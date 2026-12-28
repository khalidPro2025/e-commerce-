import unittest
from app.repository import flatten_order, _dt
class RepositoryTests(unittest.TestCase):
    def test_flatten(self):
        order = {"id":42,"status":"processing","date_modified_gmt":"2026-01-01T10:00:00","billing":{"first_name":"A","last_name":"B"},"line_items":[]}
        result = flatten_order(order)
        self.assertEqual(result["customer"], "A B")
        self.assertEqual(result["id"],42)
    def test_date(self):
        self.assertEqual(_dt("2026-01-01T00:00:00Z").year,2026)
if __name__ == "__main__": unittest.main()
