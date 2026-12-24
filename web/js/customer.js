/* Passline Customer Storefront, Customizer Drawer, Cart Checkout, & Live Order Tracker. */

import { api, esc, money } from './api.js';
import { icon } from './icons.js';

export const customerState = {
  filterCat: 'All',
  filterMode: 'all', // all | veg | nonveg | chef | spicy | fast
  search: '',
  selectedAddons: {}, // dishId -> Set(addonId)
  spiceChoice: {}, // dishId -> string
  dishNotes: {}, // dishId -> string
  simQueue: [
    { id: '1041', label: 'Aarav · Paneer Tikka Wrap', tier: 'Standard', eta: 11 },
    { id: '1042', label: 'Design Team · 9 Items', tier: 'Bulk', eta: 18 },
    { id: '1043', label: 'Meera · Butter Chicken Bowl', tier: 'Standard', eta: 22 },
  ],
  checkout: {
    customer_name: localStorage.getItem('pl_guest_name') || '',
    service: 'Standard',
    fulfillment: 'Pickup',
    scheduled_for: 'ASAP',
    notes: '',
    promo_code: '',
    promo_discount: 0,
    promo_message: '',
    tip_pct: 0,
  },
  trackId: localStorage.getItem('pl_last_order') || '',
  trackData: null,
  trackRating: 5,
};

function currency(ctx) {
  return ctx.boot?.settings?.currency_symbol || '₹';
}

function dietDot(diet) {
  if (!diet) return '';
  const cls = diet === 'Non-veg' ? 'pl-diet-dot pl-diet-dot--nonveg' : 'pl-diet-dot';
  return `<span class="${cls}" title="${esc(diet)}" aria-label="${esc(diet)}"><i></i></span>`;
}

function spicePips(level) {
  if (!level) return '';
  return `<span class="pl-spice" title="Spice level ${level}/3">${icon('flame', 12).repeat(Math.min(3, level))}</span>`;
}

function filteredDishes(ctx) {
  const dishes = Object.values(ctx.boot.menu || {});
  const q = customerState.search.trim().toLowerCase();
  return dishes.filter((d) => {
    if (customerState.filterCat !== 'All' && d.category !== customerState.filterCat) return false;
    if (customerState.filterMode === 'veg' && d.diet !== 'Veg' && d.diet !== 'Vegan') return false;
    if (customerState.filterMode === 'nonveg' && d.diet !== 'Non-veg') return false;
    if (customerState.filterMode === 'chef' && !/chef|signature|bestseller/i.test(d.meta?.badge || '')) return false;
    if (customerState.filterMode === 'spicy' && (d.meta?.spice || 0) < 2) return false;
    if (customerState.filterMode === 'fast' && Number(d.prep_time || 99) > 7) return false;
    if (q) {
      const hay = `${d.name} ${d.description} ${d.category} ${d.meta?.badge || ''} ${Object.keys(d.recipe || {}).join(' ')}`.toLowerCase();
      if (!q.split(/\s+/).every((w) => hay.includes(w))) return false;
    }
    return true;
  });
}

function dishCardHtml(d, ctx) {
  const cur = currency(ctx);
  const qty = Number(ctx.cart[d.id] || 0);
  const badgeLeft = d.meta?.badge
    ? `<span class="pl-badge pl-badge--ember">${esc(d.meta.badge)}</span>`
    : '<span></span>';
  let badgeRight = '';
  if (!d.available) badgeRight = `<span class="pl-badge pl-badge--bad">Sold out</span>`;
  else if (d.portions_available > 0 && d.portions_available <= 6)
    badgeRight = `<span class="pl-badge pl-badge--warn">Only ${d.portions_available} left</span>`;

  const customizeBtn = `<button class="btn btn--sm pl-customize-btn" data-stop data-act="customize-dish" data-id="${esc(d.id)}" ${d.available ? '' : 'disabled'}>${icon('sliders', 13)} Customize</button>`;
  const primaryAction = !d.available
    ? `<button class="btn btn--sm" disabled>Sold out</button>`
    : qty > 0
      ? `<div class="pl-stepper" data-stop>
           <button data-act="cart-dec" data-id="${esc(d.id)}" aria-label="Decrease">−</button>
           <span>${qty}</span>
           <button data-act="cart-inc" data-id="${esc(d.id)}" aria-label="Increase">+</button>
         </div>`
      : `<button class="btn btn--primary btn--sm" data-stop data-act="cart-inc" data-id="${esc(d.id)}">${icon('plus', 14)} Add</button>`;

  const m = d.meta || {};
  return `
    <article class="pl-dish-card ${d.available ? '' : 'is-off'}" data-act="open-dish" data-id="${esc(d.id)}">
      <div class="pl-dish-img-wrap">
        <img src="${esc(d.photo_url || '/static/dishes/M101.jpg')}" alt="${esc(d.name)}" loading="lazy" />
        <div class="pl-dish-img-fade"></div>
        <div class="pl-dish-badges">${badgeLeft}${badgeRight}</div>
      </div>
      <div class="pl-dish-body">
        <div class="pl-dish-top">
          <div class="pl-dish-title">${dietDot(d.diet)}<span>${esc(d.name)}</span></div>
          <div class="pl-dish-price">${money(d.price, cur)}</div>
        </div>
        <p class="pl-dish-desc">${esc(d.description || '')}</p>
        <div class="pl-dish-meta">
          <span><span class="pl-star">${icon('star', 13)}</span> <strong>${m.rating || 4.8}</strong> <span class="muted">(${m.review_count || 120})</span></span>
          <span>${icon('clock', 13)} ${d.prep_time} min</span>
          ${spicePips(m.spice || 0)}
          ${m.calories ? `<span class="pl-macros-mini">· ${m.calories} kcal · ${m.protein}g P</span>` : ''}
        </div>
        <div class="pl-dish-foot" style="gap:8px">
          ${customizeBtn}
          ${primaryAction}
        </div>
      </div>
    </article>
  `;
}

