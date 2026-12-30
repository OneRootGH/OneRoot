(() => {
  const source = document.getElementById('dashboard-insights-data');
  const select = document.getElementById('dashboard-product-metric');
  const host = document.getElementById('dashboard-product-ranking');
  if (!source || !select || !host) return;
  const products = JSON.parse(source.textContent);
  function render() {
    const metric = select.value === 'units' ? 'units' : 'revenue';
    const rows = [...products].sort((a, b) => b[metric] - a[metric] || a.name.localeCompare(b.name)).slice(0, 10);
    host.replaceChildren();
    if (!rows.length) {
      host.textContent = 'No paid stock-item sales this month.';
      return;
    }
    const peak = Math.max(1, ...rows.map(row => Number(row[metric]) || 0));
    for (const row of rows) {
      const item = document.createElement('div');
      item.className = 'insight-row';
      const label = document.createElement('div');
      const name = document.createElement('strong');
      name.textContent = row.name;
      const value = document.createElement('span');
      value.textContent = metric === 'revenue'
        ? `GH₵${Number(row.revenue).toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}`
        : `${Number(row.units).toLocaleString()} sale units`;
      label.append(name, value);
      const track = document.createElement('div');
      track.className = 'insight-track';
      const fill = document.createElement('span');
      fill.style.width = `${Math.max(0, Number(row[metric])) / peak * 100}%`;
      track.append(fill);
      item.append(label, track);
      host.append(item);
    }
  }
  select.addEventListener('change', render);
  render();
})();
