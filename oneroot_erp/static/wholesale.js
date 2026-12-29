(function () {
  const host = document.getElementById('wholesale-lines');
  if (!host) return;
  const products = JSON.parse(document.getElementById('wholesale-products').textContent);
  const hidden = document.getElementById('wholesale-items-json');
  const form = document.getElementById('generic-module-form');
  function update() {
    const rows = [...host.children].map(row => Object.fromEntries([...row.querySelectorAll('[data-key]')].map(input => [input.dataset.key, input.value])));
    hidden.value = JSON.stringify(rows);
    const total = rows.reduce((sum,row) => sum + Math.round(Number(row.packs || 0)*Number(row.packPrice || 0)*100)/100,0);
    const units = rows.reduce((sum,row) => sum + Number(row.packs || 0)*Number(row.unitsPerPack || 0),0);
    form.elements.namedItem('quoteTotal').value = Number.isFinite(total) ? total.toFixed(2) : '';
    form.elements.namedItem('totalUnits').value = Number.isFinite(units) ? units.toFixed(4) : '';
    document.getElementById('wholesale-preview').textContent = `Quote: GHS ${Number.isFinite(total) ? total.toFixed(2) : 'check prices'}; ${rows.length} item lines. Not a posted sale.`;
  }
  function add(data = {}) {
    const row = document.createElement('div'); row.className = 'wholesale-line';
    for (const [key,label] of [['productId','Inventory product'],['packs','Packs / cartons'],['unitsPerPack','Product sale units per pack'],['packPrice','Price per pack (GHS)']]) {
      const wrapper=document.createElement('label');wrapper.textContent=label;
      const input=document.createElement(key==='productId'?'select':'input');input.dataset.key=key;
      if(key==='productId') {
        const empty=document.createElement('option');empty.value='';empty.textContent='Choose product';input.append(empty);
        for(const p of products.filter(p=>p.active || p.id===data.productId)) {
          const option=document.createElement('option');option.value=p.id;option.textContent=`${p.name} (${p.sku || p.id})${p.active?'':' - inactive'}`;input.append(option);
        }
      } else {input.type='number';input.min=key==='packPrice'?'0':key==='packs'?'1':'0.0001';input.step=key==='packs'?'1':key==='packPrice'?'0.01':'0.0001';}
      input.required=true;input.value=data[key] ?? (key==='packs'||key==='unitsPerPack'?'1':'');wrapper.append(input);row.append(wrapper);
    }
    const remove=document.createElement('button');remove.type='button';remove.className='button subtle';remove.textContent='Remove';remove.addEventListener('click',()=>{row.remove();update();});row.append(remove);
    row.addEventListener('input',update);row.addEventListener('change',event=>{
      if(event.target.dataset.key==='productId') {
        const product=products.find(p=>p.id===event.target.value);
        row.querySelector('[data-key="unitsPerPack"]').value=product?.unitsPerPack || 1;
        row.querySelector('[data-key="packPrice"]').value=product?.packPrice || '';
      }
      update();
    });host.append(row);update();
  }
  let rows=[];try{rows=JSON.parse(hidden.value);}catch{}
  (rows.length?rows:[{}]).forEach(add);
  document.getElementById('wholesale-add').addEventListener('click',()=>{if(host.children.length<100)add();});
  form.addEventListener('submit',update);
})();
