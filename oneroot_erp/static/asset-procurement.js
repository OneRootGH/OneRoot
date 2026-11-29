document.addEventListener('DOMContentLoaded', () => {
  const field = name => document.querySelector(`[name="${name}"]`);
  const service = field('serviceType');
  if (!service) return;
  const fields = JSON.parse(document.getElementById('asset-service-config').textContent);
  const number = name => Math.max(0, Number(field(name)?.value) || 0);
  const set = (name, value) => { if (field(name)) field(name).value = value; };
  const round = value => (Math.round((value + Number.EPSILON) * 100) / 100).toFixed(2);
  const rental = () => ['Rent-to-Earn', 'Tool Library'].includes(service.value);
  const guidance = {
    'Pay-to-Own': 'Agree the purchase price and contribution plan. Record advance money once under Customer Prepaid; link receipts here. Handover follows the agreed terms.',
    'Rent-to-Earn': 'Quote quantity × daily rate × planned days. Create the equipment booking separately; actual return and collections remain in Equipment Rentals.',
    'Work-to-Own': 'Plan contributions from earned income. Owner approval and explicit consent are required; no payroll deduction happens automatically.',
    'Trade-In': 'Describe and inspect the offered asset. The owner must agree its value before approving the exchange; the plan value is not a payment.',
    'Group Buying': 'Enter total order quantity and participant count. Equal shares are estimates; agree any rounding difference and individual allocations before collection.',
    'Tool Library': 'Quote shared equipment use, then record the actual booking in Equipment Rentals to check availability and track return.',
    'Family Purchase': 'Identify the sponsor and beneficiary. Record sponsor contributions once under Customer Prepaid, then link receipt references.',
    'Business Starter Packs': 'Describe every pack component, quote the number of packs, and link the eventual sale and supplier records. This quote does not reduce stock.'
  };
  const calculated = ['quoteTotal', 'plannedBalance', 'plannedInstalments', 'estimatedShare', 'reference'];
  calculated.forEach(name => { if (field(name)) field(name).readOnly = true; });
  function refresh() {
    Object.entries(fields).forEach(([name, services]) => {
      const input = field(name);
      if (!input) return;
      const relevant = services.includes(service.value);
      const label = input.closest('label');
      if (label) {
        label.hidden = !relevant;
        label.style.display = relevant ? '' : 'none';
      }
      input.disabled = !relevant;
      input.required = relevant && ['rentalDays','groupSize','sponsorName','sponsorPhone','tradeInDescription'].includes(name);
    });
    const q = number('quantity'), days = rental() ? number('rentalDays') : 1;
    const gross = Number(round(q * number('unitPrice') * days));
    const balance = Math.max(0, gross - (service.value === 'Trade-In' ? number('tradeInValue') : 0));
    const instalment = ['Pay-to-Own','Work-to-Own','Family Purchase'].includes(service.value) ? number('instalmentAmount') : 0;
    set('quoteTotal', round(gross)); set('plannedBalance', round(balance));
    set('plannedInstalments', instalment > 0 ? Math.ceil(balance / instalment) : 0);
    set('estimatedShare', service.value === 'Group Buying' && number('groupSize') > 0 ? round(gross / number('groupSize')) : '0.00');
    document.getElementById('asset-service-guidance').textContent = guidance[service.value] || 'Choose a service to show only the relevant fields.';
    const unitLabel = field('unitPrice')?.closest('label')?.querySelector('span');
    if (unitLabel) unitLabel.textContent = rental() ? 'Daily Rate per Unit (GHS)' : 'Quoted Price per Unit / Pack (GHS)';
    const module = rental() ? 'equipment_rental_bookings' : ['Pay-to-Own','Family Purchase','Group Buying'].includes(service.value) ? 'customer_prepaid' : service.value === 'Work-to-Own' ? 'customer_credit_accounts' : null;
    const action = document.getElementById('asset-service-action');
    action.hidden = !module;
    if (module) {
      const query = new URLSearchParams({customerName: field('customerName')?.value || '', customerPhone: field('customerPhone')?.value || '', businessAreaId: field('businessAreaId')?.value || ''});
      document.getElementById('asset-service-link').href = `/app/modules/${module}/new?${query}`;
    }
  }
  const form = service.closest('form');
  form.addEventListener('input', refresh);
  form.addEventListener('change', refresh);
  service.addEventListener('change', () => {
    if (rental() && !number('rentalDays')) set('rentalDays', 1);
    if (service.value === 'Group Buying' && number('groupSize') < 2) set('groupSize', 2);
    refresh();
  });
  refresh();
});
