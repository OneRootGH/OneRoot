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

async function loadPage(filename, query = '', width = 1440, items = catalog, pathname = `/${filename}`, reorder = null) {
  const html = fs.readFileSync(path.join(root, 'website', filename), 'utf8');
  const dom = new JSDOM(html, {url: `https://oneroot.shop${pathname}${query}`, runScripts: 'outside-only'});
  const {window} = dom;
  const failures = [];
  window.console.error = error => failures.push(error);
  window.matchMedia = () => ({matches: width < 1025, addEventListener() {}, removeEventListener() {}});
  window.HTMLElement.prototype.scrollIntoView = function() {};
  window.fetch = async url => ({ok: true, json: async () => String(url).includes('catalog')
    ? {items, businessAreas: [{id:'groceries', label:'Groceries & More', shortLabel:'Groceries'}]}
    : {paymentMethods:['Cash', 'Mobile Money'], supportPhone:'0544995005', whatsappNumber:'0544995005'}});
  if (reorder) window.sessionStorage.setItem('oneroot-shop:reorder-preview:v1',JSON.stringify(reorder));
  window.eval(fs.readFileSync(path.join(root, 'website/customer-header.js'), 'utf8'));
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
    {...catalog[0], id:'food-1', name:'Banku', businessAreaId:'cold-store-groceries', category:'Main Meals'},
    {...catalog[1], id:'food-2', name:'Fish', businessAreaId:'cold-store-groceries', category:'Proteins & Extras'}
  ];
  const dom = await loadPage('food.html', '?area=groceries', 390, [...catalog, ...foods]);
  const doc = dom.window.document;
  assert.equal(doc.querySelectorAll('#catalogGrid .catalog-card').length, 2);
  assert.equal(doc.querySelectorAll('#catalogQuickFilters [data-filter-area]').length, 0);
  assert.match(doc.querySelector('#catalogQuickFilters').textContent, /All food items2/);
  doc.querySelector('#catalogQuickFilters [data-filter-category="Main Meals"]').click();
  assert.equal(doc.querySelectorAll('#catalogGrid .catalog-card').length, 1);
  assert.match(doc.querySelector('#catalogGrid').textContent, /Banku/);
  doc.querySelector('#clearCatalogFiltersBtn').click();
  assert.equal(doc.querySelectorAll('#catalogGrid .catalog-card').length, 2);
  assert.equal(doc.querySelectorAll('#catalogAreaFilter option').length, 1);
  dom.window.close();
});

test('food uses six-item pages and short checkout steps without sending an order', async () => {
  const items = catalog.slice(0, 14).map(item => ({...item, businessAreaId:'cold-store-groceries', category:'Main Meals'}));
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
  assert.equal(doc.querySelectorAll('.customer-search').length, 1);
  assert.ok(doc.querySelector('[data-customer-header] a[href="/operations/"]'));
  assert.ok(doc.querySelector('[data-customer-header] a[href="/tenant/login"]'));
  assert.ok(doc.querySelector('#homeCategoryGrid a[href*="groceries"]'));
  const wholesale = doc.querySelector('.customer-nav a[href="/wholesale"]');
  assert.equal(wholesale.nextElementSibling.textContent, 'Laundry Services');
  assert.equal(doc.querySelectorAll('.customer-nav a[href="/wholesale"]').length, 1);
  dom.window.close();
});

