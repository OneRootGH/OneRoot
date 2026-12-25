"""Check inventory valuation expressions without requiring a database connection."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest


class InventoryValuationTests(unittest.TestCase):
    def evaluate(self, products):
        tree = ast.parse((Path(__file__).resolve().parents[1] / "oneroot_erp/app.py").read_text())
        statements = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                      and node.name == "inventory_valuation"]
        namespace = {
            "products": products,
            "product_tracks_inventory": lambda item: item.tracked,
            "product_uses_shared_stock": lambda item: item.shared,
            "product_expiry_status": lambda item: {"isExpired": item.expired},
            "parse_amount": lambda value: float(value or 0),
        }
        exec(compile(ast.Module(body=statements, type_ignores=[]), "valuation", "exec"), namespace)
        return namespace["inventory_valuation"](products)

    def item(self, quantity=10, cost=2, **changes):
        values = dict(quantity_on_hand=quantity, cost_price=cost, active=True,
                      quantity_known=True, tracked=True, track_inventory=True, shared=False, expired=False)
        values.update(changes)
        return SimpleNamespace(**values)

    def test_exclusions_and_review_flags(self):
        result = self.evaluate([
            self.item(), self.item(expired=True), self.item(quantity=-5),
            self.item(cost=None), self.item(cost=0), self.item(cost=-2),
            self.item(shared=True), self.item(tracked=False),
            self.item(quantity_known=False), self.item(active=False),
        ])
        self.assertEqual(result["usable"], 20)
        self.assertEqual(result["expired"], 20)
        self.assertEqual(result["inactive"], 20)
        self.assertEqual(result["recorded"], 60)
        self.assertEqual(result["missing_cost_count"], 3)
        self.assertEqual(len(result["review_items"]), 5)

    def test_quantity_times_cost_and_rounding(self):
        result = self.evaluate([self.item(quantity=3, cost=1.335), self.item(quantity=2, cost=4)])
        self.assertEqual(result["usable"], 12.0)

    def test_all_items_beyond_old_300_limit(self):
        result = self.evaluate([self.item() for _ in range(350)])
        self.assertEqual(result["usable"], 7000)
        self.assertEqual(result["eligible_count"], 350)

    def test_untracked_equipment_and_expired_inactive_not_double_counted(self):
        result = self.evaluate([self.item(track_inventory=False),
                                self.item(active=False, expired=True)])
        self.assertEqual(result["usable"], 0)
        self.assertEqual(result["expired"], 20)
        self.assertEqual(result["inactive"], 0)
        self.assertEqual(result["recorded"], 20)

    def test_both_pages_call_shared_valuation_without_row_cap(self):
        source = (Path(__file__).resolve().parents[1] / "oneroot_erp/app.py").read_text()
        tree = ast.parse(source)
        for name in ("inventory", "profits_page"):
            function = next(node for node in ast.walk(tree)
                            if isinstance(node, ast.FunctionDef) and node.name == name)
            self.assertTrue(any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                                and node.func.id == "inventory_valuation"
                                for node in ast.walk(function)))

    def test_inventory_purchases_and_linked_petty_not_deducted_twice(self):
        tree = ast.parse((Path(__file__).resolve().parents[1] / "oneroot_erp/app.py").read_text())
        functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                     and node.name in {"operating_expense_amount", "petty_cash_operating_expense_amount"}]
        # Remove annotations so these accounting rules can run without application dependencies.
        for function in functions:
            function.returns = None
            for argument in function.args.args:
                argument.annotation = None
        namespace = {"normalize_text": lambda value: str(value or "").strip(),
                     "parse_amount": lambda value: float(value or 0)}
        exec(compile(ast.Module(body=functions, type_ignores=[]), "expenses", "exec"), namespace)
        expense = namespace["operating_expense_amount"]
        petty = namespace["petty_cash_operating_expense_amount"]
        for category in ("Stock Purchase", "Water Stock Purchase", "Restock Purchase"):
            self.assertEqual(expense(SimpleNamespace(payload={"category": category}, amount=500)), 0)
        self.assertEqual(petty({"transactionTypeId": "Restock Purchase", "amount": 500}), 0)
        self.assertEqual(petty({"transactionTypeId": "Transport", "amount": 40,
                               "linkedExpenseId": "expense-1"}), 0)
        costs = expense(SimpleNamespace(payload={"category": "Transport"}, amount=40))
        self.assertEqual(1000 - 600 - costs, 360)


if __name__ == "__main__":
    unittest.main()
