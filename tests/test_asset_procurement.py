import unittest

from oneroot_erp.asset_procurement import SERVICES, calculate_case


class AssetProcurementTests(unittest.TestCase):
    def payload(self, kind='Pay-to-Own', **changes):
        p = dict(id='abc123456789ffff', serviceType=kind, quantity=2, unitPrice=100,
                 rentalDays=3, groupSize=4, tradeInValue=25,
                 tradeInDescription='Used asset; inspected', sponsorName='Sponsor',
                 sponsorPhone='0500000000', incomeConsent='Confirmed',
                 instalmentAmount=60, status='Quoted')
        p.update(changes)
        return p

    def test_all_services(self):
        for kind, _ in SERVICES:
            with self.subTest(service=kind):
                p = self.payload(kind)
                self.assertEqual(calculate_case(p), [])
                self.assertEqual(p['quoteTotal'], 600 if kind in {'Rent-to-Earn','Tool Library'} else 200)
                self.assertEqual(p['reference'], 'AP-ABC123456789')

    def test_hidden_fields_cannot_affect_quote(self):
        p = self.payload('Business Starter Packs', tradeInValue='bad', rentalDays='NaN', groupSize=-3)
        self.assertEqual(calculate_case(p), [])
        self.assertEqual(p['plannedBalance'], 200)
        self.assertEqual(p['plannedInstalments'], 0)
        self.assertEqual(p['sponsorName'], '')

    def test_group_share(self):
        p = self.payload('Group Buying')
        self.assertEqual(calculate_case(p), [])
        self.assertEqual(p['estimatedShare'], 50)

    def test_instalments(self):
        p = self.payload()
        self.assertEqual(calculate_case(p), [])
        self.assertEqual(p['plannedInstalments'], 4)

    def test_owner_approval(self):
        p = self.payload(status='Approved', agreementNotes='Terms agreed')
        self.assertTrue(calculate_case(p, owner=False))
        self.assertEqual(calculate_case(p, owner=True), [])

    def test_work_request_before_consent(self):
        self.assertEqual(calculate_case(self.payload('Work-to-Own',status='Requested',incomeConsent='Pending')), [])
        self.assertTrue(calculate_case(self.payload('Work-to-Own',status='Approved',incomeConsent='Pending',agreementNotes='Terms'),owner=True))

    def test_validation(self):
        for kind, changes in [('Rent-to-Earn',dict(rentalDays=1.5)),
                              ('Group Buying',dict(groupSize=1)),
                              ('Trade-In',dict(tradeInValue=300)),
                              ('Family Purchase',dict(sponsorPhone='')),
                              ('Pay-to-Own',dict(unitPrice=float('inf')))]:
            self.assertTrue(calculate_case(self.payload(kind, **changes)))

    def test_complete_requires_reference(self):
        p = self.payload(status='Completed', agreementNotes='Terms')
        self.assertTrue(calculate_case(p, owner=True))


if __name__ == '__main__':
    unittest.main()
