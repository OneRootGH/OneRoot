import csv
from dataclasses import replace
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from flask import template_rendered
from sqlalchemy import select
from oneroot_erp.app import create_app
from oneroot_erp.config import load_config
from oneroot_erp.models import Base, Product, User


class InventoryStockFilterTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.app = create_app(replace(load_config(), database_url=f'sqlite:///{Path(self.temp.name) / "stock.db"}'))
        self.app.config.update(TESTING=True, DATABASE_READY=True)
        self.sessions = self.app.config['SESSION_LOCAL']
        db = self.sessions()
        Base.metadata.create_all(db.bind)
        db.add(User(id='owner', username='owner', role='owner', active=True, login_enabled=True))
        samples = [('at39', 39, {}), ('at40', 40, {}), ('at49', 49, {}), ('at50', 50, {}),
                   ('unknown', 10, {'quantity_known': False}), ('no-baseline', 10, {'stock_baseline': 0}),
                   ('inactive', 10, {'active': False}), ('shared', 10, {'stock_source_product_id': 'at39'}),
                   ('untracked', 10, {'track_inventory': False})]
        for name, quantity, changes in samples:
            values = dict(id=name, name=name, item_type='stock', business_area_id='groceries', category='Test',
                          active=True, track_inventory=True, quantity_known=True, stock_baseline=100,
                          quantity_on_hand=quantity, sales_price=2, cost_price=1)
            db.add(Product(**dict(values, **changes)))
        db.commit()
        self.client = self.app.test_client()
        with self.client.session_transaction() as session:
            session['user_id'] = 'owner'

    def tearDown(self):
        self.sessions.remove()
        self.sessions.bind.dispose()
        self.temp.cleanup()

    def test_filters_and_exports_match_and_keep_40_percent(self):
        before = {p.id: (p.quantity_on_hand, p.stock_baseline) for p in self.sessions().scalars(select(Product)).all()}
        for stock, expected in [('below40', {'at39'}), ('below20', {'at39'}), ('below50', {'at39', 'at40', 'at49'})]:
            captured = []
            def capture(sender, template, context, **extra):
                captured.extend(p.id for p in context['products'])
            with template_rendered.connected_to(capture, self.app):
                response = self.client.get('/app/inventory', query_string={'stock': stock})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(set(captured), expected)
            html = response.get_data(as_text=True)
            self.assertIn('Below 40% Remaining', html)
            self.assertIn('Below 50% Remaining', html)
            response = self.client.get('/app/inventory/export.csv', query_string={'stock': stock})
            self.assertEqual(response.status_code, 200)
            rows = list(csv.DictReader(StringIO(response.get_data(as_text=True).lstrip('\ufeff'))))
            self.assertEqual({row['name'] for row in rows}, expected)
        self.sessions().expire_all()
        after = {p.id: (p.quantity_on_hand, p.stock_baseline) for p in self.sessions().scalars(select(Product)).all()}
        self.assertEqual(before, after)