export function renderMenuView(ctx) {
  const b = ctx.boot;
  const cur = currency(ctx);
  const met = b.metrics || {};
  const list = filteredDishes(ctx);
  const cats = ['All', ...(b.categories || [])];

  const heroHtml = `
    <section class="pl-hero">
      <img class="pl-hero-bg" src="${esc(b.hero?.image || '/static/hero.jpg')}" alt="Passline open-fire kitchen pass" />
      <div class="pl-hero-scrim"></div>
      <div class="pl-hero-inner">
        <div class="pl-hero-content">
          <div class="pl-hero-pill">
            <span class="pl-dot-live"></span>
            <span>${met.active_stations || 4} stations live · Est. dispatch ~${met.est_dispatch_minutes || 6} min · Express open</span>
          </div>
          <h1>Fire-crafted.<br/><em>Dispatched in order.</em></h1>
          <p>
            Every dish is seared to order on live hearth, wok, and stone oven — routed automatically through our real-time priority queue straight to the pass counter.
          </p>
          <div class="pl-hero-actions">
            <a class="btn btn--primary btn--lg" href="#menu-grid">Explore the menu ${icon('arrow-right', 17)}</a>
            <button class="btn btn--lg" data-route="track">${icon('clock', 17)} Track order</button>
            <button class="btn btn--lg" data-route="ops">${icon('layers', 17)} Open Kitchen OS</button>
          </div>
        </div>
      </div>
    </section>

    <div class="pl-telemetry-bar">
      <div class="pl-telemetry-inner">
        <div class="pl-tele-item"><strong>${met.available_dishes ?? 12} / ${met.total_dishes ?? 12}</strong><span>Dishes live right now</span></div>
        <div class="pl-tele-item"><strong>${met.avg_turnaround ? `${met.avg_turnaround} min` : '14.2 min'}</strong><span>Average placed-to-pass</span></div>
        <div class="pl-tele-item"><strong>${met.queue_depth || 0} waiting · ${met.cooking_now || 0} firing</strong><span>Live kitchen pipeline</span></div>
        <div class="pl-tele-item"><strong>${met.avg_rating || 4.88} ★</strong><span>Across ${met.total_fulfilled || 100}+ fulfilled orders</span></div>
      </div>
    </div>
  `;

  const filterBar = `
    <div class="pl-filter-bar" id="menu-grid">
      <div class="pl-container pl-filter-row">
        <div class="pl-chips" role="tablist" aria-label="Categories">
          ${cats.map((c) => `<button class="pl-chip ${customerState.filterCat === c ? 'is-active' : ''}" data-act="set-cat" data-val="${esc(c)}">${esc(c)}</button>`).join('')}
        </div>
        <div class="pl-search-wrap">
          ${icon('search', 16)}
          <input class="pl-search" id="menu-search-input" type="search" placeholder="Search dishes, ingredients…" value="${esc(customerState.search)}" />
        </div>
      </div>
      <div class="pl-container" style="margin-top:7px">
        <div class="pl-chips">
          ${[
            ['all', 'All dishes'],
            ['veg', 'Veg only'],
            ['nonveg', 'Non-veg'],
            ['chef', "Chef's signatures"],
            ['spicy', 'Fiery & spiced'],
            ['fast', 'Under 7 min'],
          ].map(([k, lbl]) => `<button class="pl-chip pl-chip--ember ${customerState.filterMode === k ? 'is-active' : ''}" data-act="set-mode" data-val="${k}">${lbl}</button>`).join('')}
        </div>
      </div>
    </div>
  `;

  const menuSection = `
    <section class="pl-section pl-section--tight">
      <div class="pl-container">
        <div class="pl-sec-head">
          <div>
            <span class="pl-sec-kicker">The Pass Menu</span>
            <h2>${customerState.filterCat === 'All' ? 'Cooked to order, right now' : esc(customerState.filterCat)}</h2>
          </div>
          <span class="muted num">${list.length} dish${list.length !== 1 ? 'es' : ''} shown</span>
        </div>
        ${list.length
          ? `<div class="pl-dish-grid">${list.map((d) => dishCardHtml(d, ctx)).join('')}</div>`
          : `<div class="pl-empty">${icon('search', 30)}<strong>No dishes match those filters</strong><p class="muted">Clear filters to browse the full Passline menu.</p><button class="btn btn--sm" data-act="clear-filters" style="margin-top:10px">Clear filters</button></div>`
        }
      </div>
    </section>
  `;

  const combosSection = renderCombosBand(ctx);
  const prioritySection = renderPrioritySimulator(ctx);
  const reviewsSection = renderReviewsBand(ctx);

  return heroHtml + filterBar + menuSection + combosSection + prioritySection + reviewsSection;
}

