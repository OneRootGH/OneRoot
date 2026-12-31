const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

test('custom project names appear only for Other and preserve saved values', () => {
  const label = {hidden:false};
  const input = {value:'Saved custom stage', required:false, closest:() => label};
  let change;
  const select = {value:'Roofing', closest:() => ({querySelector:() => input}), addEventListener:(_, listener) => {change=listener;}};
  vm.runInNewContext(fs.readFileSync('oneroot_erp/static/property-workspace.js','utf8'), {
    document:{querySelectorAll:() => [select]},
  });
  assert.equal(input.closest('label').hidden,true);
  assert.equal(input.required,false);
  select.value='__custom__';
  change();
  assert.equal(input.closest('label').hidden,false);
  assert.equal(input.required,true);
  assert.equal(input.value,'Saved custom stage');
});
