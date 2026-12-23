import unittest

from oneroot_erp.app import (
    apartment_agreement_expiry_date,
    apartment_cycle_label,
    apartment_cycle_months,
    agreement_interval_label,
)


class ApartmentFractionalTermTests(unittest.TestCase):
    def test_half_month_is_preserved(self):
        payload = dict(rentCycleType="custom", rentCycleMonths=2.5)
        self.assertEqual(apartment_cycle_months(payload), 2.5)
        self.assertEqual(apartment_cycle_label(payload), "2.5 Months")
        self.assertEqual(agreement_interval_label(2.5), "2.5 months")
        self.assertEqual(1000 / apartment_cycle_months(payload), 400)

    def test_explicit_end_date_is_authoritative(self):
        payload = dict(leaseStartDate="2026-12-22", leaseEndDate="2027-03-07",
                       rentCycleType="custom", rentCycleMonths=2.5)
        self.assertEqual(apartment_agreement_expiry_date(payload), "2027-03-07")

    def test_half_month_fallback_uses_fifteen_days(self):
        payload = dict(leaseStartDate="2026-12-22", rentCycleType="custom", rentCycleMonths=2.5)
        self.assertEqual(apartment_agreement_expiry_date(payload), "2027-03-08")

    def test_existing_whole_month_term(self):
        payload = dict(leaseStartDate="2026-12-22", rentCycleType="12-month")
        self.assertEqual(apartment_agreement_expiry_date(payload), "2027-12-21")
