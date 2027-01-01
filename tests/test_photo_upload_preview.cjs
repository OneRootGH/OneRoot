const {test} = require('node:test');
const assert = require('node:assert/strict');
const {JSDOM} = require('jsdom');
const fs = require('node:fs');

test('upload preview resets item confirmation and blocks unsupported files without posting', () => {
  const dom = new JSDOM('<form data-photo-upload><input data-photo-file type="file"><input type="checkbox" name="confirmed_item" checked><img data-photo-preview hidden><p data-photo-status></p></form>', {runScripts:'outside-only'});
  const w = dom.window, d = w.document;
  w.URL.createObjectURL = () => 'blob:preview';
  w.URL.revokeObjectURL = () => {};
  w.eval(fs.readFileSync('oneroot_erp/static/product-photo-upload.js', 'utf8'));
  const file = d.querySelector('[type=file]');
  Object.defineProperty(file, 'files', {configurable:true, value:[new w.File(['photo'],'test.jpg',{type:'image/jpeg'})]});
  file.dispatchEvent(new w.Event('change'));
  assert.equal(d.querySelector('[name=confirmed_item]').checked, false);
  assert.equal(d.querySelector('img').hidden, false);
  assert.match(d.querySelector('p').textContent, /Preview only/);
  Object.defineProperty(file, 'files', {value:[new w.File(['svg'],'test.svg',{type:'image/svg+xml'})]});
  file.dispatchEvent(new w.Event('change'));
  assert.equal(d.querySelector('img').hidden, true);
  assert.equal(file.checkValidity(), false);
  w.close();
});
