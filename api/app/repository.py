from datetime import datetime
from decimal import Decimal
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from .db import MedusaId, MedusaOrder, Order, Product, Session, SyncState
VALID_STATUSES = ["pending", "processing", "on-hold", "completed", "cancelled", "refunded", "failed"]
def _dt(s):
    if not s: return None
    return datetime.fromisoformat(s.replace("Z", "+00:00")).replace(tzinfo=None)
def _clean(v):
    if v is None: return None
    return str(v).strip() or None
def flatten_order(o):
    b, sh = o.get("billing") or {}, o.get("shipping") or {}
    return dict(id=o["id"], date_created=_dt(o.get("date_created_gmt")),
        date_modified=_dt(o.get("date_modified_gmt")), status=o.get("status"),
        customer=f"{b.get('first_name', '')} {b.get('last_name', '')}".strip(), email=b.get("email"),
        total=Decimal(str(o.get("total") or "0")), currency=o.get("currency"),
        items="; ".join(f"{i.get('quantity', 0)}x {i.get('name', '')} ({i.get('sku', '')})" for i in o.get("line_items", [])),
        shipping_address=f"{sh.get('address_1', '')}, {sh.get('postcode', '')} {sh.get('city', '')}, {sh.get('country', '')}")
async def upsert_order(o):
    data = flatten_order(o)
    stmt = insert(Order).values(**data)
    stmt = stmt.on_conflict_do_update(index_elements=[Order.id],
        set_={**{k: stmt.excluded[k] for k in data if k != "id"}, "updated_at": func.now()},
        where=Order.date_modified.is_(None) | (Order.date_modified <= stmt.excluded.date_modified)).returning(Order.id)
    async with Session() as s:
        row = (await s.execute(stmt)).first()
        await s.commit()
    return "applied" if row else "ignored_stale"
async def upsert_product(d, parent=None):
    name = d.get("name")
    if not name and parent:
        name = f"{parent['name']} - " + ", ".join(a.get("option", "") for a in d.get("attributes", []))
    vals = dict(id=d["id"], parent_id=parent["id"] if parent else 0, sku=d.get("sku") or None,
                name=name, stock_quantity=d.get("stock_quantity"))
    stmt = insert(Product).values(**vals)
    stmt = stmt.on_conflict_do_update(index_elements=[Product.id],
        set_={k: stmt.excluded[k] for k in vals if k != "id"} | {"updated_at": func.now()})
    async with Session() as s:
        await s.execute(stmt); await s.commit()
async def local_id(medusa_id):
    async with Session() as s:
        await s.execute(insert(MedusaId).values(medusa_id=medusa_id).on_conflict_do_nothing(index_elements=[MedusaId.medusa_id]))
        await s.commit()
        return await s.scalar(select(MedusaId.id).where(MedusaId.medusa_id == medusa_id))
async def link_order(display_id, medusa_id):
    stmt = insert(MedusaOrder).values(display_id=display_id, medusa_id=medusa_id)
    async with Session() as s:
        await s.execute(stmt.on_conflict_do_update(index_elements=[MedusaOrder.display_id], set_={"medusa_id": medusa_id}))
        await s.commit()
async def settle_matching_stock():
    async with Session() as s:
        await s.execute(update(Product).where(Product.sync_status == "pending", Product.stock_quantity == Product.target_stock).values(sync_status="done"))
        await s.commit()
async def get_state(key):
    async with Session() as s:
        row = await s.get(SyncState, key)
        return row.value if row else None
async def set_state(key, value):
    stmt = insert(SyncState).values(key=key, value=value)
    stmt = stmt.on_conflict_do_update(index_elements=[SyncState.key], set_={"value": value})
    async with Session() as s:
        await s.execute(stmt); await s.commit()
async def apply_manual_orders(rows):
    rep = {"updated": 0, "unchanged": 0, "errors": []}
    async with Session() as s:
        for r in rows:
            oid, target, tracking = r.get("order_id"), _clean(r.get("statut_cible")), _clean(r.get("numero_suivi"))
            if oid in (None, "") or not (target or tracking): continue
            if target and target not in VALID_STATUSES:
                rep["errors"].append(f"#{oid}: statut invalide"); continue
            try: o = await s.get(Order, int(oid))
            except (TypeError, ValueError):
                rep["errors"].append(f"#{oid}: identifiant invalide"); continue
            if not o:
                rep["errors"].append(f"#{oid}: commande inconnue"); continue
            if not r.get("revision") or not o.updated_at or str(r["revision"]) != o.updated_at.isoformat():
                rep["errors"].append(f"#{oid}: version obsolete, telecharger un nouvel export"); continue
            if (o.target_status, o.tracking_number) == (target, tracking):
                rep["unchanged"] += 1; continue
            o.target_status, o.tracking_number = target, tracking
            o.sync_status, o.sync_error = "pending", None
            rep["updated"] += 1
        await s.commit()
    return rep
async def apply_manual_stock(rows):
    rep = {"updated": 0, "unchanged": 0, "errors": []}
    async with Session() as s:
        for r in rows:
            pid, raw = r.get("product_id"), r.get("stock_cible")
            if pid in (None, "") or raw in (None, ""): continue
            try:
                qty = int(raw)
                if qty < 0 or str(raw).strip() != str(qty): raise ValueError
                p = await s.get(Product, int(pid))
            except (TypeError, ValueError):
                rep["errors"].append(f"produit {pid}: quantité ou identifiant invalide"); continue
            if not p:
                rep["errors"].append(f"produit {pid}: inconnu"); continue
            if not r.get("revision") or not p.updated_at or str(r["revision"]) != p.updated_at.isoformat():
                rep["errors"].append(f"produit {pid}: version obsolete, telecharger un nouvel export"); continue
            if p.target_stock == qty and p.sync_status in ("pending", "done"):
                rep["unchanged"] += 1; continue
            p.target_stock, p.sync_status, p.sync_error = qty, "pending", None
            rep["updated"] += 1
        await s.commit()
    return rep
