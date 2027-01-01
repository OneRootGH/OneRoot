from datetime import date, datetime
import unittest

from sqlalchemy import select
import test_storefront_value as fixtures
from oneroot_erp.models import AuditLog, AppSetting, ModuleRecord, PosOrder, PosOrderLine, Product


class StorefrontDiscoveryTests(unittest.TestCase):
    setUp = fixtures.StorefrontValueTests.setUp
    tearDown = fixtures.StorefrontValueTests.tearDown
    snapshot = fixtures.StorefrontValueTests.snapshot

    def test_best_sellers_use_exact_previous_30_days_without_summary_or_gift_double_counting(self):
        db = self.sessions()
        for identity, day, quantity, total, method in [
            ('eligible', date(2027,1,4), 3, 300, 'Cash'),
            ('boundary', date(2026,12,6), 2, 200, 'Cash'),
            ('too-old', date(2026,12,5), 100, 10000, 'Cash'),
            ('today', date(2027,1,5), 100, 10000, 'Cash'),
            ('gift', date(2027,1,4), 100, 0, 'Cash'),
        ]:
            order = PosOrder(id=identity, order_number=identity, order_date=day, payment_method=method)
            order.lines.append(PosOrderLine(id=identity+':1', product_id='rice', quantity=quantity, total_amount=total))
            db.add(order)
        db.add(ModuleRecord(id='summary', module_key='sales', record_date=date(2027,1,4), payload={'sourceType':'pos-summary','quantity':999}))
        db.add(ModuleRecord(id='website', module_key='online_orders', record_date=date(2027,1,4), payload={
            'inventoryPostedAt':'2027-01-04', 'paymentStatus':'paid', 'items':[{'productId':'rice','quantity':4,'unitPrice':100}]}))
        db.add(ModuleRecord(id='linked', module_key='online_orders', record_date=date(2027,1,4), payload={
            'linkedPosOrderId':'eligible', 'inventoryPostedAt':'2027-01-04', 'paymentStatus':'paid',
            'items':[{'productId':'rice','quantity':3,'unitPrice':100}]}))
        db.commit()
        before = self.snapshot()
        result = self.client.get('/api/catalog').json
        items = {p['id']:p for p in result['items']}
        self.assertEqual(items['rice']['unitsSold30Days'], 9)
        self.assertEqual(result['salesWindow']['start'], '2026-12-06')
        self.assertEqual(result['salesWindow']['end'], '2027-01-04')
        self.assertEqual(before, self.snapshot())

    def test_back_in_stock_requires_zero_to_positive_recent_receipt(self):
        db = self.sessions()
        for identity, product, day, detail in [
            ('receipt','rice',datetime(2027,1,4),'Stock increased 0 -> 12; received.'),
            ('not-zero','ten-percent',datetime(2027,1,4),'Stock increased 5 -> 12; received.'),
            ('old','frozen',datetime(2026,12,28),'Stock increased 0 -> 12; received.'),
        ]:
            db.add(AuditLog(id=identity,module_key='inventory', action='stock_received',record_id=product,created_at=day,detail=detail))
        db.commit()
        before = self.snapshot()
        items = {p['id']:p for p in self.client.get('/api/catalog').json['items']}
        self.assertEqual(items['rice']['backInStockDate'], '2027-01-04')
        self.assertIsNone(items['frozen']['backInStockDate'])
        self.assertIsNone(items['ten-percent']['backInStockDate'])
        self.assertEqual(before, self.snapshot())

    def test_existing_pack_price_and_savings_are_not_new_discounts(self):
        db = self.sessions()
        db.add(Product(id='pack',name='Approved two-pack',sku='pack',business_area_id='groceries',category='Pantry',
            item_type='stock',track_inventory=True,quantity_known=True,quantity_on_hand=10,
            stock_source_product_id='rice',stock_units_per_sale=2,sales_price=150,cost_price=120))
        db.commit()
        before = self.snapshot()
        items = {p['id']:p for p in self.client.get('/api/catalog').json['items']}
        pack = items['pack']['valuePack']
        self.assertEqual(pack['units'], 2)
        self.assertEqual(pack['price'], 150)
        self.assertEqual(pack['separatePrice'], items['rice']['salesPrice']*2)
        self.assertEqual(pack['savings'], pack['separatePrice']-150)
        self.assertEqual(before, self.snapshot())

    def test_delivery_publishes_only_approved_settings(self):
        self.assertEqual(self.client.get('/api/public-config').json['delivery']['areas'], [])
        db = self.sessions()
        db.add(AppSetting(key='public_delivery',value={'approved':False,'areas':[{'name':'Unverified','charge':7}]}))
        db.commit()
        self.assertEqual(self.client.get('/api/public-config').json['delivery']['areas'], [])
        db.get(AppSetting,'public_delivery').value = {'approved':True,'areas':[{'name':'Verified test area','charge':12},{'name':'Quote area','charge':None}], 'terms':'Confirmed test terms'}
        db.commit()
        before = self.snapshot()
        details = self.client.get('/api/public-config').json['delivery']
        self.assertEqual(details['areas'][0]['charge'],12)
        self.assertIsNone(details['areas'][1]['charge'])
        self.assertEqual(before,self.snapshot())

    def previous_order(self):
        db = self.sessions()
        db.add(ModuleRecord(id='previous',module_key='online_orders',reference='TEST-RECEIPT',record_date=date(2027,1,1),payload={
            'customerPhone':'0501234567','customerName':'Private customer','status':'completed',
            'items':[{'productId':'rice','quantity':2,'unitPrice':1},{'productId':'expired','quantity':1,'unitPrice':1}]}))
        db.commit()

    def test_buy_again_rejects_other_customers_and_never_lists_history(self):
        self.previous_order()
        for data in [{}, {'orderNumber':'TEST-RECEIPT','phone':'0509999999'}, {'orderNumber':'UNKNOWN','phone':'0501234567'}]:
            response = self.client.post('/api/public/orders/reorder-preview',json=data)
            self.assertEqual(response.status_code,404)
            self.assertNotIn('Private customer',response.get_data(as_text=True))
            self.assertNotIn('items',response.json)

    def test_buy_again_uses_current_prices_skips_expired_and_never_posts_a_sale(self):
        self.previous_order()
        before = self.snapshot()
        response = self.client.post('/api/public/orders/reorder-preview',json={'orderNumber':'TEST-RECEIPT','phone':'+233501234567'})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json['items'],[{'id':'rice','quantity':2,'unitPrice':80}])
        self.assertEqual(response.json['skipped'],1)
        self.assertNotIn('customerPhone',response.json)
        self.assertEqual(response.headers['Cache-Control'],'no-store')
        self.assertEqual(before,self.snapshot())

    def test_buy_again_does_not_duplicate_an_open_order_and_caps_stock(self):
        self.previous_order()
        db = self.sessions()
        record = db.get(ModuleRecord,'previous')
        record.payload = dict(record.payload,status='new')
        db.commit()
        data = {'orderNumber':'TEST-RECEIPT','phone':'0501234567'}
        self.assertEqual(self.client.post('/api/public/orders/reorder-preview',json=data).status_code,409)
        db = self.sessions()
        record = db.get(ModuleRecord,'previous')
        record.payload = dict(record.payload,status='completed',items=[{'productId':'rice','quantity':999}])
        db.commit()
        response = self.client.post('/api/public/orders/reorder-preview',json=data)
        self.assertEqual(response.json['items'][0]['quantity'],20)
