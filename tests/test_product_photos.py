import unittest
import json
from pathlib import Path

from oneroot_erp.product_photos import PRODUCT_PHOTOS, reviewed_product_photo


class ProductPhotoTests(unittest.TestCase):
    def test_sources_have_credits_and_images_are_lightweight(self):
        root = Path(__file__).resolve().parents[1] / 'oneroot_erp/static/product-photos'
        sources = json.loads((root / 'provenance.json').read_text())
        self.assertEqual(set(sources), set(PRODUCT_PHOTOS))
        for identity, source in sources.items():
            data = (root / source['filename']).read_bytes()
            is_webp = data[:4] == b'RIFF' and data[8:12] == b'WEBP'
            self.assertTrue(is_webp or data.startswith((b'\xff\xd8\xff', b'\x89PNG\r\n\x1a\n')))
            if is_webp:
                self.assertTrue(source['filename'].endswith('.webp'))
            self.assertLess(len(data), 500_000)
            self.assertNotIn('/Users/', json.dumps(source))
            if source.get('licenseUrl'):
                self.assertTrue(source['licenseUrl'].startswith(('http://creativecommons.org/', 'https://creativecommons.org/')))
                self.assertTrue(source['sourceUrl'].startswith('https://'))
                self.assertTrue(source['author'])

    def test_reviewed_files_exist_and_are_exact_id_matches(self):
        root = Path(__file__).resolve().parents[1] / 'oneroot_erp/static/product-photos'
        self.assertGreater(len(PRODUCT_PHOTOS), 20)
        for identity, filename in PRODUCT_PHOTOS.items():
            self.assertTrue((root / filename).is_file())
            self.assertEqual(reviewed_product_photo(identity, ''), '/static/product-photos/' + filename)
        self.assertIsNone(reviewed_product_photo('unknown', ''))

    def test_uploaded_photos_are_preserved(self):
        for identity in PRODUCT_PHOTOS:
            self.assertIsNone(reviewed_product_photo(identity, 'data:image/jpeg;base64,photo'))
            self.assertIsNone(reviewed_product_photo(identity, '/uploads/photo.jpg'))
            self.assertIsNotNone(reviewed_product_photo(identity, '/static/catalog-images/default.jpg'))


if __name__ == '__main__':
    unittest.main()
