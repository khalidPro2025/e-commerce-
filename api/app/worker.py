import asyncio, json, logging, shutil, time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from functools import wraps
from itertools import batched
import httpx
from arq import Retry, cron
from arq.connections import RedisSettings
from sqlalchemy import select
from sqlalchemy.exc import InterfaceError, OperationalError
from . import excel_service as xl, medusa_client as medusa, repository as repo, woo_client as woo
from .config import settings
from .db import MedusaOrder, Order, Product, Session, engine
log = logging.getLogger("worker")
def transient(e):
    if isinstance(e, httpx.HTTPStatusError): return e.response.status_code in (429, 500, 502, 503, 504)
    return isinstance(e, (httpx.TransportError, OperationalError, InterfaceError, OSError))
def retry_on_error(fn):
    @wraps(fn)
    async def wrapper(ctx, *args, **kwargs):
        try: return await fn(ctx, *args, **kwargs)
        except Exception as e:
            if transient(e) and ctx["job_try"] < settings.max_tries:
                raise Retry(defer=10 * 2 ** ctx["job_try"]) from e
            log.exception("Echec definitif: %s", fn.__name__)
            await ctx["redis"].lpush("dlq", json.dumps({"fn":fn.__name__,"args":args,"error":repr(e),"at":datetime.now(timezone.utc).isoformat()},default=str))
            await ctx["redis"].ltrim("dlq", 0, 999)
            return {"error":str(e), "dead_letter":True}
    return wrapper
def single(name, ttl=600):
    def deco(fn):
        @wraps(fn)
        async def wrapper(ctx, *args, **kwargs):
            lock = ctx["redis"].lock("lock:"+name, timeout=ttl, blocking=False)
            if not await lock.acquire(blocking=False): return "already running"
            try: return await fn(ctx, *args, **kwargs)
            finally:
                try: await lock.release()
                except Exception: log.warning("Lock expired: %s", name)
        return wrapper
    return deco
async def enqueue(ctx, name, delay=0):
    await ctx["redis"].enqueue_job(name, _job_id=name, _defer_by=delay)
@retry_on_error
async def process_order(ctx, order):
    result = await repo.upsert_order(order)
    await enqueue(ctx, "export_excel", 10)
    return result
@retry_on_error
@single("orders-push")
async def push_orders(ctx):
    if settings.medusa_enabled:
        if not settings.medusa_push_tracking: return {"disabled": True, "reason": "MEDUSA_PUSH_TRACKING désactivé"}
        return await push_to_medusa(ctx)
    if not settings.wc_enabled: return {"disabled": True, "reason": "Aucune boutique configurée"}
    ok=ko=0
    async with Session() as s, woo.client() as c:
        rows=(await s.scalars(select(Order).where(Order.sync_status=="pending").order_by(Order.id))).all()
        for o in rows:
            try:
                await woo.update_order(c,o.id,o.target_status,o.tracking_number)
                o.sync_status,o.sync_error="done",None; ok+=1
            except httpx.HTTPStatusError as e:
                if transient(e):
                    await s.commit(); raise
                o.sync_status="error"; o.sync_error=f"{e.response.status_code}: {e.response.text[:200]}"; ko+=1
            await s.commit()
    if ok or ko: await enqueue(ctx,"export_excel",5)
    return {"ok":ok,"errors":ko}
async def push_to_medusa(ctx):
    ok=ko=0
    async with Session() as s, medusa.client() as c:
        rows=(await s.scalars(select(Order).where(Order.sync_status=="pending").order_by(Order.id))).all()
        for o in rows:
            try:
                link=await s.get(MedusaOrder,o.id)
                if not link: raise medusa.Refused("commande inconnue de Medusa")
                await medusa.ship_order(c,link.medusa_id,o.target_status,o.tracking_number,settings.medusa_notify_customer)
                o.sync_status,o.sync_error="done",None; ok+=1
            except medusa.Refused as e:
                o.sync_status,o.sync_error="error",str(e); ko+=1
            except httpx.HTTPStatusError as e:
                if transient(e): raise
                o.sync_status,o.sync_error="error",f"{e.response.status_code}: {e.response.text[:200]}"; ko+=1
            await s.commit()
    if ok or ko: await enqueue(ctx,"export_excel",5)
    return {"ok":ok,"errors":ko}