export function renderCombosBand(ctx) {
  const cur = currency(ctx);
  const combos = ctx.boot.combos || [];
  if (!combos.length) return '';
  return `
    <section class="pl-section pl-section--alt">
      <div class="pl-container">
        <div class="pl-sec-head">
          <div>
            <span class="pl-sec-kicker">Curated Tasting Sets</span>
            <h2>Built to share. Priced to beat à la carte.</h2>
            <p>One click loads the entire chef pairing into your order with bundle savings ready at checkout.</p>
          </div>
          <button class="btn btn--sm" data-route="combos">View all sets ${icon('arrow-right', 15)}</button>
        </div>
        <div class="pl-combo-grid">
          ${combos.map((c) => {
            const rawTotal = c.items.reduce((s, id) => s + Number(ctx.boot.menu[id]?.price || 0), 0);
            const discTotal = Math.round(rawTotal * (1 - (c.discount_percent || 0) / 100));
            return `
              <article class="pl-combo-card">
                <div class="pl-combo-media">
                  <img src="${esc(c.image)}" alt="${esc(c.name)}" loading="lazy" />
                  <div class="pl-dish-badges"><span class="pl-badge pl-badge--gold">${esc(c.badge)}</span></div>
                </div>
                <div class="pl-combo-body">
                  <h3>${esc(c.name)}</h3>
                  <p>${esc(c.tagline)}</p>
                  <div class="pl-combo-items">
                    ${c.items.map((id) => `<span>${esc(ctx.boot.menu[id]?.name || id)}</span>`).join('')}
                  </div>
                  <div class="pl-combo-price-row">
                    <div class="pl-combo-price"><strong>${money(discTotal, cur)}</strong><s>${money(rawTotal, cur)}</s></div>
                    <button class="btn btn--primary btn--sm" data-act="add-combo" data-id="${esc(c.id)}">${icon('plus', 14)} Add set</button>
                  </div>
                </div>
              </article>
            `;
          }).join('')}
        </div>
      </div>
    </section>
  `;
}

export function renderPrioritySimulator(ctx) {
  const pct = ctx.boot.settings?.express_surcharge_percent ?? 10;
  const bulk = ctx.boot.settings?.bulk_order_threshold ?? 8;
  return `
    <section class="pl-section">
      <div class="pl-container">
        <div class="pl-priority-box">
          <div>
            <span class="pl-sec-kicker">Heap Priority Engine</span>
            <h2 style="font-size:clamp(1.7rem,3vw,2.3rem);margin:6px 0 14px">Express goes straight to the flame.</h2>
            <p class="muted" style="margin:0 0 20px">
              Unlike flat first-come queues, Passline schedules every ticket with a live min-heap:
              <strong style="color:var(--gold)">Priority 1 Express (+${pct}%)</strong> jumps straight ahead of
              <strong style="color:var(--bulk)">Priority 2 Bulk (${bulk}+ items)</strong> and Standard orders, dispatching to whichever workstation has the fewest minutes of work left.
            </p>
            <div style="display:flex;gap:10px;flex-wrap:wrap">
              <button class="btn btn--gold btn--sm" data-act="sim-express">${icon('zap', 15)} Fire Express Ticket</button>
              <button class="btn btn--sm" data-act="sim-standard">${icon('plus', 15)} Add Standard</button>
              <button class="btn btn--sm" data-act="sim-reset">${icon('refresh', 14)} Reset</button>
            </div>
          </div>
          <div class="pl-pq-lanes">
            ${customerState.simQueue.map((o, i) => `
              <div class="pl-pq-item ${o.tier === 'Express' ? 'is-express' : o.tier === 'Bulk' ? 'is-bulk' : ''}">
                <div class="pl-pq-pos">${i + 1}</div>
                <div>
                  <strong style="display:block;font-size:.92rem">#${esc(o.id)} · ${esc(o.label)}</strong>
                  <span class="muted" style="font-size:.76rem">${o.tier === 'Express' ? 'Priority 1 · Jumps rail' : o.tier === 'Bulk' ? 'Priority 2 · Auto-queued Bulk' : 'Priority 3 · FIFO'}</span>
                </div>
                <span class="pl-badge ${o.tier === 'Express' ? 'pl-badge--gold' : o.tier === 'Bulk' ? 'pl-badge--bulk' : ''}">~${o.eta} min</span>
              </div>
            `).join('')}
          </div>
        </div>
      </div>
    </section>
  `;
}

export function renderReviewsBand(ctx) {
  const reviews = (ctx.boot.reviews || []).slice(0, 6);
  if (!reviews.length) return '';
  return `
    <section class="pl-section pl-section--alt">
      <div class="pl-container">
        <div class="pl-sec-head">
          <div>
            <span class="pl-sec-kicker">Verified Pass Feedback</span>
            <h2>Rated 4.88 across the city</h2>
          </div>
        </div>
        <div class="pl-review-grid">
          ${reviews.map((r) => `
            <article class="pl-review-card">
              <div style="display:flex;justify-content:space-between;align-items:center">
                <span class="pl-star">${icon('star', 14).repeat(r.rating)}</span>
                <span class="pl-badge ${r.tier === 'Express' ? 'pl-badge--gold' : ''}">${esc(r.tier || 'Verified')}</span>
              </div>
              <p>“${esc(r.comment)}”</p>
              <div class="pl-review-foot">
                <strong style="color:var(--ink)">${esc(r.author)}</strong>
                <span>${esc(r.dish_name || '')}</span>
              </div>
            </article>
          `).join('')}
        </div>
      </div>
    </section>
  `;
}

export function renderCombosPage(ctx) {
  return `
    <section class="pl-section pl-section--tight">
      <div class="pl-container">
        <div class="pl-sec-head">
          <div>
            <span class="pl-sec-kicker">Chef's Curated Sets</span>
            <h1>Tasting Sets & Combos</h1>
            <p>Designed to balance smoke, crunch, acid, and sweet — automatically discounted when added as a set.</p>
          </div>
        </div>
      </div>
    </section>
    ${renderCombosBand(ctx)}
  `;
}