for (const width of [1440, 375, 320]) {
  test(`retail homepage uses real seller ranking and unchanged offer cart prices at ${width}px`, async () => {
    const items = [
      {...catalog[0], name:'Ten percent item', regularPrice:2.5, salesPrice:2.25, unitsSold30Days:3, imageUrl:'/api/public/products/a/image'},
      {...catalog[1], name:'Twenty percent item', regularPrice:5, salesPrice:4, unitsSold30Days:8, imageUrl:'/api/public/products/b/image'},
      {...catalog[2], name:'Unavailable item', quantityOnHand:0, availabilityLabel:'Out of stock', unitsSold30Days:999}
    ];
    const dom = await loadPage('index.html', '', width, items, '/');
    const doc = dom.window.document;
    assert.equal(doc.getElementById('homeFeaturedTitle').textContent, 'Best Sellers');
    assert.match(doc.querySelector('#homeFeaturedGrid .home-product-card > strong').textContent, /Twenty percent/);
    assert.doesNotMatch(doc.querySelector('#homeFeaturedGrid').textContent, /Unavailable/);
    assert.equal(doc.querySelector('[data-retail-styles]').getAttribute('href'), '/website/retail.css?v=retail-1');
    assert.equal(doc.querySelectorAll('.customer-bottom-nav').length, 1);
    assert.deepEqual([...doc.querySelectorAll('.customer-bottom-nav a,.customer-bottom-nav button')].map(n => n.textContent), ['Home','Shop','Offers','Cart','More']);
    doc.querySelector('[data-bottom-more]').click();
    assert.equal(doc.querySelector('[data-bottom-more]').getAttribute('aria-expanded'), 'true');
    doc.querySelector('[data-bottom-more]').click();
    assert.equal(doc.querySelector('[data-bottom-more]').getAttribute('aria-expanded'), 'false');
    const buttons = doc.querySelectorAll('#homeDealsGrid [data-shop-action="add-to-cart"]');
    buttons[0].click(); buttons[1].click();
    assert.match(doc.getElementById('cartSubtotalValue').textContent, /6\.25/);
    assert.equal(doc.getElementById('cartToggleCount').textContent, '2');
    assert.equal(doc.getElementById('cartPanel').classList.contains('hidden'), false);
    assert.match(doc.getElementById('cartWhatsApp').href, /6\.25/);
    doc.getElementById('closeCartBtn').click();
    assert.equal(doc.getElementById('cartPanel').classList.contains('hidden'), true);
    doc.querySelector('[data-bottom-cart]').click();
    assert.equal(doc.getElementById('cartPanel').classList.contains('hidden'), false);
    const stored = JSON.parse(dom.window.localStorage.getItem('oneroot-shop:cart:v1'));
    assert.deepEqual(stored.map(x => x.unitPrice).sort(), [2.25,4]);
    assert.equal(doc.querySelectorAll('#checkoutForm').length, 0, 'homepage continues to existing checkout rather than introducing another order submission');
    dom.window.close();
  });
}

