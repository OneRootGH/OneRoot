from dataclasses import replace
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image
from sqlalchemy import select
from oneroot_erp.app import create_app
from oneroot_erp.config import load_config
from oneroot_erp.models import Base, Product, User, AuditLog, PosOrder, ModuleRecord


class PhotoUploadTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.app = create_app(replace(load_config(), database_url=f'sqlite:///{Path(self.temp.name) / "photos.db"}'))
        self.app.config.update(TESTING=True, DATABASE_READY=True)
        self.sessions = self.app.config['SESSION_LOCAL']
        db = self.sessions()
        Base.metadata.create_all(db.bind)
        db.add(User(id='owner', username='owner', role='owner', active=True, login_enabled=True))
        db.add(Product(id='missing', name='Test product', sku='PHOTO-1', item_type='stock',
                       active=True, business_area_id='groceries', category='Pantry',
                       sales_price=8, cost_price=4, quantity_on_hand=15, quantity_known=True,
                       track_inventory=True))
        db.commit()
        self.client = self.app.test_client()
        with self.client.session_transaction() as session:
            session['user_id'] = 'owner'

    def tearDown(self):
        self.sessions.remove()
        self.sessions.bind.dispose()
        self.temp.cleanup()

    def form(self):
        from bs4 import BeautifulSoup
        response = self.client.get('/app/inventory/photos')
        self.assertEqual(response.status_code, 200)
        soup = BeautifulSoup(response.data, 'html.parser')
        return {item['name']:item.get('value','') for item in soup.select('input[type=hidden]')}

    def photo(self):
        stream = BytesIO()
        Image.new('RGB', (100,100), 'green').save(stream, 'JPEG')
        stream.seek(0)
        return stream, 'product.jpg'

    def test_save_changes_only_photo_and_adds_audit(self):
        fields = self.form()
        fields.update(confirmed_item='missing', photo=self.photo(), action='next', sales_price='999', quantity_on_hand='0')
        response = self.client.post('/app/inventory/photos', data=fields)
        self.assertEqual(response.status_code, 302)
        db = self.sessions()
        db.expire_all()
        product = db.get(Product, 'missing')
        self.assertEqual((product.sales_price, product.cost_price, product.quantity_on_hand), (8,4,15))
        self.assertTrue(product.image_url.startswith('data:image/jpeg;base64,'))
        self.assertEqual(len(db.scalars(select(AuditLog).where(AuditLog.action == 'photo-update')).all()), 1)
        self.assertEqual(db.scalars(select(PosOrder)).all(), [])
        self.assertEqual(db.scalars(select(ModuleRecord)).all(), [])
        self.assertIn(b'0 active stock items need photos', self.client.get('/app/inventory/photos').data)

    def test_rejects_wrong_confirmation_invalid_images_and_stale_form(self):
        fields = self.form()
        for changes in [dict(confirmed_item='wrong', photo=self.photo()),
                        dict(confirmed_item='missing', photo=(BytesIO(b'not a photo'),'bad.jpg')),
                        dict(confirmed_item='missing', photo=self.photo(), image_version='stale')]:
            response = self.client.post('/app/inventory/photos', data={**fields, **changes})
            self.assertEqual(response.status_code, 200)
            self.sessions().expire_all()
            self.assertFalse(self.sessions().get(Product, 'missing').image_url)

    def test_csrf_and_login_required(self):
        self.assertEqual(self.client.post('/app/inventory/photos', data={}).status_code, 403)
        with self.client.session_transaction() as session:
            session.clear()
        self.assertEqual(self.client.get('/app/inventory/photos').status_code, 302)

    def test_mobile_header_scrolls_with_photo_workspace_only(self):
        html = self.client.get('/app/inventory/photos').get_data(as_text=True)
        self.assertIn('@media(max-width:780px) { .content:has(.photo-workspace) > .topbar { position:static; } }', html)

    def test_inactive_and_service_items_cannot_receive_stock_photos(self):
        fields = self.form()
        db = self.sessions()
        product = db.get(Product, 'missing')
        product.active = False
        db.commit()
        self.assertEqual(self.client.post('/app/inventory/photos', data={**fields, 'confirmed_item':'missing', 'photo':self.photo()}).status_code, 404)
        product.active = True
        product.item_type = 'service'
        db.commit()
        self.assertEqual(self.client.post('/app/inventory/photos', data={**fields, 'confirmed_item':'missing', 'photo':self.photo()}).status_code, 404)


if __name__ == '__main__':
    unittest.main()