export function renderStoryPage(ctx) {
  const editorial = ctx.boot.editorial || [];
  const stations = Object.values(ctx.boot.stations || {});
  return `
    <section class="pl-section">
      <div class="pl-container">
        <div class="pl-sec-head" style="margin-bottom:48px">
          <div>
            <span class="pl-sec-kicker">Inside Passline</span>
            <h1 style="font-size:clamp(2.2rem,5vw,3.6rem);font-weight:800">Built like a Michelin pass.<br/>Engineered like a distributed system.</h1>
            <p>We replaced opaque delivery queues and heat-lamp batching with real-time ingredient reservations, heap-prioritized dispatch, and live open-fire stations.</p>
          </div>
        </div>
        <div class="pl-editorial-grid">
          ${editorial.map((e) => `
            <div class="pl-ed-row">
              <div class="pl-ed-img"><img src="${esc(e.image)}" alt="${esc(e.title)}" loading="lazy" /></div>
              <div class="pl-ed-text">
                <span class="pl-sec-kicker">${esc(e.kicker)}</span>
                <h3>${esc(e.title)}</h3>
                <p>${esc(e.body)}</p>
              </div>
            </div>
          `).join('')}
        </div>
        <div style="margin-top:72px">
          <div class="pl-sec-head">
            <div>
              <span class="pl-sec-kicker">Active Kitchen Floor</span>
              <h2>Four Specialized Workstations</h2>
            </div>
          </div>
          <div class="pl-kpi-grid">
            ${stations.map((s) => `
              <div class="pl-kpi">
                <small><span class="pl-dot-live" style="margin-right:6px"></span>${esc(s.name)}</small>
                <strong style="font-size:1.35rem">${esc(s.specialty || 'Main Pass')}</strong>
                <span>Lead: ${esc(s.chef || 'Chef on duty')}</span>
              </div>
            `).join('')}
          </div>
        </div>
      </div>
    </section>
  `;
}

/* ===== Deterministic minimalist pickup QR pattern SVG ===== */
function pickupQrSvg(orderId) {
  let seed = 0;
  for (const ch of String(orderId)) seed = ((seed << 5) - seed + ch.charCodeAt(0)) | 0;
  const cells = [];
  for (let r = 0; r < 9; r++) {
    for (let c = 0; c < 9; c++) {
      const corner = (r < 3 && c < 3) || (r < 3 && c > 5) || (r > 5 && c < 3);
      seed = (seed * 1103515245 + 12345) & 0x7fffffff;
      if (corner || seed % 3 !== 0) {
        cells.push(`<rect x="${c * 10}" y="${r * 10}" width="8.5" height="8.5" rx="2" fill="#F7F2E8"/>`);
      }
    }
  }
  return `<svg width="90" height="90" viewBox="0 0 90 90" aria-label="Pickup verification code">${cells.join('')}</svg>`;
}

