/* Passline Operations OS — Executive Overview, Live KDS, Analytics, Inventory, Menu Studio, Stations & Settings. */

import { esc, getToken, money } from './api.js';
import { areaRevenueChart, horizontalBars, hourlyBarChart, tierDonutChart } from './charts.js';
import { icon } from './icons.js';
import { actionLabel, capacityRingSvg, stationSceneSvg } from './stationArt.js';

export const opsState = {
  tab: 'overview', // overview | kds | analytics | inventory | menu | stations | settings
  soundOn: true,
  orderFilter: 'All',
  orderQuery: '',
  invFilter: 'all', // all | out | low | healthy
  invGroup: 'All',
  invSearch: '',
  invView: 'grid', // grid | table
  stepOverrides: {}, // taskId -> manual step index
  taskStartTicks: {}, // taskId -> opsState.tick when first observed
  tick: 0,
  data: null,
};

const STANDBY_PREP = {
  hearth: 'Workstation is empty and ready for incoming orders.',
  wok: 'Workstation is empty and ready for incoming orders.',
  oven: 'Workstation is empty and ready for incoming orders.',
  bar: 'Workstation is empty and ready for incoming orders.',
};

function standbyNote(specialty = '') {
  const s = specialty.toLowerCase();
  if (s.includes('oven')) return STANDBY_PREP.oven;
  if (s.includes('bar') || s.includes('pastry')) return STANDBY_PREP.bar;
  if (s.includes('wok') || s.includes('plancha')) return STANDBY_PREP.wok;
  return STANDBY_PREP.hearth;
}

function getDishSteps(s, dishId) {
  const steps = s.menu?.[dishId]?.meta?.steps;
  if (Array.isArray(steps) && steps.length >= 3) return steps;
  return [
    { title: 'Prep & Fire', action: 'fire', seconds: 16, detail: 'Bringing fresh ingredients straight to the flame' },
    { title: 'Cook & Glaze', action: 'simmer', seconds: 16, detail: 'Balancing heat, seasoning & signature finish' },
    { title: 'Plate & Check', action: 'plate', seconds: 10, detail: 'Final garnish & heat-sealed pass inspection' },
  ];
}

function currentStepInfo(s, order) {
  const firstDishId = Object.keys(order.items || {})[0] || 'M101';
  const steps = getDishSteps(s, firstDishId);
  const totalSec = steps.reduce((acc, st) => acc + Number(st.seconds || 14), 0);
  const override = opsState.stepOverrides[order.order_id];
  let stepIdx = 0;
  let pct = 0;

  if (typeof override === 'number') {
    stepIdx = Math.max(0, Math.min(steps.length - 1, override));
    pct = Math.round(((stepIdx + 0.65) / steps.length) * 100);
  } else {
    // Smooth live cycle based on elapsed clock + order seed so every active bay moves independently
    const seed = String(order.order_id || '').split('').reduce((a, c) => a + c.charCodeAt(0), 0);
    const cursor = (opsState.tick + seed * 7) % totalSec;
    let acc = 0;
    for (let i = 0; i < steps.length; i++) {
      const dur = Number(steps[i].seconds || 14);
      if (cursor < acc + dur) {
        stepIdx = i;
        pct = Math.round(((acc + (cursor - acc)) / totalSec) * 100);
        break;
      }
      acc += dur;
    }
  }
  return { firstDishId, steps, stepIdx, activeStep: steps[stepIdx], pct: Math.max(8, Math.min(99, pct)) };
}

const PANTRY_GROUPS = [
  ['Proteins & Dairy', /paneer|chicken|milk|cheese|mozzarella|yogurt|butter|patty/i],
  ['Breads & Bases', /tortilla|bun|bread|flatbread|rice|tart/i],
  ['Produce & Herbs', /lettuce|potato|mushroom|lotus|onion|mango/i],
  ['Sauces & Spices', /sauce|spice|glaze|gravy|truffle|saffron/i],
  ['Pantry & Bar', /.*/],
];

function classifyIngredient(name) {
  for (const [group, rx] of PANTRY_GROUPS) {
    if (rx.test(name)) return group;
  }
  return 'Pantry & Bar';
}

function dishesUsingIngredient(menu, name) {
  return Object.values(menu || {})
    .filter((d) => d.recipe && Object.prototype.hasOwnProperty.call(d.recipe, name))
    .map((d) => d.name);
}

function cur() {
  return opsState.data?.settings?.currency_symbol || '₹';
}

export function renderOpsLogin() {
  return `
    <section class="pl-section">
      <div class="pl-container" style="max-width:460px">
        <div class="pl-card" style="padding:36px 32px;text-align:center">
          <div style="width:54px;height:54px;border-radius:16px;background:var(--ember-tint);color:var(--ember-bright);display:inline-flex;align-items:center;justify-content:center;margin-bottom:18px">${icon('lock', 24)}</div>
          <h1 style="font-size:1.9rem;font-weight:800;margin-bottom:8px">Passline Operations OS</h1>
          <p class="muted" style="margin:0 0 24px">Sign in to manage the live Kitchen Display System, dispatch priority queue, inventory, and executive analytics.</p>
          <div class="pl-field" style="text-align:left">
            <label for="ops-pin-input">Manager PIN</label>
            <input class="pl-input" type="password" id="ops-pin-input" placeholder="Enter PIN" style="text-align:center;font-size:1.15rem;letter-spacing:0.25em" />
          </div>
          <button class="btn btn--primary btn--block btn--lg" data-act="ops-login">Unlock Command Center</button>
          <p class="muted" style="font-size:.78rem;margin:14px 0 0">Demo PIN: <code style="color:var(--ember-bright)">2468</code></p>
        </div>
      </div>
    </section>
  `;
}

export function renderOpsShell() {
  const s = opsState.data;
  if (!s) return `<div class="pl-boot-loader"><div class="pl-boot-ring"></div><span>Loading telemetry…</span></div>`;
  const pendingCount = s.queue?.length || 0;
  const lowCount = s.low_stock?.length || 0;

  const navItems = [
    ['overview', 'grid', 'Overview', 0],
    ['kds', 'flame', 'Live KDS', pendingCount],
    ['analytics', 'chart', 'Analytics', 0],
    ['inventory', 'package', 'Inventory', lowCount + (s.restock_requests?.length || 0)],
    ['menu', 'utensils', 'Menu Studio', 0],
    ['stations', 'layers', 'Stations', 0],
    ['settings', 'sliders', 'Settings', 0],
  ];

  let content = '';
  if (opsState.tab === 'overview') content = renderOverview(s);
  else if (opsState.tab === 'kds') content = renderKds(s);
  else if (opsState.tab === 'analytics') content = renderAnalytics(s);
  else if (opsState.tab === 'inventory') content = renderInventory(s);
  else if (opsState.tab === 'menu') content = renderMenuStudio(s);
  else if (opsState.tab === 'stations') content = renderStations(s);
  else if (opsState.tab === 'settings') content = renderSettings(s);

  return `
    <div class="pl-ops-shell">
      <aside class="pl-ops-sidebar">
        <div class="pl-ops-sec-label">Command Center</div>
        ${navItems.map(([key, ic, lbl, badge]) => `
          <button class="pl-ops-nav-btn ${opsState.tab === key ? 'is-active' : ''}" data-act="ops-tab" data-tab="${key}">
            <span>${icon(ic, 17)} ${lbl}</span>
            ${badge > 0 ? `<span class="pl-ops-pill">${badge}</span>` : ''}
          </button>
        `).join('')}
        <div class="pl-ops-sec-label">Controls</div>
        <button class="pl-ops-nav-btn" data-act="ops-toggle-sound">
          <span>${icon('bell', 17)} Pass bell: ${opsState.soundOn ? 'ON' : 'OFF'}</span>
        </button>
        <button class="pl-ops-nav-btn" data-act="ops-logout">
          <span>${icon('logout', 17)} Sign out</span>
        </button>
      </aside>
      <div class="pl-ops-main">${content}</div>
    </div>
  `;
}

