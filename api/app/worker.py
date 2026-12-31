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
from . import excel_service as xl, repository as repo, medusa_client as medusa
from .config import settings
from .db import Order, Product, Session, engine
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
    ok=ko=0
    async with Session() as s, medusa.client() as c:
        rows=(await s.scalars(select(Order).where(Order.sync_status=="pending").order_by(Order.id))).all()
        for o in rows:
            try:
                await medusa.apply_order_change(c,o.id,o.target_status,o.tracking_number)
                o.sync_status,o.sync_error="done",None; ok+=1
            except Exception as e:
                if transient(e):
                    await s.commit(); raise
                detail = e.response.text if isinstance(e, httpx.HTTPStatusError) else ""
                o.sync_status="error"; o.sync_error=f"{e}: {detail}"[:200]; ko+=1
        await s.commit()
    if ok or ko: await enqueue(ctx,"export_excel",5)
    return {"ok":ok,"errors":ko}
@retry_on_error
@single("orders-reconcile",1800)
async def reconcile_orders(ctx):
    since=await repo.get_state("orders_last_sync")
    started=datetime.now(timezone.utc); n=0
    params={"updated_at[gte]":since} if since else {}
    async with medusa.client() as c:
        async for o in medusa.iter_paginated(c,"/admin/orders","orders",fields="+summary,+items,+currency_code,+email,+customer.first_name,+customer.last_name,+customer.phone,+billing_address.first_name,+billing_address.last_name,+billing_address.phone,+shipping_address.phone,+shipping_address.address_1,+shipping_address.city,+shipping_address.postal_code,+shipping_address.country_code",**params):
            await repo.upsert_order(o); n+=1
    await repo.set_state("orders_last_sync",started.isoformat())
    await enqueue(ctx,"export_excel",5)
    return {"orders":n}
@retry_on_error
@single("stock-pull",1800)
async def pull_products(ctx):
    n=0
    async with medusa.client() as c:
        async for item in medusa.iter_paginated(c,"/admin/inventory-items","inventory_items",fields="id,sku"):
            r=await c.get(f"/admin/inventory-items/{item['id']}/location-levels"); r.raise_for_status()
            levels=r.json().get("inventory_levels",[])
            await repo.upsert_product({"id":item["id"],"sku":item.get("sku"),"name":item.get("sku"),
                                       "stock_quantity":sum(l.get("stocked_quantity") or 0 for l in levels)})
            n+=1
    await repo.settle_matching_stock(); await enqueue(ctx,"export_excel",5)
    return {"products":n}
@retry_on_error
@single("stock-push")
async def push_stock(ctx):
    # safety guard: stock writes to Medusa stay disabled until an inventory design is validated
    return {"disabled": True, "reason": "Stock absolute writes require inventory freeze"}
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
