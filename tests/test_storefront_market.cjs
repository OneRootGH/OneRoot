const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM } = require('jsdom');

const root = path.resolve(__dirname, '..');
const catalog = Array.from({length: 55}, (_, index) => ({
  id: `item-${index + 1}`, name: `Product ${String(index + 1).padStart(2, '0')}`,
  sku: `SKU-${index}`, businessAreaId: 'groceries', category: index % 2 ? 'Household' : 'Pantry',
  salesPrice: 10, regularPrice: index === 0 ? 20 : null, itemType: 'stock',
  trackInventory: true, quantityKnown: true, quantityOnHand: index === 54 ? 0 : 8,
  availabilityLabel: index === 54 ? 'Out of stock' : 'In stock',
  imageUrl: '/assets/oneroot-icon-transparent.png'
}));

async function loadPage(filename, query = '', width = 1440, items = catalog) {
  const html = fs.readFileSync(path.join(root, 'website', filename), 'utf8');
  const dom = new JSDOM(html, {url: `https://oneroot.shop/${filename}${query}`, runScripts: 'outside-only'});
  const {window} = dom;
  const failures = [];
  window.console.error = error => failures.push(error);
  window.matchMedia = () => ({matches: width < 1025, addEventListener() {}, removeEventListener() {}});
  window.HTMLElement.prototype.scrollIntoView = function() {};
  window.fetch = async url => ({ok: true, json: async () => String(url).includes('catalog')
    ? {items, businessAreas: [{id:'groceries', label:'Groceries & More', shortLabel:'Groceries'}]}
    : {paymentMethods:['Cash', 'Mobile Money'], supportPhone:'0544995005', whatsappNumbers:['0544995005']}});
  window.eval(fs.readFileSync(path.join(root, 'website/app.js'), 'utf8'));
  // JSDOM delivers DOMContentLoaded once parsing is complete.
  for (let i = 0; i < 5; i++) await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(failures, [], failures.map(String).join('\n'));
  return dom;
}

for (const [file, prefix, selectId] of [['laundry.html', 'laundry', 'laundryServiceSelect'], ['equipment-rentals.html', 'equipment', 'equipmentItemSelect']]) {
  test(`${prefix} booking has three short steps, validates details and preserves Back navigation`, async () => {
    const dom = await loadPage(file, '', 390);
    const {document: doc} = dom.window;
    dom.window.eval(fs.readFileSync(path.join(root, 'website/service-flow.js'), 'utf8'));
    const form = doc.getElementById(`${prefix}BookingForm`);
    const select = doc.getElementById(selectId);
    select.innerHTML = '<option value="demo">Demo service</option>';
    const next = form.querySelector('.service-flow-actions .button-primary:not([type=submit])');
    const back = form.querySelector('.service-flow-actions .button-secondary');
    const submit = form.querySelector('[type=submit]');
    assert.equal(submit.hidden, true);
    assert.equal(form.querySelector('.service-request-builder').hidden, false);
    next.click();
    assert.equal(form.querySelector('.service-request-builder').hidden, true);
    next.click();
    assert.equal(submit.hidden, true, 'required details must be completed');
    doc.getElementById(`${prefix}CustomerName`).value = 'Test customer';
    doc.getElementById(`${prefix}CustomerPhone`).value = '0500000000';
    next.click();
    assert.equal(submit.hidden, false);
    assert.match(form.querySelector('.service-flow-review').textContent, /Test customer/);
    back.click();
    assert.equal(doc.getElementById(`${prefix}CustomerName`).value, 'Test customer');
    assert.equal(submit.hidden, true);
    dom.window.close();
  });
}

test('food categories exclude other businesses even after clear or an unrelated area URL', async () => {
  const foods = [
    {...catalog[0], id:'food-1', name:'Banku', businessAreaId:'cold-store-groceries', category:'Meals'},
    {...catalog[1], id:'food-2', name:'Fish', businessAreaId:'cold-store-groceries', category:'Proteins'}
  ];
  const dom = await loadPage('food.html', '?area=groceries', 390, [...catalog, ...foods]);
  const doc = dom.window.document;
  assert.equal(doc.querySelectorAll('#catalogGrid .catalog-card').length, 2);
  assert.equal(doc.querySelectorAll('#catalogQuickFilters [data-filter-area]').length, 0);
  assert.match(doc.querySelector('#catalogQuickFilters').textContent, /All food items2/);
  doc.querySelector('#catalogQuickFilters [data-filter-category="Meals"]').click();
  assert.equal(doc.querySelectorAll('#catalogGrid .catalog-card').length, 1);
  assert.match(doc.querySelector('#catalogGrid').textContent, /Banku/);
  doc.querySelector('#clearCatalogFiltersBtn').click();
  assert.equal(doc.querySelectorAll('#catalogGrid .catalog-card').length, 2);
  assert.equal(doc.querySelectorAll('#catalogAreaFilter option').length, 1);
  dom.window.close();
});

