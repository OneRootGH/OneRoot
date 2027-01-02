from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import unittest
from unittest.mock import patch

from sqlalchemy import select
from oneroot_erp.app import create_app, set_module_record_metadata, daily_cash_movement_context
from oneroot_erp.config import load_config
from oneroot_erp.models import Base, ModuleRecord, User
from oneroot_erp.registry import MODULES


class MaintenanceRequestTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.app = create_app(replace(load_config(), database_url=f'sqlite:///{Path(self.temp.name) / "test.db"}'))
        self.app.config.update(TESTING=True, DATABASE_READY=True)
        self.sessions = self.app.config['SESSION_LOCAL']
        db = self.sessions()
        Base.metadata.create_all(db.bind)
        db.add(User(id='owner', username='owner', full_name='Test Owner', role='owner', active=True, login_enabled=True))
        db.commit()
        self.client = self.app.test_client()

    def tearDown(self):
        self.sessions.remove()
        self.sessions.bind.dispose()
        self.temp.cleanup()

    def request_job(self, **request_options):
        data = dict(requestId='a'*32, service='Plumbing', customer='Test Customer', phone='0500000000', area='Medie', issue='Leaking tap')
        for _ in range(2):
            response = self.client.post('/api/public/maintenance', json=data, **request_options)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json['ok'])
        db = self.sessions()
        jobs = db.scalars(select(ModuleRecord).where(ModuleRecord.module_key == 'maintenance_records')).all()
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].payload['status'], 'Open')
        self.assertEqual(jobs[0].payload['customerPhone'], '0500000000')
        self.assertEqual(db.scalars(select(ModuleRecord).where(ModuleRecord.module_key == 'sales')).all(), [])
        return jobs[0].id

    def test_public_https_origin_through_http_proxy(self):
        self.request_job(base_url='http://oneroot.shop', headers={'Origin': 'https://oneroot.shop'})

    def test_unrelated_origins_remain_blocked(self):
        for origin in ('https://other.example', 'https://oneroot.shop.evil.example', 'null'):
            response = self.client.post('/api/public/maintenance', json={},
                base_url='http://oneroot.shop', headers={'Origin': origin})
            self.assertEqual(response.status_code, 403)

    def test_public_request_validation_and_private_staff_access(self):
        self.assertEqual(self.client.post('/api/public/maintenance', json={}).status_code, 400)
        self.assertEqual(self.client.post('/api/public/maintenance', json={}, headers={'Origin':'https://other.example'}).status_code,403)
        identity = self.request_job()
        self.assertEqual(self.client.get(f'/app/maintenance/{identity}/payments').status_code,302)
        with self.client.get('/home-maintenance') as response:
            self.assertNotIn('Test Customer', response.get_data(as_text=True))

    def test_payment_once_and_cash_movement_once(self):
        identity = self.request_job()
        db = self.sessions()
        record = db.get(ModuleRecord, identity)
        set_module_record_metadata(record, MODULES['maintenance_records'], dict(record.payload, customerCharge=100))
        db.commit()
        with self.client.session_transaction() as session:
            session['user_id']='owner'
        path=f'/app/maintenance/{identity}/payments'
        html = self.client.get(path).get_data(as_text=True)
        csrf=re.search(r'name="csrf" value="([^"]+)"',html)[1]
        data=dict(csrf=csrf,paymentId='b'*32,amount='40',paymentDate=date.today().isoformat(),paymentMethod='Cash',cashDesk='groceries',confirmed='yes')
        for _ in range(2):
            self.assertEqual(self.client.post(path,data=data).status_code,302)
        db.expire_all()
        record=db.get(ModuleRecord,identity)
        self.assertEqual(len(record.payload['maintenancePayments']),1)
        self.assertEqual(len(db.scalars(select(ModuleRecord).where(ModuleRecord.module_key=='cashbook_entries')).all()),1)
        sales=db.scalars(select(ModuleRecord).where(ModuleRecord.module_key=='sales')).all()
        self.assertEqual(len(sales),1)
        self.assertEqual(float(sales[0].amount),40)
        movement=daily_cash_movement_context(db,date.today())
        self.assertEqual(movement['effects']['groceriesCash'],40)
        data.update(paymentId='c'*32,amount='61')
        self.client.post(path,data=data)
        db.expire_all()
        self.assertEqual(len(db.get(ModuleRecord,identity).payload['maintenancePayments']),1)
        self.assertIn('Test Owner',self.client.get(path).get_data(as_text=True))
        data.update(paymentId='d'*32,amount='30',paymentMethod='Mobile Money',cashDesk='')
        self.client.post(path,data=data)
        data.update(paymentId='e'*32,amount='30',paymentMethod='Bank Transfer')
        self.client.post(path,data=data)
        db.expire_all()
        self.assertEqual(sum(e['amount'] for e in db.get(ModuleRecord,identity).payload['maintenancePayments']),100)
        with patch('oneroot_erp.app.fresh_accountability_active', return_value=True):
            movement=daily_cash_movement_context(db,date.today())
            self.assertEqual(movement['effects']['groceriesCash'],40)
            self.assertEqual(movement['effects']['merchantECash'],30)
        self.assertIn('Payments / Receipt',self.client.get('/app/modules/maintenance_records').get_data(as_text=True))
        response=self.client.post(f'/app/modules/maintenance_records/{identity}/edit',data=dict(
            reportedDate=date.today().isoformat(),businessAreaId='home-maintenance-artisans',
            issue='Leaking tap',customerName='Test Customer',customerPhone='0500000000',
            customerCharge=100,priority='Medium',status='In Progress',assignedTo='Test Artisan',laborCost=20))
        self.assertEqual(response.status_code,302)
        db.expire_all()
        payload=db.get(ModuleRecord,identity).payload
        self.assertEqual(payload['assignedTo'],'Test Artisan')
        self.assertEqual(payload['status'],'In Progress')
        self.assertEqual(len(payload['maintenancePayments']),3)
        from oneroot_erp.app import maintenance_amount
        self.assertEqual(maintenance_amount(dict(businessAreaId='home-maintenance-artisans',estimatedCost=90)),0)
        self.assertEqual(maintenance_amount(payload),20)
        html=self.client.get(f'/app/modules/maintenance_records/{identity}/edit').get_data(as_text=True)
        self.assertIn('Emmanuel - Electrical - 0541589956',html)
        self.assertIn('Samuel - Plumbing - 0249577103',html)
        self.assertIn('Test Artisan (existing assignment)',html)
        for artisan, phone in [('Emmanuel','0541589956'),('Samuel','0249577103')]:
            self.client.post(f'/app/modules/maintenance_records/{identity}/edit',data=dict(
                reportedDate=date.today().isoformat(),businessAreaId='home-maintenance-artisans',
                issue='Leaking tap',customerCharge=100,priority='Medium',status='In Progress',assignedTo=artisan))
            db.expire_all()
            saved=db.get(ModuleRecord,identity).payload
            self.assertEqual(saved['assignedTo'],artisan)
            self.assertIn(phone,saved['vendor'])
            self.assertEqual(sum(e['amount'] for e in saved['maintenancePayments']),100)
        before=dict(saved)
        for status in ('Sent','Accepted','Declined'):
            update=dict(before,artisanDispatchStatus=status,artisanDispatchNote='Staff verified response',
                        location='Medie',scheduledDate=date.today().isoformat())
            response=self.client.post(f'/app/modules/maintenance_records/{identity}/edit',data={k:v for k,v in update.items() if not isinstance(v,(dict,list))})
            self.assertEqual(response.status_code,302)
            db.expire_all()
            current=db.get(ModuleRecord,identity).payload
            self.assertEqual(current['artisanDispatchStatus'],status)
            self.assertEqual(current['artisanDispatchUpdatedBy'],'Test Owner')
            self.assertEqual(current['maintenancePayments'],before['maintenancePayments'])
            self.assertEqual(current['customerCharge'],before['customerCharge'])
        self.assertEqual(len(current['artisanDispatchHistory']),3)

    def test_dashboard_followups_render_without_changing_jobs(self):
        identity=self.request_job()
        db=self.sessions()
        record=db.get(ModuleRecord,identity)
        set_module_record_metadata(record,MODULES['maintenance_records'],dict(record.payload,
            assignedTo='Emmanuel',artisanDispatchStatus='Sent',scheduledDate=(date.today()-timedelta(days=2)).isoformat()))
        db.commit()
        before=dict(record.payload)
        self.assertEqual(self.client.get('/app/maintenance/follow-ups').status_code,302)
        with self.client.session_transaction() as session:
            session['user_id']='owner'
        for path in ('/app/','/app/maintenance/follow-ups'):
            response=self.client.get(path)
            self.assertEqual(response.status_code,200)
            html=response.get_data(as_text=True)
            self.assertIn('Awaiting Artisan Acceptance',html)
            self.assertIn('Overdue Maintenance Jobs',html)
            self.assertIn('2 days overdue',html)
            self.assertIn(f'/app/modules/maintenance_records/{identity}/edit',html)
            self.assertIn('Job Follow-ups',html)
        db.expire_all()
        self.assertEqual(db.get(ModuleRecord,identity).payload,before)
