(() => {
  const form = document.getElementById('checkoutForm');
  if (!form || !document.body.classList.contains('food-menu-page')) return;
  const panels = [...form.querySelectorAll('.checkout-block')];
  const submit = form.querySelector('[type="submit"]');
  const progress = document.createElement('p');
  progress.className = 'food-checkout-progress';
  progress.setAttribute('aria-live', 'polite');
  form.prepend(progress);
  const actions = document.createElement('div');
  actions.className = 'food-checkout-actions';
  const back = document.createElement('button');
  const next = document.createElement('button');
  back.type = next.type = 'button';
  back.className = 'button button-secondary';
  next.className = 'button button-primary';
  back.textContent = 'Back';
  actions.append(back, next, submit);
  form.append(actions);
  let current = 0;
  const labels = ['Your contact details', 'Pickup or delivery', 'Review & send'];
  const summary = document.createElement('p');
  summary.className = 'food-review-summary';
  panels[2].prepend(summary);
  function show(step) {
    current = step;
    panels.forEach((panel, index) => { panel.hidden = step !== index; });
    progress.textContent = `Step ${step + 1} of 3: ${labels[step]}`;
    back.hidden = step === 0;
    next.hidden = step === 2;
    submit.hidden = step !== 2;
    next.textContent = step === 0 ? 'Continue to delivery' : 'Review order';
    if (step === 2) {
      summary.textContent = panels.slice(0, 2).flatMap(panel => [...panel.querySelectorAll('label')]).map(label => {
        const field = label.querySelector('input,select,textarea');
        return field?.value ? `${label.querySelector('span')?.textContent}: ${field.value}` : '';
      }).filter(Boolean).join(' | ');
    }
  }
  next.addEventListener('click', () => {
    const invalid = [...panels[current].querySelectorAll('input,select,textarea')].find(field => !field.checkValidity());
    if (invalid) { invalid.reportValidity(); return; }
    show(current + 1);
    progress.scrollIntoView({block:'nearest'});
  });
  back.addEventListener('click', () => show(current - 1));
  form.addEventListener('submit', event => {
    if (current !== 2) { event.preventDefault(); event.stopImmediatePropagation(); next.click(); }
  }, true);
  form.addEventListener('reset', () => show(0));
  show(0);
})();
