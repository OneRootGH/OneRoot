"""Read-only storefront discovery. Never creates promotions or stock movements."""
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import math
import re


def number(value):
    try:
        result = float(value or 0)
        return result if math.isfinite(result) else 0.0
    except (TypeError, ValueError):
        return 0.0


def zero_stock_receipts(products, audits, today):
    products = {p.id: p for p in products}
    result = {}
    for entry in audits:
        product = products.get(entry.record_id)
        if not product:
            continue
        physical = products.get(product.stock_source_product_id) or product
        day = entry.created_at.date()
        if not 0 <= (today - day).days <= 6 or physical.created_at.date() >= day:
            continue
        detail = entry.detail or ''
        if entry.action == 'stock_received' or (entry.action == 'update' and detail.startswith('Barcode stock update ')):
            match = re.search(r'(-?[\d,]+(?:\.\d+)?) -> (-?[\d,]+(?:\.\d+)?)', detail)
            if match and number(match[1].replace(',', '')) == 0 and number(match[2].replace(',', '')) > 0:
                result[physical.id] = max(result.get(physical.id, day.isoformat()), day.isoformat())
    return result


def enrich_discovery(catalog, sold_units, receipts):
    lookup = {item['id']: item for item in catalog}
    for item in catalog:
        item['unitsSold30Days'] = round(max(number(sold_units.get(item['id'])), 0), 4)
        item['backInStockDate'] = receipts.get(item.get('stockSourceProductId') or item['id'])
        item['valuePack'] = None
        source = lookup.get(item.get('stockSourceProductId'))
        units = number(item.get('stockUnitsPerSale'))
        if (not source or units <= 1 or item.get('availabilityLabel') != 'In stock'
                or item.get('itemType') != 'stock' or source.get('itemType') != 'stock'):
            continue
        try:
            price = Decimal(str(item['salesPrice']))
            separate = (Decimal(str(source['salesPrice'])) * Decimal(str(units))).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
            if not price.is_finite() or not separate.is_finite() or price <= 0 or separate < price:
                continue
            item['valuePack'] = dict(units=units, componentName=source['name'], price=float(price),
                                     separatePrice=float(separate), savings=float(separate-price))
        except (InvalidOperation, TypeError, ValueError):
            continue
    return catalog


def delivery_details(value, pickup_note):
    value = value if isinstance(value, dict) and value.get('approved') is True else {}
    areas = []
    for row in value.get('areas', []) if isinstance(value.get('areas'), list) else []:
        if not isinstance(row, dict) or not str(row.get('name') or '').strip():
            continue
        charge = row.get('charge')
        valid = charge is not None and str(charge).strip() != '' and number(charge) >= 0
        try:
            valid = valid and math.isfinite(float(charge))
        except (ValueError, TypeError):
            valid = False
        areas.append(dict(name=str(row['name'])[:120], charge=number(charge) if valid else None))
    return dict(pickupLocation='Amasaman, Medie, Ghana', pickupNote=pickup_note, areas=areas,
                terms=str(value.get('terms') or 'Delivery area, fee and timing must be confirmed by OneRoot before payment. Sending a request does not confirm delivery.')[:1000])
