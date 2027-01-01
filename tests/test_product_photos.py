import unittest
from pathlib import Path

from oneroot_erp.product_photos import PRODUCT_PHOTOS, reviewed_product_photo


class ProductPhotoTests(unittest.TestCase):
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