function renderOverview(s) {
  const c = cur();
  const a = s.analytics || {};
  const live = a.live_summary || {};
  const all = a.all_summary || {};
  const limit = Number(s.settings?.bottleneck_minutes || 20);
  const alerts = s.alerts || [];

  return `
    <div class="pl-ops-head">
      <div>
        <h1>Executive Overview</h1>
        <p><span class="pl-dot-live" style="margin-right:6px"></span>Real-time SSE telemetry across ${Object.keys(s.stations || {}).length} stations · ${Object.keys(s.menu || {}).length} active dishes</p>
      </div>
      <div style="display:flex;gap:10px;flex-wrap:wrap">
        <button class="btn btn--gold btn--sm" data-act="ops-simulate-rush">${icon('zap', 15)} Simulate Lunch Rush</button>
        <button class="btn btn--primary btn--sm" data-act="ops-dispatch" ${s.queue?.length ? '' : 'disabled'}>Dispatch next</button>
      </div>
    </div>

    <div class="pl-kpi-grid">
      <div class="pl-kpi"><small>Total Revenue (14d + Live)</small><strong>${money(all.order_value_not_cancelled, c)}</strong><span>${all.completed || 0} completed orders</span></div>
      <div class="pl-kpi"><small>Avg Order Value</small><strong>${money(a.aov, c)}</strong><span>Live queue: ${live.pending || 0} pending</span></div>
      <div class="pl-kpi"><small>Gross Margin</small><strong style="color:var(--ok)">${a.gross_margin_pct || 64}%</strong><span>Real recipe-cost calculation</span></div>
      <div class="pl-kpi"><small>On-Time SLA (&le;${limit}m)</small><strong style="color:var(--ember-bright)">${a.on_time_sla_pct || 98}%</strong><span>Avg ${a.avg_turnaround || '14.2'} min to pass</span></div>
      <div class="pl-kpi"><small>Stock Valuation</small><strong>${money(s.inventory_value, c)}</strong><span>${s.low_stock?.length || 0} low · ${s.out_of_stock?.length || 0} out</span></div>
    </div>

    <div class="pl-ops-2col">
      <div class="pl-card">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">
          <h3>Revenue Velocity & 3-Day Forecast</h3>
          <button class="btn btn--sm" data-act="ops-tab" data-tab="analytics">Full suite ${icon('arrow-right', 14)}</button>
        </div>
        ${areaRevenueChart(a.revenue_by_day || [], a.forecast || [], c)}
      </div>

      <div class="pl-card">
        <h3 style="margin-bottom:14px">Needs Attention</h3>
        ${alerts.length
          ? alerts.map((al) => `
              <div class="pl-alert pl-alert--${al.level}">
                <div><strong style="display:block;font-size:.88rem">${esc(al.title)}</strong><span class="muted" style="font-size:.78rem">${esc(al.text)}</span></div>
                <button class="btn btn--sm" data-act="ops-tab" data-tab="${esc(al.target)}">${esc(al.action)}</button>
              </div>
            `).join('')
          : `<div class="pl-alert pl-alert--info"><div><strong>All systems nominal</strong><span class="muted" style="display:block;font-size:.78rem">Queue, stations, and stock are within SLA.</span></div></div>`
        }
        <h3 style="margin:20px 0 12px">Live Station Load</h3>
        ${Object.entries(s.workloads || {}).map(([name, load]) => {
          const pct = Math.min(100, (load / Math.max(1, limit)) * 100);
          const cls = load > limit ? 'is-bad' : load === 0 ? 'is-ok' : '';
          const activeItem = s.active_item_by_station?.[name];
          const itemLabel = activeItem ? `Cooking: 1× ${esc(activeItem.name)} (#${esc(activeItem.order_id)})` : 'Idle';
          return `
            <div style="margin-bottom:11px">
              <div style="display:flex;justify-content:space-between;font-size:.82rem;margin-bottom:4px;gap:8px">
                <span style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap"><strong>${esc(name)}</strong> <span class="muted">· ${itemLabel}</span></span>
                <span class="num" style="flex:none">${load} / ${limit} min</span>
              </div>
              <div class="pl-gauge-track"><div class="pl-gauge-fill ${cls}" style="width:${pct}%"></div></div>
            </div>
          `;
        }).join('')}
      </div>
    </div>

    <div class="pl-card">
      <h3 style="margin-bottom:12px">Recent Kitchen Feed</h3>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:10px">
        ${(a.recent_activity || []).slice(0, 6).map((ev) => `
          <div style="padding:10px 12px;border:1px solid var(--line);border-radius:10px;background:var(--bg-2);font-size:.84rem">
            <span class="muted num" style="display:block;font-size:.72rem">${esc((ev.time || '').slice(11, 16) || 'Now')}</span>
            ${esc(ev.text)}
          </div>
        `).join('')}
      </div>
    </div>
  `;
}

function ticketHtml(o, c, actionsHtml) {
  const tier = o.tier || 'Standard';
  const cls = o.late ? 'is-late' : tier === 'Express' ? 'is-express' : tier === 'Bulk' ? 'is-bulk' : '';
  return `
    <div class="pl-ticket ${cls}">
      <div class="pl-ticket-head">
        <span class="pl-ticket-id">${o.position ? `<span class="pl-badge" style="margin-right:6px">#${o.position}</span>` : ''}#${esc(o.order_id)}</span>
        <span style="display:flex;gap:6px;align-items:center">
          <span class="pl-badge ${tier === 'Express' ? 'pl-badge--gold' : tier === 'Bulk' ? 'pl-badge--bulk' : ''}">${esc(tier)}</span>
          <span class="muted num" style="font-size:.76rem">${o.age_minutes || 0}m</span>
        </span>
      </div>
      <div style="font-size:.82rem;color:var(--muted)">${esc(o.customer || '')}${o.projected_station ? ` → ${esc(o.projected_station)}` : o.station ? ` · ${esc(o.station)}` : ''}</div>
      <ul class="pl-ticket-items">
        ${Object.values(o.items || {}).map((it) => `<li><b>${it.quantity}×</b><span>${esc(it.name)}</span></li>`).join('')}
      </ul>
      ${o.notes ? `<div class="pl-ticket-note">${esc(o.notes)}</div>` : ''}
      <div style="display:flex;justify-content:space-between;align-items:center;font-size:.78rem;color:var(--muted);margin-bottom:10px">
        <span>ETA ~${o.eta_minutes || '?'} min</span>
        <strong class="num" style="color:var(--ink)">${money(o.total, c)}</strong>
      </div>
      <div style="display:flex;gap:8px">${actionsHtml}</div>
    </div>
  `;
}

function renderKds(s) {
  const c = cur();
  const q = s.queue || [];
  const activeItems = Object.entries(s.active_item_by_station || {})
    .filter(([, task]) => Boolean(task))
    .map(([stName, task]) => ({ ...task, station: stName }));
  const totalQueuedItems = Object.values(s.station_queues || {}).reduce((acc, list) => acc + list.length, 0);
  const ready = s.ready_orders || [];

  const filteredLedger = (s.orders || []).filter((o) => {
    if (opsState.orderFilter !== 'All' && o.status !== opsState.orderFilter) return false;
    const qry = opsState.orderQuery.trim().toLowerCase();
    if (qry && !String(o.order_id).toLowerCase().includes(qry) && !String(o.customer || '').toLowerCase().includes(qry)) return false;
    return true;
  });

  return `
    <div class="pl-ops-head">
      <div>
        <h1>Live Kitchen Display (KDS)</h1>
        <p>Heap priority dispatch: Express (P1) → Bulk (P2) → Standard (P3) with automatic station load balancing.</p>
      </div>
      <div style="display:flex;gap:10px;flex-wrap:wrap">
        <button class="btn btn--gold btn--sm" data-act="ops-simulate-ten">${icon('zap', 15)} Fire 10 Orders</button>
        <button class="btn btn--sm" data-act="ops-simulate-rush">Fire 4 Orders</button>
        <a class="btn btn--sm" href="/api/manager/orders/export?token=${encodeURIComponent(getToken())}" target="_blank" download="passline-orders.csv">${icon('download', 14)} CSV</a>
      </div>
    </div>

    <div class="pl-kds-grid" style="margin-bottom:28px">
      <div class="pl-card">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">
          <h3>Queued Items</h3><span class="pl-badge pl-badge--ember num">${totalQueuedItems}</span>
        </div>
        ${totalQueuedItems
          ? Object.entries(s.station_queues || {}).map(([stName, qlist]) => qlist.map((qt, qi) => `
              <div class="pl-st-q-item ${qt.tier === 'Express' ? 'is-express' : qt.tier === 'Bulk' ? 'is-bulk' : ''}" style="margin-bottom:8px">
                <span class="pl-st-q-pos">${qi === 0 ? 'NEXT' : `#${qi + 1}`}</span>
                <div class="pl-st-q-body">
                  <strong>1× ${esc(qt.name)}</strong>
                  <span class="muted">${esc(stName)} · Order #${esc(qt.order_id)} · ${qt.prep_minutes}m</span>
                </div>
                <span class="pl-badge ${qt.tier === 'Express' ? 'pl-badge--gold' : qt.tier === 'Bulk' ? 'pl-badge--bulk' : ''}">${esc(qt.tier)}</span>
              </div>
            `).join('')).join('')
          : `<div class="pl-empty"><strong>All item queues clear</strong><p class="muted" style="font-size:.82rem">Click “Fire 10 Orders” above to see item splitting live.</p></div>`
        }
      </div>

      <div class="pl-card">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">
          <h3>On the Flame (1 Item / Station)</h3><span class="pl-badge pl-badge--warn num">${activeItems.length}</span>
        </div>
        ${activeItems.length
          ? activeItems.map((task) => {
              const dish = s.menu?.[task.item_id];
              return `
                <div class="pl-ticket ${task.tier === 'Express' ? 'is-express' : task.tier === 'Bulk' ? 'is-bulk' : ''}">
                  <div class="pl-ticket-head">
                    <span class="pl-badge pl-badge--ember">${esc(task.station)}</span>
                    <span class="pl-badge ${task.tier === 'Express' ? 'pl-badge--gold' : task.tier === 'Bulk' ? 'pl-badge--bulk' : ''}">${esc(task.tier)} · ${task.prep_minutes}m</span>
                  </div>
                  <div style="display:flex;align-items:center;gap:10px;margin:8px 0 12px">
                    <img src="${esc(dish?.photo_url || '/static/dishes/M101.jpg')}" alt="${esc(task.name)}" style="width:46px;height:34px;border-radius:7px;object-fit:cover;border:1px solid var(--line);flex:none" />
                    <div>
                      <strong style="display:block;font-size:.96rem">1× ${esc(task.name)}</strong>
                      <span class="muted" style="font-size:.76rem">Task #${esc(task.task_id)} · Order #${esc(task.order_id)} · ${esc(task.customer || '')}</span>
                    </div>
                  </div>
                  <button class="btn btn--primary btn--sm btn--block" data-act="task-ready" data-id="${esc(task.task_id)}">${icon('check', 14)} Mark Item Ready</button>
                </div>
              `;
            }).join('')
          : `<div class="pl-empty"><strong>Stations idle</strong><p class="muted" style="font-size:.82rem">Active food items appear here, strictly 1 per station.</p></div>`
        }
      </div>

      <div class="pl-card">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">
          <h3>Pickup Pass</h3><span class="pl-badge pl-badge--ok num">${ready.length}</span>
        </div>
        ${ready.length
          ? ready.map((o) => ticketHtml(o, c, `<button class="btn btn--sm btn--block" style="background:var(--ok-bg);color:#6ee7b7;border-color:rgba(56,178,122,.4)" data-act="ops-complete" data-id="${esc(o.order_id)}">Hand off & Complete</button>`)).join('')
          : `<div class="pl-empty"><strong>Pass is clear</strong><p class="muted" style="font-size:.82rem">Orders marked ready wait here for collection.</p></div>`
        }
      </div>
    </div>

    <div class="pl-card">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:14px">
        <h3>Live Order Ledger</h3>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <input class="pl-input" id="ops-order-search" style="width:200px" placeholder="Search # or guest" value="${esc(opsState.orderQuery)}" />
          <select class="pl-select" id="ops-order-status" style="width:140px">
            ${['All', 'Pending', 'Preparing', 'Ready', 'Completed', 'Cancelled'].map((st) => `<option ${opsState.orderFilter === st ? 'selected' : ''}>${st}</option>`).join('')}
          </select>
        </div>
      </div>
      <div class="pl-table-wrap">
        <table class="pl-table">
          <thead><tr><th>Order</th><th>Customer</th><th>Tier</th><th>Status</th><th>Station</th><th>Units</th><th class="right">Total</th></tr></thead>
          <tbody>
            ${filteredLedger.length
              ? filteredLedger.map((o) => `
                <tr>
                  <td><strong class="num">#${esc(o.order_id)}</strong></td>
                  <td>${esc(o.customer)}</td>
                  <td><span class="pl-badge ${o.tier === 'Express' ? 'pl-badge--gold' : o.tier === 'Bulk' ? 'pl-badge--bulk' : ''}">${esc(o.tier)}</span></td>
                  <td>${esc(o.status)}</td>
                  <td>${esc(o.station || '—')}</td>
                  <td class="num">${o.total_units}</td>
                  <td class="right"><strong>${money(o.total, c)}</strong></td>
                </tr>
              `).join('')
              : `<tr><td colspan="7" class="muted" style="text-align:center;padding:24px">No live orders yet — place one from the storefront or click Fire Rush!</td></tr>`
            }
          </tbody>
        </table>
      </div>
    </div>
  `;
}

function renderAnalytics(s) {
  const c = cur();
  const a = s.analytics || {};
  return `
    <div class="pl-ops-head">
      <div>
        <h1>Executive Analytics</h1>
        <p>Merged telemetry across 14-day sales ledger + real-time orders, powered by live recipe COGS.</p>
      </div>
    </div>

    <div class="pl-kpi-grid">
      <div class="pl-kpi"><small>Gross Margin</small><strong style="color:var(--ok)">${a.gross_margin_pct}%</strong><span>Across all billed items</span></div>
      <div class="pl-kpi"><small>Avg Daily Revenue</small><strong>${money(a.projected_daily_revenue, c)}</strong><span>Trailing 14-day pace</span></div>
      <div class="pl-kpi"><small>Avg Order Value</small><strong>${money(a.aov, c)}</strong><span>Per non-cancelled ticket</span></div>
      <div class="pl-kpi"><small>On-Time SLA</small><strong style="color:var(--ember-bright)">${a.on_time_sla_pct}%</strong><span>Avg ${a.avg_turnaround || 14.2} min</span></div>
    </div>

    <div class="pl-card" style="margin-bottom:18px">
      <h3 style="margin-bottom:14px">Revenue Trend & 3-Day Forecast</h3>
      ${areaRevenueChart(a.revenue_by_day || [], a.forecast || [], c)}
    </div>

    <div class="pl-ops-even">
      <div class="pl-card">
        <h3 style="margin-bottom:14px">Hourly Demand Curve</h3>
        ${hourlyBarChart(a.hourly_demand || [])}
      </div>
      <div class="pl-card">
        <h3 style="margin-bottom:14px">Service Tier Mix</h3>
        ${tierDonutChart(a.service_mix || [])}
      </div>
    </div>

    <div class="pl-ops-even">
      <div class="pl-card">
        <h3 style="margin-bottom:14px">Top Dishes by Revenue</h3>
        ${horizontalBars((a.popular_dishes || []).slice(0, 8), 'name', 'revenue', (v, r) => `${money(v, c)} (${r.units})`)}
      </div>
      <div class="pl-card">
        <h3 style="margin-bottom:14px">Revenue by Category</h3>
        ${horizontalBars(a.category_revenue || [], 'category', 'revenue', (v) => money(v, c))}
      </div>
    </div>

    <div class="pl-card">
      <h3 style="margin-bottom:14px">Dish Profitability & Gross Margin Matrix</h3>
      <div class="pl-table-wrap">
        <table class="pl-table">
          <thead><tr><th>Dish</th><th>Category</th><th class="right">Price</th><th class="right">Recipe Cost</th><th class="right">Margin</th><th class="right">Units</th><th class="right">Net Profit</th></tr></thead>
          <tbody>
            ${(a.margin_matrix || []).map((r) => `
              <tr>
                <td><strong>${esc(r.name)}</strong></td>
                <td>${esc(r.category)}</td>
                <td class="right">${money(r.price, c)}</td>
                <td class="right">${money(r.cost, c)}</td>
                <td class="right"><span class="pl-badge ${r.margin_pct >= 65 ? 'pl-badge--ok' : r.margin_pct >= 50 ? 'pl-badge--warn' : 'pl-badge--bad'}">${r.margin_pct}%</span></td>
                <td class="right">${r.units}</td>
                <td class="right"><strong style="color:var(--ember-bright)">${money(r.profit, c)}</strong></td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

function renderInventory(s) {
  const c = cur();
  const invEntries = Object.entries(s.inventory || {});
  const requests = s.restock_requests || [];
  const requestedSet = new Set(requests.map((r) => r.name));

  let outCount = 0, lowCount = 0, healthyCount = 0;
  const enriched = invEntries.map(([name, row]) => {
    const stock = Number(row.stock || 0);
    const minPar = Math.max(0.001, Number(row.minimum_stock || 0.1));
    const ratio = stock / minPar;
    const state = stock <= 0 ? 'out' : stock <= minPar ? 'low' : 'healthy';
    if (state === 'out') outCount++;
    else if (state === 'low') lowCount++;
    else healthyCount++;
    const pctPar = Math.round(ratio * 100);
    const fillPct = Math.min(100, Math.round((stock / (minPar * 3)) * 100));
    const usedIn = dishesUsingIngredient(s.menu, name);
    const group = classifyIngredient(name);
    return { name, row, stock, minPar, ratio, state, pctPar, fillPct, usedIn, group };
  });

  // Sort most urgent first
  const urgencyRank = { out: 0, low: 1, healthy: 2 };
  enriched.sort((a, b) => (urgencyRank[a.state] - urgencyRank[b.state]) || (a.ratio - b.ratio));

  const q = opsState.invSearch.trim().toLowerCase();
  const filtered = enriched.filter((it) => {
    if (opsState.invFilter !== 'all' && it.state !== opsState.invFilter) return false;
    if (opsState.invGroup !== 'All' && it.group !== opsState.invGroup) return false;
    if (q && !it.name.toLowerCase().includes(q) && !it.usedIn.join(' ').toLowerCase().includes(q)) return false;
    return true;
  });

  const groups = ['All', ...PANTRY_GROUPS.map((g) => g[0])];

  // Group filtered items for super fast chef scanning
  const bucketed = {};
  filtered.forEach((it) => {
    (bucketed[it.group] ||= []).push(it);
  });

  return `
    <div class="pl-ops-head">
      <div>
        <h1>Pantry & Inventory</h1>
        <p>Organized by kitchen zone · Sorted by urgency · Total valuation <strong style="color:var(--ember-bright)">${money(s.inventory_value, c)}</strong></p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <div class="pl-seg" style="width:146px">
          <button class="${opsState.invView === 'grid' ? 'is-active' : ''}" data-act="inv-view" data-val="grid">Cards</button>
          <button class="${opsState.invView === 'table' ? 'is-active' : ''}" data-act="inv-view" data-val="table">Table</button>
        </div>
        <button class="btn btn--primary btn--sm" data-act="open-add-ingredient">${icon('plus', 14)} Add item</button>
      </div>
    </div>

    <!-- 0.5-second visual scan strip -->
    <div class="pl-inv-stats">
      <button class="pl-inv-stat is-out ${opsState.invFilter === 'out' ? 'is-selected' : ''}" data-act="inv-filter" data-val="${opsState.invFilter === 'out' ? 'all' : 'out'}">
        <small>${outCount > 0 ? '<i class="pl-pulse-bad"></i>' : ''}Out of Stock</small>
        <strong>${outCount}</strong>
        <span>Dishes blocked now</span>
      </button>
      <button class="pl-inv-stat is-low ${opsState.invFilter === 'low' ? 'is-selected' : ''}" data-act="inv-filter" data-val="${opsState.invFilter === 'low' ? 'all' : 'low'}">
        <small>Low · Request Soon</small>
        <strong>${lowCount}</strong>
        <span>At or below min par</span>
      </button>
      <button class="pl-inv-stat is-ok ${opsState.invFilter === 'healthy' ? 'is-selected' : ''}" data-act="inv-filter" data-val="${opsState.invFilter === 'healthy' ? 'all' : 'healthy'}">
        <small>Healthy Par</small>
        <strong>${healthyCount}</strong>
        <span>Ready for full service</span>
      </button>
      <div class="pl-inv-stat is-req">
        <small>Open Chef Requests</small>
        <strong>${requests.length}</strong>
        <span>Waiting manager restock</span>
      </div>
    </div>

    <!-- Chef Restock Request Queue (visible whenever any request is open) -->
    ${requests.length ? `
      <div class="pl-card pl-req-queue" style="margin-bottom:20px">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
          <h3 style="display:flex;align-items:center;gap:8px">${icon('bell', 18)} Open Restock Requests <span class="pl-badge pl-badge--warn">${requests.length}</span></h3>
        </div>
        <div class="pl-req-list">
          ${requests.map((r) => `
            <div class="pl-req-item ${r.urgency === 'Urgent' ? 'is-urgent' : ''}">
              <div>
                <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                  <strong>${esc(r.name)}</strong>
                  <span class="pl-badge ${r.urgency === 'Urgent' ? 'pl-badge--bad' : 'pl-badge--ember'}">${esc(r.urgency)}</span>
                  <span class="num" style="color:var(--ember-bright);font-weight:700">+${r.quantity} ${esc(r.unit)}</span>
                </div>
                <span class="muted" style="font-size:.78rem">Requested by ${esc(r.requested_by)}${r.note ? ` · “${esc(r.note)}”` : ''}</span>
              </div>
              <div style="display:flex;gap:8px;flex-wrap:wrap">
                <button class="btn btn--primary btn--sm" data-act="fulfill-request" data-id="${esc(r.id)}">${icon('check', 14)} Fulfill & Add</button>
                <button class="btn btn--sm" data-act="dismiss-request" data-id="${esc(r.id)}">Dismiss</button>
              </div>
            </div>
          `).join('')}
        </div>
      </div>
    ` : ''}

    <!-- Search + Pantry Zone Chips -->
    <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:18px">
      <div class="pl-chips">
        ${groups.map((g) => `<button class="pl-chip ${opsState.invGroup === g ? 'is-active' : ''}" data-act="inv-group" data-val="${esc(g)}">${esc(g)}</button>`).join('')}
      </div>
      <div class="pl-search-wrap" style="flex:0 1 260px;min-width:200px">
        ${icon('search', 15)}
        <input class="pl-search" id="ops-inv-search" type="search" placeholder="Find ingredient or dish…" value="${esc(opsState.invSearch)}" />
      </div>
    </div>

    ${filtered.length === 0 ? `<div class="pl-empty"><strong>No matching ingredients</strong><p class="muted">Clear filters to see the full pantry.</p></div>` : ''}

    ${opsState.invView === 'table' && filtered.length ? `
      <div class="pl-table-wrap">
        <table class="pl-table">
          <thead><tr><th>Ingredient</th><th>Zone</th><th>Level</th><th class="right">On Hand</th><th class="right">Min Par</th><th class="right">Status</th><th class="right">Actions</th></tr></thead>
          <tbody>
            ${filtered.map((it) => `
              <tr>
                <td><strong>${esc(it.name)}</strong><div class="muted" style="font-size:.73rem">${it.usedIn.length ? esc(it.usedIn.slice(0, 2).join(', ')) : 'Reserve'}</div></td>
                <td><span class="pl-badge">${esc(it.group)}</span></td>
                <td style="width:130px"><div class="pl-gauge-track"><div class="pl-gauge-fill ${it.state === 'out' ? 'is-bad' : it.state === 'low' ? '' : 'is-ok'}" style="width:${it.fillPct}%"></div></div></td>
                <td class="right num"><strong>${it.stock}</strong> ${esc(it.row.unit)}</td>
                <td class="right num muted">${it.minPar} ${esc(it.row.unit)}</td>
                <td class="right"><span class="pl-badge ${it.state === 'out' ? 'pl-badge--bad' : it.state === 'low' ? 'pl-badge--warn' : 'pl-badge--ok'}">${it.state === 'out' ? 'Out' : it.state === 'low' ? 'Low' : 'Healthy'}</span></td>
                <td class="right" style="white-space:nowrap">
                  <button class="btn btn--sm" data-act="open-req-restock" data-name="${esc(it.name)}" data-unit="${esc(it.row.unit)}" data-qty="${it.row.unit === 'pcs' ? 15 : 3}">${requestedSet.has(it.name) ? 'Requested' : 'Request'}</button>
                  <button class="btn btn--sm" data-act="restock" data-name="${esc(it.name)}" data-qty="${it.row.unit === 'pcs' ? 10 : 2}">+${it.row.unit === 'pcs' ? 10 : 2}</button>
                </td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      </div>
    ` : Object.entries(bucketed).map(([zone, items]) => `
      <div style="margin-bottom:26px">
        <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:12px">
          <h3 style="font-size:1.05rem;font-weight:800;display:flex;align-items:center;gap:8px">${esc(zone)} <span class="muted num" style="font-size:.82rem;font-weight:500">(${items.length})</span></h3>
        </div>
        <div class="pl-inv-grid">
          ${items.map((it) => {
            const qAdd = it.row.unit === 'pcs' ? 10 : 2;
            const reqQty = it.row.unit === 'pcs' ? 15 : 3;
            const isReq = requestedSet.has(it.name);
            return `
              <article class="pl-inv-card is-${it.state}">
                <div class="pl-inv-card-top">
                  <div>
                    <strong>${esc(it.name)}</strong>
                    <span class="muted" style="font-size:.76rem;display:block">${it.usedIn.length ? `In: ${esc(it.usedIn.slice(0, 2).join(', '))}${it.usedIn.length > 2 ? ` +${it.usedIn.length - 2}` : ''}` : 'Pantry reserve'}</span>
                  </div>
                  <span class="pl-badge ${it.state === 'out' ? 'pl-badge--bad' : it.state === 'low' ? 'pl-badge--warn' : 'pl-badge--ok'}">
                    ${it.state === 'out' ? 'OUT' : it.state === 'low' ? 'LOW' : 'OK'}
                  </span>
                </div>

                <div class="pl-inv-measure">
                  <span class="pl-inv-big num">${it.stock} <small>${esc(it.row.unit)}</small></span>
                  <span class="muted num" style="font-size:.76rem">Min ${it.minPar} · <strong>${it.pctPar}%</strong> par</span>
                </div>

                <div class="pl-gauge-track" style="height:10px;margin:8px 0 12px">
                  <div class="pl-gauge-fill ${it.state === 'out' ? 'is-bad' : it.state === 'low' ? '' : 'is-ok'}" style="width:${Math.max(it.stock > 0 ? 4 : 0, it.fillPct)}%"></div>
                </div>

                <div class="pl-inv-actions">
                  <button class="btn btn--sm ${it.state !== 'healthy' && !isReq ? 'btn--primary' : ''}" data-act="open-req-restock" data-name="${esc(it.name)}" data-unit="${esc(it.row.unit)}" data-qty="${reqQty}" style="flex:1">
                    ${isReq ? `${icon('check', 13)} Requested` : `${icon('bell', 13)} Ask Restock`}
                  </button>
                  <button class="btn btn--sm" data-act="restock" data-name="${esc(it.name)}" data-qty="${qAdd}" title="Instant add">+${qAdd}</button>
                </div>
              </article>
            `;
          }).join('')}
        </div>
      </div>
    `).join('')}
  `;
}

function renderMenuStudio(s) {
  const c = cur();
  const dishes = Object.values(s.menu || {});
  return `
    <div class="pl-ops-head">
      <div>
        <h1>Menu & Recipe Studio</h1>
        <p>Live food-cost margins, portion capacity from current inventory, and instant photo uploads.</p>
      </div>
    </div>

    <div class="pl-dish-grid">
      ${dishes.map((d) => `
        <div class="pl-dish-card" style="cursor:default">
          <div class="pl-dish-img-wrap">
            <img src="${esc(d.photo_url || '/static/dishes/M101.jpg')}" alt="${esc(d.name)}" />
            <div class="pl-dish-img-fade"></div>
            <div class="pl-dish-badges">
              <span class="pl-badge">${esc(d.id)} · ${esc(d.category)}</span>
              <span class="pl-badge ${d.margin_percent >= 65 ? 'pl-badge--ok' : 'pl-badge--warn'}">${d.margin_percent}% margin</span>
            </div>
          </div>
          <div class="pl-dish-body">
            <div class="pl-dish-top">
              <strong class="pl-dish-title">${esc(d.name)}</strong>
              <span class="pl-dish-price">${money(d.price, c)}</span>
            </div>
            <div class="pl-dish-meta" style="padding-top:2px">
              <span>Cost ${money(d.food_cost, c)}</span>
              <span>· ${d.portions_available} portions left</span>
              <span>· ${d.prep_time}m prep</span>
            </div>
            <div class="pl-dish-foot">
              <label class="btn btn--sm" style="cursor:pointer">
                ${icon('upload', 14)} Replace photo
                <input type="file" accept="image/*" hidden data-act="upload-photo" data-id="${esc(d.id)}" />
              </label>
              <span class="pl-badge ${d.available ? 'pl-badge--ok' : 'pl-badge--bad'}">${d.available ? 'Live' : 'Stock short'}</span>
            </div>
          </div>
        </div>
      `).join('')}
    </div>
  `;
}

function currentTaskStepInfo(s, task) {
  const dishId = task.item_id || 'M101';
  const steps = getDishSteps(s, dishId);
  const totalSec = steps.reduce((acc, st) => acc + Number(st.seconds || 14), 0);
  const taskId = String(task.task_id || '');
  if (!(taskId in opsState.taskStartTicks)) {
    opsState.taskStartTicks[taskId] = opsState.tick;
  }

  const override = opsState.stepOverrides[taskId];
  let stepIdx = 0;
  let pct = 0;
  let done = false;

  if (typeof override === 'number') {
    stepIdx = Math.max(0, Math.min(steps.length - 1, override));
    const priorSec = steps.slice(0, stepIdx).reduce((acc, st) => acc + Number(st.seconds || 14), 0);
    const curSec = Number(steps[stepIdx].seconds || 14);
    const elapsedSinceOverride = Math.max(0, opsState.tick - (opsState.taskStartTicks[taskId] ?? opsState.tick));
    const cursor = priorSec + elapsedSinceOverride;
    if (cursor >= totalSec) {
      done = true;
      stepIdx = steps.length - 1;
      pct = 100;
    } else if (cursor >= priorSec + curSec) {
      // Advance naturally through remaining steps without looping
      let acc = 0;
      for (let i = 0; i < steps.length; i++) {
        const dur = Number(steps[i].seconds || 14);
        if (cursor < acc + dur) {
          stepIdx = i;
          pct = Math.round((cursor / totalSec) * 100);
          break;
        }
        acc += dur;
      }
    } else {
      pct = Math.round((cursor / totalSec) * 100);
    }
  } else {
    const cursor = Math.max(0, opsState.tick - opsState.taskStartTicks[taskId]);
    if (cursor >= totalSec) {
      done = true;
      stepIdx = steps.length - 1;
      pct = 100;
    } else {
      let acc = 0;
      for (let i = 0; i < steps.length; i++) {
        const dur = Number(steps[i].seconds || 14);
        if (cursor < acc + dur) {
          stepIdx = i;
          pct = Math.round((cursor / totalSec) * 100);
          break;
        }
        acc += dur;
      }
    }
  }
  return {
    firstDishId: dishId,
    steps,
    stepIdx,
    activeStep: steps[stepIdx],
    pct: done ? 100 : Math.max(8, Math.min(99, pct)),
    done,
  };
}

export function patchStationsLive() {
  const s = opsState.data;
  if (!s) return;
  const stationEntries = Object.entries(s.stations || {});

  const tickerEl = document.querySelector('.pl-ticker-scroll');
  if (tickerEl) {
    const msgs = stationEntries.map(([name, info]) => {
      const task = s.active_item_by_station?.[name];
      const chef = info.chef || name;
      if (task) {
        const stepData = currentTaskStepInfo(s, task);
        return stepData.done
          ? `${chef}: Ready to pass (${task.name} · #${task.order_id})`
          : `${chef}: ${stepData.activeStep.title} (${task.name} · #${task.order_id})`;
      }
      return `${chef}: Idle — ready for orders`;
    });
    tickerEl.innerHTML = msgs.map((msg) => `<span>${esc(msg)}</span>`).join('<i class="pl-ticker-dot">•</i>');
  }

  stationEntries.forEach(([name]) => {
    const task = s.active_item_by_station?.[name];
    if (!task) return;
    const bayEl = document.querySelector(`.pl-bay[data-station="${CSS.escape(name)}"]`);
    if (!bayEl) return;

    const primaryInfo = currentTaskStepInfo(s, task);
    const sceneAction = primaryInfo.activeStep.action;
    const stageEl = bayEl.querySelector('.pl-bay-stage-svg');
    if (stageEl && stageEl.dataset.action !== sceneAction) {
      stageEl.dataset.action = sceneAction;
      stageEl.innerHTML = stationSceneSvg(sceneAction, true);
    }

    const techBadge = bayEl.querySelector('.pl-bay-tech');
    if (techBadge) techBadge.textContent = actionLabel(sceneAction);

    const capEl = bayEl.querySelector('.pl-stage-caption');
    if (capEl) {
      capEl.innerHTML = primaryInfo.done
        ? `<span class="pl-dot-live" style="background:var(--ok)"></span> <strong>All ${primaryInfo.steps.length} steps complete</strong> — Press Item Ready to serve!`
        : `<span class="pl-dot-live" style="background:var(--ember-bright)"></span> <strong>Step ${primaryInfo.stepIdx + 1}/${primaryInfo.steps.length}: ${esc(primaryInfo.activeStep.title)}</strong> — ${esc(primaryInfo.activeStep.detail)}`;
    }

    const tEl = bayEl.querySelector(`.pl-bay-ticket[data-order="${CSS.escape(String(task.task_id))}"]`);
    if (!tEl) return;
    tEl.querySelectorAll('.pl-step-pill').forEach((pill, idx) => {
      const pillDone = primaryInfo.done || idx < primaryInfo.stepIdx;
      pill.classList.toggle('is-done', pillDone);
      pill.classList.toggle('is-active', !primaryInfo.done && idx === primaryInfo.stepIdx);
      const numEl = pill.querySelector('.num');
      if (numEl) numEl.textContent = pillDone ? '✓' : String(idx + 1);
    });
    const barFill = tEl.querySelector('.pl-prep-bar i');
    if (barFill) {
      barFill.style.width = `${primaryInfo.pct}%`;
      barFill.style.background = primaryInfo.done ? 'var(--ok)' : '';
    }
    const nextBtn = tEl.querySelector('.pl-next-step-btn');
    const onFinal = primaryInfo.done || primaryInfo.stepIdx === primaryInfo.steps.length - 1;
    if (nextBtn) {
      nextBtn.hidden = onFinal;
      if (!onFinal) {
        nextBtn.dataset.step = String(primaryInfo.stepIdx + 1);
        nextBtn.textContent = `Next: ${primaryInfo.steps[primaryInfo.stepIdx + 1].title} →`;
      }
    }
    const readyBtn = tEl.querySelector('.pl-ready-step-btn');
    if (readyBtn) readyBtn.style.flex = onFinal ? '1' : '0 0 auto';
  });
}

function renderStations(s) {
  const limit = Number(s.settings?.bottleneck_minutes || 20);
  const stationEntries = Object.entries(s.stations || {});
  const totalLoad = stationEntries.reduce((acc, [n]) => acc + Number(s.workloads?.[n] || 0), 0);
  const activeCount = stationEntries.filter(([n]) => Boolean(s.active_item_by_station?.[n])).length;
  const totalQueuedItems = stationEntries.reduce((acc, [n]) => acc + (s.station_queues?.[n] || []).length, 0);
  const floorPct = stationEntries.length ? Math.round((totalLoad / (stationEntries.length * Math.max(1, limit))) * 100) : 0;

  const liveChatter = stationEntries.map(([name, info]) => {
    const task = s.active_item_by_station?.[name];
    const chef = info.chef || name;
    if (task) {
      const stepData = currentTaskStepInfo(s, task);
      return stepData.done
        ? `${chef}: Ready to pass (${task.name} · #${task.order_id})`
        : `${chef}: ${stepData.activeStep.title} (${task.name} · #${task.order_id})`;
    }
    return `${chef}: Idle — ready for orders`;
  });

  return `
    <div class="pl-ops-head">
      <div>
        <h1>Live Kitchen Floor</h1>
        <p><span class="pl-dot-live" style="margin-right:6px"></span>Strictly <strong>1 food item</strong> per workstation · Multi-item orders split automatically across counters.</p>
      </div>
      <div style="display:flex;gap:10px;flex-wrap:wrap">
        <button class="btn btn--gold btn--sm" data-act="ops-simulate-ten">${icon('zap', 15)} Fire 10 Orders</button>
        <button class="btn btn--sm" data-act="ops-simulate-rush">Fire 4 Orders</button>
        <button class="btn btn--primary btn--sm" data-act="open-add-station">${icon('plus', 14)} Add workstation</button>
      </div>
    </div>

    <div class="pl-floor-ticker" aria-live="polite">
      <span class="pl-badge pl-badge--ember"><i class="pl-dot-live" style="background:currentColor"></i> LIVE PASS</span>
      <div class="pl-ticker-scroll">
        ${liveChatter.map((msg) => `<span>${esc(msg)}</span>`).join('<i class="pl-ticker-dot">•</i>')}
      </div>
    </div>

    <div class="pl-kpi-grid">
      <div class="pl-kpi"><small>Chefs Cooking Now</small><strong style="color:${activeCount ? 'var(--ember-bright)' : 'var(--ok)'}">${activeCount} / ${stationEntries.length}</strong><span>1 food item per active bay</span></div>
      <div class="pl-kpi"><small>Items on the Fire</small><strong>${activeCount}</strong><span>Live individual prep tasks</span></div>
      <div class="pl-kpi"><small>Floor Load</small><strong>${Math.min(100, floorPct)}%</strong><span>${totalLoad} min total (active + queued)</span></div>
      <div class="pl-kpi"><small>Items Queued</small><strong>${totalQueuedItems} / ${stationEntries.length * Number(s.max_queue_per_station || 10)}</strong><span>Express → Bulk → Standard</span></div>
    </div>

    <div class="pl-floor-grid">
      ${stationEntries.map(([name, info]) => {
        const load = Number(s.workloads?.[name] || 0);
        const task = s.active_item_by_station?.[name] || null;
        const stationQ = s.station_queues?.[name] || [];
        const maxQ = Number(s.max_queue_per_station || 10);
        const queuedMins = stationQ.reduce((sum, qo) => sum + Number(qo.prep_minutes || 0), 0);
        const isFiring = Boolean(task);
        const isOver = load > limit;
        const statusLabel = isOver ? 'BUSY LOAD' : isFiring ? 'COOKING 1 ITEM' : 'IDLE / READY';
        const statusCls = isOver ? 'pl-badge--bad' : isFiring ? 'pl-badge--ember' : 'pl-badge--ok';
        const primaryInfo = task ? currentTaskStepInfo(s, task) : null;
        const sceneAction = primaryInfo ? primaryInfo.activeStep.action : 'idle';
        const techLabel = primaryInfo ? actionLabel(primaryInfo.activeStep.action) : 'Empty · Ready';
        const dishObj = task ? s.menu?.[task.item_id] : null;
        const onFinal = primaryInfo ? (primaryInfo.done || primaryInfo.stepIdx === primaryInfo.steps.length - 1) : false;

        return `
          <article class="pl-bay ${isFiring ? 'is-firing' : 'is-idle'} ${isOver ? 'is-over' : ''}" data-station="${esc(name)}">
            <div class="pl-bay-top">
              <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                <span class="pl-badge ${statusCls}">${isFiring ? '<i class="pl-dot-live" style="background:currentColor"></i>' : ''}${statusLabel}</span>
                <span class="pl-badge pl-bay-tech">${esc(techLabel)}</span>
              </div>
              <button class="btn btn--danger btn--sm" data-act="delete-station" data-name="${esc(name)}" title="Remove station">${icon('trash', 14)}</button>
            </div>

            <div class="pl-bay-stage">
              <div class="pl-bay-stage-svg" data-action="${esc(sceneAction)}">${stationSceneSvg(sceneAction, isFiring)}</div>
              <div class="pl-stage-caption">
                ${primaryInfo
                  ? primaryInfo.done
                    ? `<span class="pl-dot-live" style="background:var(--ok)"></span> <strong>All ${primaryInfo.steps.length} steps complete</strong> — Press Item Ready to serve!`
                    : `<span class="pl-dot-live" style="background:var(--ember-bright)"></span> <strong>Step ${primaryInfo.stepIdx + 1}/${primaryInfo.steps.length}: ${esc(primaryInfo.activeStep.title)}</strong> — ${esc(primaryInfo.activeStep.detail)}`
                  : `<span class="muted">${esc(standbyNote(info.specialty || ''))}</span>`
                }
              </div>
            </div>

            <div class="pl-bay-meta">
              <div>
                <h3 style="font-size:1.22rem;font-weight:800">${esc(name)}</h3>
                <span class="muted" style="font-size:.83rem">Lead: <strong style="color:var(--ink)">${esc(info.chef || 'Chef on duty')}</strong> · <span class="num">${load}m total</span></span>
              </div>
              ${capacityRingSvg(load, limit)}
            </div>

            <div class="pl-bay-tickets">
              ${task ? `
                <div class="pl-bay-ticket ${task.tier === 'Express' ? 'is-express' : ''}" data-order="${esc(task.task_id)}">
                  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px">
                    <span style="display:flex;align-items:center;gap:9px;min-width:0">
                      <img src="${esc(dishObj?.photo_url || '/static/dishes/M101.jpg')}" alt="${esc(task.name)}" style="width:44px;height:33px;border-radius:7px;object-fit:cover;border:1px solid var(--line);flex:none" />
                      <span style="min-width:0">
                        <strong style="display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">1× ${esc(task.name)}</strong>
                        <small class="muted" style="display:block;font-size:.73rem">Task #${esc(task.task_id)} · Order #${esc(task.order_id)} · ${esc(task.customer || '')} · ${task.prep_minutes}m</small>
                      </span>
                    </span>
                    <span class="pl-badge ${task.tier === 'Express' ? 'pl-badge--gold' : task.tier === 'Bulk' ? 'pl-badge--bulk' : ''}">${esc(task.tier || 'Standard')}</span>
                  </div>

                  <div class="pl-step-rail">
                    ${primaryInfo.steps.map((st, idx) => {
                      const pillDone = primaryInfo.done || idx < primaryInfo.stepIdx;
                      return `
                      <button class="pl-step-pill ${pillDone ? 'is-done' : idx === primaryInfo.stepIdx ? 'is-active' : ''}" data-act="set-step" data-id="${esc(task.task_id)}" data-step="${idx}" title="${esc(st.detail)}">
                        <span class="num">${pillDone ? '✓' : idx + 1}</span>
                        <span>${esc(st.title)}</span>
                      </button>
                    `;
                    }).join('')}
                  </div>

                  <div class="pl-prep-bar" style="margin:10px 0 11px"><i style="width:${primaryInfo.pct}%${primaryInfo.done ? ';background:var(--ok)' : ''}"></i></div>
                  <div style="display:flex;gap:8px">
                    <button class="btn btn--sm pl-next-step-btn" style="flex:1" data-act="set-step" data-id="${esc(task.task_id)}" data-step="${Math.min(primaryInfo.steps.length - 1, primaryInfo.stepIdx + 1)}" ${onFinal ? 'hidden' : ''}>Next: ${esc(primaryInfo.steps[Math.min(primaryInfo.steps.length - 1, primaryInfo.stepIdx + 1)].title)} →</button>
                    <button class="btn btn--primary btn--sm pl-ready-step-btn" style="flex:${onFinal ? '1' : '0 0 auto'}" data-act="task-ready" data-id="${esc(task.task_id)}">${icon('check', 14)} ${onFinal ? 'Item Ready → Next' : 'Item Ready'}</button>
                  </div>
                </div>
              ` : `
                <div class="pl-bay-standby">
                  <span>Station sanitized & free — next food item auto-routes here.</span>
                </div>
              `}
            </div>

            <!-- Individual Station Priority Item Queue -->
            <div class="pl-st-queue">
              <div class="pl-st-queue-head">
                <span>Item Queue <span class="muted">(${queuedMins}m queued)</span></span>
                <span class="pl-badge ${stationQ.length >= maxQ ? 'pl-badge--bad' : stationQ.length >= maxQ - 2 ? 'pl-badge--warn' : ''} num">${stationQ.length} / ${maxQ}</span>
              </div>
              ${stationQ.length ? stationQ.map((qt, qi) => `
                <div class="pl-st-q-item ${qt.tier === 'Express' ? 'is-express' : qt.tier === 'Bulk' ? 'is-bulk' : ''}">
                  <span class="pl-st-q-pos">${qi === 0 ? 'NEXT' : `#${qi + 1}`}</span>
                  <div class="pl-st-q-body">
                    <strong>1× ${esc(qt.name)}</strong>
                    <span class="muted">Task #${esc(qt.task_id)} · Order #${esc(qt.order_id)} · ${esc(qt.customer || '')}</span>
                  </div>
                  <span class="pl-badge ${qt.tier === 'Express' ? 'pl-badge--gold' : qt.tier === 'Bulk' ? 'pl-badge--bulk' : ''} num">${esc(qt.tier)} · ${qt.prep_minutes}m</span>
                </div>
              `).join('') : `<div class="muted" style="font-size:.76rem;padding:6px 2px">${
                totalQueuedItems > 0
                  ? `This queue is empty · ${totalQueuedItems} item(s) waiting on other stations (auto-pulls next when done).`
                  : isFiring
                    ? 'Kitchen queue is empty — this station will go idle when done.'
                    : 'No food items waiting behind this station.'
              }</div>`}
            </div>
          </article>
        `;
      }).join('')}
    </div>
  `;
}

function renderSettings(s) {
  const st = s.settings || {};
  return `
    <div class="pl-ops-head">
      <div>
        <h1>Kitchen OS Settings</h1>
        <p>Changes persist instantly to <code>data/settings.json</code> and apply to every new order.</p>
      </div>
    </div>

    <div class="pl-card" style="max-width:560px">
      <div class="pl-field"><label>GST / Tax (%)</label><input class="pl-input" type="number" step="0.5" id="set-gst" value="${st.gst_percent ?? 5}" /></div>
      <div class="pl-field"><label>Express Priority 1 Surcharge (%)</label><input class="pl-input" type="number" step="1" id="set-express" value="${st.express_surcharge_percent ?? 10}" /></div>
      <div class="pl-field"><label>Auto-Bulk Threshold (items)</label><input class="pl-input" type="number" step="1" id="set-bulk" value="${st.bulk_order_threshold ?? 8}" /></div>
      <div class="pl-field"><label>Station Overload SLA (minutes)</label><input class="pl-input" type="number" step="1" id="set-sla" value="${st.bottleneck_minutes ?? 20}" /></div>
      <div class="pl-field"><label>Currency Symbol</label><input class="pl-input" id="set-cur" value="${esc(st.currency_symbol || '₹')}" /></div>
      <div style="display:flex;gap:10px;margin-top:18px;flex-wrap:wrap">
        <button class="btn btn--primary" data-act="save-settings">Save configuration</button>
        <button class="btn btn--danger" data-act="ops-reset-demo">Reset demo data</button>
      </div>
    </div>
  `;
}
