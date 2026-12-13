(() => {
  const source = document.getElementById('analytics-chart-data');
  const dashboardSource = document.getElementById('dashboard-chart-data');
  if (!source && !dashboardSource) return;
  const data = source ? JSON.parse(source.textContent) : null;
  const colors = ['#205b48', '#bf7b22', '#357caa'];
  const money = value => `GH₵${Number(value).toLocaleString(undefined, {maximumFractionDigits: 2})}`;
  const ns = 'http://www.w3.org/2000/svg';
  function element(tag, attrs = {}, text = '') {
    const node = document.createElementNS(ns, tag);
    Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, value));
    if (text) node.textContent = text;
    return node;
  }
  function chart(key, rows, kind, currency = true) {
    const host = document.querySelector(`[data-analytics-chart="${key}"]`);
    if (!host) return;
    const values = rows.map(row => Math.max(Number(row.value) || 0, 0));
    if (!values.some(value => value > 0)) {
      host.textContent = 'No recorded data to chart yet.';
      return;
    }
    const svg = element('svg', {viewBox: '0 0 600 260', role: 'img', 'aria-label': host.parentElement.querySelector('h3').textContent});
    svg.style.cssText = 'display:block;width:100%;height:auto;max-height:320px';
    const format = value => currency ? money(value) : String(value);
    if (kind === 'donut') {
      const total = values.reduce((a, b) => a + b, 0);
      let offset = 0;
      rows.forEach((row, i) => {
        const share = values[i] / total * 100;
        const ring = element('circle', {cx: 135, cy: 125, r: 83, fill: 'none', stroke: colors[i % colors.length], 'stroke-width': 32, pathLength: 100, 'stroke-dasharray': `${share} ${100 - share}`, 'stroke-dashoffset': -offset, transform: 'rotate(-90 135 125)'});
        ring.append(element('title', {}, `${row.label}: ${format(values[i])}`));
        svg.append(ring);
        svg.append(element('rect', {x: 260, y: 62 + i * 58, width: 14, height: 14, fill: colors[i % colors.length]}));
        svg.append(element('text', {x: 285, y: 75 + i * 58, fill: '#20362e', 'font-size': 16}, row.label));
        svg.append(element('text', {x: 285, y: 97 + i * 58, fill: '#20362e', 'font-size': 18, 'font-weight': 'bold'}, format(values[i])));
        offset += share;
      });
      svg.append(element('text', {x: 135, y: 133, 'text-anchor': 'middle', fill: '#20362e', 'font-size': 17, 'font-weight': 'bold'}, currency ? 'Paid sales' : `${total} suites`));
    } else {
      const max = Math.max(...values);
      for (let i = 0; i <= 4; i++) {
        const y = 215 - i * 47;
        svg.append(element('line', {x1: 90, x2: 580, y1: y, y2: y, stroke: '#dce4de'}));
        svg.append(element('text', {x: 82, y: y + 4, 'text-anchor': 'end', 'font-size': 11, fill: '#41584c'}, format(max * i / 4)));
      }
      const step = 480 / rows.length;
      const points = [];
      rows.forEach((row, i) => {
        const x = 95 + step * (i + .5), y = 215 - values[i] / max * 188;
        points.push(`${x},${y}`);
        const mark = kind === 'line'
          ? element('circle', {cx: x, cy: y, r: 4, fill: colors[0]})
          : element('rect', {x: x - step * .32, y, width: step * .64, height: 215 - y, rx: 2, fill: colors[0]});
        mark.append(element('title', {}, `${row.label}: ${format(values[i])}`));
        svg.append(mark);
        if (i % Math.max(1, Math.ceil(rows.length / 7)) === 0 || i === rows.length - 1) {
          svg.append(element('text', {x, y: 242, 'text-anchor': 'middle', 'font-size': 11, fill: '#41584c'}, row.label));
        }
      });
      if (kind === 'line') svg.prepend(element('polyline', {points: points.join(' '), fill: 'none', stroke: colors[0], 'stroke-width': 3}));
    }
    host.append(svg);
    const details = document.createElement('details');
    const summary = document.createElement('summary');
    summary.textContent = 'View chart values';
    details.append(summary);
    const list = document.createElement('ul');
    rows.forEach((row, i) => {
      const item = document.createElement('li');
      item.textContent = `${row.label}: ${format(values[i])}`;
      list.append(item);
    });
    details.append(list); host.append(details);
  }
  if (dashboardSource) {
    const dashboard = JSON.parse(dashboardSource.textContent);
    const extraSource = document.getElementById('dashboard-extra-data');
    if (extraSource) {
      const extra = JSON.parse(extraSource.textContent);
      const values = dashboard.week.map(r => Number(r.chartValue));
      const sum = values.reduce((a,b) => a+b,0);
      const peak = dashboard.week.reduce((best,r) => !best || Number(r.chartValue) > Number(best.chartValue) ? r : best, null);
      const latest = values.at(-1) || 0, previous = values.at(-2) || 0;
      const insights = [
        ['Seven-day paid sales', money(sum)],
        ['Average per displayed day', values.length ? money(sum / values.length) : 'No data'],
        ['Best displayed day', peak ? `${peak.chartLabel}: ${money(peak.chartValue)}` : 'No data'],
        ['Latest day versus previous day', values.length < 2 ? 'Insufficient data' : `${money(latest - previous)}${previous > 0 ? ` (${((latest - previous) / previous * 100).toFixed(1)}%)` : ' (percentage unavailable)'}`],
      ];
      insights.forEach(([label,value]) => {
        const p = document.createElement('p'); p.textContent = `${label}: ${value}`;
        document.getElementById('dashboard-week-insights').append(p);
      });
      function ranking(id, rows, currency) {
        const host = document.getElementById(id);
        const max = Math.max(1,...rows.map(r => Number(r.value)));
        if (!rows.length) host.textContent = 'No recorded data yet.';
        rows.forEach(row => {
          const item = document.createElement(row.href ? 'a' : 'div');
          if (row.href) item.href = row.href;
          item.style.cssText = 'display:block;margin:12px 0;color:inherit';
          item.textContent = `${row.label}: ${currency ? money(row.value) : row.value}`;
          const bar = document.createElement('span');
          bar.style.cssText = `display:block;margin-top:6px;height:12px;border-radius:6px;background:#bf7b22;width:${Math.max(0,Number(row.value)) / max * 100}%`;
          item.append(bar); host.append(item);
        });
      }
      ranking('dashboard-sales-ranking', [...dashboard.sales].sort((a,b) => b.chartValue-a.chartValue).slice(0,5).map(r => ({label:r.chartLabel,value:r.chartValue})), true);
      ranking('dashboard-action-chart', extra.actions, false);
      if (extra.cash) {
        const c = extra.cash, n = key => Number(c[key]) || 0;
        chart('cash', [{label:'Shops incl. petty',value:n('groceriesCash')+n('foodCash')}, {label:'Agent physical cash',value:n('momoCash')}, {label:'All phone e-cash',value:n('momoECash')+n('merchantECash')+n('momoPay')+n('commissionBalance')}], 'donut');
      }
    }
    chart('days', dashboard.week.map(r => ({label: r.chartLabel, value: r.chartValue})), 'line');
    const measure = document.getElementById('dashboard-chart-measure');
    const area = document.getElementById('dashboard-chart-area');
    const bars = document.getElementById('dashboard-area-bars');
    [...new Set([...dashboard.sales, ...dashboard.profit].map(r => r.chartLabel))].sort().forEach(label => {
      const option = document.createElement('option');
      option.value = label; option.textContent = label; area.append(option);
    });
    function update() {
      bars.replaceChildren();
      const rows = dashboard[measure.value].filter(r => !area.value || r.chartLabel === area.value);
      const max = Math.max(1, ...rows.map(r => Math.abs(Number(r.chartValue))));
      document.getElementById('dashboard-chart-total').textContent = `${measure.value === 'sales' ? 'Paid sales' : 'Gross profit'}: ${money(rows.reduce((sum, r) => sum + Number(r.chartValue), 0))}`;
      if (!rows.length) bars.textContent = 'No recorded data for this selection.';
      rows.forEach(row => {
        const button = document.createElement('button');
        button.type = 'button';
        button.style.cssText = 'display:block;width:100%;text-align:left;background:transparent;color:inherit;border:1px solid #dce4de;border-radius:12px;padding:12px;margin:8px 0;cursor:pointer';
        const label = document.createElement('span');
        label.textContent = `${row.chartLabel} · ${money(row.chartValue)}`;
        const track = document.createElement('span');
        track.style.cssText = 'display:block;height:14px;background:#e7ece8;border-radius:7px;margin-top:8px;overflow:hidden';
        const fill = document.createElement('span');
        fill.style.cssText = `display:block;height:100%;width:${Math.abs(Number(row.chartValue)) / max * 100}%;background:${Number(row.chartValue) < 0 ? '#af3d32' : '#205b48'}`;
        track.append(fill); button.append(label, track);
        button.addEventListener('click', () => { area.value = row.chartLabel; update(); });
        bars.append(button);
      });
    }
    measure.addEventListener('change', update); area.addEventListener('change', update); update();
    return;
  }
  chart('days', data.sales.dayChart.map(r => ({label: r.chartLabel, value: r.chartValue})), 'line');
  chart('hours', data.sales.hourChart.map(r => ({label: r.chartLabel, value: r.chartValue})), 'bar');
  chart('mix', [{label: 'Paid POS', value: data.sales.posSales}, {label: 'Other paid sales', value: data.sales.otherSales}], 'donut');
  chart('occupancy', [{label: 'Occupied', value: data.apartments.occupied}, {label: 'Reserved', value: data.apartments.reserved}, {label: 'Other / available', value: Math.max(0, data.apartments.totalSuites - data.apartments.occupied - data.apartments.reserved)}], 'donut', false);
})();
