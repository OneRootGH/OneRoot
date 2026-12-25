"""Check inventory valuation expressions without requiring a database connection."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest


class InventoryValuationTests(unittest.TestCase):
    def evaluate(self, products):
        tree = ast.parse((Path(__file__).resolve().parents[1] / "oneroot_erp/app.py").read_text())
        names = {"stock_value", "discard_value", "missing_cost_count", "stock_review_items"}
        statements = [node for node in ast.walk(tree) if isinstance(node, ast.Assign)
                      and any(isinstance(target, ast.Name) and target.id in names
                              for target in node.targets)]
        namespace = {
            "products": products,
            "product_tracks_inventory": lambda item: item.tracked,
            "product_uses_shared_stock": lambda item: item.shared,
            "product_expiry_status": lambda item: {"isExpired": item.expired},
        }
        exec(compile(ast.Module(body=statements, type_ignores=[]), "valuation", "exec"), namespace)
        return namespace

    def item(self, quantity=10, cost=2, **changes):
        values = dict(quantity_on_hand=quantity, cost_price=cost, active=True,
                      quantity_known=True, tracked=True, shared=False, expired=False)
        values.update(changes)
        return SimpleNamespace(**values)

    def test_exclusions_and_review_flags(self):
        result = self.evaluate([
            self.item(), self.item(expired=True), self.item(quantity=-5),
            self.item(cost=None), self.item(cost=0), self.item(cost=-2),
            self.item(shared=True), self.item(tracked=False),
            self.item(quantity_known=False), self.item(active=False),
        ])
        self.assertEqual(result["stock_value"], 20)
        self.assertEqual(result["discard_value"], 20)
        self.assertEqual(result["missing_cost_count"], 3)
        self.assertEqual(len(result["stock_review_items"]), 5)

    def test_quantity_times_cost_and_rounding(self):
        result = self.evaluate([self.item(quantity=3, cost=1.335), self.item(quantity=2, cost=4)])
        self.assertEqual(result["stock_value"], 12.0)


if __name__ == "__main__":
    unittest.main()
