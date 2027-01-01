"""Dated POS offers. Base inventory prices and component stock stay unchanged."""
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import json
import re
from pathlib import Path

START = '2026-11-28'
END = '2026-11-30'
PRICES = {'Exercise Books':4.05, 'Ruler Big':3.60, 'VIP Toothbrush':2.25,
    'Handkerchief Coloured':3.15, 'Pad Lock Small':7.20, 'Pad Lock Solix Medium':9,
    'Fatala Spray Big 750ml':50.40, 'Sankofa Beef':1.35,
    'Madar Blue Antiseptic Soap':4.95, 'Ruler Small':1.08, 'Tiger Battery':3.15,
    'Air Fresher Butterfly':6.30, 'Ginger Biscuit Small':1.98, 'Cotton Swabs':1.35,
    'Pad Lock Big':11.70, 'Bathroom Slippers Colours':9,
    'Wheat Tombrown with Cinnamon 200g':12.60, 'Perla Mineral Water 750ml':3.15}
BUNDLES = [
    {'name':'Home Care Pack','price':13.50,'items':{'Topco Jumbo Multipurpose Soap':2,'Pocket Flora Tissue':2}},
    {'name':'Pantry & Snack Pack','price':23.40,'items':{'Oba Spaghetti':2,'Munchkins Choko Chips Biscuit':1}},
]
CONFIG = dict(start=START,end=END,prices=PRICES,bundles=BUNDLES)

# The approved December snapshot replaces the expired November campaign.
CONFIG = json.loads(Path(__file__).with_name('december_offers.json').read_text())
START, END, PRICES, BUNDLES = CONFIG['start'], CONFIG['end'], CONFIG['prices'], CONFIG['bundles']
CONFIG['clearance'] = dict(
    start='2026-12-22', end='2026-12-31',
    offers=json.loads(Path(__file__).with_name('christmas_clearance.json').read_text()),
)
CONFIG['inventoryAddedBefore'] = '2026-12-21'


def monthly_offer_window(day):
    day = date.fromisoformat(str(day)[:10])
    if day < date(2027, 1, 1) or day.day > 15:
        return None
    return day.replace(day=1), day.replace(day=15)


def monthly_offer_cutoff(day):
    """The previous calendar month's first day, anchored to this offer cycle."""
    start = date.fromisoformat(str(day)[:10]).replace(day=1)
    month_index = start.year * 12 + start.month - 2
    year, month = divmod(month_index, 12)
    return date(year, month + 1, 1)


def monthly_stock_candidate(product, day, recently_sold_ids):
    window = monthly_offer_window(day)
    if not window:
        return False
    cutoff = monthly_offer_cutoff(day)
    try:
        created = date.fromisoformat(str(product.created_at)[:10])
    except (ValueError, TypeError):
        return False
    if (created >= cutoff or product.id in recently_sold_ids or not product.active
            or not product.track_inventory or product.item_type != 'stock'
            or product.stock_source_product_id or not product.quantity_known
            or product.quantity_on_hand <= 0
            or (product.expiry_date and product.expiry_date < date.fromisoformat(str(day)[:10]))):
        return False
    return True


def monthly_stock_offer(product, day, recently_sold_ids):
    """A calendar-month cohort; discounts never change the base stock price."""
    if not monthly_stock_candidate(product, day, recently_sold_ids):
        return None
    start, end = monthly_offer_window(day)
    try:
        regular, cost = Decimal(str(product.sales_price)), Decimal(str(product.cost_price))
        if not regular.is_finite() or not cost.is_finite() or regular <= 0 or cost <= 0:
            return None
        for percent, margin in [(20, Decimal('.20')), (10, Decimal('.10'))]:
            price = (regular * (100 - percent) / 100).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
            if price < regular and price > 0 and (price - cost) / price >= margin:
                return dict(price=float(price), regular=float(regular), percent=percent,
                            start=start.isoformat(), end=end.isoformat())
    except (ValueError, ArithmeticError):
        return None
    return None


def inventory_offer_eligible(created_at):
    """New listings cannot bypass the stock-receipt cutoff."""
    if not created_at:
        return False
    try:
        created_day = date.fromisoformat(str(created_at)[:10])
    except ValueError:
        return False
    return created_day < date.fromisoformat(CONFIG['inventoryAddedBefore'])


