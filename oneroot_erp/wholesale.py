"""Wholesale quotes and dispatch tracking; financial posting stays in the POS."""
import math

STATUSES = ['Draft', 'Quoted', 'Awaiting Owner Approval', 'Approved', 'Picking', 'Dispatched', 'Delivered', 'Cancelled']


def public_wholesale_eligible(product, today):
    """Only list confirmed physical stock; packs are sale units, not new stock."""
    size = product.wholesale_pack_size or 0
    price = product.wholesale_pack_price or 0
    quantity = product.quantity_on_hand or 0
    return (product.wholesale_enabled and product.active and product.item_type == 'stock'
            and product.track_inventory and product.quantity_known and not product.stock_source_product_id
            and (not product.expiry_date or product.expiry_date >= today)
            and all(math.isfinite(n) for n in (size, price, quantity))
            and size >= 1 and int(size) == size and price > 0 and quantity >= size)


def calculate_order(payload, raw_items, products, previous=None, owner=False, actor='', timestamp=''):
    previous = previous or {}
    errors, items = [], []
    if not isinstance(raw_items, list) or not 1 <= len(raw_items) <= 100:
        return ['Add between one and 100 wholesale item lines.']
    for raw in raw_items:
        if not isinstance(raw, dict):
            errors.append('Invalid wholesale item line.')
            continue
        product = products.get(str(raw.get('productId') or ''))
        if not product or product.item_type != 'stock':
            errors.append('Choose a stock product from inventory for every line.')
            continue
        try:
            packs, units, price = (float(raw.get(key) or 0) for key in ('packs', 'unitsPerPack', 'packPrice'))
            if not all(math.isfinite(n) for n in (packs, units, price)) or packs <= 0 or packs != int(packs) or units <= 0 or price < 0:
                raise ValueError
        except (TypeError, ValueError, OverflowError):
            errors.append('Use whole positive pack quantities, positive units per pack and non-negative pack prices.')
            continue
        quantity, total = round(packs * units, 4), round(packs * price, 2)
        if not math.isfinite(quantity) or not math.isfinite(total):
            errors.append('The quantities or prices are too large.')
            continue
        items.append(dict(productId=product.id, name=product.name, sku=product.sku, packs=int(packs),
                          unitsPerPack=units, packPrice=price, quantity=quantity, lineTotal=total))
    if errors:
        return errors
    status = payload.get('status') or 'Draft'
    if status not in STATUSES:
        return ['Choose a valid wholesale order status.']
    commercial = lambda rows: [(r.get('productId'),r.get('packs'),r.get('unitsPerPack'),r.get('packPrice')) for r in rows]
    changed = (commercial(items) != commercial(previous.get('wholesaleItems') or [])
               or payload.get('customerPhone') != previous.get('customerPhone')
               or payload.get('businessAreaId') != previous.get('businessAreaId'))
    if previous.get('linkedPosOrderId') and (changed
            or payload.get('posReceiptNumber') != previous.get('posReceiptNumber')
            or status not in {'Approved', 'Picking', 'Dispatched', 'Delivered'}):
        return ['This order already has a POS sale. Keep its commercial details and receipt unchanged; correct the original POS sale through the owner-controlled process.']
    if previous.get('status') in {'Dispatched', 'Delivered'} and (changed or status not in {'Dispatched','Delivered'} or payload.get('posReceiptNumber') != previous.get('posReceiptNumber')):
        return ['Dispatched commercial details are locked. Correct the original POS sale through the existing owner-controlled process.']
    if status != 'Draft' and any(row['packPrice'] <= 0 for row in items):
        errors.append('Enter a positive pack price before quoting or progressing an order.')
    if status not in {'Draft','Cancelled'} and any(not products[row['productId']].active for row in items) and previous.get('status') not in {'Dispatched','Delivered'}:
        errors.append('Inactive products cannot be quoted or dispatched.')
    if payload.get('deliveryMode') == 'Delivery' and not str(payload.get('deliveryAddress') or '').strip():
        errors.append('Enter the delivery address or landmark.')
    if not owner and changed and previous.get('approvedBy'):
        status = 'Awaiting Owner Approval'
        payload.pop('approvedBy', None)
        payload.pop('approvedAt', None)
    if status in {'Approved','Picking','Dispatched','Delivered'}:
        if not owner and not payload.get('approvedBy'):
            errors.append('The owner must approve the wholesale quote before picking or dispatch.')
        elif owner and (changed or not payload.get('approvedBy')):
            payload['approvedBy'] = actor
            payload['approvedAt'] = timestamp
    payload['status'] = status
    payload['reference'] = 'WH-' + str(payload.get('id') or '')[:12].upper()
    payload['wholesaleItems'] = items
    payload['quoteTotal'] = round(sum(row['lineTotal'] for row in items),2)
    payload['totalUnits'] = round(sum(row['quantity'] for row in items),4)
    payload['itemSummary'] = '; '.join(f"{r['name']}: {r['packs']} packs x {r['unitsPerPack']:g} units" for r in items)
    return errors
