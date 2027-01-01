import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class CustomerNavigationTests(unittest.TestCase):
    def test_customer_menu_order_matches_storefront(self):
        expected = ['Groceries & More', 'Order Food', 'Cold Store', 'Offers & Deals',
                    'Wholesale', 'Laundry Services', 'Tools & Rentals', 'Apartments for Rent',
                    'Home Repairs', 'Track Order', 'Contact Us']
        for filename in ('website/customer-header.js',):
            source = (ROOT / filename).read_text()
            menu = source.split('const links = [', 1)[1].split('];', 1)[0]
            labels = re.findall(r"\['[^']+', '([^']+)'", menu)
            self.assertEqual(labels, expected, filename)
            self.assertIn('/track-order', menu)
            self.assertIn('/contact', menu)

    def test_service_pages_share_customer_header(self):
        for filename in ('website/home-maintenance.html',
                         'oneroot_erp/templates/public_wholesale.html'):
            source = (ROOT / filename).read_text()
            self.assertIn('data-customer-header', source)
            self.assertIn('/website/customer-header.js?v=value-2', source)
            self.assertIn('/website/customer-header.css?v=value-2', source)


if __name__ == '__main__':
    unittest.main()
