from copy import deepcopy
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Item
import unittest

from flask import template_rendered
from oneroot_erp.app import create_app, current_local_datetime
from oneroot_erp.config import load_config
from oneroot_erp.dashboard_insights import dashboard_insights
from oneroot_erp.models import Base, Product, User, PosOrder, PosOrderLine, ModuleRecord


class DashboardInsightCalculationTests(unittest.TestCase):
    def order(self, day, amount, method='Cash', lines=None):
        return Item(order_date=date(2026, 12, day), total_amount=amount, payment_method=method, lines=lines or [])

    def test_paid_receipts_periods_and_product_rankings(self):
        line = lambda amount, quantity, kind='stock': Item(product_id='water', name='Water', item_type=kind,
                                                         total_amount=amount, quantity=quantity)
        orders = [self.order(29, 100, lines=[line(80, 4), line(20, 1, 'service'), line(0, 1)]),
                  self.order(23, 70, 'Mobile Money', [line(70, 7)]), self.order(22, 30),
                  self.order(16, 50), self.order(30, 20, 'Card'), self.order(1, 10, 'Bank Transfer'),
                  self.order(29, 999, 'Credit'), self.order(29, 999, 'Cash On Delivery'),
                  self.order(29, 999, 'Pay On Pickup'), self.order(29, 999, 'Kitchen Stock Issue'),
                  self.order(31, 999), self.order(29, 0)]
        before = deepcopy(orders)
        result = dashboard_insights(orders, [], [], date(2026, 12, 30))
        self.assertEqual(result['posTotal'], 280)
        self.assertEqual(result['receipts'], 6)
        self.assertEqual(result['averageReceipt'], 46.67)
        self.assertEqual(result['lastWeek'], 170)
        self.assertEqual(result['priorWeek'], 80)
        self.assertEqual(result['changePercent'], 112.5)
        self.assertEqual(sum(r['value'] for r in result['payments']), 280)
        self.assertEqual(result['products'], [dict(id='water', name='Water', revenue=150, units=11)])
        self.assertEqual(orders, before)

    def test_stock_buckets_and_wholesale_are_not_extra_sales(self):
        def stock(quantity, **changes):
            return Item(**dict(dict(active=True, track_inventory=True, item_type='stock',
                stock_source_product_id='', quantity_known=True, stock_baseline=100, quantity_on_hand=quantity), **changes))
        products = [stock(39), stock(40), stock(49), stock(50), stock(10, stock_baseline=0),
                    stock(10, active=False), stock(10, stock_source_product_id='main')]
        wholesale = [Item(status=status, payload=payload) for status, payload in [
            ('Draft', {'quoteTotal': 9999}), ('Approved', {'approvedBy': 'Owner'}),
            ('Picking', {'linkedPosOrderId': 'one-receipt'}), ('Delivered', {}), ('Cancelled', {})]]
        result = dashboard_insights([], products, wholesale, date(2026, 12, 30))
        self.assertEqual(result['stock'], dict(below40=1, from40to50=2, atLeast50=1, unknown=1))
        self.assertEqual(result['wholesale'], dict(needsReview=1, readyToCollect=1, awaitingDelivery=1))
        self.assertEqual(result['posTotal'], 0)
        self.assertIsNone(result['averageReceipt'])
        self.assertIsNone(result['changePercent'])


class DashboardInsightRouteTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.app = create_app(replace(load_config(), database_url=f'sqlite:///{Path(self.temp.name) / "dashboard.db"}'))
        self.app.config.update(TESTING=True, DATABASE_READY=True)
        self.sessions = self.app.config['SESSION_LOCAL']
        db = self.sessions()
        Base.metadata.create_all(db.bind)
        db.add(User(id='owner', username='owner', role='owner', active=True, login_enabled=True))
        db.add(Product(id='water', name='Test Water', category='Water', business_area_id='groceries',
                       active=True, item_type='stock', track_inventory=True, quantity_on_hand=40,
                       stock_baseline=100, sales_price=2, cost_price=1))
        today = current_local_datetime().date()
        for key, amount, method in [('paid', 12, 'Cash'), ('credit', 100, 'Credit')]:
            order = PosOrder(id=key, order_number=key, order_date=today, total_amount=amount,
                             payment_method=method, primary_business_area_id='groceries', business_area_ids=['groceries'])
            order.lines = [PosOrderLine(id=key+'-line', product_id='water', name='Test Water', item_type='stock',
                                       business_area_id='groceries', quantity=6, total_amount=amount, cost_amount=6)]
            db.add(order)
        db.commit()
        self.client = self.app.test_client()
        with self.client.session_transaction() as session:
            session['user_id'] = 'owner'

    def tearDown(self):
        self.sessions.remove()
        self.sessions.bind.dispose()
        self.temp.cleanup()

    def test_dashboard_shows_read_only_original_receipt_analytics(self):
        captured = []
        def capture(sender, template, context, **extra):
            if template.name == 'dashboard.html':
                captured.append(context['insights'])
        with template_rendered.connected_to(capture, self.app):
            for _ in range(2):
                response = self.client.get('/app/')
                self.assertEqual(response.status_code, 200)
                html = response.get_data(as_text=True)
                for label in ['Paid POS Payment Mix', 'Top Paid POS Products', 'Two Weeks of Paid POS Sales',
                              'Stock Remaining Watch', 'Wholesale Workflow', 'dashboard-insights.js']:
                    self.assertIn(label, html)
        self.assertEqual(captured[0]['posTotal'], 12)
        self.assertEqual(captured[0]['receipts'], 1)
        self.assertEqual(captured[0], captured[1])
        self.assertEqual(self.sessions().get(Product, 'water').quantity_on_hand, 40)

    def test_expenses_match_profit_centre_without_stock_or_linked_petty_duplicates(self):
        today = current_local_datetime().date()
        db = self.sessions()
        for key, module, amount, payload in [
            ('stock-purchase', 'expenses', 500, {'category': 'Stock Purchase'}),
            ('transport', 'expenses', 2, {'category': 'Transport'}),
            ('linked', 'petty_cash', 2, {'amount': 2, 'transactionTypeId': 'Transport', 'linkedExpenseId': 'transport'}),
            ('float', 'petty_cash', 200, {'amount': 200, 'transactionTypeId': 'Float Top-Up'}),
            ('restock', 'petty_cash', 100, {'amount': 100, 'transactionTypeId': 'Restock Purchase'}),
        ]:
            db.add(ModuleRecord(id=key, module_key=module, business_area_id='groceries',
                record_date=today, month=today.strftime('%Y-%m'), amount=amount, payload=payload))
        db.commit()
        captured = {}
        def capture(sender, template, context, **extra):
            if template.name in {'dashboard.html', 'profits.html'}:
                captured[template.name] = context
        with template_rendered.connected_to(capture, self.app):
            self.assertEqual(self.client.get('/app/').status_code, 200)
            self.assertEqual(self.client.get('/app/profits').status_code, 200)
        summary = captured['dashboard.html']['dashboard_profit']
        centre = captured['profits.html']
        self.assertEqual(summary['expenseTotal'], 2)
        self.assertEqual(summary['pettyCashTotal'], 0)
        self.assertEqual(summary['operatingCostTotal'], 2)
        self.assertEqual(summary['net'], summary['gross'] - 2)
        self.assertEqual(summary['net'], centre['net_total'])
        self.assertEqual(summary['gross'], centre['profit_total'])
        self.assertEqual(db.get(ModuleRecord, 'stock-purchase').amount, 500)
