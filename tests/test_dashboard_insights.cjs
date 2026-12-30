const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {JSDOM} = require('jsdom');

test('product rankings change measure safely without changing source figures', () => {
  const rows = [{name:'Low units & high sales', units:2, revenue:100}, {name:'<Stock item>', units:9, revenue:45}];
  const dom = new JSDOM(`<script id="dashboard-insights-data" type="application/json">${JSON.stringify(rows)}</script>
    <select id="dashboard-product-metric"><option value="revenue">Sales value</option><option value="units">Sale units</option></select>
    <div id="dashboard-product-ranking"></div>`, {runScripts:'outside-only'});
  const d = dom.window.document;
  dom.window.eval(fs.readFileSync(path.join(__dirname, '../oneroot_erp/static/dashboard-insights.js'), 'utf8'));
  const host = d.getElementById('dashboard-product-ranking');
  assert.match(host.firstElementChild.textContent, /Low units & high sales/);
  const select = d.getElementById('dashboard-product-metric');
  select.value='units'; select.dispatchEvent(new dom.window.Event('change'));
  assert.match(host.firstElementChild.textContent, /<Stock item>9 sale units/);
  assert.equal(host.querySelectorAll('stock').length, 0);
  assert.equal(host.querySelector('.insight-track span').style.width, '100%');
  assert.deepEqual(JSON.parse(d.getElementById('dashboard-insights-data').textContent), rows);
  dom.window.close();
});
