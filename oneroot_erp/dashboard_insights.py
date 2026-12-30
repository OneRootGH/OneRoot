"""Read-only dashboard summaries from original POS receipts and stock records."""
from collections import defaultdict
from datetime import timedelta
import math


def number(value):
    try:
        value = float(value or 0)
        return value if math.isfinite(value) else 0
    except (TypeError, ValueError):
        return 0


def dashboard_insights(orders, products, wholesale_records, today):
    month_start = today.replace(day=1)
    last_start, prior_start = today - timedelta(days=7), today - timedelta(days=14)
    methods = {'cash': 'Cash', 'mobile money': 'Mobile Money', 'momo': 'Mobile Money',
               'mtn mobile money': 'Mobile Money', 'bank transfer': 'Bank Transfer', 'card': 'Card'}
    paid = [o for o in orders if o.order_date and o.order_date <= today
            and str(o.payment_method or '').strip().lower() in methods and number(o.total_amount) > 0]
    month = [o for o in paid if o.order_date >= month_start]
    payments = defaultdict(float)
    product_totals = {}
    for order in month:
        payments[methods[order.payment_method.strip().lower()]] += number(order.total_amount)
        for line in order.lines:
            # Gifts and non-stock service lines are not paid stock-item purchases.
            if line.item_type != 'stock' or number(line.total_amount) <= 0 or number(line.quantity) <= 0:
                continue
            key = line.product_id or line.name
            row = product_totals.setdefault(key, dict(id=line.product_id, name=line.name, revenue=0, units=0))
            row['revenue'] += number(line.total_amount)
            row['units'] += number(line.quantity)
    total = round(sum(number(o.total_amount) for o in month), 2)
    last_week = round(sum(number(o.total_amount) for o in paid if last_start <= o.order_date < today), 2)
    prior_week = round(sum(number(o.total_amount) for o in paid if prior_start <= o.order_date < last_start), 2)
    rankings = list(product_totals.values())
    for row in rankings:
        row['revenue'], row['units'] = round(row['revenue'], 2), round(row['units'], 4)
    # Keep the complete top ten for either measure without sending the whole catalogue.
    ranked = {r['id'] or r['name']: r for metric in ('revenue', 'units')
              for r in sorted(rankings, key=lambda r: (-r[metric], r['name']))[:10]}
    buckets = dict(below40=0, from40to50=0, atLeast50=0, unknown=0)
    for product in products:
        if not product.active or not product.track_inventory or product.item_type != 'stock' or product.stock_source_product_id:
            continue
        baseline, quantity = number(product.stock_baseline), number(product.quantity_on_hand)
        if not product.quantity_known or baseline <= 0:
            buckets['unknown'] += 1
        elif quantity < baseline * .4:
            buckets['below40'] += 1
        elif quantity < baseline * .5:
            buckets['from40to50'] += 1
        else:
            buckets['atLeast50'] += 1
    pipeline = dict(needsReview=0, readyToCollect=0, awaitingDelivery=0)
    for record in wholesale_records:
        payload = record.payload or {}
        status = payload.get('status') or record.status
        if status in {'Cancelled', 'Delivered'}:
            continue
        if payload.get('linkedPosOrderId'):
            pipeline['awaitingDelivery'] += 1
        elif status in {'Approved', 'Picking'} and payload.get('approvedBy'):
            pipeline['readyToCollect'] += 1
        else:
            pipeline['needsReview'] += 1
    return dict(month=month_start.strftime('%B %Y'), asOf=today.isoformat(), posTotal=total,
                receipts=len(month), averageReceipt=round(total / len(month), 2) if month else None,
                payments=[dict(label=k, value=round(v, 2), share=round(v / total * 100, 1))
                          for k, v in sorted(payments.items(), key=lambda item: (-item[1], item[0]))] if total else [],
                products=list(ranked.values()), lastWeek=last_week, priorWeek=prior_week,
                change=round(last_week-prior_week, 2),
                changePercent=round((last_week-prior_week) / prior_week * 100, 1) if prior_week > 0 else None,
                lastRange=f'{last_start:%d %b} - {today-timedelta(days=1):%d %b}',
                priorRange=f'{prior_start:%d %b} - {last_start-timedelta(days=1):%d %b}',
                stock=buckets, wholesale=pipeline)
