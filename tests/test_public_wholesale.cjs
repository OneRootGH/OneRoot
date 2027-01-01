const {test} = require('node:test');
const assert = require('node:assert/strict');
const {JSDOM} = require('jsdom');
const fs = require('node:fs');
const path = require('node:path');

test('wholesale quote captures business, location and products through existing lead workflow', async () => {
  const dom = new JSDOM('<form id="wholesaleEnquiry"><input name="customerName" value="Test only"><input name="businessName" value="Test kiosk"><input name="customerPhone" value="0500000000"><input name="customerLocation" value="Medie"><textarea name="products">2 cartons of sponges</textarea><button>Send</button><p id="wholesaleEnquiryStatus"></p></form>', {runScripts:'outside-only'});
  const calls = [];
  dom.window.fetch = async (url, options) => {calls.push([url,JSON.parse(options.body)]); return {ok:true,json:async () => ({ok:true})};};
  dom.window.eval(fs.readFileSync(path.join(__dirname, '../oneroot_erp/static/public-wholesale.js'), 'utf8'));
  dom.window.document.querySelector('form').dispatchEvent(new dom.window.Event('submit', {cancelable:true}));
  for (let i = 0; i < 3; i++) await new Promise(resolve => setImmediate(resolve));
  assert.equal(calls.length, 1);
  assert.equal(calls[0][0], '/api/public/leads');
  assert.equal(calls[0][1].leadSource, 'Website Wholesale');
  assert.match(calls[0][1].notes, /Test kiosk.*Medie.*2 cartons of sponges/);
  assert.match(dom.window.document.getElementById('wholesaleEnquiryStatus').textContent, /No payment has been taken/);
  dom.window.close();
});

test('broken inventory photos use one clearly labelled fallback', () => {
  const dom = new JSDOM('<figure><img src="/missing.jpg" data-image-fallback="/placeholder.svg"><figcaption>Product image.</figcaption></figure>', {runScripts:'outside-only', url:'https://oneroot.shop/wholesale'});
  dom.window.eval(fs.readFileSync(path.join(__dirname, '../oneroot_erp/static/public-wholesale.js'), 'utf8'));
  const image = dom.window.document.querySelector('img');
  image.dispatchEvent(new dom.window.Event('error'));
  assert.equal(image.getAttribute('src'), '/placeholder.svg');
  assert.match(dom.window.document.querySelector('figcaption').textContent, /Illustrative image/);
  image.dispatchEvent(new dom.window.Event('error'));
  assert.equal(image.getAttribute('src'), '/placeholder.svg');
  dom.window.close();
});

test('website pack totals, filtering, delivery and submit validation', () => {
  const dom = new JSDOM(`<form id="wholesaleOrder"><input id="wholesaleSearch"><p id="searchStatus"></p>
    <article class="product" data-search="water"><input type="number" data-price="20" data-name="Water & bottles" value="0"></article>
    <article class="product" data-search="rice"><input type="number" data-price="30.55" data-name="Rice" value="0"></article>
    <ul id="selectionSummary"></ul><p id="wholesaleTotal"></p>
    <select name="deliveryMode"><option>Pickup</option><option>Delivery</option></select>
    <label id="deliveryAddressLabel"><textarea name="deliveryAddress"></textarea></label>
    <button type="submit">Send</button><p id="submitStatus"></p></form>`, {runScripts:'outside-only'});
  const w = dom.window, d = w.document, form = d.querySelector('form');
  w.eval(fs.readFileSync(path.join(__dirname, '../oneroot_erp/static/public-wholesale.js'), 'utf8'));
  const submit = new w.Event('submit', {cancelable:true});
  form.dispatchEvent(submit);
  assert.equal(submit.defaultPrevented, true);
  assert.match(d.getElementById('submitStatus').textContent, /Choose at least one pack/);
  const inputs = d.querySelectorAll('[data-price]');
  inputs[0].value = 2; inputs[1].value = 3;
  inputs[0].dispatchEvent(new w.Event('input', {bubbles:true}));
  assert.equal(d.getElementById('wholesaleTotal').textContent, 'GH₵131.65');
  assert.equal(d.querySelectorAll('#selectionSummary li').length, 2);
  const search = d.getElementById('wholesaleSearch');
  search.value = 'rice'; search.dispatchEvent(new w.Event('input', {bubbles:true}));
  assert.equal(d.querySelector('.product').hidden, true);
  assert.equal(d.getElementById('wholesaleTotal').textContent, 'GH₵131.65');
  const mode = form.elements.namedItem('deliveryMode');
  const address = form.elements.namedItem('deliveryAddress');
  assert.equal(address.required, false);
  mode.value = 'Delivery'; mode.dispatchEvent(new w.Event('change', {bubbles:true}));
  assert.equal(address.required, true);
  assert.equal(d.getElementById('deliveryAddressLabel').hidden, false);
  form.dispatchEvent(new w.Event('submit', {cancelable:true}));
  assert.equal(form.querySelector('button').disabled, true);
  w.dispatchEvent(new w.Event('pageshow'));
  assert.equal(form.querySelector('button').disabled, false);
  w.close();
});
