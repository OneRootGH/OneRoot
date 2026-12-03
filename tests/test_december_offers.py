import unittest
from datetime import date
import importlib.util
from pathlib import Path
spec = importlib.util.spec_from_file_location('dated_offers', Path(__file__).resolve().parents[1] / 'oneroot_erp' / 'black_friday.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
CONFIG, quote, cents = module.CONFIG, module.quote, module.cents

class DecemberOfferTests(unittest.TestCase):
    def line(self, name, cost=0.01, quantity=1):
        return dict(name=name,cost=cost,quantity=quantity,price=CONFIG['normalPrices'][name])

    def test_all_prices_and_tiers(self):
        self.assertEqual(len(CONFIG['prices']),275)
        for name,price in CONFIG['prices'].items():
            self.assertEqual(quote([self.line(name)],'Cash','2026-12-03',date(2026,12,3)),[cents(price)])
            self.assertEqual(cents(price),cents(CONFIG['normalPrices'][name]*(1-CONFIG['tiers'][name]/100)))

    def test_expiry_and_backdating(self):
        line=self.line('Victoria Tea',17)
        for day,today in [('2027-01-01',date(2027,1,1)),('2026-12-31',date(2027,1,1)),('2026-11-30',date(2026,12,3))]:
            self.assertEqual(quote([line],'Cash',day,today),[2000])

    def test_cost_and_price_changes(self):
        for cost in [0,19]:
            self.assertEqual(quote([self.line('Victoria Tea',cost)],'Cash','2026-12-03',date(2026,12,3)),[2000])
        line=self.line('Victoria Tea',17);line['price']=19
        self.assertEqual(quote([line],'Cash','2026-12-03',date(2026,12,3)),[1900])

    def test_non_paid_methods(self):
        for method in ['Credit','Cash On Delivery','Internal Kitchen Credit']:
            self.assertEqual(quote([self.line('Victoria Tea',17)],method,'2026-12-03',date(2026,12,3)),[2000])

    def test_three_tiers(self):
        for name,value,cost in [('Victoria Tea',1800,17),('H & H Mix Fruit Pop',95,.8)]:
            self.assertEqual(quote([self.line(name,cost)],'Cash','2026-12-31',date(2026,12,31)),[value])

if __name__=='__main__':unittest.main()
