const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const source = fs.readFileSync(path.join(__dirname, '../oneroot_erp/static/app.js'), 'utf8');
const label = source.match(/<span class="muted">[^\n]*regular unit price<\/span>/)[0];
const render = new Function('quotedTotals', 'index', 'item', 'formatCurrency', `return \`${label}\`;`);
const currency = amount => `GHS${amount.toFixed(2)}`;

test('POS labels both offer tiers without a hard-coded campaign month', () => {
  for (const [regular, discounted] of [[2.50, 225], [5, 400]]) {
    const totals = [discounted];
    const item = {quantity: 1, unitPrice: regular};
    assert.equal(render(totals, 0, item, currency),
      `<span class="muted">Current offer applied · ${currency(regular)} regular unit price</span>`);
    assert.deepEqual(totals, [discounted]);
    assert.deepEqual(item, {quantity: 1, unitPrice: regular});
  }
  assert.doesNotMatch(label, /December/);
});

test('POS regular-price lines do not claim an offer', () => {
  assert.equal(render([250], 0, {quantity: 1, unitPrice: 2.5}, currency),
    '<span class="muted">GHS2.50 regular unit price</span>');
});
