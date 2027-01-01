const {test} = require('node:test');
const assert = require('node:assert/strict');
const {JSDOM} = require('jsdom');
const fs = require('node:fs');
const path = require('node:path');

test('photo credits show every external source and licence without writes', async () => {
  const dom = new JSDOM('<ul id="photoCredits"></ul>', {runScripts: 'outside-only'});
  const sources = JSON.parse(fs.readFileSync(path.join(__dirname, '../oneroot_erp/static/product-photos/provenance.json')));
  const calls = [];
  dom.window.fetch = async (url, options) => {
    calls.push([url, options]);
    return {ok: true, json: async () => sources};
  };
  dom.window.eval(fs.readFileSync(path.join(__dirname, '../website/photo-credits.js'), 'utf8'));
  for (let i = 0; i < 3; i++) await new Promise(resolve => setImmediate(resolve));
  const external = Object.values(sources).filter(source => source.licenseUrl);
  assert.equal(dom.window.document.querySelectorAll('li').length, external.length);
  assert.equal(dom.window.document.querySelectorAll('a').length, external.length * 2);
  for (const source of external) {
    assert.ok(dom.window.document.body.textContent.includes(source.name));
    assert.ok(dom.window.document.body.textContent.includes(source.author));
    assert.ok(dom.window.document.body.textContent.includes(source.license));
  }
  assert.deepEqual(calls, [['/static/product-photos/provenance.json', undefined]]);
  dom.window.close();
});

test('credit source errors do not leave a false loading state', async () => {
  const dom = new JSDOM('<ul id="photoCredits"></ul>', {runScripts: 'outside-only'});
  dom.window.fetch = async () => ({ok: false});
  dom.window.eval(fs.readFileSync(path.join(__dirname, '../website/photo-credits.js'), 'utf8'));
  for (let i = 0; i < 3; i++) await new Promise(resolve => setImmediate(resolve));
  assert.match(dom.window.document.body.textContent, /could not be loaded/);
  dom.window.close();
});
