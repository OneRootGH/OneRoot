(() => {
  const form = document.querySelector('[data-photo-upload]');
  if (!form) return;
  const file = form.querySelector('[data-photo-file]');
  const preview = form.querySelector('[data-photo-preview]');
  const status = form.querySelector('[data-photo-status]');
  const confirmation = form.querySelector('[name=confirmed_item]');
  let previewUrl;
  file.addEventListener('change', () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    preview.hidden = true;
    confirmation.checked = false;
    file.setCustomValidity('');
    const photo = file.files[0];
    if (!photo) { status.textContent = ''; return; }
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(photo.type) || photo.size > 10 * 1024 * 1024) {
      status.textContent = 'Choose JPG, PNG or WebP under 10 MB. Export HEIC as JPG first.';
      file.setCustomValidity(status.textContent);
      return;
    }
    previewUrl = URL.createObjectURL(photo);
    preview.src = previewUrl;
    preview.hidden = false;
    status.textContent = 'Preview only. Check the item name, brand and pack size before saving.';
  });
  preview.addEventListener('error', () => {
    preview.hidden = true;
    file.setCustomValidity('This photo cannot be previewed. Choose another JPG, PNG or WebP.');
    status.textContent = file.validationMessage;
  });
  form.addEventListener('submit', () => { status.textContent = 'Saving photo. Please wait...'; });
})();
