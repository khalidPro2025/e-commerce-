import tempfile
import unittest
from pathlib import Path
from openpyxl import Workbook
from app.excel_service import write_export, parse_workbook, ORDER_HEADERS, STOCK_HEADERS
class ExcelTests(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "test.xlsx"
            write_export([[1, None, "pending", "Client", None, 5.0, "EUR", None, None, None, None, "", None, None, "2026-01-01T00:00:00"]], [[2,0,"sku","Produit",4,None,"",None,"2026-01-01T00:00:00"]], path)
            orders, products = parse_workbook(path)
            self.assertEqual(orders[0]["order_id"], 1)
            self.assertEqual(products[0]["product_id"], 2)
    def test_reject_missing_sheet(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "invalid.xlsx"
            Workbook().save(path)
            with self.assertRaises(ValueError): parse_workbook(path)
if __name__ == "__main__": unittest.main()
