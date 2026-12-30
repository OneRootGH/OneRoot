from copy import deepcopy
from datetime import date

from oneroot_erp.app import salary_open_balance, salary_cost_for_reporting, set_module_record_metadata, MODULES
from oneroot_erp.models import ModuleRecord
from oneroot_erp.staff_payroll import prepare_monthly_payslips
from tests.test_dashboard_insights import DashboardInsightRouteTests


class SalaryResignationTests(DashboardInsightRouteTests):
    def test_clears_obligation_not_payment_and_stops_schedule(self):
        db = self.sessions()
        original = dict(staffName='Suzzy Agyemang', baseSalary=1200, allowance=200,
                        amountPaid=100, paymentDate='2026-11-14', paymentMethod='Cash',
                        paymentReference='original', month='2026-11')
        record = ModuleRecord(id='salary', module_key='salary_records', payload=deepcopy(original), title='Suzzy Agyemang')
        profile = ModuleRecord(id='profile', module_key='staff_onboarding_profiles', title='Suzzy Agyemang',
            payload=dict(staffName='Suzzy Agyemang', automaticPayslips=True, onboardingStatus='Active'))
        db.add_all([record, profile]); db.commit()
        self.assertEqual(self.client.get('/app/salaries/salary/resignation').status_code, 200)
        with self.client.session_transaction() as session:
            csrf = session['salaryResignationCsrf']
        self.assertEqual(self.client.post('/app/salaries/salary/resignation', data={'note': 'Owner confirms nothing owed'}).status_code, 403)
        response = self.client.post('/app/salaries/salary/resignation', data={'csrf': csrf, 'note': 'Owner confirms resigned; nothing owed'})
        self.assertEqual(response.status_code, 302)
        db.expire_all()
        p = db.get(ModuleRecord, 'salary').payload
        for key, value in original.items():
            self.assertEqual(p[key], value)
        self.assertEqual(p['cancelledBalance'], 1300)
        self.assertEqual(salary_open_balance(dict(p)), 0)
        self.assertEqual(salary_cost_for_reporting(dict(p)), 100)
        self.assertEqual(p['status'], 'Not Payable')
        saved = db.get(ModuleRecord, 'profile').payload
        self.assertFalse(saved['automaticPayslips'])
        self.assertEqual(saved['employmentStatus'], 'Resigned')
        prepare_monthly_payslips(db, date(2027, 1, 1), set_module_record_metadata, MODULES, lambda p: None)
        self.assertEqual(db.get(ModuleRecord, 'salary').payload['amountPaid'], 100)
