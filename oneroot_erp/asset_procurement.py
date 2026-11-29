"""Non-posting service case calculations; money stays in linked transaction modules."""
import math

SERVICES = [
    ('Pay-to-Own', 'Pay-to-Own - advance purchases'),
    ('Rent-to-Earn', 'Rent-to-Earn - productive asset rentals'),
    ('Work-to-Own', 'Work-to-Own - purchases from earned income'),
    ('Trade-In', 'Trade-In - asset exchange'),
    ('Group Buying', 'Group Buying - wholesale purchases'),
    ('Tool Library', 'Tool Library - shared equipment'),
    ('Family Purchase', 'Family Purchase - sponsored purchases'),
    ('Business Starter Packs', 'Business Starter Packs - entrepreneurship supplies'),
]

def calculate_case(payload, owner=False):
    errors = []
    if payload.get('serviceType') not in dict(SERVICES):
        errors.append('Choose an Asset & Procurement service.')
    values = {}
    for key in ('quantity', 'unitPrice', 'tradeInValue', 'instalmentAmount', 'rentalDays', 'groupSize'):
        try:
            value = float(payload.get(key) or 0)
            if not math.isfinite(value) or value < 0:
                raise ValueError
            values[key] = value
        except (TypeError, ValueError):
            errors.append(f'Enter a valid non-negative {key}.')
            values[key] = 0
    if values['quantity'] <= 0:
        errors.append('Quantity must be greater than zero.')
    kind = payload.get('serviceType')
    days = values['rentalDays'] if kind in {'Rent-to-Earn', 'Tool Library'} else 1
    if days < 1:
        errors.append('Enter at least one rental day.')
    gross = round(values['quantity'] * values['unitPrice'] * days, 2)
    trade = values['tradeInValue'] if kind == 'Trade-In' else 0
    if trade > gross:
        errors.append('Trade-in value exceeds the quote. Review separately; do not create automatic credit.')
    payload['quoteTotal'] = gross
    payload['plannedBalance'] = round(max(gross - trade, 0), 2)
    payload['plannedInstalments'] = math.ceil(payload['plannedBalance'] / values['instalmentAmount']) if values['instalmentAmount'] > 0 else 0
    payload['estimatedShare'] = round(gross / values['groupSize'], 2) if kind == 'Group Buying' and values['groupSize'] > 0 else 0
    if kind == 'Group Buying' and (values['groupSize'] < 2 or not values['groupSize'].is_integer()):
        errors.append('Group buying requires a whole number of at least two participants.')
    if kind == 'Family Purchase' and (not payload.get('sponsorName') or not payload.get('sponsorPhone')):
        errors.append('Enter the sponsor name and phone.')
    if kind == 'Trade-In' and not payload.get('tradeInDescription'):
        errors.append('Describe the asset offered for trade-in and its condition.')
    if kind == 'Work-to-Own' and payload.get('incomeConsent') != 'Confirmed':
        errors.append('Record explicit agreement to the income-funded purchase plan. No salary deduction is automatic.')
    if payload.get('status') in {'Approved', 'Active', 'Completed'}:
        if not owner:
            errors.append('Only the owner can approve, activate or complete a case.')
        if not payload.get('agreementNotes'):
            errors.append('Record the agreed terms before approval.')
    if payload.get('status') == 'Completed' and not payload.get('fulfilmentReference'):
        errors.append('Link the sale, rental or delivery reference before completing the case.')
    return errors
