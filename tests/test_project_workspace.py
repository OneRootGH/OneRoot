from sqlalchemy import select

from oneroot_erp.models import ModuleRecord
from tests.test_dashboard_insights import DashboardInsightRouteTests


class ProjectWorkspaceTests(DashboardInsightRouteTests):
    def test_sections_keep_site_context_and_do_not_change_records(self):
        db = self.sessions()
        before = [(r.id, r.amount, r.payload) for r in db.scalars(select(ModuleRecord)).all()]
        for site in ('kumasi', 'medie', 'samsam', 'sefwi-wiawso'):
            for view in ('overview', 'construction', 'funding', 'payments', 'history', 'settings'):
                response = self.client.get('/app/property-projects', query_string={'project':site, 'view':view})
                self.assertEqual(response.status_code, 200, (site,view))
                html = response.get_data(as_text=True)
                self.assertIn('aria-label="Project sections"', html)
                if view == 'overview':
                    self.assertNotIn('name="amountPaid"', html)
                    self.assertNotIn('name="titleChoice"', html)
                    self.assertIn('Available Project Fund', html)
                if view == 'construction':
                    self.assertIn('aria-label="Construction registers"', html)
                    self.assertEqual(html.count('name="titleChoice"'), 1)
        db.expire_all()
        self.assertEqual(before, [(r.id, r.amount, r.payload) for r in db.scalars(select(ModuleRecord)).all()])

    def test_invalid_navigation_falls_back_and_registers_are_separate(self):
        for register in ('stages','tasks','contractors','units','documents','invalid'):
            response = self.client.get('/app/property-projects?project=medie&view=construction&register='+register)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.get_data(as_text=True).count('name="titleChoice"'),1)
        response = self.client.get('/app/property-projects?view=invalid')
        self.assertIn('Available Project Fund', response.get_data(as_text=True))
