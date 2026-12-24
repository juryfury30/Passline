/* Zero-dependency crisp SVG executive charts for Passline Analytics OS. */

export function areaRevenueChart(series, forecast = [], currency = '₹') {
  if (!series || !series.length) {
    return '<div class="pl-empty"><strong>No revenue data yet</strong></div>';
  }
  const all = [
    ...series.map((d) => ({ label: d.date.slice(5), value: d.revenue, isFc: false })),
    ...forecast.map((f) => ({ label: f.date.slice(5), value: f.projected_revenue, isFc: true })),
  ];
  const W = 720, H = 250, padL = 54, padR = 18, padT = 20, padB = 34;
  const maxV = Math.max(100, ...all.map((d) => d.value)) * 1.15;
  const stepX = (W - padL - padR) / Math.max(1, all.length - 1);
  const y = (v) => padT + (H - padT - padB) * (1 - v / maxV);
  const x = (i) => padL + i * stepX;

  const actualCount = series.length;
  const actualPts = all.slice(0, actualCount).map((d, i) => `${x(i).toFixed(1)},${y(d.value).toFixed(1)}`).join(' ');
  const areaPts = `${x(0).toFixed(1)},${(H - padB).toFixed(1)} ${actualPts} ${x(actualCount - 1).toFixed(1)},${(H - padB).toFixed(1)}`;
  const fcPts = forecast.length
    ? all.slice(actualCount - 1).map((d, i) => `${x(actualCount - 1 + i).toFixed(1)},${y(d.value).toFixed(1)}`).join(' ')
    : '';

  const gridLines = [0, 0.25, 0.5, 0.75, 1].map((t) => {
    const val = maxV * t;
    const py = y(val).toFixed(1);
    return `<line class="pl-chart-grid" x1="${padL}" y1="${py}" x2="${W - padR}" y2="${py}"/>
            <text class="pl-chart-label" x="${padL - 8}" y="${Number(py) + 4}" text-anchor="end">${currency}${Math.round(val)}</text>`;
  }).join('');

  const xLabels = all.map((d, i) => {
    if (all.length > 10 && i % 2 === 1 && i !== all.length - 1) return '';
    return `<text class="pl-chart-label" x="${x(i).toFixed(1)}" y="${H - 10}" text-anchor="middle">${d.label}${d.isFc ? '*' : ''}</text>`;
  }).join('');

  const dots = all.map((d, i) =>
    `<circle cx="${x(i).toFixed(1)}" cy="${y(d.value).toFixed(1)}" r="${d.isFc ? 3.5 : 4}"
      fill="${d.isFc ? '#151922' : '#E89A3C'}" stroke="${d.isFc ? '#FFB85C' : '#0B0D11'}" stroke-width="2">
      <title>${d.label}: ${currency}${d.value.toLocaleString('en-IN')}${d.isFc ? ' (projected)' : ''}</title>
    </circle>`
  ).join('');

  return `
    <svg class="pl-chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Revenue trend and forecast">
      <defs>
        <linearGradient id="revGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#E89A3C" stop-opacity="0.34"/>
          <stop offset="100%" stop-color="#E89A3C" stop-opacity="0.01"/>
        </linearGradient>
      </defs>
      ${gridLines}
      <polygon points="${areaPts}" fill="url(#revGrad)" />
      <polyline points="${actualPts}" fill="none" stroke="#E89A3C" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"/>
      ${fcPts ? `<polyline points="${fcPts}" fill="none" stroke="#FFB85C" stroke-width="2.2" stroke-dasharray="6 5"/>` : ''}
      ${dots}
      ${xLabels}
    </svg>
    <div style="display:flex;gap:16px;font-size:.76rem;color:var(--muted);margin-top:8px">
      <span><i style="display:inline-block;width:10px;height:3px;background:#E89A3C;vertical-align:middle;margin-right:5px"></i>Actual billed revenue</span>
      <span><i style="display:inline-block;width:10px;height:0;border-top:2px dashed #FFB85C;vertical-align:middle;margin-right:5px"></i>* 3-day projection</span>
    </div>
  `;
}

