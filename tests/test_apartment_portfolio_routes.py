from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from io import BytesIO
from unittest.mock import patch

from sqlalchemy import select
from oneroot_erp.app import create_app, set_module_record_metadata
from oneroot_erp.config import load_config
from oneroot_erp.models import Base, ModuleRecord, User, AppSetting, TenantPortalAccount
from oneroot_erp.registry import MODULES


class ApartmentPortfolioRouteTests(unittest.TestCase):
    def test_bill_credit_offsets_net_display_without_changing_records(self):
        db = self.sessions()
        record = db.get(ModuleRecord, 'demo-tenant')
        payload = dict(record.payload, rentDue=50, rentPaid=0, billArrearsBroughtForward=0,
                       waterBill=75, toiletBill=0, sweepingBill=0, billAmountPaid=125)
        set_module_record_metadata(record, MODULES['apartments'], payload)
        db.add(TenantPortalAccount(id='portal', suite='Grace', tenant_name='Demo Tenant', username='demo', active=True))
        db.commit()
        before = dict(record.payload)
        with self.client.session_transaction() as session:
            session['tenant_portal_account_id'] = 'portal'
        from oneroot_erp.app import apartment_statement_rows, apartment_profile
        row = apartment_statement_rows(record, [record])[-1]
        self.assertEqual(row['rentBalance'], 50)
        self.assertEqual(row['billCreditHeld'], 50)
        self.assertEqual(row['runningBalance'], 0)
        self.assertEqual(apartment_profile(record)['outstanding'], 0)
        for path in ('/app/modules/apartments', '/tenant', '/app/apartments/demo-tenant/statement', '/tenant/documents/statement/demo-tenant'):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertIn('Bill credit held', response.get_data(as_text=True))
        db.expire_all()
        self.assertEqual(db.get(ModuleRecord, 'demo-tenant').payload, before)

    def test_suite_photos_private_by_default_and_occupied_never_public(self):
        from PIL import Image
        def picture():
            image = BytesIO()
            Image.new('RGB', (30,30), 'green').save(image, 'PNG')
            image.seek(0)
            return image
        for suite, public in [('Grace','yes'),('Love',''),('Wisdom','yes')]:
            response = self.client.post('/app/apartments/photos', data=dict(suite=suite, public=public, photos=(picture(),'test.png')), content_type='multipart/form-data')
            self.assertEqual(response.status_code,302)
        db = self.sessions()
        self.assertEqual(db.get(ModuleRecord,'demo-tenant').payload['rentPaid'],5900)
        html = self.client.get('/apartments').get_data(as_text=True)
        self.assertNotIn('Demo Tenant',html)
        self.assertNotIn('Suite Grace property photo',html)
        self.assertNotIn('Suite Love property photo',html)
        self.assertIn('Suite Wisdom property photo',html)
        self.assertEqual(self.client.get('/app/apartments/photos?suite=Grace').status_code,200)
        response = self.client.post('/app/apartments/photos', data=dict(suite='Love',photos=(BytesIO(b'<svg>bad</svg>'),'bad.png')),content_type='multipart/form-data')
        self.assertEqual(response.status_code,200)
        self.assertIn('Invalid photo',response.get_data(as_text=True))

    def test_tenant_owner_statement_balances_and_payment_dates_agree(self):
        self.collect()
        db = self.sessions()
        db.add(TenantPortalAccount(id='portal',suite='Grace',tenant_name='Demo Tenant',username='demo',active=True))
        db.commit()
        with self.client.session_transaction() as session:
            session['tenant_portal_account_id']='portal'
        owner = self.client.get('/app/apartments/demo-tenant/statement')
        tenant = self.client.get('/tenant/documents/statement/demo-tenant')
        portal = self.client.get('/tenant')
        self.assertEqual(tenant.status_code,200)
        self.assertEqual(portal.status_code,200)
        for text in ('980.00','1,300.00','2,280.00'):
            self.assertIn(text,owner.get_data(as_text=True))
            self.assertIn(text,tenant.get_data(as_text=True))
            self.assertIn(text,portal.get_data(as_text=True))
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.app = create_app(replace(load_config(), database_url=f'sqlite:///{Path(self.temp.name) / "test.db"}'))
        self.app.config.update(TESTING=True, DATABASE_READY=True)
        self.sessions = self.app.config['SESSION_LOCAL']
        db = self.sessions()
        Base.metadata.create_all(db.bind)
        db.add(User(id='owner', username='owner', role='owner', active=True, login_enabled=True))
        record = ModuleRecord(id='demo-tenant', module_key='apartments')
        set_module_record_metadata(record, MODULES['apartments'], dict(
            suite='Grace', tenantName='Demo Tenant', tenantPhone='0500000000',
            occupancyStatus='Occupied', month='2026-12', rentDue=7200, rentPaid=5900,
            billArrearsBroughtForward=1195, waterBill=30, toiletBill=30, sweepingBill=125,
            rentCycleType='12-month'))
        db.add(record)
        db.commit()
        self.client = self.app.test_client()
        with self.client.session_transaction() as session:
            session['user_id'] = 'owner'

    def tearDown(self):
        self.sessions.remove()
        self.sessions.bind.dispose()
        self.temp.cleanup()

    def collect(self):
        with patch('oneroot_erp.app.current_local_datetime', return_value=datetime(2026,12,27)):
            response = self.client.post('/app/apartments/demo-tenant/payment', data=dict(
                collectionRequestId='unique-test-payment', billsAmount=400, rentAmount=0,
                paymentDate='2026-12-27', paymentMethod='Mobile Money'))
        self.assertEqual(response.status_code, 302)

    def test_collecting_400_never_generates_a_new_5900_sale(self):
        self.collect()
        self.collect()
        db = self.sessions()
        db.expire_all()
        record = db.get(ModuleRecord, 'demo-tenant')
        self.assertEqual(record.payload['rentPaid'], 5900)
        self.assertEqual(record.payload['billAmountPaid'], 400)
        opening = record.payload['apartmentPaymentEntries'][0]
        self.assertTrue(opening['balanceOnly'])
        self.assertEqual(opening['paymentDate'], '')
        sales = db.scalars(select(ModuleRecord).where(ModuleRecord.module_key == 'sales')).all()
        self.assertEqual([(sale.amount, sale.record_date) for sale in sales], [(400, date(2026,12,27))])

    def test_portfolio_and_statement_render_separate_balances(self):
        self.collect()
        with patch('oneroot_erp.app.current_local_datetime', return_value=datetime(2026,12,27)):
            response = self.client.get('/app/modules/apartments')
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        for label in ('Apartment portfolio', 'Rent owed', 'Monthly bills owed', 'Received today', 'Payments received', '980.00', '2,280.00'):
            self.assertIn(label, html)
        self.assertNotIn('Latest Apartment Summary', html)
        self.assertNotIn('module_delete', html)
        statement = self.client.get('/app/apartments/demo-tenant/statement')
        self.assertEqual(statement.status_code, 200)
        for label in ('Rent owed', 'Monthly bills owed', '980.00', '1,300.00', '2,280.00'):
            self.assertIn(label, statement.get_data(as_text=True))

    def test_owner_can_correct_individual_date_without_changing_balance(self):
        self.collect()
        db = self.sessions()
        db.expire_all()
        record = db.get(ModuleRecord, 'demo-tenant')
        original = dict(record.payload)
        with patch('oneroot_erp.app.current_local_datetime', return_value=datetime(2026,12,27)):
            response = self.client.post('/app/apartments/demo-tenant/correct', data=dict(
                targetId=record.id, version=record.updated_at.isoformat(),
                correctionType='payment-date', dateField='rentPaymentDate',
                datePaymentId='opening-rent', correctedPaymentDate='2026-06-17',
                reason='Owner confirmed historical rent, not a new collection today.'))
        self.assertEqual(response.status_code, 302)
        db.expire_all()
        record = db.get(ModuleRecord, 'demo-tenant')
        self.assertEqual(record.payload['rentPaid'], original['rentPaid'])
        self.assertEqual(record.payload['billAmountPaid'], original['billAmountPaid'])
        self.assertEqual(record.payload['apartmentPaymentEntries'][0]['paymentDate'], '2026-06-17')
        self.assertIn('Owner confirmed', record.payload['apartmentPaymentEntries'][0]['dateCorrectionReason'])
        sales = db.scalars(select(ModuleRecord).where(ModuleRecord.module_key == 'sales')).all()
        self.assertEqual(sum(sale.amount for sale in sales if sale.record_date == date(2026,12,27)), 400)


if __name__ == '__main__':
    unittest.main()