test('query links populate the shop search and only matching products render', async () => {
  const dom = await loadPage('shop.html', '?q=Product%2003');
  const doc = dom.window.document;
  assert.equal(doc.querySelector('#customerSearch').value, 'Product 03');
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

for (const width of [1440, 390, 320]) {
  test(`budget, sellers, packs, clearance and restock collections at ${width}px`, async () => {
    const items = [
      {...catalog[0],id:'low',name:'Low price',salesPrice:5,regularPrice:null,unitsSold30Days:4,backInStockDate:'2027-01-01'},
      {...catalog[1],id:'ten',name:'Ten price',salesPrice:10,unitsSold30Days:9,valuePack:{units:2,componentName:'Unit',price:10,separatePrice:12,savings:2}},
      {...catalog[2],id:'clear',name:'Clearance',salesPrice:20,regularPrice:25,isClearanceOffer:true,unitsSold30Days:1},
      {...catalog[3],id:'sold-out',salesPrice:1,availabilityLabel:'Out of stock',quantityOnHand:0,unitsSold30Days:999}
    ];
    const cases = [['under5',['low']],['under10',['low','ten']],['best-sellers',['ten','low','clear']],['value-packs',['ten']],['clearance',['clear']],['back-in-stock',['low']]];
    for (const [feature, expected] of cases) {
      const dom = await loadPage('shop.html', `?feature=${feature}`, width, items);
      const doc = dom.window.document;
      const found = [...doc.querySelectorAll('#catalogGrid [data-item-id]')].map(button => button.dataset.itemId);
      assert.deepEqual(feature === 'best-sellers' ? found : found.sort(), feature === 'best-sellers' ? expected : [...expected].sort());
      assert.equal(new URL(dom.window.location.href).searchParams.get('feature'), feature);
      assert.equal(doc.querySelectorAll('#valueNavigation a').length,9);
      doc.querySelector('#clearCatalogFiltersBtn').click();
      assert.equal(new URL(dom.window.location.href).searchParams.get('feature'),null);
      dom.window.close();
    }
  });

  test(`WhatsApp cart contains only selected goods and estimated total at ${width}px`, async () => {
    const dom = await loadPage('shop.html','',width);
    const doc = dom.window.document;
    assert.equal(doc.getElementById('cartWhatsApp').hidden,true);
    doc.querySelector('[data-shop-action="add-to-cart"]').click();
    const link = doc.getElementById('cartWhatsApp');
    assert.equal(link.hidden,false);
    const url = new URL(link.href);
    assert.equal(url.hostname,'wa.me');
    const message = url.searchParams.get('text');
    assert.match(message,/1 x Product 01/);
    assert.match(message,/10\.00/);
    assert.match(message,/Delivery is not included/);
    assert.match(message,/No payment has been made/);
    assert.doesNotMatch(message,/Product 02/);
    dom.window.close();
  });

  test(`Buy Again verifies one receipt and exposes a review link, not a history list at ${width}px`, async () => {
    const dom = await loadPage('track-order.html','',width);
    const doc = dom.window.document;
    doc.getElementById('trackingOrderNumber').value='TEST-RECEIPT';
    doc.getElementById('trackingPhoneNumber').value='0501234567';
    const calls=[];
    dom.window.fetch = async (url,options) => {calls.push([url,JSON.parse(options.body)]);return {ok:true,json:async()=>({ok:true,items:[{id:'item-1',quantity:2,unitPrice:10}],skipped:1})};};
    doc.getElementById('buyAgainBtn').click();
    for (let i=0;i<3;i++) await new Promise(resolve=>setImmediate(resolve));
    assert.equal(calls[0][0],'/api/public/orders/reorder-preview');
    assert.equal(calls[0][1].orderNumber,'TEST-RECEIPT');
    assert.ok(doc.querySelector('#trackingMessage a[href="/shop?buyAgain=1#shop"]'));
    assert.deepEqual(JSON.parse(dom.window.sessionStorage.getItem('oneroot-shop:reorder-preview:v1')),[{id:'item-1',quantity:2}]);
    dom.window.close();
    const review = await loadPage('shop.html','?buyAgain=1',width,catalog,'/shop',[{id:'item-1',quantity:2,unitPrice:1}]);
    const rdoc = review.window.document;
    assert.match(rdoc.getElementById('cartSubtotalValue').textContent,/0\.00/);
    rdoc.querySelector('[data-shop-action="add-to-cart"]').click();
    const add = rdoc.querySelector('section.delivery-information button');
    add.click();
    assert.match(rdoc.getElementById('cartSubtotalValue').textContent,/30\.00/);
    assert.equal(add.disabled,true);
    add.click();
    assert.match(rdoc.getElementById('cartSubtotalValue').textContent,/30\.00/);
    assert.equal(review.window.sessionStorage.getItem('oneroot-shop:reorder-preview:v1'),null);
    review.window.close();
  });

  test(`prepared food cart reaches final review without submitting at ${width}px`, async () => {
    const item = {...catalog[0], id:'meal-fixture', name:'Prepared meal fixture', regularPrice:null, businessAreaId:'cold-store-groceries', category:'Main Meals'};
    const dom = await loadPage('food.html', '', width, [item]);
    const doc = dom.window.document;
    doc.querySelector('[data-shop-action="add-to-cart"]').click();
    assert.match(doc.getElementById('cartSubtotalValue').textContent, /10\.00/);
    dom.window.eval(fs.readFileSync(path.join(root, 'website/food-flow.js'), 'utf8'));
    const form = doc.getElementById('checkoutForm');
    doc.getElementById('customerNameInput').value = 'Test only';
    doc.getElementById('customerPhoneInput').value = '0500000000';
    const next = form.querySelector('.food-checkout-actions .button-primary:not([type=submit])');
    next.click(); next.click();
    assert.equal(doc.getElementById('submitOrderBtn').hidden, false);
    assert.match(form.querySelector('.food-review-summary').textContent, /Test only/);
    assert.match(doc.getElementById('cartSubtotalValue').textContent, /10\.00/);
    dom.window.close();
  });
  test(`laundry and rental booking review and back navigation at ${width}px`, async () => {
    for (const [file, prefix, selectId] of [['laundry.html', 'laundry', 'laundryServiceSelect'], ['equipment-rentals.html', 'equipment', 'equipmentItemSelect']]) {
      const dom = await loadPage(file, '', width);
      const doc = dom.window.document;
      dom.window.eval(fs.readFileSync(path.join(root, 'website/service-flow.js'), 'utf8'));
      const form = doc.getElementById(`${prefix}BookingForm`);
      doc.getElementById(selectId).innerHTML = '<option value="fixture">Isolated test service</option>';
      const next = form.querySelector('.service-flow-actions .button-primary:not([type=submit])');
      const submit = form.querySelector('[type=submit]');
      next.click();
      doc.getElementById(`${prefix}CustomerName`).value = 'Test only';
      doc.getElementById(`${prefix}CustomerPhone`).value = '0500000000';
      next.click();
      assert.equal(submit.hidden, false);
      assert.match(form.querySelector('.service-flow-review').textContent, /Test only/);
      form.querySelector('.service-flow-actions .button-secondary').click();
      assert.equal(submit.hidden, true);
      dom.window.close();
    }
  });

  test(`order tracking validates details and reads status without writes at ${width}px`, async () => {
    const dom = await loadPage('track-order.html', '', width);
    const doc = dom.window.document;
    const form = doc.getElementById('trackingForm');
    form.dispatchEvent(new dom.window.Event('submit', {cancelable:true}));
    assert.match(doc.getElementById('trackingMessage').textContent, /Enter both/);
    const calls = [];
    dom.window.fetch = async (url, options) => {
      calls.push([String(url), options]);
      return {ok:true, json:async () => ({ok:true, order:{orderNumber:'TEST-ONLY',status:'confirmed',paymentStatus:'pending',items:[],statusHistory:[],totalAmount:10}})};
    };
    doc.getElementById('trackingOrderNumber').value = 'TEST-ONLY';
    doc.getElementById('trackingPhoneNumber').value = '0500000000';
    form.dispatchEvent(new dom.window.Event('submit', {cancelable:true}));
    for (let i = 0; i < 3; i++) await new Promise(resolve => setImmediate(resolve));
    assert.match(doc.getElementById('trackingResult').textContent, /Confirmed/);
    assert.equal(calls.length, 1);
    assert.equal(calls[0][1].method, undefined);
    assert.match(calls[0][0], /\/api\/orders\/track/);
    dom.window.close();
  });

  test(`shared menus and cart binding remain intact at ${width}px`, async () => {
    const expected = ['Groceries & More', 'Order Food', 'Cold Store', 'Offers & Deals', 'Wholesale', 'Laundry Services', 'Tools & Rentals', 'Apartments for Rent', 'Home Repairs', 'Track Order', 'Contact Us'];
    for (const file of ['index.html', 'shop.html', 'food.html', 'laundry.html', 'equipment-rentals.html', 'contact.html', 'track-order.html', 'services.html', 'vacancies.html']) {
      const dom = await loadPage(file, '', width);
      const doc = dom.window.document;
      assert.deepEqual([...doc.querySelectorAll('.customer-nav a')].map(a => a.textContent), expected, file);
      assert.equal(doc.querySelectorAll('[aria-label="Primary"]').length, 1, file);
      assert.equal(doc.querySelector('.customer-brand').getAttribute('href'), '/');
      const toggle = doc.querySelector('.customer-menu-toggle');
      toggle.click();
      assert.equal(toggle.getAttribute('aria-expanded'), 'true');
      toggle.click();
      assert.equal(toggle.getAttribute('aria-expanded'), 'false');
      if (file === 'shop.html') {
        assert.equal(doc.querySelector('.order-guide-panel details').open, width > 800);
        doc.querySelector('[data-shop-action="add-to-cart"]').click();
        assert.match(doc.querySelector('#cartToggleBtn').textContent, /1/);
        assert.match(doc.querySelector('#cartSubtotalValue').textContent, /10\.00/);
      }
      dom.window.close();
    }
  });

  test(`Cold Store filters frozen inventory only and hides departments at ${width}px`, async () => {
    const items = [
      {...catalog[0], id:'frozen', name:'Frozen chicken 1kg', businessAreaId:'cold-store-groceries', category:'Frozen Foods & Proteins'},
      {...catalog[1], id:'meal', name:'Banku', businessAreaId:'cold-store-groceries', category:'Main Meals'},
      {...catalog[2], id:'ingredient', name:'Rice for prep', businessAreaId:'cold-store-groceries', category:'Ingredients & Prep'},
      {...catalog[3], id:'expired', name:'Expired fish', businessAreaId:'cold-store-groceries', category:'Frozen Foods & Proteins', isExpired:true}
    ];
    const dom = await loadPage('shop.html', '?area=cold-store-groceries&frozen=1', width, items);
    const doc = dom.window.document;
    assert.equal(doc.querySelectorAll('#catalogGrid .catalog-card').length, 1);
    assert.match(doc.querySelector('#catalogGrid').textContent, /Frozen chicken/);
    assert.equal(doc.querySelector('#catalogQuickFilters').closest('article').hidden, true);
    assert.equal(doc.querySelector('#catalogCategoryFilters').closest('article').hidden, true);
    doc.querySelector('#clearCatalogFiltersBtn').click();
    assert.equal(doc.querySelectorAll('#catalogGrid .catalog-card').length, 1);
    dom.window.close();
    const dedicated = await loadPage('shop.html', '', width, items, '/cold-store');
    assert.equal(dedicated.window.document.querySelectorAll('#catalogGrid .catalog-card').length, 1);
    assert.equal(dedicated.window.document.querySelector('#catalogAreaFilter').closest('label').hidden, true);
    assert.equal(dedicated.window.document.querySelector('.customer-nav [aria-current="page"]').textContent, 'Cold Store');
    dedicated.window.close();
  });

  test(`deals hide expired and unavailable promotions; honest fallback at ${width}px`, async () => {
    const items = [
      {...catalog[0], id:'active', name:'Active approved offer'},
      {...catalog[0], id:'expired-offer', offerEnds:'2000-01-01'},
      {...catalog[0], id:'expired-stock', isExpired:true},
      {...catalog[0], id:'sold-out', availabilityLabel:'Out of stock', quantityOnHand:0}
    ];
    const dom = await loadPage('shop.html', '?offers=1', width, items);
    assert.equal(dom.window.document.querySelectorAll('#catalogGrid .catalog-card').length, 1);
    assert.match(dom.window.document.querySelector('#catalogGrid').textContent, /Active approved offer/);
    dom.window.close();
    const empty = await loadPage('shop.html', '?offers=1', width, catalog.map(item => ({...item, regularPrice:null})));
    const doc = empty.window.document;
    assert.match(doc.querySelector('.deals-empty').textContent, /normal prices, not discounts/);
    assert.equal(doc.querySelectorAll('#catalogGrid .catalog-card').length, 6);
    assert.equal(doc.querySelectorAll('#catalogGrid .market-sale-badge').length, 0);
    empty.window.close();
  });
}