export function renderTrackPage(ctx) {
  const cur = currency(ctx);
  const recent = JSON.parse(localStorage.getItem('pl_recent_orders') || '[]');
  const d = customerState.trackData;
  const order = d?.order;

  let body = `<div class="pl-empty">${icon('receipt', 32)}<strong>Enter your order number to follow it live</strong><p class="muted">You'll see priority queue position, active workstation, countdown ETA, and pickup pass.</p></div>`;
  if (order) {
    const status = order.status || 'Pending';
    const steps = ['Pending', 'Preparing', 'Ready', 'Completed'];
    const idx = status === 'Cancelled' ? -1 : steps.indexOf(status);
    body = `
      <div class="pl-track-grid">
        <div class="pl-card">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:16px;flex-wrap:wrap">
            <div>
              <div style="display:flex;gap:8px;margin-bottom:8px">
                <span class="pl-badge ${status === 'Ready' || status === 'Completed' ? 'pl-badge--ok' : status === 'Cancelled' ? 'pl-badge--bad' : 'pl-badge--ember'}">${esc(status)}</span>
                <span class="pl-badge ${order.tier === 'Express' ? 'pl-badge--gold' : order.tier === 'Bulk' ? 'pl-badge--bulk' : ''}">${esc(order.tier || 'Standard')}</span>
              </div>
              <h2 style="font-size:2rem;font-weight:800">Order #${esc(order.order_id)}</h2>
              <p class="muted" style="margin:4px 0 0">${esc(order.customer)} · ${order.station ? `Cooking on ${esc(order.station)}` : d.queue_position ? `Position #${d.queue_position} in priority queue` : 'Live update synced'}</p>
            </div>
            <div style="text-align:right">
              <small class="muted">${status === 'Ready' ? 'Pickup now' : status === 'Completed' ? 'Fulfilled' : 'Estimated ETA'}</small>
              <div style="font:800 2rem/1 var(--display);color:var(--ember-bright)" class="num">${status === 'Ready' ? 'READY' : status === 'Completed' ? 'DONE' : status === 'Cancelled' ? '—' : `~${order.eta_minutes || 6} min`}</div>
            </div>
          </div>

          <div class="pl-progress-rail">
            ${[
              ['Placed', 'Ticket logged'],
              ['Cooking', 'On the flame'],
              ['Ready', 'On pickup pass'],
              ['Collected', 'Enjoy hot'],
            ].map(([t, s], i) => `
              <div class="pl-rail-step ${i < idx ? 'is-done' : i === idx ? 'is-active' : ''}">
                <span class="muted num" style="font-size:.72rem">0${i + 1}</span>
                <strong>${t}</strong>
                <span>${s}</span>
              </div>
            `).join('')}
          </div>

          <ul class="pl-ticket-items" style="margin-top:14px;border-top:1px solid var(--line);padding-top:14px">
            ${Object.values(order.items || {}).map((it) => `
              <li style="justify-content:space-between;padding:5px 0">
                <span><b>${it.quantity}×</b> ${esc(it.name)}</span>
                <span class="num">${money(it.unit_price * it.quantity, cur)}</span>
              </li>
            `).join('')}
          </ul>
          <div class="pl-bill-lines">
            <div class="pl-bill-row"><span>Subtotal</span><span>${money(order.subtotal, cur)}</span></div>
            ${Number(order.addon_total || 0) > 0 ? `<div class="pl-bill-row"><span>Extras & Add-ons</span><span>${money(order.addon_total, cur)}</span></div>` : ''}
            ${Number(order.express_fee || 0) > 0 ? `<div class="pl-bill-row"><span>Express Priority 1</span><span>${money(order.express_fee, cur)}</span></div>` : ''}
            ${Number(order.promo_discount || 0) > 0 ? `<div class="pl-bill-row is-discount"><span>Promo (${esc(order.promo_code)})</span><span>−${money(order.promo_discount, cur)}</span></div>` : ''}
            <div class="pl-bill-row"><span>GST (${order.gst_percent || 5}%)</span><span>${money(order.tax_amount, cur)}</span></div>
            ${Number(order.tip_amount || 0) > 0 ? `<div class="pl-bill-row"><span>Kitchen crew tip</span><span>${money(order.tip_amount, cur)}</span></div>` : ''}
            <div class="pl-bill-total"><span>Total</span><span>${money(order.total, cur)}</span></div>
          </div>
          <div style="display:flex;gap:10px;margin-top:18px;flex-wrap:wrap">
            <button class="btn btn--primary btn--sm" data-act="reorder" data-id="${esc(order.order_id)}">${icon('refresh', 14)} Reorder items</button>
            <button class="btn btn--sm" data-act="track-refresh">Refresh now</button>
          </div>
        </div>

        <div style="display:flex;flex-direction:column;gap:18px">
          <div class="pl-card" style="display:flex;align-items:center;gap:18px">
            <div style="padding:10px;border-radius:12px;background:#0b0d11;border:1px solid var(--line)">${pickupQrSvg(order.order_id)}</div>
            <div>
              <span class="pl-sec-kicker">Passline Pickup Pass</span>
              <h3 style="margin:4px 0">#${esc(order.order_id)}</h3>
              <p class="muted" style="margin:0;font-size:.82rem">Show this pass at the counter. Updates stream live via SSE.</p>
            </div>
          </div>

          <div class="pl-card">
            <h3 style="margin-bottom:12px">Rate your experience</h3>
            <div style="display:flex;gap:6px;margin-bottom:12px">
              ${[1, 2, 3, 4, 5].map((n) => `<button class="btn btn--sm ${customerState.trackRating >= n ? 'btn--gold' : ''}" data-act="set-rating" data-val="${n}" aria-label="${n} stars">★</button>`).join('')}
            </div>
            <div class="pl-field">
              <textarea class="pl-textarea" id="rate-comment" rows="2" placeholder="How was the char, spice, and dispatch speed?"></textarea>
            </div>
            <button class="btn btn--primary btn--sm btn--block" data-act="submit-rating" data-id="${esc(order.order_id)}">Submit verified review</button>
          </div>
        </div>
      </div>
    `;
  }

  return `
    <section class="pl-section pl-section--tight">
      <div class="pl-container">
        <div class="pl-sec-head">
          <div>
            <span class="pl-sec-kicker">Real-Time Telemetry</span>
            <h1>Track your order</h1>
            <p>Live updates push straight from the kitchen pass the instant your ticket moves.</p>
          </div>
        </div>
        <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:22px">
          <input class="pl-input" id="track-input" style="max-width:260px" placeholder="Order number (e.g. 1001)" value="${esc(customerState.trackId)}" />
          <button class="btn btn--primary" data-act="track-lookup">Track live</button>
          ${recent.slice(0, 5).map((id) => `<button class="pl-chip" data-act="track-chip" data-id="${esc(id)}">#${esc(id)}</button>`).join('')}
        </div>
        ${body}
      </div>
    </section>
  `;
}

/* ===== Dedicated Per-Item Customize Modal Box ===== */
export function renderCustomizeModal(dishId, draft, ctx) {
  const d = ctx.boot.menu[dishId];
  if (!d) return '';
  const cur = currency(ctx);
  const m = d.meta || {};
  const optionGroups = (m.custom_options || []).length
    ? m.custom_options
    : [{ id: 'spice', label: 'Heat level', choices: ['Mild', 'Medium', 'Fiery'] }];

  const addonSum = (m.addons || [])
    .filter((a) => draft.addons.has(a.id))
    .reduce((sum, a) => sum + Number(a.price || 0), 0);
  const unitPrice = Number(d.price || 0) + addonSum;
  const total = unitPrice * draft.qty;

  return `
    <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px">
      <div style="display:flex;align-items:center;gap:12px;min-width:0">
        <img src="${esc(d.photo_url || '/static/dishes/M101.jpg')}" alt="${esc(d.name)}" style="width:62px;height:46px;border-radius:10px;object-fit:cover;border:1px solid var(--line);flex:none" />
        <div style="min-width:0">
          <h3 style="font-size:1.18rem;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${dietDot(d.diet)} ${esc(d.name)}</h3>
          <span class="muted num" style="font-size:.8rem">Base ${money(d.price, cur)} · Customizing this item only</span>
        </div>
      </div>
      <button class="pl-icon-btn" data-act="close-drawers" aria-label="Close" style="flex:none">${icon('x', 18)}</button>
    </div>

    <div style="display:flex;flex-direction:column;gap:14px">
      ${optionGroups.map((g) => {
        const current = draft.options[g.id] || g.choices[0];
        return `
          <div class="pl-field" style="margin-bottom:0">
            <label>${esc(g.label)}</label>
            <div class="pl-seg" style="grid-template-columns:repeat(${Math.min(3, g.choices.length)}, minmax(0, 1fr))">
              ${g.choices.map((ch) => `
                <button type="button" class="${current === ch ? 'is-active' : ''}" data-act="cust-opt" data-group="${esc(g.id)}" data-val="${esc(ch)}">${esc(ch)}</button>
              `).join('')}
            </div>
          </div>
        `;
      }).join('')}

      ${(m.addons || []).length ? `
        <div class="pl-field" style="margin-bottom:0">
          <label>Add-ons for this ${esc(d.name)}</label>
          ${m.addons.map((a) => `
            <label class="pl-addon-row ${draft.addons.has(a.id) ? 'is-checked' : ''}" data-act="cust-addon" data-addon="${esc(a.id)}" style="margin-bottom:6px">
              <span style="display:flex;align-items:center;gap:10px">
                <input type="checkbox" ${draft.addons.has(a.id) ? 'checked' : ''} tabindex="-1" />
                <span>${esc(a.name)}</span>
              </span>
              <strong class="num" style="color:var(--ember-bright)">+${money(a.price, cur)}</strong>
            </label>
          `).join('')}
        </div>
      ` : ''}

      <div class="pl-field" style="margin-bottom:0">
        <label for="cust-item-note">Note for this specific item</label>
        <input class="pl-input" id="cust-item-note" placeholder="e.g. Cut in half, extra crispy, dressing separate…" value="${esc(draft.note || '')}" />
      </div>

      <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding-top:12px;border-top:1px solid var(--line)">
        <div class="pl-stepper">
          <button type="button" data-act="cust-qty" data-delta="-1" aria-label="Decrease">−</button>
          <span>${draft.qty}</span>
          <button type="button" data-act="cust-qty" data-delta="1" aria-label="Increase">+</button>
        </div>
        <button type="button" class="btn btn--primary" style="flex:1" data-act="cust-save">
          Add customized item · ${money(total, cur)}
        </button>
      </div>
    </div>
  `;
}

/* ===== Dish Customizer Drawer ===== */
export function renderDishDrawer(dishId, ctx) {
  const d = ctx.boot.menu[dishId];
  if (!d) return '';
  const cur = currency(ctx);
  const m = d.meta || {};
  const chosenSet = (customerState.selectedAddons[dishId] ||= new Set());
  const spiceVal = customerState.spiceChoice[dishId] || (m.spice >= 2 ? 'Medium' : 'Mild');
  const qty = Math.max(1, Number(ctx.cart[dishId] || 1));

  const addonSum = (m.addons || []).filter((a) => chosenSet.has(a.id)).reduce((s, a) => s + Number(a.price || 0), 0);
  const pairings = (m.pairings || []).map((id) => ctx.boot.menu[id]).filter(Boolean);

  return `
    <div class="pl-drawer-head">
      <h3>${dietDot(d.diet)} ${esc(d.name)}</h3>
      <button class="pl-icon-btn" data-act="close-drawers" aria-label="Close">${icon('x', 18)}</button>
    </div>
    <div class="pl-drawer-body">
      <div class="pl-drawer-hero">
        <img src="${esc(d.photo_url || '/static/dishes/M101.jpg')}" alt="${esc(d.name)}" />
        <div class="pl-dish-badges">
          ${m.badge ? `<span class="pl-badge pl-badge--ember">${esc(m.badge)}</span>` : '<span></span>'}
          <span class="pl-badge">${icon('clock', 12)} ${d.prep_time} min · ${esc(m.station || 'Pass')}</span>
        </div>
      </div>
      <div style="display:flex;justify-content:space-between;align-items:baseline">
        <strong style="font:800 1.4rem var(--display);color:var(--ember-bright)" class="num">${money(d.price, cur)}</strong>
        <span style="font-size:.85rem"><span class="pl-star">★</span> <strong>${m.rating || 4.8}</strong> <span class="muted">(${m.review_count || 120} reviews)</span></span>
      </div>
      <p class="muted" style="margin:10px 0 6px;line-height:1.55">${esc(d.description)}</p>
      ${!d.available && (d.problems || []).length ? `<div class="pl-alert pl-alert--bad" style="font-size:.82rem;margin:12px 0"><span><strong>Unavailable:</strong> ${d.problems.map(esc).join(' ')}</span></div>` : ''}
      ${m.chef_note ? `<div class="pl-alert pl-alert--info" style="font-size:.82rem;margin:12px 0"><span><strong>Chef's note:</strong> ${esc(m.chef_note)}</span></div>` : ''}

      ${m.calories ? `
        <div class="pl-macro-grid">
          <div class="pl-macro-cell"><strong>${m.calories}</strong><span>kcal</span></div>
          <div class="pl-macro-cell"><strong>${m.protein}g</strong><span>Protein</span></div>
          <div class="pl-macro-cell"><strong>${m.carbs}g</strong><span>Carbs</span></div>
          <div class="pl-macro-cell"><strong>${m.fat}g</strong><span>Fat</span></div>
        </div>
      ` : ''}

      ${(m.allergens || []).length ? `<p class="muted" style="font-size:.76rem;margin:0 0 16px">Contains: ${m.allergens.map(esc).join(', ')}</p>` : ''}

      <div class="pl-field">
        <label>Heat preference</label>
        <div class="pl-seg pl-seg--3">
          ${['Mild', 'Medium', 'Fiery'].map((s) => `<button class="${spiceVal === s ? 'is-active' : ''}" data-act="set-spice" data-id="${esc(dishId)}" data-val="${s}">${s}</button>`).join('')}
        </div>
      </div>

      ${(m.addons || []).length ? `
        <div class="pl-field">
          <label>Chef extras & add-ons</label>
          ${m.addons.map((a) => `
            <label class="pl-addon-row ${chosenSet.has(a.id) ? 'is-checked' : ''}" data-act="toggle-addon" data-id="${esc(dishId)}" data-addon="${esc(a.id)}">
              <span style="display:flex;align-items:center;gap:10px">
                <input type="checkbox" ${chosenSet.has(a.id) ? 'checked' : ''} tabindex="-1" />
                <span>${esc(a.name)}</span>
              </span>
              <strong class="num" style="color:var(--ember-bright)">+${money(a.price, cur)}</strong>
            </label>
          `).join('')}
        </div>
      ` : ''}

      <div class="pl-field" style="margin-top:12px">
        <label for="dish-custom-note">Special preparation note</label>
        <input class="pl-input" id="dish-custom-note" data-id="${esc(dishId)}" placeholder="e.g. No onions, sauce on the side, extra crisp" value="${esc(customerState.dishNotes[dishId] || '')}" />
      </div>

      ${pairings.length ? `
        <div style="margin-top:18px">
          <label style="font-size:.8rem;font-weight:600;color:var(--ink-2);display:block;margin-bottom:8px">Pairs well with</label>
          <div style="display:flex;flex-direction:column;gap:8px">
            ${pairings.map((p) => `
              <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;padding:8px 10px;border:1px solid var(--line);border-radius:10px;background:var(--surface)">
                <div style="display:flex;align-items:center;gap:10px">
                  <img src="${esc(p.photo_url)}" alt="${esc(p.name)}" style="width:44px;height:34px;border-radius:6px;object-fit:cover"/>
                  <div><strong style="font-size:.86rem;display:block">${esc(p.name)}</strong><span class="muted num" style="font-size:.76rem">${money(p.price, cur)}</span></div>
                </div>
                <button class="btn btn--sm" data-act="cart-inc" data-id="${esc(p.id)}" ${p.available ? '' : 'disabled'}>${p.available ? '+ Add' : 'Unavailable'}</button>
              </div>
            `).join('')}
          </div>
        </div>
      ` : ''}
    </div>
    <div class="pl-drawer-foot">
      <button class="btn btn--primary btn--block btn--lg" data-act="drawer-add" data-id="${esc(dishId)}" ${d.available ? '' : 'disabled'}>
        ${d.available ? `Add to order · ${money((d.price + addonSum) * (ctx.cart[dishId] ? 1 : qty), cur)}` : 'Currently unavailable'}
      </button>
    </div>
  `;
}

/* ===== Cart & Express Checkout Drawer ===== */
export function computeCartTotals(ctx) {
  const menu = ctx.boot?.menu || {};
  const settings = ctx.boot?.settings || {};
  let subtotal = 0;
  let units = 0;
  const lines = [];
  for (const [id, rawQ] of Object.entries(ctx.cart)) {
    const q = Number(rawQ || 0);
    if (q <= 0 || !menu[id]) continue;
    const d = menu[id];
    const lineTotal = d.price * q;
    subtotal += lineTotal;
    units += q;
    lines.push({ ...d, qty: q, lineTotal });
  }
  const addonTotal = (ctx.addonsList || []).reduce((s, a) => s + Number(a.price || 0) * Number(a.qty || 1), 0);
  const service = customerState.checkout.service;
  const bulkThreshold = Number(settings.bulk_order_threshold || 8);
  const expressPct = Number(settings.express_surcharge_percent || 10);
  const gstPct = Number(settings.gst_percent || 5);
  const tier = service === 'Express' ? 'Express' : units >= bulkThreshold ? 'Bulk' : 'Standard';
  const expressFee = service === 'Express' ? (subtotal + addonTotal) * expressPct / 100 : 0;
  const promoDisc = Number(customerState.checkout.promo_discount || 0);
  const taxable = Math.max(0, subtotal + addonTotal + expressFee - promoDisc);
  const tax = taxable * gstPct / 100;
  const tip = (subtotal * Number(customerState.checkout.tip_pct || 0)) / 100;
  const total = taxable + tax + tip;
  return { lines, units, subtotal, addonTotal, tier, expressFee, expressPct, gstPct, promoDisc, tax, tip, total };
}

export function renderCartDrawer(ctx) {
  const cur = currency(ctx);
  const t = computeCartTotals(ctx);
  const co = customerState.checkout;

  if (!t.lines.length) {
    return `
      <div class="pl-drawer-head">
        <h3>Your order</h3>
        <button class="pl-icon-btn" data-act="close-drawers" aria-label="Close">${icon('x', 18)}</button>
      </div>
      <div class="pl-drawer-body">
        <div class="pl-empty" style="margin-top:40px">
          ${icon('shopping-bag', 34)}
          <strong>Your order bag is empty</strong>
          <p class="muted">Explore our fire-crafted dishes or add a curated tasting set.</p>
          <button class="btn btn--primary btn--sm" data-act="close-drawers" style="margin-top:12px">Browse menu</button>
        </div>
      </div>
    `;
  }

  return `
    <div class="pl-drawer-head">
      <h3>Your order <span class="muted num" style="font-size:.9rem;font-weight:500">(${t.units} item${t.units !== 1 ? 's' : ''})</span></h3>
      <button class="pl-icon-btn" data-act="close-drawers" aria-label="Close">${icon('x', 18)}</button>
    </div>
    <div class="pl-drawer-body">
      ${t.lines.map((l) => `
        <div class="pl-cart-line">
          <div style="display:flex;gap:12px;align-items:center">
            <img src="${esc(l.photo_url)}" alt="${esc(l.name)}" style="width:52px;height:40px;border-radius:8px;object-fit:cover"/>
            <div>
              <strong style="display:block;font-size:.92rem">${esc(l.name)}</strong>
              <span class="muted num" style="font-size:.78rem">${money(l.price, cur)} each</span>
            </div>
          </div>
          <div style="display:flex;flex-direction:column;align-items:flex-end;gap:6px">
            <strong class="num" style="font-size:.92rem">${money(l.lineTotal, cur)}</strong>
            <div class="pl-stepper">
              <button data-act="cart-dec" data-id="${esc(l.id)}">−</button>
              <span>${l.qty}</span>
              <button data-act="cart-inc" data-id="${esc(l.id)}">+</button>
            </div>
          </div>
        </div>
      `).join('')}

      ${(ctx.customLines || []).length ? `
        <div style="padding:10px 0;border-bottom:1px solid var(--line);font-size:.82rem">
          <strong style="display:block;color:var(--ember-bright);margin-bottom:6px">Per-item customizations</strong>
          ${ctx.customLines.map((cl, idx) => `
            <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;padding:7px 9px;border-radius:8px;background:var(--surface);border:1px solid var(--line);margin-bottom:6px">
              <div style="min-width:0">
                <strong style="display:block;font-size:.82rem">${cl.qty}× ${esc(cl.dish_name)}</strong>
                <span class="muted" style="font-size:.75rem;display:block">${esc(cl.summary)}</span>
              </div>
              <button class="btn btn--sm" data-act="remove-custom-line" data-idx="${idx}" title="Remove customization" style="min-height:26px;padding:0 8px;font-size:.72rem">×</button>
            </div>
          `).join('')}
        </div>
      ` : ''}

      ${(ctx.addonsList || []).length ? `
        <div style="padding:10px 0;border-bottom:1px solid var(--line);font-size:.82rem">
          <strong class="muted">Selected extras:</strong>
          ${ctx.addonsList.map((a) => `<span class="pl-badge" style="margin:4px 4px 0 0">${esc(a.name)} (+${money(a.price, cur)})</span>`).join('')}
        </div>
      ` : ''}

      <div style="margin-top:16px">
        <div class="pl-field">
          <label>Service priority</label>
          <div class="pl-seg">
            <button class="${co.service === 'Standard' ? 'is-active' : ''}" data-act="co-service" data-val="Standard">${t.tier === 'Bulk' ? 'Bulk (Priority 2)' : 'Standard'}</button>
            <button class="is-express ${co.service === 'Express' ? 'is-active' : ''}" data-act="co-service" data-val="Express">${icon('zap', 13)} Express (+${t.expressPct}%)</button>
          </div>
        </div>

        <div class="pl-field">
          <label>Fulfillment</label>
          <div class="pl-seg">
            <button class="${co.fulfillment === 'Pickup' ? 'is-active' : ''}" data-act="co-fulfill" data-val="Pickup">${icon('store', 14)} Pickup Counter</button>
            <button class="${co.fulfillment === 'Delivery' ? 'is-active' : ''}" data-act="co-fulfill" data-val="Delivery">${icon('truck', 14)} Priority Drop</button>
          </div>
        </div>

        <div class="pl-field">
          <label for="co-name">Name for the pass ticket</label>
          <input class="pl-input" id="co-name" placeholder="e.g. Aarav" value="${esc(co.customer_name)}" />
        </div>

        <div class="pl-field">
          <label for="co-slot">Schedule</label>
          <select class="pl-select" id="co-slot">
            ${['ASAP', 'In 30 min', 'In 1 hour', 'Dinner 8:00 PM'].map((s) => `<option ${co.scheduled_for === s ? 'selected' : ''}>${s}</option>`).join('')}
          </select>
        </div>

        <div class="pl-field">
          <label for="co-notes">Kitchen instructions (optional)</label>
          <textarea class="pl-textarea" id="co-notes" rows="2" placeholder="Less spicy, extra napkins, no onions…">${esc(co.notes)}</textarea>
        </div>

        <div class="pl-field">
          <label>Promo code <span class="muted">(Try PASSLINE10, FIRSTORDER, EXPRESSFREE)</span></label>
          <div style="display:flex;gap:8px">
            <input class="pl-input" id="co-promo" placeholder="Enter code" value="${esc(co.promo_code)}" />
            <button class="btn btn--sm" data-act="apply-promo">Apply</button>
          </div>
          ${co.promo_message ? `<small style="color:${co.promo_discount > 0 ? '#6ee7b7' : '#fca5a5'}">${esc(co.promo_message)}</small>` : ''}
        </div>

        <div class="pl-field">
          <label>Tip the kitchen crew</label>
          <div class="pl-seg pl-seg--4">
            ${[0, 10, 15, 20].map((p) => `<button class="${co.tip_pct === p ? 'is-active' : ''}" data-act="co-tip" data-val="${p}">${p === 0 ? 'None' : `${p}%`}</button>`).join('')}
          </div>
        </div>
      </div>

      <div class="pl-bill-lines">
        <div class="pl-bill-row"><span>Food subtotal</span><span>${money(t.subtotal, cur)}</span></div>
        ${t.addonTotal > 0 ? `<div class="pl-bill-row"><span>Extras</span><span>${money(t.addonTotal, cur)}</span></div>` : ''}
        ${t.expressFee > 0 ? `<div class="pl-bill-row"><span>Express Priority 1 (${t.expressPct}%)</span><span>${money(t.expressFee, cur)}</span></div>` : ''}
        ${t.promoDisc > 0 ? `<div class="pl-bill-row is-discount"><span>Promo discount</span><span>−${money(t.promoDisc, cur)}</span></div>` : ''}
        <div class="pl-bill-row"><span>Tax (${t.gstPct}%)</span><span>${money(t.tax, cur)}</span></div>
        ${t.tip > 0 ? `<div class="pl-bill-row"><span>Crew tip (${co.tip_pct}%)</span><span>${money(t.tip, cur)}</span></div>` : ''}
        <div class="pl-bill-total"><span>Total</span><span>${money(t.total, cur)}</span></div>
      </div>
    </div>
    <div class="pl-drawer-foot">
      <button class="btn btn--primary btn--block btn--lg" data-act="place-order">Place ${t.tier} Order · ${money(t.total, cur)}</button>
    </div>
  `;
}
