import os
import zipfile
from pathlib import Path
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from .repository import VALID_STATUSES
ORDER_HEADERS = ["order_id", "date", "statut", "client", "email", "total", "devise", "articles", "adresse_livraison", "statut_cible", "numero_suivi", "traite", "erreur", "maj_le", "revision"]
STOCK_HEADERS = ["product_id", "parent_id", "sku", "nom", "stock_woo", "stock_cible", "traite", "erreur", "revision"]
LABEL = {"pending": "EN ATTENTE", "done": "OUI", "error": "ERREUR", None: ""}
def order_row(o):
    return [o.id, o.date_created, o.status, o.customer, o.email, float(o.total or 0), o.currency, o.items, o.shipping_address, o.target_status, o.tracking_number, LABEL.get(o.sync_status, ""), o.sync_error, o.updated_at, o.updated_at.isoformat() if o.updated_at else None]
def product_row(p):
    return [p.id, p.parent_id, p.sku, p.name, p.stock_quantity, p.target_stock if p.sync_status in ("pending", "error") else None, LABEL.get(p.sync_status, ""), p.sync_error, p.updated_at.isoformat() if p.updated_at else None]
def _sheet(wb, name, headers, rows, inputs):
    ws = wb.create_sheet(name); ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)
        if cell.value in inputs: cell.fill = PatternFill("solid", fgColor="FFF2CC")
    for row in rows: ws.append(row)
    ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
    return ws
def write_export(orders, products, path: Path):
    wb = Workbook(); wb.remove(wb.active)
    ws = _sheet(wb, "Commandes", ORDER_HEADERS, orders, {"statut_cible", "numero_suivi"})
    dv = DataValidation(type="list", formula1='"' + ",".join(VALID_STATUSES) + '"', allow_blank=True)
    ws.add_data_validation(dv)
    col = ORDER_HEADERS.index("statut_cible") + 1
    dv.add(f"{ws.cell(2, col).coordinate}:{ws.cell(max(len(orders) + 1, 2000), col).coordinate}")
    _sheet(wb, "Stock", STOCK_HEADERS, products, {"stock_cible"})
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    wb.save(tmp); os.replace(tmp, path)
def parse_workbook(path: Path):
    with zipfile.ZipFile(path) as z:
        if len(z.infolist()) > 300 or sum(i.file_size for i in z.infolist()) > 50 * 1024 * 1024:
            raise ValueError("Classeur trop volumineux ou suspect")
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        def rows(name):
            if name not in wb.sheetnames: return []
            it = wb[name].iter_rows(values_only=True)
            headers = [str(x).strip() if x is not None else "" for x in next(it, [])]
            if not headers: return []
            return [dict(zip(headers, r)) for r in it]
        if "Commandes" not in wb.sheetnames or "Stock" not in wb.sheetnames:
            raise ValueError("Feuilles Commandes et Stock requises")
        orders, stock = rows("Commandes"), rows("Stock")
        if orders and not {"order_id", "revision", "statut_cible", "numero_suivi"}.issubset(orders[0]):
            raise ValueError("Colonnes Commandes invalides")
        if stock and not {"product_id", "revision", "stock_cible"}.issubset(stock[0]):
            raise ValueError("Colonnes Stock invalides")
        return orders, stock
    finally: wb.close()