export function hourlyBarChart(hours) {
  const W = 540, H = 220, padL = 32, padR = 12, padT = 18, padB = 30;
  const maxV = Math.max(4, ...hours.map((h) => h.orders));
  const bw = (W - padL - padR) / hours.length;
  const peak = Math.max(...hours.map((h) => h.orders));

  const bars = hours.map((h, i) => {
    const bh = ((H - padT - padB) * h.orders) / maxV;
    const x = padL + i * bw + 4;
    const y = H - padB - bh;
    const isPeak = h.orders === peak && peak > 0;
    return `
      <rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${Math.max(8, bw - 8).toFixed(1)}" height="${Math.max(2, bh).toFixed(1)}"
        rx="4" fill="${isPeak ? '#FFB85C' : 'rgba(232,154,60,0.42)'}">
        <title>${h.hour}: ${h.orders} orders</title>
      </rect>
      <text class="pl-chart-label" x="${(x + Math.max(8, bw - 8) / 2).toFixed(1)}" y="${H - 10}" text-anchor="middle">${h.hour.slice(0, 2)}</text>
    `;
  }).join('');

  return `<svg class="pl-chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Hourly order demand">${bars}</svg>`;
}

export function tierDonutChart(mix) {
  const colors = { Express: '#FFD43B', Bulk: '#A78BFA', Standard: '#E89A3C' };
  const total = Math.max(1, mix.reduce((s, m) => s + m.count, 0));
  const R = 64, C = 2 * Math.PI * R;
  let offset = 0;
  const arcs = mix.filter((m) => m.count > 0).map((m) => {
    const frac = m.count / total;
    const dash = frac * C;
    const seg = `<circle cx="90" cy="90" r="${R}" fill="none" stroke="${colors[m.tier] || '#8b857a'}"
      stroke-width="20" stroke-dasharray="${dash.toFixed(2)} ${(C - dash).toFixed(2)}" stroke-dashoffset="${(-offset).toFixed(2)}"
      transform="rotate(-90 90 90)"><title>${m.tier}: ${m.count} orders (${Math.round(frac * 100)}%)</title></circle>`;
    offset += dash;
    return seg;
  }).join('');

  const legend = mix.map((m) => {
    const pct = Math.round((m.count / total) * 100);
    return `<div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:7px 0;border-bottom:1px solid var(--line)">
      <span style="display:inline-flex;align-items:center;gap:8px;font-size:.88rem">
        <i style="width:10px;height:10px;border-radius:3px;background:${colors[m.tier] || '#8b857a'};display:inline-block"></i>${m.tier}
      </span>
      <strong class="num" style="font-size:.88rem">${m.count} <span class="muted">(${pct}%)</span></strong>
    </div>`;
  }).join('');

  return `<div style="display:flex;align-items:center;gap:24px;flex-wrap:wrap">
    <svg width="180" height="180" viewBox="0 0 180 180" role="img" aria-label="Service tier mix">
      <circle cx="90" cy="90" r="${R}" fill="none" stroke="rgba(255,255,255,0.06)" stroke-width="20"/>
      ${arcs}
      <text x="90" y="86" text-anchor="middle" fill="#F7F2E8" font-family="Bricolage Grotesque" font-weight="800" font-size="24">${total}</text>
      <text x="90" y="106" text-anchor="middle" fill="#8B857A" font-size="11">orders</text>
    </svg>
    <div style="flex:1;min-width:170px">${legend}</div>
  </div>`;
}

export function horizontalBars(rows, labelKey, valueKey, formatFn) {
  const max = Math.max(1, ...rows.map((r) => Number(r[valueKey] || 0)));
  return rows.map((r) => {
    const val = Number(r[valueKey] || 0);
    const pct = Math.max(3, (val / max) * 100);
    return `
      <div style="margin-bottom:11px">
        <div style="display:flex;justify-content:space-between;font-size:.84rem;margin-bottom:4px">
          <span>${r[labelKey]}</span>
          <strong class="num">${formatFn ? formatFn(val, r) : val}</strong>
        </div>
        <div class="pl-gauge-track"><div class="pl-gauge-fill" style="width:${pct.toFixed(1)}%"></div></div>
      </div>
    `;
  }).join('');
}