test('food uses six-item pages and short checkout steps without sending an order', async () => {
  const items = catalog.slice(0, 14).map(item => ({...item, businessAreaId:'cold-store-groceries', category:'Meals'}));
  const dom = await loadPage('food.html', '', 390, items);
  const doc = dom.window.document;
  assert.equal(doc.querySelectorAll('#catalogGrid .catalog-card').length, 6);
  doc.querySelector('[data-catalog-page="2"]').click();
  assert.match(doc.querySelector('#catalogResultsMeta').textContent, /7.*12/);
  dom.window.eval(fs.readFileSync(path.join(root, 'website/food-flow.js'), 'utf8'));
  const form = doc.getElementById('checkoutForm');
  const next = form.querySelector('.food-checkout-actions .button-primary:not([type=submit])');
  const submit = doc.getElementById('submitOrderBtn');
  next.click();
  assert.match(form.querySelector('.food-checkout-progress').textContent, /Step 1/);
  doc.getElementById('customerNameInput').value = 'Test customer';
  doc.getElementById('customerPhoneInput').value = '0500000000';
  next.click();
  assert.match(form.querySelector('.food-checkout-progress').textContent, /Step 2/);
  next.click();
  assert.equal(submit.hidden, false);
  assert.match(form.querySelector('.food-review-summary').textContent, /Test customer/);
  form.querySelector('.food-checkout-actions .button-secondary').click();
  assert.equal(submit.hidden, true);
  assert.equal(doc.getElementById('customerNameInput').value, 'Test customer');
  dom.window.close();
});

test('shop displays 24 products per page and accessible numbered navigation', async () => {
  const dom = await loadPage('shop.html');
  const doc = dom.window.document;
  assert.equal(doc.querySelectorAll('#catalogGrid .catalog-card').length, 24);
  assert.match(doc.querySelector('#catalogResultsMeta').textContent, /Showing 1–24 of 55/);
  doc.querySelector('[data-catalog-page="2"]').click();
  assert.equal(doc.querySelectorAll('#catalogGrid .catalog-card').length, 24);
  assert.match(doc.querySelector('#catalogResultsMeta').textContent, /Showing 25–48 of 55/);
  doc.querySelector('[data-catalog-page="3"]').click();
  assert.equal(doc.querySelectorAll('#catalogGrid .catalog-card').length, 7);
  assert.equal(doc.querySelector('#catalogPagination [aria-current="page"]').textContent, '3');
  dom.window.close();
});

test('category, stock and search controls filter and reset pagination', async () => {
  const dom = await loadPage('shop.html');
  const doc = dom.window.document;
  doc.querySelector('[data-catalog-page="2"]').click();
  doc.querySelector('[data-filter-category="Household"]').click();
  assert.match(doc.querySelector('#catalogTitle').textContent, /Household/);
  assert.match(doc.querySelector('#catalogResultsMeta').textContent, /27 products/);
  doc.querySelector('#clearCatalogFiltersBtn').click();
  const stock = doc.querySelector('#catalogInStockFilter');
  stock.checked = true;
  stock.dispatchEvent(new dom.window.Event('change', {bubbles:true}));
  assert.match(doc.querySelector('#catalogResultsMeta').textContent, /54 products/);
  const search = doc.querySelector('#catalogSearchInput');
  search.value = 'Product 01';
  search.dispatchEvent(new dom.window.Event('input', {bubbles:true}));
  assert.equal(doc.querySelectorAll('#catalogGrid .catalog-card').length, 1);
  dom.window.close();
});

test('offer-only URL and cart keep the catalog offer price without sending an order', async () => {
  const dom = await loadPage('shop.html', '?offers=1', 390);
  const doc = dom.window.document;
  assert.equal(doc.querySelectorAll('#catalogGrid .catalog-card').length, 1);
  assert.equal(doc.querySelector('.market-sale-badge').textContent, '50% off');
  doc.querySelector('[data-shop-action="add-to-cart"]').click();
  assert.match(doc.querySelector('#cartSubtotalValue').textContent, /10\.00/);
  assert.ok(doc.querySelector('#checkoutForm'));
  dom.window.close();
});

test('home loads real departments and product links and retains staff and tenant links', async () => {
  const dom = await loadPage('index.html');
  const doc = dom.window.document;
  assert.equal(doc.querySelectorAll('#homeFeaturedGrid .home-product-card').length, 8);
  assert.equal(doc.querySelectorAll('.market-search').length, 1);
  assert.ok(doc.querySelector('.portal-menu a[href="/operations/"]'));
  assert.ok(doc.querySelector('.portal-menu a[href="/tenant/login"]'));
  assert.ok(doc.querySelector('#homeCategoryGrid a[href*="groceries"]'));
  const wholesale = doc.querySelector('.site-nav a[href="/wholesale"]');
  assert.equal(wholesale.nextElementSibling.getAttribute('href'), '/contact');
  assert.equal(doc.querySelectorAll('.site-nav a[href="/wholesale"]').length, 1);
  dom.window.close();
});

test('query links populate the shop search and only matching products render', async () => {
  const dom = await loadPage('shop.html', '?q=Product%2003');
  const doc = dom.window.document;
  assert.equal(doc.querySelector('#marketSearch').value, 'Product 03');
  assert.equal(doc.querySelector('#catalogSearchInput').value, 'Product 03');
  assert.equal(doc.querySelectorAll('#catalogGrid .catalog-card').length, 1);
  dom.window.close();
});

test('page links reopen the selected page and filters are reflected in the URL', async () => {
  const dom = await loadPage('shop.html', '?page=3');
  const doc = dom.window.document;
  assert.equal(doc.querySelectorAll('#catalogGrid .catalog-card').length, 7);
  assert.equal(doc.querySelector('#catalogPagination [aria-current="page"]').textContent, '3');
  doc.querySelector('[data-filter-category="Household"]').click();
  assert.equal(new URL(dom.window.location.href).searchParams.get('category'), 'Household');
  assert.equal(new URL(dom.window.location.href).searchParams.get('page'), null);
  dom.window.close();
});
