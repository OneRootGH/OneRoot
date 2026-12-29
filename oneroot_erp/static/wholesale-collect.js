(function () {
  const form = document.getElementById('wholesaleCollect');
  if (!form) return;
  form.addEventListener('submit', async event => {
    event.preventDefault();
    const button = form.querySelector('button');
    const status = document.getElementById('collectionStatus');
    button.disabled = true;
    status.textContent = 'Saving the POS receipt…';
    try {
      const response = await fetch('/app/api/pos/orders', {
        method:'POST', headers:{'Content-Type':'application/json'},
        body:JSON.stringify({...Object.fromEntries(new FormData(form)), wholesaleOrderId:form.dataset.order,
          csrf:form.dataset.csrf, confirmedReceived:form.elements.namedItem('confirmed').checked})
      });
      const result = await response.json();
      if (!response.ok || !result.ok) throw new Error(result.error || 'Collection could not be saved.');
      window.location.assign(result.order.receiptUrl);
    } catch (error) {
      status.textContent = `${error.message} Retrying this order will reuse the same receipt if it was already saved.`;
      button.disabled = false;
    }
  });
})();
