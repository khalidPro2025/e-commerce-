import json, logging, os
from contextlib import asynccontextmanager
from uuid import uuid4
from arq import create_pool
from arq.connections import RedisSettings
from fastapi import Depends, FastAPI, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import text
from .config import settings
from .db import Session
from .security import require_api_key, verify_wc_signature
log=logging.getLogger("api")
@asynccontextmanager
async def lifespan(app):
    app.state.arq=await create_pool(RedisSettings.from_dsn(settings.redis_url))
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
@app.post("/webhooks/woocommerce")
async def webhook(request:Request,x_wc_webhook_signature:str|None=Header(None),x_wc_webhook_topic:str|None=Header(None)):
    body=await request.body()
    if len(body)>2*1024*1024: raise HTTPException(413,"Webhook too large")
    if not verify_wc_signature(body,x_wc_webhook_signature): raise HTTPException(401,"Invalid signature")
    try: order=json.loads(body)
    except (ValueError,UnicodeDecodeError): return {"received":"ping"}
    if not isinstance(order,dict) or "id" not in order or "status" not in order: return {"received":"ignored"}
    try:
        await request.app.state.arq.enqueue_job("process_order",order,_job_id=f"order-{order['id']}-{order.get('date_modified_gmt')}")
    except Exception:
        log.exception("Redis unavailable"); raise HTTPException(503,"Queue unavailable")
    return {"received":x_wc_webhook_topic}
TASKS={"orders-push":"push_orders","orders-reconcile":"reconcile_orders","stock-pull":"pull_products","stock-push":"push_stock","excel-export":"export_excel","excel-import":"import_inbox"}
@app.post("/sync/{task}",status_code=202,dependencies=[Depends(require_api_key)])
async def trigger(task:str,request:Request):
    if task not in TASKS: raise HTTPException(404,"Unknown task")
    if not settings.wc_enabled and (task=="stock-push" or task=="orders-push" and not (settings.medusa_enabled and settings.medusa_push_tracking) or task in ("orders-reconcile","stock-pull") and not settings.medusa_enabled): raise HTTPException(503,"WooCommerce non configuré")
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
