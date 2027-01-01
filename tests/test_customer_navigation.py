import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class CustomerNavigationTests(unittest.TestCase):
    def test_customer_menu_order_matches_storefront(self):
        expected = ['All Products', 'On Offer', 'Order Food', 'Cold Store',
                    'Laundry', 'Equipment', 'Apartments', 'Repairs & Artisans', 'Wholesale']
        for filename in ('website/app.js', 'website/customer-header.js'):
            source = (ROOT / filename).read_text()
            menu = source.split('const links = [', 1)[1].split('];', 1)[0]
            labels = re.findall(r"\['[^']+', '([^']+)'", menu)
            self.assertEqual(labels, expected, filename)
            self.assertNotIn('/track-order', menu)
            self.assertNotIn('/contact', menu)

    def test_service_pages_share_customer_header(self):
        for filename in ('website/home-maintenance.html',
                         'oneroot_erp/templates/public_wholesale.html'):
            source = (ROOT / filename).read_text()
            self.assertIn('data-customer-header', source)
            self.assertIn('/website/customer-header.js?v=unified-1', source)
            self.assertIn('/website/customer-header.css?v=unified-1', source)


if __name__ == '__main__':
    unittest.main()
