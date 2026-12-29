(function () {
  document.querySelectorAll('[data-image-fallback]').forEach(image => {
    const fallback = () => {
      if (image.dataset.fallbackUsed) return;
      image.dataset.fallbackUsed = '1';
      image.src = image.dataset.imageFallback;
      image.closest('figure').querySelector('figcaption').textContent = 'Illustrative image. Confirm the pack contents below.';
    };
    image.addEventListener('error', fallback, {once:true});
    if (image.complete && image.naturalWidth === 0) fallback();
  });
  const form = document.getElementById('wholesaleOrder');
  if (!form) return;
  const quantities = [...form.querySelectorAll('[data-price]')];
  const summary = document.getElementById('selectionSummary');
  const mode = form.elements.namedItem('deliveryMode');
  const address = form.elements.namedItem('deliveryAddress');
  function update() {
    let total = 0;
    summary.replaceChildren();
    for (const input of quantities) {
      const count = Number(input.value);
      if (!Number.isInteger(count) || count <= 0) continue;
      const amount = Math.round(count * Number(input.dataset.price) * 100) / 100;
      total += amount;
      const line = document.createElement('li');
      line.textContent = `${input.dataset.name}: ${count} packs — GH₵${amount.toFixed(2)}`;
      summary.append(line);
    }
    if (!summary.children.length) {
      const empty = document.createElement('li');
      empty.textContent = 'No packs selected yet.';
      summary.append(empty);
    }
    document.getElementById('wholesaleTotal').textContent = `GH₵${total.toFixed(2)}`;
    address.required = mode.value === 'Delivery';
    document.getElementById('deliveryAddressLabel').hidden = mode.value !== 'Delivery';
  }
  form.addEventListener('input', update);
  form.addEventListener('change', update);
  document.getElementById('wholesaleSearch').addEventListener('input', function () {
    const term = this.value.trim().toLowerCase();
    let visible = 0;
    for (const card of form.querySelectorAll('.product')) {
      card.hidden = !card.dataset.search.includes(term);
      if (!card.hidden) visible++;
    }
    document.getElementById('searchStatus').textContent = `${visible} products shown. Selected packs remain in your request when filtering.`;
  });
  form.addEventListener('submit', event => {
    if (!quantities.some(input => Number(input.value) > 0)) {
      event.preventDefault();
      document.getElementById('submitStatus').textContent = 'Choose at least one pack before sending.';
      return;
    }
    form.querySelector('button[type="submit"]').disabled = true;
    document.getElementById('submitStatus').textContent = 'Sending your request…';
  });
  window.addEventListener('pageshow', () => { form.querySelector('button[type="submit"]').disabled = false; });
  update();
})();
