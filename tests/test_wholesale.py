from copy import deepcopy
from dataclasses import replace
from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from sqlalchemy import select
from oneroot_erp.app import create_app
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