def stock_receipt_offer_exclusions(products, audits, receipts):
    """Exclude whole products with receipt evidence; do not infer receipts from sales."""
    products = list(products)
    excluded = {item.id for item in products if not inventory_offer_eligible(item.created_at)}
    cutoff = CONFIG['inventoryAddedBefore']
    for entry in audits:
        if str(entry.created_at)[:10] < cutoff:
            continue
        detail = entry.detail or ''
        if entry.action == 'stock_received':
            excluded.add(entry.record_id)
        elif entry.action == 'update' and detail.startswith('Barcode stock update '):
            quantities = re.search(r'(-?[\d,]+(?:\.\d+)?) -> (-?[\d,]+(?:\.\d+)?)', detail)
            if quantities and float(quantities[2].replace(',', '')) > float(quantities[1].replace(',', '')):
                excluded.add(entry.record_id)
    for receipt in receipts:
        payload = receipt.payload or {}
        try:
            received_quantity = float(str(payload.get('quantityReceived') or 0).replace(',', ''))
        except (TypeError, ValueError):
            continue
        if payload.get('receiptStatus') != 'Received' or received_quantity <= 0:
            continue
        received = payload.get('stockReceiptDate') or payload.get('purchaseDate') or receipt.record_date
        if not received or str(received)[:10] < cutoff:
            continue
        linked = payload.get('linkedProductId')
        if linked:
            excluded.add(linked)
        else:
            # Older receipts may predate product linking. Restrict fallback matches to their area.
            for item in products:
                if payload.get('businessAreaId') and item.business_area_id != payload['businessAreaId']:
                    continue
                sku = str(payload.get('productSku') or '').strip().casefold()
                name = str(payload.get('productName') or '').strip().casefold()
                if (sku and sku in {str(item.sku or '').casefold(), str(item.barcode or '').casefold()}) or (not sku and name == str(item.name or '').casefold()):
                    excluded.add(item.id)
    # Pack sizes and shared sale options must follow the physical stock source.
    changed = True
    while changed:
        before = len(excluded)
        for item in products:
            if item.id in excluded and item.stock_source_product_id:
                excluded.add(item.stock_source_product_id)
            if item.stock_source_product_id in excluded:
                excluded.add(item.id)
        changed = len(excluded) != before
    return excluded

def cents(value):
    return int((Decimal(str(value))*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))

def clearance_price(sku, area, regular_price, cost, day):
    campaign = CONFIG['clearance']
    if area != 'groceries' or not campaign['start'] <= str(day) <= campaign['end']:
        return None
    offer = campaign['offers'].get(sku)
    if offer:
        regular, price = offer
        if 0 < cost <= price < regular_price and cents(regular_price) == cents(regular):
            return price
    return None

def quote(lines, method, day, today=None):
    totals = [cents(x['price']*x['quantity']) for x in lines]
    today = today or date.today()
    if method not in {'Cash','Mobile Money','Bank Transfer','Card'}:
        return totals
    for i, x in enumerate(lines):
        offer = x.get('monthlyOffer')
        if (offer and offer['start'] <= str(day) <= offer['end']
                and offer['start'] <= str(today) <= offer['end']
                and cents(x['price']) == cents(offer['regular'])
                and x['cost'] > 0 and offer['price'] >= x['cost']):
            totals[i] = cents(offer['price'] * x['quantity'])
    if not (START <= str(day) <= END and START <= str(today) <= END):
        return totals
    for i,x in enumerate(lines):
        if x.get('offerEligible') is False:
            continue
        clearance = CONFIG['clearance']
        if (x.get('area') == 'groceries' and clearance['start'] <= str(day) <= clearance['end']
                and clearance['start'] <= str(today) <= clearance['end']):
            offer = clearance['offers'].get(x.get('sku'))
            if offer is not None:
                price = clearance_price(x.get('sku'), x.get('area'), x['price'], x['cost'], day)
                if price is not None:
                    totals[i] = cents(price*x['quantity'])
                continue
        price = PRICES.get(x['name'])
        if (price is not None and x['cost'] > 0 and price >= x['cost'] and price < x['price']
                and cents(x['price']) == cents(CONFIG['normalPrices'][x['name']])):
            totals[i] = cents(price*x['quantity'])
    for bundle in BUNDLES:
        indices = {name:[i for i,x in enumerate(lines) if x['name']==name and x.get('offerEligible') is not False] for name in bundle['items']}
        if any(len(v)!=1 for v in indices.values()):
            continue
        packs = min(int(lines[indices[n][0]]['quantity']//q) for n,q in bundle['items'].items())
        if packs <= 0:
            continue
        first = indices[next(iter(bundle['items']))][0]
        saving = (sum(cents(lines[indices[n][0]]['price']*q) for n,q in bundle['items'].items())-cents(bundle['price']))*packs
        # Never consume margin below the recorded cost of the discounted line.
        if saving > 0 and totals[first]-saving > cents(lines[first]['cost']*lines[first]['quantity']):
            totals[first] -= saving
    return totals
