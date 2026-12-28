(function () {
  const form = document.getElementById('generic-module-form');
  const link = document.getElementById('artisan-whatsapp');
  const preview = document.getElementById('artisan-dispatch-preview');
  const help = document.getElementById('artisan-dispatch-help');
  if (!form || !link || !preview || !help) return;
  const artisans = {
    Emmanuel: {phone: '233541589956', trade: 'Electrical'},
    Samuel: {phone: '233249577103', trade: 'Plumbing'}
  };
  const value = name => String(form.elements.namedItem(name)?.value || '').trim();
  function update() {
    const name = value('assignedTo');
    const artisan = artisans[name];
    const issue = value('issue');
    const location = value('location');
    const scheduled = value('scheduledDate');
    const ready = artisan && issue && location && /^\d{4}-\d{2}-\d{2}$/.test(scheduled);
    link.removeAttribute('href');
    link.setAttribute('aria-disabled', ready ? 'false' : 'true');
    link.style.opacity = ready ? '1' : '0.55';
    preview.value = '';
    help.textContent = 'Select Emmanuel or Samuel and enter the task, location and scheduled date to prepare a message.';
    if (!ready) return;
    const date = scheduled.split('-').reverse().join('/');
    const message = `Hello ${name}, OneRoot would like to arrange a ${artisan.trade.toLowerCase()} job.\nJob reference: ${value('workOrderNumber') || 'New job - reference to follow'}\nTask: ${issue}\nLocation: ${location}\nScheduled date: ${date}\nPlease confirm your availability and the scope/cost with OneRoot before starting. This message is a request, not confirmation of acceptance.`;
    preview.value = message;
    link.href = `https://wa.me/${artisan.phone}?text=${encodeURIComponent(message)}`;
    help.textContent = `Prepared for ${name} (${artisan.trade}). Check the preview before opening WhatsApp.`;
  }
  form.addEventListener('input', update);
  form.addEventListener('change', update);
  link.addEventListener('click', event => {
    update();
    if (!link.hasAttribute('href')) event.preventDefault();
  });
  update();
})();
