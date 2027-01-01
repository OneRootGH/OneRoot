(() => {
  const mount = document.getElementById('photoCredits');
  fetch('/static/product-photos/provenance.json')
    .then(response => {
      if (!response.ok) throw new Error('Photo credits unavailable');
      return response.json();
    })
    .then(photos => {
      mount.replaceChildren();
      Object.values(photos).filter(photo => photo.licenseUrl)
        .sort((a, b) => a.name.localeCompare(b.name))
        .forEach(photo => {
          const row = document.createElement('li');
          const title = document.createElement('strong');
          title.textContent = photo.name;
          const source = document.createElement('a');
          source.href = photo.sourceUrl;
          source.textContent = photo.source;
          const license = document.createElement('a');
          license.href = photo.licenseUrl;
          license.textContent = photo.license;
          row.append(title, document.createElement('br'), `${photo.author} - `,
            source, ' - ', license, `. Content alterations: ${photo.changes}.`);
          mount.append(row);
        });
    })
    .catch(() => {
      mount.textContent = 'Photo credits could not be loaded. Please refresh or contact OneRoot for source and licence details.';
    });
})();
