document.querySelectorAll('.property-workspace select[name="titleChoice"]').forEach(select => {
  const input = select.closest('form').querySelector('input[name="title"]');
  if (!input) return;
  const update = () => {
    const custom = select.value === '__custom__';
    input.closest('label').hidden = !custom;
    input.required = custom;
  };
  select.addEventListener('change', update);
  update();
});
