import json, logging, os
from contextlib import asynccontextmanager
from uuid import uuid4
from arq import create_pool
from arq.connections import RedisSettings
from fastapi import Depends, FastAPI, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import text, select, func, or_
from .config import settings
from .db import Session, Order, Product
from .security import require_api_key
log=logging.getLogger("api")
@asynccontextmanager
async def lifespan(app):
    app.state.arq=await create_pool(RedisSettings.from_dsn(settings.redis_url))
    async with Session() as s:
        await s.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS phone VARCHAR(40)"))
        await s.commit()
    yield
    await app.state.arq.aclose()
app=FastAPI(title="Order Automation API",lifespan=lifespan)
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(CORSMiddleware,allow_origins=["https://logistique.senegalnature.com"],allow_methods=["GET","POST"],allow_headers=["X-API-Key"],allow_credentials=False)
@app.get("/health")
async def health(request:Request):
    await request.app.state.arq.ping()
    async with Session() as s: await s.execute(text("select 1"))
    return {"status":"ok"}
TASKS={"orders-push":"push_orders","orders-reconcile":"reconcile_orders","stock-pull":"pull_products","stock-push":"push_stock","excel-export":"export_excel","excel-import":"import_inbox"}
@app.post("/sync/{task}",status_code=202,dependencies=[Depends(require_api_key)])
async def trigger(task:str,request:Request):
    if task not in TASKS: raise HTTPException(404,"Unknown task")
    job=await request.app.state.arq.enqueue_job(TASKS[task],_job_id=TASKS[task])
    return {"enqueued":bool(job),"task":TASKS[task]}
@app.get("/export/commandes.xlsx",dependencies=[Depends(require_api_key)])
async def download():
    if not settings.export_path.exists(): raise HTTPException(404,"Export not ready")
    return FileResponse(settings.export_path,filename="commandes.xlsx")
@app.post("/import/excel",status_code=202,dependencies=[Depends(require_api_key)])
async def upload(file:UploadFile,request:Request):
    limit=settings.max_upload_mb*1024*1024
    data=await file.read(limit+1)
    if len(data)>limit: raise HTTPException(413,"File too large")
    if not (file.filename or "").lower().endswith(".xlsx") or data[:2]!=b"PK": raise HTTPException(415,"Expected XLSX")
    dest=settings.inbox / f"{uuid4().hex}.xlsx"; part=dest.with_name(dest.name+".part")
    part.write_bytes(data); os.replace(part,dest)
    await request.app.state.arq.enqueue_job("import_inbox",_job_id="import_inbox",_defer_by=6)
    return {"accepted":dest.name}
@app.get("/admin/dlq",dependencies=[Depends(require_api_key)])
async def dlq(request:Request,limit:int=50):
    limit=max(1,min(limit,100))
    return [json.loads(x) for x in await request.app.state.arq.lrange("dlq",0,limit-1)]
@app.get("/admin/orders", dependencies=[Depends(require_api_key)])
async def admin_orders(q: str="", limit: int=100):
    limit=max(1,min(limit,500))
    async with Session() as s:
        st=select(Order)
        if q:
            x=f"%{q.strip()}%"; st=st.where(or_(Order.id.ilike(x),Order.customer.ilike(x),Order.email.ilike(x),Order.phone.ilike(x)))
        rows=(await s.scalars(st.order_by(Order.date_created.desc()).limit(limit))).all()
    return [dict(id=o.id,date=o.date_created,customer=o.customer,phone=o.phone,email=o.email,items=o.items,total=float(o.total or 0),paid=float(o.paid_amount or 0),currency=o.currency,payment_status=o.status,order_status=o.target_status or o.status,tracking=o.tracking_number) for o in rows]
@app.get("/admin/stocks", dependencies=[Depends(require_api_key)])
async def admin_stocks(q: str="", limit: int=500):
    limit=max(1,min(limit,1000))
    async with Session() as s:
        st=select(Product)
        if q:
            x=f"%{q.strip()}%"; st=st.where(or_(Product.name.ilike(x),Product.sku.ilike(x)))
        rows=(await s.scalars(st.order_by(Product.name).limit(limit))).all()
    return [dict(id=p.id,sku=p.sku,name=p.name,stock=p.stock_quantity,target_stock=p.target_stock,sync_status=p.sync_status) for p in rows]
@app.get("/admin/stats", dependencies=[Depends(require_api_key)])
async def admin_stats():
    async with Session() as s:
        total=(await s.scalar(select(func.count()).select_from(Order))) or 0
        confirmed=(await s.scalar(select(func.count()).select_from(Order).where(Order.status.in_(["completed","processing"])))) or 0
        cancelled=(await s.scalar(select(func.count()).select_from(Order).where(Order.status.in_(["cancelled","refunded","failed"])))) or 0
        revenue=(await s.scalar(select(func.coalesce(func.sum(Order.total),0)).select_from(Order).where(Order.status.in_(["completed","processing"])))) or 0
        low=(await s.scalar(select(func.count()).select_from(Product).where(Product.stock_quantity.is_not(None),Product.stock_quantity<=3))) or 0
        received=(await s.scalar(select(func.coalesce(func.sum(Order.paid_amount),0)).select_from(Order))) or 0
        return dict(orders=total,confirmed=confirmed,cancelled=cancelled,revenue=float(revenue),low_stock=low,paid=float(received))

@app.post("/admin/orders/{order_id}/confirm", status_code=202, dependencies=[Depends(require_api_key)])
async def confirm_order(order_id: str):
    from sqlalchemy import update
    async with Session() as s:
        res = await s.execute(update(Order).where(Order.id == order_id).values(target_status="completed", sync_status="pending", sync_error=None))
        await s.commit()
        if res.rowcount == 0:
            raise HTTPException(404, "Unknown order")
    return {"order": order_id, "target_status": "completed", "sync": "pending"}

@app.post("/admin/orders/{order_id}/tracking", status_code=202, dependencies=[Depends(require_api_key)])
async def set_tracking(order_id: str, request: Request):
    from sqlalchemy import update
    body = await request.json()
    tracking = str(body.get("tracking") or "").strip()[:100]
    if not tracking:
        raise HTTPException(400, "Missing tracking")
    async with Session() as s:
        res = await s.execute(update(Order).where(Order.id == order_id).values(tracking_number=tracking, sync_status="pending", sync_error=None))
        await s.commit()
        if res.rowcount == 0:
            raise HTTPException(404, "Unknown order")
    return {"order": order_id, "tracking": tracking, "sync": "pending"}
