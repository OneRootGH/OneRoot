"""Portfolio receipt rules, without a production database or framework install."""
import ast
from datetime import date
import math
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load_rules():
    tree = ast.parse((ROOT / 'oneroot_erp/app.py').read_text())
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                 and node.name in {'apartment_receipt_components', 'apartment_collection_register'}]
    def parse_date(value):
        try:
            return date.fromisoformat(str(value))
        except ValueError:
            return None
    namespace = dict(Any=object, ModuleRecord=object, date=date, math=math,
                     normalize_text=lambda value: str(value or '').strip(),
                     parse_amount=lambda value: float(value or 0), parse_date=parse_date,
                     apartment_total_rent_paid=lambda p: sum(float(p.get(k) or 0) for k in ('rentPaid', 'bedRentPaid', 'mattressRentPaid')),
                     apartment_tenant_identity=lambda p: p.get('tenantPhone', p.get('tenantName', '')))
    exec(compile(ast.Module(body=functions, type_ignores=[]), 'portfolio', 'exec'), namespace)
    return namespace


class ApartmentPortfolioTests(unittest.TestCase):
    def setUp(self):
        self.rules = load_rules()

    def record(self, id='december', **payload):
        return SimpleNamespace(id=id, reference='Grace', payload=dict(tenantName='Demo tenant', tenantPhone='demo', **payload))

    def register(self, *records):
        return self.rules['apartment_collection_register'](list(records), today=date(2026, 12, 27))

    def test_only_new_400_counts_today_not_misdated_5900_opening(self):
        result = self.register(self.record(rentPaid=5900, billAmountPaid=400, billPaymentDate='2026-12-27', apartmentPaymentEntries=[
            dict(id='opening-balance', paymentDate='2026-12-27', rentAmount=5900),
            dict(id='new-receipt', paymentDate='2026-12-27', billsAmount=400, paymentMethod='Mobile Money'),
        ]))
        self.assertEqual(result['todayTotal'], 400)
        self.assertEqual(result['todayCount'], 1)
        self.assertEqual(result['undatedCount'], 1)

    def test_genuine_historical_rent_does_not_become_todays_receipt(self):
        result = self.register(self.record('may', rentPaid=5900, rentPaymentDate='2026-06-17'),
                               self.record(billAmountPaid=400, billPaymentDate='2026-12-27'))
        self.assertEqual(result['todayTotal'], 400)

    def test_undated_snapshot_has_no_invented_receipt_date(self):
        result = self.register(self.record(rentPaid=5900, month='2026-12', rentCoverageStartDate='2026-12-27'))
        self.assertEqual(result['todayTotal'], 0)
        self.assertEqual(result['undatedCount'], 1)

    def test_balance_only_is_excluded_even_with_date(self):
        result = self.register(self.record(apartmentPaymentEntries=[dict(id='opening-rent', balanceOnly=True, paymentDate='2026-12-27', rentAmount=5900)]))
        self.assertEqual(result['todayTotal'], 0)

    def test_audited_legacy_opening_date_is_no_longer_flagged(self):
        result = self.register(self.record(apartmentPaymentEntries=[
            dict(id='opening-balance', paymentDate='2026-06-17', rentAmount=5900,
                 dateCorrectionReason='Owner verified original receipt date'),
            dict(id='new', paymentDate='2026-12-27', billsAmount=400),
        ]))
        self.assertEqual(result['todayTotal'], 400)
        self.assertEqual(result['undatedCount'], 0)

    def test_matching_amounts_without_shared_reference_are_distinct(self):
        result = self.register(self.record(apartmentPaymentEntries=[dict(id='a', paymentDate='2026-12-27', billsAmount=200), dict(id='b', paymentDate='2026-12-27', billsAmount=200)]))
        self.assertEqual(result['todayTotal'], 400)
        self.assertEqual(result['todayCount'], 2)

    def test_copied_transaction_reference_is_counted_once(self):
        result = self.register(self.record('nov', billAmountPaid=400, billPaymentDate='2026-12-27', billPaymentReference='txn-1'),
                               self.record('dec', billAmountPaid=400, billPaymentDate='2026-12-27', billPaymentReference='txn-1'))
        self.assertEqual(result['todayTotal'], 400)

    def test_rent_and_bills_dates_stay_separate(self):
        result = self.register(self.record(rentPaid=5900, rentPaymentDate='2026-06-17', billAmountPaid=400, billPaymentDate='2026-12-27'))
        self.assertEqual(result['todayTotal'], 400)

    def test_mixed_collection_counts_one_receipt(self):
        result = self.register(self.record(apartmentPaymentEntries=[dict(id='a', paymentDate='2026-12-27', rentAmount=300, billsAmount=100)]))
        self.assertEqual(result['todayTotal'], 400)
        self.assertEqual(result['todayCount'], 1)

    def test_register_is_read_only(self):
        record = self.record(rentPaid=5900, billAmountPaid=400)
        original = dict(record.payload)
        self.register(record)
        self.assertEqual(record.payload, original)

    def test_simplified_template_retains_records_but_not_delete_or_duplicate_charts(self):
        template = (ROOT / 'oneroot_erp/templates/apartments.html').read_text()
        self.assertNotIn('module_delete', template)
        self.assertNotIn('Latest Apartment Summary', template)
        self.assertNotIn('Rent Collected', template)
        for label in ('Rent owed', 'Monthly bills owed', 'Received today', 'Statement', 'Agreement', 'Available suites', 'Monthly history'):
            self.assertIn(label, template)


if __name__ == '__main__':
    unittest.main()
