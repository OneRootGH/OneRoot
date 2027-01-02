from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from oneroot_erp.app import create_app, user_access_keys, user_is_owner, user_can_manage_equipment_rentals
from oneroot_erp.config import load_config
from oneroot_erp.models import Base, User, AppSetting, ModuleRecord, PosOrder
from sqlalchemy import select


class RentalOwnerAccessTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.app = create_app(replace(load_config(), database_url=f'sqlite:///{Path(self.temp.name)/"test.db"}'))
        self.app.config.update(TESTING=True, DATABASE_READY=True)
        self.sessions = self.app.config['SESSION_LOCAL']
        db = self.sessions()
        Base.metadata.create_all(db.bind)
        db.add_all([User(id='owner', username='owner', role='owner', active=True, login_enabled=True),
                    User(id='daniel', username='daniel', role='equipment-desk', staff_role='Operations Manager', active=True, login_enabled=True)])
        db.commit()
        self.client = self.app.test_client()
        self.login('owner')

    def login(self, identity):
        with self.client.session_transaction() as session:
            session['user_id'] = identity
            session['rentalPermissionCsrf'] = 'test-csrf'

    def tearDown(self):
        self.sessions.remove()
        self.sessions.bind.dispose()
        self.temp.cleanup()

    def grant(self, enabled='yes', csrf='test-csrf'):
        return self.client.post('/app/users/daniel/equipment-rental-access', data=dict(enabled=enabled, csrf=csrf))

    def test_grant_is_scoped_and_revocable_without_financial_writes(self):
        db = self.sessions()
        before = user_access_keys(db.get(User, 'daniel'))
        self.assertEqual(self.grant().status_code, 302)
        db.expire_all()
        daniel = db.get(User, 'daniel')
        self.assertEqual(daniel.role, 'equipment-desk')
        self.assertEqual(user_access_keys(daniel), before)
        self.assertFalse(user_is_owner(daniel))
        self.login('daniel')
        with self.app.test_request_context('/app'):
            daniel.equipment_rental_owner_enabled = db.get(AppSetting, 'equipment-rental-owner|daniel').value['enabled']
            self.assertTrue(user_can_manage_equipment_rentals(daniel))
        self.assertEqual(self.client.post('/app/services/laundry_tickets/missing/payments/missing/date').status_code, 403)
        self.assertEqual(self.client.post('/app/users/owner/expense-access').status_code, 403)
        self.assertEqual(db.scalars(select(ModuleRecord)).all(), [])
        self.assertEqual(db.scalars(select(PosOrder)).all(), [])
        self.login('owner')
        self.assertEqual(self.grant('no').status_code, 302)
        db.expire_all()
        self.assertFalse(db.get(AppSetting, 'equipment-rental-owner|daniel').value['enabled'])

    def test_staff_cannot_delegate_and_csrf_is_required(self):
        self.assertEqual(self.grant(csrf='wrong').status_code, 400)
        self.login('daniel')
        self.assertEqual(self.grant().status_code, 403)
        self.assertIsNone(self.sessions().get(AppSetting, 'equipment-rental-owner|daniel'))

    def test_rental_discount_uses_delegation(self):
        self.assertEqual(self.grant().status_code, 302)
        db = self.sessions()
        db.add(ModuleRecord(id='rental', module_key='equipment_rental_bookings', title='Test rental',
                            payload=dict(rentalFee=100, amountPaid=0)))
        db.commit()
        self.login('daniel')
        path = '/app/services/equipment_rental_bookings/rental/payment'
        self.assertIn('discount', self.client.get(path).get_data(as_text=True).lower())
        response = self.client.post(path, data=dict(saveOwnerDiscount='yes', ownerDiscount=10, discountReason='Test approval'))
        self.assertEqual(response.status_code, 302)
        db.expire_all()
        self.assertEqual(db.get(ModuleRecord, 'rental').payload['ownerDiscount'], 10)
        self.assertEqual(db.get(ModuleRecord, 'rental').payload['amountPaid'], 0)
