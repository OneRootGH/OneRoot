from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from sqlalchemy import select
from oneroot_erp.app import create_app
from oneroot_erp.black_friday import monthly_stock_offer, monthly_offer_window, monthly_offer_cutoff, quote
from oneroot_erp.config import load_config
from oneroot_erp.models import Base, Product, PosOrder, PosOrderLine, ModuleRecord, User


class MonthlyOfferTests(unittest.TestCase):
    def product(self, **changes):
        values = dict(id='old', name='Old stock', sku='OLD', business_area_id='groceries',
                      created_at=datetime(2026, 10, 31), active=True, track_inventory=True,
                      item_type='stock', stock_source_product_id='', quantity_known=True,
                      quantity_on_hand=10, expiry_date=None, sales_price=100, cost_price=60)
        return SimpleNamespace(**dict(values, **changes))

    def test_margin_tiers_and_cost_protection(self):
        for cost, expected in [(60, 80), (64, 80), (65, 90), (81, 90), (82, None),
                               (0, None), (-1, None), (float('nan'), None)]:
            offer = monthly_stock_offer(self.product(cost_price=cost), date(2027, 1, 1), set())
            self.assertEqual(offer['price'] if offer else None, expected)

    def test_calendar_age_and_monthly_repeat(self):
        self.assertIsNone(monthly_stock_offer(self.product(created_at='2026-12-01'), '2027-01-01', set()))
        self.assertIsNotNone(monthly_stock_offer(self.product(created_at='2026-11-30'), '2027-01-01', set()))
        self.assertIsNotNone(monthly_stock_offer(self.product(created_at='2026-11-30'), '2027-02-01', set()))
        self.assertEqual(monthly_offer_cutoff('2027-01-15'),date(2026,12,1))
        self.assertEqual(monthly_offer_cutoff('2027-03-01'),date(2027,2,1))
        for day in ['2026-12-31', '2027-01-16', '2027-02-28']:
            self.assertIsNone(monthly_offer_window(day))
        self.assertEqual(monthly_offer_window('2027-02-15'), (date(2027, 2, 1), date(2027, 2, 15)))

    def test_ineligible_stock(self):
        for changes in [dict(active=False), dict(track_inventory=False), dict(item_type='service'),
                        dict(stock_source_product_id='source'), dict(quantity_known=False),
                        dict(quantity_on_hand=0), dict(quantity_on_hand=-1),
                        dict(expiry_date=date(2026, 12, 31)), dict(created_at=None)]:
            self.assertIsNone(monthly_stock_offer(self.product(**changes), '2027-01-01', set()))
        self.assertIsNone(monthly_stock_offer(self.product(), '2027-01-01', {'old'}))

    def test_quote_window_credit_and_no_price_override_stacking(self):
        offer = monthly_stock_offer(self.product(), '2027-01-01', set())
        line = dict(name='Old stock', price=100, cost=60, quantity=2, monthlyOffer=offer)
        self.assertEqual(quote([line], 'Cash', '2027-01-15', '2027-01-15'), [16000])
        for method, day, today in [('Credit', '2027-01-01', '2027-01-01'),
                                   ('Cash', '2027-01-16', '2027-01-16'),
                                   ('Cash', '2027-01-01', '2027-02-01')]:
            self.assertEqual(quote([line], method, day, today), [20000])
        self.assertEqual(quote([dict(line, price=85)], 'Cash', '2027-01-01', '2027-01-01'), [17000])


