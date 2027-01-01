from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from sqlalchemy import select
from oneroot_erp.app import create_app
from oneroot_erp.config import load_config
from oneroot_erp.models import Base, ModuleRecord, PosOrder, Product


class StorefrontValueTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.app = create_app(replace(load_config(), database_url=f'sqlite:///{Path(self.temp.name) / "website.db"}'))
        self.app.config.update(TESTING=True, DATABASE_READY=True)
        self.sessions = self.app.config['SESSION_LOCAL']
        db = self.sessions()
        Base.metadata.create_all(db.bind)
        for identity, changes in [
            ('rice', {}), ('frozen', dict(business_area_id='cold-store-groceries', category='Frozen Foods & Proteins')),
            ('meal', dict(business_area_id='cold-store-groceries', category='Main Meals', item_type='service', track_inventory=False)),
            ('expired', dict(expiry_date=date(2026,12,31))),
            ('pack-expired', dict(stock_source_product_id='expired')),
            ('ten-percent', dict(cost_price=70)),
        ]:
            values = dict(id=identity, name=identity, sku=identity, business_area_id='groceries', category='Pantry',
                          active=True, quantity_known=True, track_inventory=True, quantity_on_hand=20,
                          item_type='stock', cost_price=60, sales_price=100, notes='Private supplier note',
                          created_at=datetime(2026,10,1))
            db.add(Product(**dict(values, **changes)))
        db.commit()
        self.client = self.app.test_client()
        self.clock = patch('oneroot_erp.app.current_local_datetime', return_value=datetime(2027,1,5,12))
        self.clock.start()

    def tearDown(self):
        self.clock.stop()
        self.sessions.remove()
        self.sessions.bind.dispose()
        self.temp.cleanup()

    def snapshot(self):
        db = self.sessions()
        db.expire_all()
        return ({p.id:(p.sales_price,p.cost_price,p.quantity_on_hand,p.notes) for p in db.scalars(select(Product)).all()},
                [(r.id,r.module_key,r.payload) for r in db.scalars(select(ModuleRecord)).all()],
                [p.id for p in db.scalars(select(PosOrder)).all()])

    def test_public_routes_keep_bookmarks_and_never_change_records(self):
        before = self.snapshot()
        for path in ['/', '/shop', '/shop.html', '/shop?offers=1', '/cold-store', '/cold-store.html',
                     '/shop?area=cold-store-groceries&frozen=1', '/food', '/food.html', '/laundry', '/equipment',
                     '/apartments', '/home-maintenance', '/wholesale', '/track-order', '/contact']:
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200, path)
            self.assertIn('/website/customer-header.js?v=value-2', response.get_data(as_text=True), path)
            response.close()
        self.assertEqual(self.snapshot(), before)

    def test_reviewed_photo_is_public_without_changing_business_records(self):
        from oneroot_erp.product_photos import PRODUCT_PHOTOS
        identity = next(iter(PRODUCT_PHOTOS))
        db = self.sessions()
        db.add(Product(id=identity, name='Reviewed product', sku='reviewed-photo',
                       business_area_id='groceries', category='Pantry', active=True,
                       quantity_known=True, track_inventory=True, quantity_on_hand=12,
                       item_type='stock', cost_price=4, sales_price=5,
                       image_url='/static/catalog-images/default.jpg'))
        db.commit()
        before = self.snapshot()
        items = {p['id']: p for p in self.client.get('/api/catalog').json['items']}
        image_url = items[identity]['imageUrl']
        self.assertTrue(image_url.startswith('/static/product-photos/'))
        response = self.client.get(image_url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.content_type.startswith('image/'))
        response.close()
        self.assertEqual(self.snapshot(), before)

    def test_photo_credits_are_public_and_read_only(self):
        before = self.snapshot()
        page = self.client.get('/website/photo-credits.html')
        self.assertEqual(page.status_code, 200)
        self.assertIn('data-customer-header', page.get_data(as_text=True))
        page.close()
        sources = self.client.get('/static/product-photos/provenance.json')
        self.assertEqual(sources.status_code, 200)
        self.assertNotIn('/Users/', sources.get_data(as_text=True))
        sources.close()
        self.assertEqual(self.snapshot(), before)

    def test_catalog_safety_private_fields_and_existing_offer_prices(self):
        before = self.snapshot()
        items = {p['id']:p for p in self.client.get('/api/catalog').json['items']}
        self.assertNotIn('expired', items)
        self.assertNotIn('pack-expired', items)
        self.assertEqual(items['rice']['salesPrice'], 80)
        self.assertEqual(items['ten-percent']['salesPrice'], 90)
        self.assertEqual(items['rice']['regularPrice'], 100)
        for item in items.values():
            self.assertNotIn('costPrice', item)
            self.assertNotIn('notes', item)
        self.assertEqual(self.snapshot(), before)

    def test_quote_capture_uses_crm_only_without_stock_sales_or_payment_posting(self):
        products_before = self.snapshot()[0]
        response = self.client.post('/api/public/leads', json=dict(customerName='Isolated test', customerPhone='0500000000',
            businessAreaId='groceries', leadSource='Website Wholesale', interestType='Wholesale Quote',
            notes='Business: Test kiosk. Location: Medie. Products and quantities: 2 cartons of sponges.'))
        self.assertEqual(response.status_code, 200)
        rows = self.sessions().scalars(select(ModuleRecord)).all()
        self.assertEqual({r.module_key for r in rows}, {'customer_crm'})
        self.assertEqual(self.snapshot()[0], products_before)
        self.assertEqual(self.snapshot()[2], [])

    def test_expired_item_cannot_be_ordered_and_no_order_is_created(self):
        before = self.snapshot()
        response = self.client.post('/api/orders', json=dict(customerName='Isolated test', customerPhone='0500000000',
            items=[dict(id='expired', quantity=1, unitPrice=1)]))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.snapshot(), before)
