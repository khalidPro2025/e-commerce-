import httpx
from .config import settings
FIELDS = "id,display_id,status,created_at,updated_at,email,currency_code,total,*items,*shipping_address"
VARIANT_FIELDS = ("id,title,sku,manage_inventory,product.id,product.title,inventory_items.required_quantity,"
    "inventory_items.inventory.location_levels.stocked_quantity,inventory_items.inventory.location_levels.reserved_quantity")
def client():
    return httpx.AsyncClient(base_url=settings.medusa_url.rstrip("/"), auth=(settings.medusa_secret_api_key, ""), timeout=30)
def to_order(o):
    """Met une commande Medusa au format attendu par repository.flatten_order."""
    a = o.get("shipping_address") or {}
    address = {"first_name": a.get("first_name") or "", "last_name": a.get("last_name") or "",
        "address_1": a.get("address_1") or "", "postcode": a.get("postal_code") or "",
        "city": a.get("city") or "", "country": (a.get("country_code") or "").upper()}
    return {"id": o["display_id"], "status": o.get("status"), "date_created_gmt": o.get("created_at"),
        "date_modified_gmt": o.get("updated_at"), "total": o.get("total"),
        "currency": (o.get("currency_code") or "").upper(), "billing": {**address, "email": o.get("email")},
        "shipping": address,
        "line_items": [{"quantity": i.get("quantity"), "name": i.get("product_title") or i.get("title"),
            "sku": i.get("variant_sku") or ""} for i in o.get("items") or []]}
async def iter_orders(c, since=None):
    offset = 0
    while True:
        params = {"fields": FIELDS, "limit": 100, "offset": offset, "order": "updated_at"}
        if since: params["updated_at[$gt]"] = since
        r = await c.get("/admin/orders", params=params)
        r.raise_for_status(); orders = r.json()["orders"]
        for o in orders: yield to_order(o)
        if len(orders) < 100: return
        offset += 100
def available_stock(variant):
    """Stock vendable (en rayon moins réservé), tous emplacements. None si le stock n'est pas suivi."""
    if not variant.get("manage_inventory") or not variant.get("inventory_items"): return None
    return min(int(sum((l.get("stocked_quantity") or 0) - (l.get("reserved_quantity") or 0)
                       for l in (i.get("inventory") or {}).get("location_levels") or []) // (i.get("required_quantity") or 1))
               for i in variant["inventory_items"])
async def iter_variants(c):
    offset = 0
    while True:
        r = await c.get("/admin/product-variants", params={"fields": VARIANT_FIELDS, "limit": 100, "offset": offset})
        r.raise_for_status(); variants = r.json()["variants"]
        for v in variants: yield v
        if len(variants) < 100: return
        offset += 100