class MonthlyOfferRouteTests(MonthlyOfferTests):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.app = create_app(replace(load_config(), database_url=f'sqlite:///{Path(self.temp.name) / "test.db"}'))
        self.app.config.update(TESTING=True, DATABASE_READY=True)
        self.sessions = self.app.config['SESSION_LOCAL']
        db = self.sessions()
        Base.metadata.create_all(db.bind)
        db.add(User(id='owner', username='owner', role='owner', active=True, login_enabled=True))
        for identity, changes in [('old', {}), ('sold', {}), ('pack', dict(stock_source_product_id='sold')),
                                  ('new', dict(created_at=datetime(2026, 12, 21)))]:
            values = vars(self.product(id=identity, sku=identity, **changes))
            db.add(Product(**values))
        order = PosOrder(id='history', order_number='history', order_date=date(2026, 12, 1))
        order.lines.append(PosOrderLine(id='history:1', product_id='pack', stock_source_product_id='sold', quantity=1))
        db.add(order)
        db.commit()
        self.client = self.app.test_client()
        self.clock = patch('oneroot_erp.app.current_local_datetime', return_value=datetime(2027, 1, 1, 12))
        self.clock.start()

    def tearDown(self):
        self.clock.stop()
        self.sessions.remove()
        self.sessions.bind.dispose()
        self.temp.cleanup()

    def test_catalog_shared_sales_and_no_ledger_changes(self):
        items = {p['id']: p for p in self.client.get('/api/catalog').json['items']}
        self.assertEqual(items['old']['salesPrice'], 80)
        self.assertEqual(items['old']['regularPrice'], 100)
        self.assertEqual(items['old']['offerEnds'], '2027-01-15')
        for identity in ['sold', 'pack', 'new']:
            self.assertIsNone(items[identity]['regularPrice'])
        db = self.sessions()
        self.assertEqual(db.get(Product, 'old').sales_price, 100)
        self.assertEqual(db.get(Product, 'old').quantity_on_hand, 10)
        self.assertEqual(len(db.scalars(select(PosOrder)).all()), 1)
        self.assertEqual(len(db.scalars(select(ModuleRecord)).all()), 0)

    def test_manual_sales_are_not_mistaken_for_no_sales(self):
        db = self.sessions()
        db.add(ModuleRecord(id='manual', module_key='sales', business_area_id='groceries',
                            record_date=date(2026, 12, 1), payload={'productId': 'old'}))
        db.commit()
        items = {p['id']: p for p in self.client.get('/api/catalog').json['items']}
        self.assertIsNone(items['old']['regularPrice'])

    def test_repayments_and_itemized_pos_summaries_do_not_block_offers(self):
        db = self.sessions()
        db.add(ModuleRecord(id='repayment', module_key='customer_credit_accounts', business_area_id='groceries',
                            record_date=date(2026, 12, 1), payload={'transactionType': 'Payment Received', 'amount': 100}))
        db.add(ModuleRecord(id='bread-summary', module_key='sales', business_area_id='groceries',
                            record_date=date(2026, 12, 1), payload={'sourceType': 'bread-pos-summary', 'amount': 100}))
        db.commit()
        items = {p['id']: p for p in self.client.get('/api/catalog').json['items']}
        self.assertEqual(items['old']['salesPrice'], 80)

    def test_pos_offer_last_units_retry_and_next_month(self):
        with self.client.session_transaction() as session:
            session['user_id'] = 'owner'
        payload = dict(requestId='monthly-test', orderDate='2027-01-01', paymentMethod='Cash',
                       items=[dict(productId='old', quantity=10, unitPrice=100)])
        response = self.client.post('/app/api/pos/orders', json=payload)
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['totalAmount'], 800)
        retry = self.client.post('/app/api/pos/orders', json=payload)
        self.assertTrue(retry.json['alreadySaved'])
        db = self.sessions()
        db.expire_all()
        self.assertEqual(db.get(Product, 'old').quantity_on_hand, 0)
        self.assertEqual(db.get(Product, 'old').sales_price, 100)
        # A new sale this month removes the product from next month's cohort.
        db.get(Product, 'old').quantity_on_hand = 10
        db.commit()
        with patch('oneroot_erp.app.current_local_datetime', return_value=datetime(2027, 2, 1, 12)):
            items = {p['id']: p for p in self.client.get('/api/catalog').json['items']}
        self.assertIsNone(items['old']['regularPrice'])

    def test_website_price_is_server_checked_and_order_does_not_post_stock(self):
        response = self.client.post('/api/orders', json=dict(customerName='Test', customerPhone='0500000000',
            items=[dict(id='old', quantity=2, unitPrice=1, pricingMultiplier=9)]))
        self.assertEqual(response.status_code, 200, response.json)
        db = self.sessions()
        order = db.scalar(select(ModuleRecord).where(ModuleRecord.module_key == 'online_orders'))
        self.assertEqual(order.payload['quotedTotal'], 160)
        self.assertEqual(db.get(Product, 'old').quantity_on_hand, 10)
        self.assertEqual(len(db.scalars(select(PosOrder)).all()), 1)

    def test_ambiguous_history_is_flagged_in_inventory(self):
        db = self.sessions()
        db.add(ModuleRecord(id='ambiguous', module_key='sales', business_area_id='groceries',
                            record_date=date(2026, 12, 1), payload={'amount': 100}))
        db.commit()
        with self.client.session_transaction() as session:
            session['user_id'] = 'owner'
        response = self.client.get('/app/inventory')
        self.assertEqual(response.status_code, 200)
        self.assertIn('Recent sales lack item detail', response.get_data(as_text=True))

    def test_old_pos_sales_qualify_again_but_cutoff_and_recent_sales_do_not(self):
        db = self.sessions()
        order = PosOrder(id='older-sale',order_number='older-sale',order_date=date(2026,11,30))
        order.lines.append(PosOrderLine(id='older-sale:1',product_id='old',quantity=1))
        db.add(order)
        db.commit()
        before = self.sessions().get(Product,'old').quantity_on_hand
        items = {p['id']:p for p in self.client.get('/api/catalog').json['items']}
        self.assertEqual(items['old']['salesPrice'],80)
        self.assertEqual(self.sessions().get(Product,'old').quantity_on_hand,before)
        self.assertIsNone(items['sold']['regularPrice'])  # Shared-pack sale on 1 December.
        db = self.sessions()
        db.get(PosOrder,'older-sale').order_date = date(2026,12,31)
        db.commit()
        items = {p['id']:p for p in self.client.get('/api/catalog').json['items']}
        self.assertIsNone(items['old']['regularPrice'])

    def test_old_unitemized_history_does_not_block_current_months_offers(self):
        db = self.sessions()
        db.add(ModuleRecord(id='old-unclear',module_key='sales',business_area_id='groceries',
                            record_date=date(2026,11,30),payload={'amount':100}))
        db.commit()
        items = {p['id']:p for p in self.client.get('/api/catalog').json['items']}
        self.assertEqual(items['old']['salesPrice'],80)

    def test_online_supply_date_not_earlier_order_date_blocks_recent_sales(self):
        db = self.sessions()
        db.add(ModuleRecord(id='old-order-recent-supply',module_key='online_orders',business_area_id='shared-operations',
            record_date=date(2026,11,15),payload={'inventoryPostedAt':'2026-12-20T12:00:00','status':'completed',
            'items':[{'productId':'old','businessAreaId':'groceries','quantity':1}]}))
        db.commit()
        items = {p['id']:p for p in self.client.get('/api/catalog').json['items']}
        self.assertIsNone(items['old']['regularPrice'])
        db = self.sessions()
        record = db.get(ModuleRecord,'old-order-recent-supply')
        record.payload = dict(record.payload,inventoryPostedAt='2026-11-30T12:00:00')
        db.commit()
        items = {p['id']:p for p in self.client.get('/api/catalog').json['items']}
        self.assertEqual(items['old']['salesPrice'],80)

    def test_current_campaign_sales_do_not_change_cohort_mid_offer(self):
        db = self.sessions()
        order = PosOrder(id='current-sale',order_number='current-sale',order_date=date(2027,1,1))
        order.lines.append(PosOrderLine(id='current-sale:1',product_id='old',quantity=1))
        db.add(order)
        db.commit()
        items = {p['id']:p for p in self.client.get('/api/catalog').json['items']}
        self.assertEqual(items['old']['salesPrice'],80)
