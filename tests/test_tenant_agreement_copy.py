import unittest
from io import BytesIO
from zipfile import ZipFile
from xml.etree import ElementTree as ET

from oneroot_erp.app import build_tenancy_agreement_docx


class TenantAgreementCopyTests(unittest.TestCase):
    def test_word_copy_explains_separate_bills_and_preserves_payment_fields(self):
        result = build_tenancy_agreement_docx({
            '[[TENANT_NAME]]': 'Benedicta Adobea',
            '[[MONTHLY_SERVICE_TOTAL]]': 'GHS 200',
            '[[AMOUNT_RECEIVED]]': 'GHS 1,000',
        })
        with ZipFile(BytesIO(result)) as archive:
            self.assertIsNone(archive.testzip())
            root = ET.fromstring(archive.read('word/document.xml'))
        text = ' '.join(root.itertext())
        self.assertIn('GHS 200 per month', text)
        self.assertIn('Advance rent does not settle these bills', text)
        self.assertIn('GHS 1,000', text)
        self.assertIn('Benedicta Adobea', text)
        self.assertIn('return all keys', text)
        self.assertIn('Signatures', text)
        self.assertIn('Emmanuel (Emma), the electrician, on 0541589956', text)
        self.assertIn('Samuel (Sammy), the plumber, on 0249577103', text)
        self.assertNotIn('Electrician - Emmanuel', text)
