import httpx
from .config import settings
def client():
    return httpx.AsyncClient(base_url=settings.wc_url.rstrip("/") + "/wp-json/wc/v3", auth=(settings.wc_consumer_key, settings.wc_consumer_secret), timeout=30)
async def iter_paginated(c, url, **params):
    params = {k:v for k,v in params.items() if v is not None}
    page = 1
    while True:
        r = await c.get(url, params={**params, "per_page":100, "page":page})
        r.raise_for_status(); data = r.json()
        for item in data: yield item
        if len(data) < 100: return
        page += 1
async def update_order(c, order_id, status, tracking):
    payload = {}
    if status: payload["status"] = status
    if tracking: payload["meta_data"] = [{"key":"_tracking_number", "value":tracking}]
    if not payload: return
    r = await c.put(f"/orders/{order_id}", json=payload); r.raise_for_status()
async def batch_stock(c, parent_id, items):
    url = "/products/batch" if parent_id == 0 else f"/products/{parent_id}/variations/batch"
    r = await c.post(url, json={"update":[{"id":i,"manage_stock":True,"stock_quantity":q} for i,q in items]})
    r.raise_for_status(); return r.json()
