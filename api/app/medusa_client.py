import httpx
from .config import settings

def client():
    return httpx.AsyncClient(base_url=settings.medusa_url.rstrip("/"), auth=(settings.medusa_secret_api_key, ""), timeout=30)

async def iter_paginated(c, url, key, **params):
    offset, limit = 0, 100
    while True:
        query = {**{k: v for k, v in params.items() if v is not None}, "limit": limit, "offset": offset}
        r = await c.get(url, params=query); r.raise_for_status()
        body = r.json(); data = body.get(key, [])
        for item in data: yield item
        offset += len(data)
        if not data or offset >= body.get("count", 0): return

async def _add_tracking(c, order_id, tracking):
    r = await c.get(f"/admin/orders/{order_id}", params={"fields": "+items,+items.detail,+fulfillments"}); r.raise_for_status()
    order = r.json()["order"]
    pending = [{"id": i["id"], "quantity": i["quantity"] - ((i.get("detail") or {}).get("fulfilled_quantity") or 0)} for i in order.get("items", [])]
    pending = [p for p in pending if p["quantity"] > 0]
    if not pending: return
    open_f = lambda f: f.get("shipped_at") is None and f.get("canceled_at") is None
    if not any(open_f(f) for f in order.get("fulfillments", [])):
        r = await c.post(f"/admin/orders/{order_id}/fulfillments", json={"items": pending}); r.raise_for_status()
        r = await c.get(f"/admin/orders/{order_id}", params={"fields": "+fulfillments"}); r.raise_for_status()
        order = r.json()["order"]
    candidates = [f for f in order.get("fulfillments", []) if open_f(f)]
    if not candidates: return
    r = await c.post(f"/admin/orders/{order_id}/fulfillments/{candidates[-1]['id']}/shipments", json={"labels": [{"tracking_number": tracking, "tracking_url": "", "label_url": ""}]}); r.raise_for_status()

async def apply_order_change(c, order_id, status, tracking):
    if tracking: await _add_tracking(c, order_id, tracking)
    if status == "completed":
        r = await c.post(f"/admin/orders/{order_id}/complete"); r.raise_for_status()
    elif status == "cancelled":
        r = await c.post(f"/admin/orders/{order_id}/cancel"); r.raise_for_status()
    elif status:
        raise ValueError(f"statut non gere: {status}")
