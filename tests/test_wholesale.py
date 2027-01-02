from copy import deepcopy
from dataclasses import replace
from datetime import date
from datetime import timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from sqlalchemy import create_engine, select
from oneroot_erp.app import create_app, ensure_schema_columns
from oneroot_erp.config import load_config
from oneroot_erp.models import Base, ModuleRecord, PosOrder, PosOrderLine, Product, User
from oneroot_erp.wholesale import calculate_order


class WholesaleTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.app=create_app(replace(load_config(),database_url=f'sqlite:///{Path(self.temp.name)/"test.db"}'))
        self.app.config.update(TESTING=True,DATABASE_READY=True)
        self.sessions=self.app.config['SESSION_LOCAL']
        db=self.sessions();Base.metadata.create_all(db.bind)
        db.add(User(id='owner',username='owner',role='owner',active=True,login_enabled=True))
        db.add(User(id='staff',username='staff',role='cashier',active=True,login_enabled=True))
        db.add(Product(id='bottle',name='Bottle Water',sku='W1',business_area_id='groceries',item_type='stock',active=True,quantity_on_hand=100,sales_price=2,cost_price=1))
        db.commit()
        self.client=self.app.test_client()
        with self.client.session_transaction() as session:session['user_id']='owner'
        self.data=dict(orderDate=date.today().isoformat(),businessAreaId='groceries',customerName='Test Retailer',customerPhone='0500000000',
            customerType='Retailer',status='Quoted',deliveryMode='Pickup',wholesaleItemsJson=json.dumps([dict(productId='bottle',packs=2,unitsPerPack=12,packPrice=24)]))

    def tearDown(self):
        self.sessions.remove();self.sessions.bind.dispose();self.temp.cleanup()

    def test_wholesale_pos_entry_is_read_only_and_requires_access(self):
        response = self.client.get('/app/pos/wholesale')
        self.assertEqual(response.status_code, 200)
        self.assertIn('New Wholesale Sale', response.get_data(as_text=True))
        self.assertIn('Wholesale Sales', self.client.get('/app/pos').get_data(as_text=True))
        db = self.sessions()
        self.assertEqual(db.get(Product, 'bottle').quantity_on_hand, 100)
        self.assertEqual(db.scalars(select(PosOrder)).all(), [])
        from oneroot_erp.app import user_has_access
        with patch('oneroot_erp.app.user_has_access', side_effect=lambda user, key: False if key == 'wholesale_orders' else user_has_access(user, key)):
            self.assertEqual(self.client.get('/app/pos/wholesale').status_code, 403)

    def test_wholesale_alert_links_to_existing_record_without_financial_posting(self):
        self.client.post('/app/modules/wholesale_orders/new', data=self.data)
        result = self.client.get('/app/api/online-orders/notifications').get_json()
        alerts = [row for row in result['orders'] if row.get('wholesale')]
        self.assertEqual(len(alerts), 1)
        self.assertIn('/app/modules/wholesale_orders/', alerts[0]['href'])
        self.assertEqual(alerts[0]['totalAmount'], 48)
        with self.client.session_transaction() as session:
            session['wholesaleReceived'] = 'WH-TEST'
        page = self.client.get('/wholesale?received=1')
        self.assertEqual(page.status_code, 200)
        self.assertIn('Notify OneRoot on WhatsApp', page.get_data(as_text=True))
        db = self.sessions()
        self.assertEqual(db.get(Product, 'bottle').quantity_on_hand, 100)
        self.assertEqual(db.scalars(select(PosOrder)).all(), [])

    def test_order_quote_dispatch_and_no_duplicate_finance(self):
        response=self.client.get('/app/modules/wholesale_orders/new')
        self.assertEqual(response.status_code,200)
        self.assertIn('Bulk items',response.get_data(as_text=True))
        self.assertEqual(self.client.post('/app/modules/wholesale_orders/new',data=self.data).status_code,302)
        db=self.sessions()
        record=db.scalar(select(ModuleRecord).where(ModuleRecord.module_key=='wholesale_orders'))
        self.assertEqual(record.payload['quoteTotal'],48)
        self.assertEqual(record.payload['totalUnits'],24)
        self.assertEqual(db.get(Product,'bottle').quantity_on_hand,100)
        self.assertEqual(db.scalars(select(ModuleRecord).where(ModuleRecord.module_key.in_(['sales','cashbook_entries','customer_credit_accounts']))).all(),[])
        path=f'/app/modules/wholesale_orders/{record.id}/edit'
        self.assertEqual(self.client.post(path,data=dict(self.data,status='Dispatched')).status_code,200)
        db.expire_all();self.assertEqual(db.get(ModuleRecord,record.id).status,'Quoted')
        sale=PosOrder(id='sale',order_number='POS-TEST',order_date=date.today(),payment_method='Cash',customer_phone='0500000000',total_amount=48)
        sale.lines=[PosOrderLine(id='sale-line',product_id='bottle',quantity=24,total_amount=48,name='Bottle Water')]
        db.add(sale);db.commit()
        self.assertEqual(self.client.post(path,data=dict(self.data,status='Dispatched',posReceiptNumber='POS-TEST')).status_code,302)
        db.expire_all();record=db.get(ModuleRecord,record.id)
        self.assertEqual(record.status,'Dispatched')
        self.assertEqual(record.payload['linkedPosOrderId'],'sale')
        self.assertEqual(db.get(Product,'bottle').quantity_on_hand,100)
        self.assertEqual(db.scalars(select(ModuleRecord).where(ModuleRecord.module_key.in_(['sales','cashbook_entries']))).all(),[])
        self.assertEqual(self.client.post('/app/modules/wholesale_orders/new',data=dict(self.data,status='Dispatched',posReceiptNumber='POS-TEST')).status_code,200)
        self.assertIn('Quoted Order Value',self.client.get('/app/modules/wholesale_orders').get_data(as_text=True))

    def test_staff_cannot_approve_and_invalid_numbers_fail(self):
        with self.client.session_transaction() as session:session['user_id']='staff'
        response=self.client.post('/app/modules/wholesale_orders/new',data=dict(self.data,status='Approved'))
        self.assertEqual(response.status_code,200)
        self.assertIn('owner must approve',response.get_data(as_text=True))
        db=self.sessions();products={'bottle':db.get(Product,'bottle')}
        for raw in ([dict(productId='bottle',packs='NaN',unitsPerPack=1,packPrice=10)],[],[dict(productId='missing',packs=1,unitsPerPack=1,packPrice=10)]):
            self.assertTrue(calculate_order(dict(id='abc',status='Quoted'),raw,products,owner=True))
        original=dict(id='abc',status='Approved',approvedBy='owner',customerPhone='1',businessAreaId='groceries',wholesaleItems=[dict(productId='bottle',packs=1,unitsPerPack=1,packPrice=2)])
        updated=deepcopy(original)
        self.assertEqual(calculate_order(updated,[dict(productId='bottle',packs=2,unitsPerPack=1,packPrice=2)],products,original,owner=False),[])
        self.assertEqual(updated['status'],'Awaiting Owner Approval')
        self.assertNotIn('approvedBy',updated)

    def test_print_documents_keep_finance_and_order_unchanged(self):
        self.client.post('/app/modules/wholesale_orders/new',data=self.data)
        db=self.sessions()
        record=db.scalar(select(ModuleRecord).where(ModuleRecord.module_key=='wholesale_orders'))
        before=deepcopy(record.payload)
        self.assertEqual(before['servedBy'],'owner')
        for kind in ('quotation','delivery-note'):
            for paper in ('80','58'):
                response=self.client.get(f'/app/wholesale/{record.id}/{kind}?paper={paper}')
                self.assertEqual(response.status_code,200)
                slip=response.get_data(as_text=True)
                for text in ('Test Retailer','Bottle Water','48.00','Served by:','owner','Packs: 2','Sale units per pack: 12','overflow-wrap:anywhere',f'size:{paper}mm auto'):
                    self.assertIn(text,slip)
                self.assertNotIn('<table',slip)
            response=self.client.get(f'/app/wholesale/{record.id}/{kind}')
            self.assertEqual(response.status_code,200)
            html=response.get_data(as_text=True)
            for text in ('Test Retailer','0500000000','Bottle Water','W1','48.00','Served by:','owner','Not a payment receipt','Print'):
                self.assertIn(text,html)
            if kind=='delivery-note':self.assertIn('DRAFT DELIVERY NOTE',html)
        db.expire_all()
        self.assertEqual(db.get(ModuleRecord,record.id).payload,before)
        self.assertEqual(db.get(Product,'bottle').quantity_on_hand,100)
        self.assertEqual(db.scalars(select(ModuleRecord).where(ModuleRecord.module_key.in_(['sales','cashbook_entries']))).all(),[])
        listing=self.client.get('/app/modules/wholesale_orders').get_data(as_text=True)
        self.assertIn('Print Quotation',listing);self.assertIn('Print Delivery Note',listing)
        self.assertEqual(self.client.get('/app/wholesale/missing/quotation').status_code,404)
        with self.client.session_transaction() as session:session.clear()
        self.assertEqual(self.client.get(f'/app/wholesale/{record.id}/quotation').status_code,302)

    def enable_website_pack(self):
        db = self.sessions()
        product = db.get(Product, 'bottle')
        product.wholesale_enabled = True
        product.wholesale_pack_size = 12
        product.wholesale_pack_label = 'carton'
        product.wholesale_pack_price = 20
        db.commit()

    def website_request(self, token='a' * 32):
        self.client.get('/wholesale')
        with self.client.session_transaction() as session:
            csrf = session['wholesaleCsrf']
        return dict(csrf=csrf, requestId=token, customerName='Website Retailer', customerPhone='0501234567',
                    deliveryMode='Pickup', packs_bottle='2', offer_bottle='12|20.00')

    def test_public_request_is_server_priced_idempotent_and_not_a_sale(self):
        self.enable_website_pack()
        data = self.website_request()
        html = self.client.get('/wholesale').get_data(as_text=True)
        self.assertIn('GH₵20.00', html)
        self.assertNotIn('cost_price', html)
        self.assertIn('no-store', self.client.get('/wholesale').headers['Cache-Control'])
        for _ in range(2):
            response = self.client.post('/wholesale', data=data, follow_redirects=True)
            self.assertIn('Request received:', response.get_data(as_text=True))
        db = self.sessions(); db.expire_all()
        records = db.scalars(select(ModuleRecord)).all()
        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertEqual(record.module_key, 'wholesale_orders')
        self.assertEqual(record.status, 'Draft')
        self.assertEqual(record.payload['quoteTotal'], 40)
        self.assertEqual(record.payload['totalUnits'], 24)
        self.assertNotIn('approvedBy', record.payload)
        self.assertEqual(db.get(Product, 'bottle').quantity_on_hand, 100)
        self.assertEqual(db.scalars(select(PosOrder)).all(), [])
        listing = self.client.get('/app/modules/wholesale_orders').get_data(as_text=True)
        self.assertIn('Website Retailer', listing)
        self.assertEqual(self.client.get(f'/app/modules/wholesale_orders/{record.id}/edit').status_code, 200)

    def test_wholesale_images_use_saved_inventory_photo_and_fallback(self):
        self.enable_website_pack()
        db = self.sessions()
        product = db.get(Product, 'bottle')
        product.image_url = '/assets/test-bottle-photo.jpg'
        db.commit()
        html = self.client.get('/wholesale').get_data(as_text=True)
        self.assertIn('src="/assets/test-bottle-photo.jpg"', html)
        self.assertIn('alt="Bottle Water"', html)
        self.assertIn('data-image-fallback=', html)
        self.assertIn('object-fit:contain', html)
        product = db.get(Product, 'bottle')
        product.image_url = ''
        db.commit()
        html = self.client.get('/wholesale').get_data(as_text=True)
        self.assertIn('class="wholesale-photo"', html)
        self.assertEqual(db.get(Product, 'bottle').quantity_on_hand, 100)

    def test_public_validation_and_ineligible_products(self):
        self.enable_website_pack()
        data = self.website_request()
        for changes in (dict(csrf='bad'), dict(requestId='bad')):
            self.assertEqual(self.client.post('/wholesale', data=dict(data, **changes)).status_code, 400)
        for changes in (dict(packs_bottle='-1'), dict(packs_bottle='1.5'), dict(packs_bottle='999'),
                        dict(offer_bottle='12|0.01'), dict(customerPhone=''), dict(packs_missing='1'),
                        dict(packs_bottle='0'), dict(deliveryMode='Delivery', deliveryAddress='')):
            response = self.client.post('/wholesale', data=dict(data, **changes))
            self.assertIn('Please check your request', response.get_data(as_text=True))
        db = self.sessions()
        self.assertEqual(db.scalars(select(ModuleRecord)).all(), [])
        product = db.get(Product, 'bottle')
        for field, value in [('active', False), ('quantity_known', False), ('quantity_on_hand', 11),
                             ('expiry_date', date.today() - timedelta(days=1)),
                             ('stock_source_product_id', 'another'), ('item_type', 'service')]:
            original = getattr(product, field)
            setattr(product, field, value); db.commit()
            self.assertIn('Wholesale packs are being prepared', self.client.get('/wholesale').get_data(as_text=True))
            self.assertIn('Please check your request', self.client.post('/wholesale', data=data).get_data(as_text=True))
            setattr(product, field, original); db.commit()

    def test_inventory_pack_settings_do_not_receive_stock_or_change_retail(self):
        data = dict(id='bottle', name='Bottle Water', business_area_id='groceries', category='Water',
                    item_type='stock', quantity_on_hand='100', min_stock_level='5', sales_price='2',
                    cost_price='1', active='on', wholesale_settings='1', wholesale_enabled='on',
                    wholesale_pack_label='carton', wholesale_pack_size='12', wholesale_pack_price='20')
        self.assertEqual(self.client.post('/app/inventory', data=data).status_code, 302)
        db = self.sessions(); db.expire_all(); product = db.get(Product, 'bottle')
        self.assertTrue(product.wholesale_enabled)
        self.assertEqual(product.wholesale_pack_size, 12)
        self.assertEqual(product.wholesale_pack_price, 20)
        self.assertEqual(product.quantity_on_hand, 100)
        self.assertEqual(product.sales_price, 2)
        self.assertEqual(product.cost_price, 1)
        self.assertEqual(len(db.scalars(select(Product)).all()), 1)
        self.assertEqual(db.scalars(select(ModuleRecord)).all(), [])
        self.assertEqual(self.client.post('/app/inventory', data=dict(data, wholesale_pack_price='NaN')).status_code, 200)
        db.expire_all(); self.assertEqual(db.get(Product, 'bottle').wholesale_pack_price, 20)

    def test_existing_inventory_schema_upgrade_preserves_stock(self):
        engine = create_engine('sqlite://')
        with engine.begin() as connection:
            connection.exec_driver_sql('CREATE TABLE products (id TEXT PRIMARY KEY, quantity_on_hand FLOAT, cost_price FLOAT)')
            connection.exec_driver_sql("INSERT INTO products VALUES ('old', 99, 4.5)")
        ensure_schema_columns(engine)
        ensure_schema_columns(engine)
        with engine.connect() as connection:
            row = connection.exec_driver_sql('SELECT quantity_on_hand, cost_price, wholesale_enabled, wholesale_pack_size, wholesale_pack_price FROM products').one()
            self.assertEqual(tuple(row), (99, 4.5, 0, 1, 0))
        engine.dispose()

    def test_website_request_then_pos_then_dispatch_posts_only_once(self):
        self.enable_website_pack()
        self.client.post('/wholesale', data=self.website_request())
        db = self.sessions()
        record = db.scalar(select(ModuleRecord).where(ModuleRecord.module_key == 'wholesale_orders'))
        order_id = record.id
        collect_url = f'/app/wholesale/{order_id}/collect'
        self.assertEqual(self.client.get(collect_url).status_code, 200)
        with self.client.session_transaction() as session: csrf = session['wholesaleCollectCsrf']
        sale_request = dict(requestId='wholesale-pos-test', orderDate=date.today().isoformat(), desk='groceries',
                            paymentMethod='Cash', wholesaleOrderId=order_id, csrf=csrf, confirmedReceived=True,
                            items=[dict(productId='bottle', quantity=1, unitPrice=.01)])
        self.assertEqual(self.client.post('/app/api/pos/orders', json=sale_request).status_code, 400)
        edit = dict(self.data, customerName='Website Retailer', customerPhone='0501234567', status='Approved',
                    wholesaleItemsJson=json.dumps([dict(productId='bottle', packs=2, unitsPerPack=12, packPrice=20)]))
        self.assertEqual(self.client.post(f'/app/modules/wholesale_orders/{order_id}/edit', data=edit).status_code, 302)
        self.assertEqual(self.client.get(collect_url).status_code, 200)
        response = self.client.post('/app/api/pos/orders', json=sale_request)
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
        sale = response.get_json()
        self.assertEqual(sale['totalAmount'], 40)
        retry = self.client.post('/app/api/pos/orders', json=dict(sale_request, requestId='different')).get_json()
        self.assertTrue(retry['alreadySaved'])
        self.assertEqual(retry['order']['orderNumber'], sale['orderNumber'])
        db.expire_all()
        self.assertEqual(db.get(Product, 'bottle').quantity_on_hand, 76)
        before = {r.id: deepcopy(r.payload) for r in db.scalars(select(ModuleRecord)).all() if r.module_key != 'wholesale_orders'}
        edit = dict(self.data, customerName='Website Retailer', customerPhone='0501234567', status='Dispatched',
                    posReceiptNumber=sale['orderNumber'], wholesaleItemsJson=json.dumps([
                        dict(productId='bottle', packs=2, unitsPerPack=12, packPrice=20)]))
        for _ in range(2):
            self.assertEqual(self.client.post(f'/app/modules/wholesale_orders/{order_id}/edit', data=edit).status_code, 302)
        db.expire_all()
        self.assertEqual(db.get(Product, 'bottle').quantity_on_hand, 76)
        self.assertEqual(len(db.scalars(select(PosOrder)).all()), 1)
        after = {r.id: deepcopy(r.payload) for r in db.scalars(select(ModuleRecord)).all() if r.module_key != 'wholesale_orders'}
        self.assertEqual(before, after)
        self.assertEqual(db.get(ModuleRecord, order_id).payload['servedBy'], 'owner')
        bad_edit = dict(edit, wholesaleItemsJson=json.dumps([dict(productId='bottle', packs=1, unitsPerPack=12, packPrice=20)]))
        self.assertEqual(self.client.post(f'/app/modules/wholesale_orders/{order_id}/edit', data=bad_edit).status_code, 200)
        db.expire_all()
        self.assertEqual(db.get(ModuleRecord, order_id).payload['quoteTotal'], 40)