@retry_on_error
@single("orders-reconcile",1800)
async def reconcile_orders(ctx):
    if settings.medusa_enabled: key="medusa_orders_last_sync"
    elif settings.wc_enabled: key="orders_last_sync"
    else: return {"disabled": True, "reason": "Aucune boutique configurée"}
    since=await repo.get_state(key)
    started=datetime.now(timezone.utc)
    n=0
    if settings.medusa_enabled:
        async with medusa.client() as c:
            async for o in medusa.iter_orders(c,since+"Z" if since else None):
                await repo.upsert_order(o); await repo.link_order(o["id"],o["medusa_id"]); n+=1
    else:
        async with woo.client() as c:
            async for o in woo.iter_paginated(c,"/orders",orderby="modified",order="asc",dates_are_gmt="true",modified_after=since):
                await repo.upsert_order(o); n+=1
    await repo.set_state(key,(started-timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%S"))
    if n: await enqueue(ctx,"export_excel",5)
    return {"orders":n}
@retry_on_error
@single("stock-pull",1800)
async def pull_products(ctx):
    n=0
    if settings.medusa_enabled:
        async with medusa.client() as c:
            async for v in medusa.iter_variants(c):
                product=v.get("product") or {}
                parent={"id":await repo.local_id(product["id"]),"name":product.get("title")} if product else None
                await repo.upsert_product({"id":await repo.local_id(v["id"]),"sku":v.get("sku"),
                    "name":" - ".join(x for x in (product.get("title"),v.get("title")) if x),
                    "stock_quantity":medusa.available_stock(v)},parent=parent); n+=1
        await repo.settle_matching_stock(); await enqueue(ctx,"export_excel",5)
        return {"products":n}
    if not settings.wc_enabled: return {"disabled": True, "reason": "Aucune boutique configurée"}
    async with woo.client() as c:
        async for p in woo.iter_paginated(c,"/products"):
            if p["type"]=="variable":
                async for v in woo.iter_paginated(c,f"/products/{p['id']}/variations"):
                    await repo.upsert_product(v,parent=p); n+=1
            else: await repo.upsert_product(p); n+=1
    await repo.settle_matching_stock(); await enqueue(ctx,"export_excel",5)
    return {"products":n}
@retry_on_error
@single("stock-push")
async def push_stock(ctx):
    if True:  # safety guard: stock pushes require a separately validated design
        return {"disabled": True, "reason": "Stock absolute writes require inventory freeze"}
    ok=ko=0
    async with Session() as s, woo.client() as c:
        rows=(await s.scalars(select(Product).where(Product.sync_status=="pending"))).all()
        groups=defaultdict(list)
        for p in rows: groups[p.parent_id].append(p)
        for parent,items in groups.items():
            for chunk in batched(items,100):
                result=await woo.batch_stock(c,parent,[(p.id,p.target_stock) for p in chunk])
                by_id={u["id"]:u for u in result.get("update",[])}
                for p in chunk:
                    u=by_id.get(p.id,{})
                    if not u or u.get("error"):
                        p.sync_status="error"; p.sync_error=str(u.get("error") or "Missing response")[:500]; ko+=1
                    else:
                        p.sync_status,p.sync_error,p.stock_quantity="done",None,p.target_stock; ok+=1
                await s.commit()
    if ok or ko: await enqueue(ctx,"export_excel",5)
    return {"ok":ok,"errors":ko}
@retry_on_error
@single("excel-export",1800)
async def export_excel(ctx):
    async with Session() as s:
        orders=[xl.order_row(o) for o in (await s.scalars(select(Order).order_by(Order.id.desc()))).all()]
        products=[xl.product_row(p) for p in (await s.scalars(select(Product).order_by(Product.parent_id,Product.id))).all()]
    await asyncio.to_thread(xl.write_export,orders,products,settings.export_path)
    return {"orders":len(orders),"products":len(products)}
@retry_on_error
@single("excel-import",1800)
async def import_inbox(ctx):
    now=time.time(); reports=[]
    files=sorted((f for f in settings.inbox.glob("*.xlsx") if not f.name.startswith("~$") and now-f.stat().st_mtime>5),key=lambda f:f.stat().st_mtime)
    for f in files:
        dest=settings.archive
        try:
            orders,stock=await asyncio.to_thread(xl.parse_workbook,f)
            if not orders and not stock: raise ValueError("No importable rows")
            reports.append({"file":f.name,"orders":await repo.apply_manual_orders(orders),"stock":await repo.apply_manual_stock(stock)})
        except Exception:
            log.exception("Rejected %s",f.name); dest=settings.rejected
        dest.mkdir(parents=True,exist_ok=True)
        shutil.move(str(f),str(dest / f"{datetime.now():%Y%m%d-%H%M%S}-{f.name}"))
    if files:
        await enqueue(ctx,"push_orders",2)
        
    return reports
async def shutdown(ctx): await engine.dispose()
class WorkerSettings:
    functions=[process_order,push_orders,reconcile_orders,pull_products,push_stock,export_excel,import_inbox]
    cron_jobs=[cron(import_inbox),cron(push_orders,minute=set(range(0,60,5))),cron(export_excel,minute=set(range(2,60,5))),cron(reconcile_orders,minute={0,15,30,45}),cron(pull_products,minute=10)]
    redis_settings=RedisSettings.from_dsn(settings.redis_url)
    on_shutdown=shutdown
    max_tries=settings.max_tries
    keep_result=0
    max_jobs=4
    job_timeout=900
