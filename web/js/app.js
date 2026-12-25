/* Passline OS — Main SPA Controller, Live SSE Sync, Command Palette & Event Delegation. */

import { api, connectEvents, esc, getToken, money, setToken } from './api.js';
import {
  audioState,
  soundExpressAlert,
  soundOrderCompleted,
  soundOrderConfirmed,
  soundOrderPlaced,
  soundOrderReady,
  soundServiceBell,
  soundStepTick,
  startJazz,
  toggleJazz,
  toggleSfx,
} from './audio.js';
import {
  computeCartTotals,
  customerState,
  renderCartDrawer,
  renderCombosPage,
  renderCustomizeModal,
  renderDishDrawer,
  renderMenuView,
  renderStoryPage,
  renderTrackPage,
} from './customer.js';
import { hydrateIcons, icon } from './icons.js';
import { opsState, patchStationsLive, renderOpsLogin, renderOpsShell } from './ops.js';

const ctx = {
  route: 'menu',
  boot: null,
  cart: JSON.parse(localStorage.getItem('pl_cart') || '{}'),
  addonsList: JSON.parse(localStorage.getItem('pl_addons') || '[]'),
  customLines: JSON.parse(localStorage.getItem('pl_custom_lines') || '[]'),
  custDraft: null, // { dishId, options: {}, addons: Set, note: '', qty: 1 }
  activeDishId: null,
  cartOpen: false,
  modalType: null,
};

const root = document.getElementById('app-root');
const footer = document.getElementById('site-footer');
const dishDrawer = document.getElementById('dish-drawer');
const dishBackdrop = document.getElementById('dish-backdrop');
const cartDrawer = document.getElementById('cart-drawer');
const cartBackdrop = document.getElementById('cart-backdrop');
const genericModal = document.getElementById('generic-modal');
const modalBackdrop = document.getElementById('modal-backdrop');
const cmdkModal = document.getElementById('cmdk-modal');
const cmdkBackdrop = document.getElementById('cmdk-backdrop');

function saveCart() {
  localStorage.setItem('pl_cart', JSON.stringify(ctx.cart));
  localStorage.setItem('pl_addons', JSON.stringify(ctx.addonsList));
  localStorage.setItem('pl_custom_lines', JSON.stringify(ctx.customLines));
  updateCartBadges();
}

function updateCartBadges() {
  const t = computeCartTotals(ctx);
  const countEl = document.getElementById('cart-count');
  const pill = document.getElementById('mobile-cart-pill');
  const cur = ctx.boot?.settings?.currency_symbol || '₹';
  if (countEl) {
    const prev = countEl.textContent;
    countEl.textContent = String(t.units);
    if (prev !== String(t.units) && t.units > 0) {
      countEl.classList.remove('is-pop');
      void countEl.offsetWidth;
      countEl.classList.add('is-pop');
    }
  }
  if (pill) {
    if (t.units > 0 && ctx.route !== 'ops') {
      pill.hidden = false;
      document.getElementById('mobile-pill-count').textContent = String(t.units);
      document.getElementById('mobile-pill-total').textContent = money(t.total, cur);
    } else {
      pill.hidden = true;
    }
  }
}

export function toast(msg, tone = '') {
  const wrap = document.getElementById('toast-container');
  const el = document.createElement('div');
  el.className = `pl-toast ${tone ? `pl-toast--${tone}` : ''}`;
  el.textContent = msg;
  wrap.appendChild(el);
  setTimeout(() => { el.style.opacity = '0'; setTimeout(() => el.remove(), 220); }, 3400);
}

function closeDrawers() {
  ctx.activeDishId = null;
  ctx.cartOpen = false;
  dishDrawer.hidden = true;
  dishBackdrop.hidden = true;
  cartDrawer.hidden = true;
  cartBackdrop.hidden = true;
  genericModal.hidden = true;
  modalBackdrop.hidden = true;
  cmdkModal.hidden = true;
  cmdkBackdrop.hidden = true;
}

function openDishDrawer(id) {
  closeDrawers();
  ctx.activeDishId = id;
  dishDrawer.innerHTML = renderDishDrawer(id, ctx);
  dishDrawer.hidden = false;
  dishBackdrop.hidden = false;
}

function openCartDrawer() {
  closeDrawers();
  ctx.cartOpen = true;
  cartDrawer.innerHTML = renderCartDrawer(ctx);
  cartDrawer.hidden = false;
  cartBackdrop.hidden = false;
}

function openCustomizeBox(dishId) {
  const dish = ctx.boot?.menu?.[dishId];
  if (!dish) return;
  const groups = (dish.meta?.custom_options || []).length
    ? dish.meta.custom_options
    : [{ id: 'spice', label: 'Heat level', choices: ['Mild', 'Medium', 'Fiery'] }];
  const options = {};
  groups.forEach((g) => { options[g.id] = g.choices[0]; });
  ctx.custDraft = { dishId, options, addons: new Set(), note: '', qty: 1 };
  openModal(renderCustomizeModal(dishId, ctx.custDraft, ctx));
}

function openModal(html) {
  closeDrawers();
  genericModal.innerHTML = html;
  genericModal.hidden = false;
  modalBackdrop.hidden = false;
}

function syncJazzButton() {
  const btn = document.getElementById('jazz-toggle');
  if (!btn) return;
  btn.classList.toggle('is-playing', audioState.musicOn);
  btn.title = audioState.musicOn ? 'Pause Bistro Jazz Lounge' : 'Play Bistro Jazz Lounge';
}

function renderRoute() {
  if (!ctx.boot) return;
  document.querySelectorAll('.pl-nav-link').forEach((btn) => {
    btn.classList.toggle('is-active', btn.dataset.route === ctx.route);
  });
  footer.hidden = ctx.route === 'ops';

  if (ctx.route === 'menu') root.innerHTML = renderMenuView(ctx);
  else if (ctx.route === 'combos') root.innerHTML = renderCombosPage(ctx);
  else if (ctx.route === 'story') root.innerHTML = renderStoryPage(ctx);
  else if (ctx.route === 'track') root.innerHTML = renderTrackPage(ctx);
  else if (ctx.route === 'ops') root.innerHTML = getToken() ? renderOpsShell() : renderOpsLogin();

  if (ctx.activeDishId && !dishDrawer.hidden) dishDrawer.innerHTML = renderDishDrawer(ctx.activeDishId, ctx);
  if (ctx.cartOpen && !cartDrawer.hidden) cartDrawer.innerHTML = renderCartDrawer(ctx);
  updateCartBadges();
}

async function navigate(route, opsTab = null) {
  ctx.route = route;
  if (opsTab) opsState.tab = opsTab;
  document.getElementById('primary-nav')?.classList.remove('is-open');
  if (window.location.hash !== `#${route}`) history.replaceState(null, '', `#${route}`);
  if (route === 'ops' && getToken()) await loadOps();
  if (route === 'track' && customerState.trackId) await lookupOrder(customerState.trackId, true);
  renderRoute();
  window.scrollTo({ top: 0, behavior: 'instant' });
}

async function refreshBootstrap() {
  try {
    ctx.boot = await api.bootstrap();
  } catch (e) {
    toast('Failed to refresh live menu.', 'bad');
  }
}

async function loadOps() {
  try {
    opsState.data = await api.opsState();
  } catch (e) {
    if (e.status === 401) {
      setToken('');
      opsState.data = null;
    } else {
      toast(e.message, 'bad');
    }
  }
}

async function lookupOrder(id, silent = false) {
  const clean = String(id || '').trim();
  if (!clean) return;
  customerState.trackId = clean;
  try {
    customerState.trackData = await api.getOrder(clean);
    localStorage.setItem('pl_last_order', clean);
    renderRoute();
  } catch (e) {
    customerState.trackData = null;
    if (!silent) toast(e.message, 'bad');
    renderRoute();
  }
}

/* ===== Command Palette (⌘K / Ctrl+K) ===== */
function openCmdk() {
  closeDrawers();
  cmdkModal.hidden = false;
  cmdkBackdrop.hidden = false;
  const input = document.getElementById('cmdk-input');
  input.value = '';
  renderCmdkList('');
  setTimeout(() => input.focus(), 30);
}

function renderCmdkList(q) {
  const listEl = document.getElementById('cmdk-list');
  const query = q.trim().toLowerCase();
  const actions = [
    { label: 'Explore full menu', meta: 'Navigation', run: () => navigate('menu') },
    { label: 'Tasting sets & combos', meta: 'Bundle savings', run: () => navigate('combos') },
    { label: 'Track an order live', meta: 'Real-time SSE', run: () => navigate('track') },
    { label: 'Open Operations OS & KDS', meta: 'Staff console', run: () => navigate('ops', 'kds') },
    { label: 'Executive Analytics Suite', meta: 'Margins & forecast', run: () => navigate('ops', 'analytics') },
    { label: 'Open cart drawer', meta: 'Checkout', run: () => openCartDrawer() },
  ];
  const dishes = Object.values(ctx.boot?.menu || {}).map((d) => ({
    label: d.name,
    meta: `${d.category} · ${money(d.price, ctx.boot?.settings?.currency_symbol || '₹')}`,
    run: () => openDishDrawer(d.id),
  }));
  const items = [...actions, ...dishes].filter((i) => !query || `${i.label} ${i.meta}`.toLowerCase().includes(query)).slice(0, 10);
  window._cmdkRuns = items.map((i) => i.run);
  listEl.innerHTML = items.length
    ? items.map((i, idx) => `<button class="pl-cmdk-item" data-cmdk-idx="${idx}"><span>${esc(i.label)}</span><small>${esc(i.meta)}</small></button>`).join('')
    : '<div class="muted" style="padding:18px;text-align:center">No matches</div>';
}

/* ===== Global Click Delegation ===== */
document.addEventListener('click', async (e) => {
  // Route links
  const routeEl = e.target.closest('[data-route]');
  if (routeEl) {
    e.preventDefault();
    await navigate(routeEl.dataset.route, routeEl.dataset.opsTab || null);
    return;
  }
  // Command palette item
  const cmdItem = e.target.closest('[data-cmdk-idx]');
  if (cmdItem) {
    const fn = window._cmdkRuns?.[Number(cmdItem.dataset.cmdkIdx)];
    closeDrawers();
    if (fn) fn();
    return;
  }

  const actEl = e.target.closest('[data-act]');
  const stop = e.target.closest('[data-stop]');
  if (!actEl) return;
  const act = actEl.dataset.act;
  if (stop) e.stopPropagation();

  // Prevent card click when clicking nested controls
  if (act === 'open-dish' && stop) return;

  try {
    if (act === 'close-drawers') return closeDrawers();
    if (act === 'customize-dish') return openCustomizeBox(actEl.dataset.id);
    if (act === 'cust-opt' && ctx.custDraft) {
      ctx.custDraft.options[actEl.dataset.group] = actEl.dataset.val;
      soundStepTick();
      genericModal.innerHTML = renderCustomizeModal(ctx.custDraft.dishId, ctx.custDraft, ctx);
      return;
    }
    if (act === 'cust-addon' && ctx.custDraft) {
      e.preventDefault();
      const aid = actEl.dataset.addon;
      if (ctx.custDraft.addons.has(aid)) ctx.custDraft.addons.delete(aid);
      else ctx.custDraft.addons.add(aid);
      genericModal.innerHTML = renderCustomizeModal(ctx.custDraft.dishId, ctx.custDraft, ctx);
      return;
    }
    if (act === 'cust-qty' && ctx.custDraft) {
      ctx.custDraft.qty = Math.max(1, Math.min(20, ctx.custDraft.qty + Number(actEl.dataset.delta)));
      genericModal.innerHTML = renderCustomizeModal(ctx.custDraft.dishId, ctx.custDraft, ctx);
      return;
    }
    if (act === 'cust-save' && ctx.custDraft) {
      const dr = ctx.custDraft;
      const dish = ctx.boot.menu[dr.dishId];
      if (!dish) return;
      ctx.cart[dr.dishId] = Math.min(50, Number(ctx.cart[dr.dishId] || 0) + dr.qty);
      const pickedAddons = (dish.meta?.addons || []).filter((a) => dr.addons.has(a.id));
      pickedAddons.forEach((a) => ctx.addonsList.push({ item_id: dr.dishId, name: a.name, price: a.price, qty: dr.qty }));
      const parts = [
        ...Object.values(dr.options),
        ...pickedAddons.map((a) => `+${a.name}`),
      ];
      const noteText = (document.getElementById('cust-item-note')?.value || dr.note || '').trim();
      if (noteText) parts.push(`Note: ${noteText}`);
      ctx.customLines.push({
        dish_id: dr.dishId,
        dish_name: dish.name,
        qty: dr.qty,
        options: { ...dr.options },
        addons: pickedAddons.map((a) => ({ id: a.id, name: a.name, price: a.price })),
        note: noteText,
        summary: parts.join(' · '),
      });
      ctx.custDraft = null;
      saveCart();
      closeDrawers();
      soundOrderConfirmed();
      toast(`Customized ${dr.qty}× ${dish.name} added!`, 'ok');
      openCartDrawer();
      return;
    }
    if (act === 'remove-custom-line') {
      const idx = Number(actEl.dataset.idx);
      const removed = ctx.customLines.splice(idx, 1)[0];
      if (removed) {
        // Also reduce cart count and matching add-ons cleanly
        const left = Number(ctx.cart[removed.dish_id] || 0) - Number(removed.qty || 1);
        if (left <= 0) delete ctx.cart[removed.dish_id];
        else ctx.cart[removed.dish_id] = left;
        (removed.addons || []).forEach((ra) => {
          const ai = ctx.addonsList.findIndex((a) => a.item_id === removed.dish_id && a.name === ra.name);
          if (ai !== -1) ctx.addonsList.splice(ai, 1);
        });
      }
      saveCart();
      return renderRoute();
    }
    if (act === 'open-dish') return openDishDrawer(actEl.dataset.id);
    if (act === 'set-cat') { customerState.filterCat = actEl.dataset.val; return renderRoute(); }
    if (act === 'set-mode') { customerState.filterMode = actEl.dataset.val; return renderRoute(); }
    if (act === 'clear-filters') { customerState.filterCat = 'All'; customerState.filterMode = 'all'; customerState.search = ''; return renderRoute(); }

    if (act === 'cart-inc') {
      const id = actEl.dataset.id;
      ctx.cart[id] = Math.min(50, Number(ctx.cart[id] || 0) + 1);
      saveCart();
      renderRoute();
      return;
    }
    if (act === 'cart-dec') {
      const id = actEl.dataset.id;
      const n = Number(ctx.cart[id] || 0) - 1;
      if (n <= 0) delete ctx.cart[id];
      else ctx.cart[id] = n;
      saveCart();
      renderRoute();
      return;
    }
    if (act === 'add-combo') {
      const c = (ctx.boot.combos || []).find((x) => x.id === actEl.dataset.id);
      if (c) {
        c.items.forEach((id) => { if (ctx.boot.menu[id]?.available) ctx.cart[id] = Number(ctx.cart[id] || 0) + 1; });
        saveCart();
        toast(`Added ${c.name} to your order!`, 'ok');
        openCartDrawer();
      }
      return;
    }
    if (act === 'set-spice') {
      customerState.spiceChoice[actEl.dataset.id] = actEl.dataset.val;
      dishDrawer.innerHTML = renderDishDrawer(actEl.dataset.id, ctx);
      return;
    }
    if (act === 'toggle-addon') {
      e.preventDefault();
      const set = (customerState.selectedAddons[actEl.dataset.id] ||= new Set());
      const aid = actEl.dataset.addon;
      if (set.has(aid)) set.delete(aid);
      else set.add(aid);
      dishDrawer.innerHTML = renderDishDrawer(actEl.dataset.id, ctx);
      return;
    }
    if (act === 'drawer-add') {
      const id = actEl.dataset.id;
      const dish = ctx.boot.menu[id];
      ctx.cart[id] = Math.min(50, Number(ctx.cart[id] || 0) + 1);
      const chosen = customerState.selectedAddons[id] || new Set();
      (dish.meta?.addons || []).forEach((a) => {
        if (chosen.has(a.id)) ctx.addonsList.push({ item_id: id, name: a.name, price: a.price, qty: 1 });
      });
      chosen.clear();
      saveCart();
      toast(`Added ${dish.name}`, 'ok');
      openCartDrawer();
      return;
    }

    // Interactive Priority Queue demo
    if (act === 'sim-express') {
      const num = 1044 + customerState.simQueue.length;
      customerState.simQueue.unshift({ id: String(num), label: 'You · Express Order', tier: 'Express', eta: 6 });
      customerState.simQueue = customerState.simQueue.slice(0, 6);
      return renderRoute();
    }
    if (act === 'sim-standard') {
      const num = 1044 + customerState.simQueue.length;
      customerState.simQueue.push({ id: String(num), label: 'Guest · Standard Order', tier: 'Standard', eta: 24 + customerState.simQueue.length * 2 });
      customerState.simQueue = customerState.simQueue.slice(0, 6);
      return renderRoute();
    }
    if (act === 'sim-reset') {
      customerState.simQueue = [
        { id: '1041', label: 'Aarav · Paneer Tikka Wrap', tier: 'Standard', eta: 11 },
        { id: '1042', label: 'Design Team · 9 Items', tier: 'Bulk', eta: 18 },
        { id: '1043', label: 'Meera · Butter Chicken Bowl', tier: 'Standard', eta: 22 },
      ];
      return renderRoute();
    }

    // Checkout controls
    if (act === 'co-service') { customerState.checkout.service = actEl.dataset.val; customerState.checkout.promo_discount = 0; customerState.checkout.promo_message = ''; return renderRoute(); }
    if (act === 'co-fulfill') { customerState.checkout.fulfillment = actEl.dataset.val; return renderRoute(); }
    if (act === 'co-tip') { customerState.checkout.tip_pct = Number(actEl.dataset.val); return renderRoute(); }
    if (act === 'apply-promo') {
      const code = (document.getElementById('co-promo')?.value || '').trim().toUpperCase();
      customerState.checkout.promo_code = code;
      const t = computeCartTotals(ctx);
      const res = await api.previewPromo(code, t.subtotal + t.addonTotal, customerState.checkout.service);
      customerState.checkout.promo_discount = res.valid ? res.discount : 0;
      customerState.checkout.promo_message = res.message;
      toast(res.message || 'Promo updated', res.valid ? 'ok' : 'bad');
      return renderRoute();
    }
    if (act === 'place-order') {
      const name = (document.getElementById('co-name')?.value || customerState.checkout.customer_name || '').trim();
      if (!name) return toast('Please enter your name for the pass ticket.', 'bad');
      customerState.checkout.customer_name = name;
      localStorage.setItem('pl_guest_name', name);
      const customText = (ctx.customLines || [])
        .map((cl) => `[${cl.qty}x ${cl.dish_name}: ${cl.summary}]`)
        .join(' · ');
      const dishNotesText = Object.entries(customerState.dishNotes || {})
        .filter(([id, n]) => ctx.cart[id] && String(n).trim())
        .map(([id, n]) => `${ctx.boot.menu[id]?.name || id}: ${n.trim()}`)
        .join(' · ');
      const userNotes = (document.getElementById('co-notes')?.value || customerState.checkout.notes || '').trim();
      const combinedNotes = [customText, dishNotesText, userNotes].filter(Boolean).join(' · ');
      const payload = {
        customer_name: name,
        cart: ctx.cart,
        requested_service: customerState.checkout.service,
        notes: combinedNotes,
        promo_code: customerState.checkout.promo_code,
        tip_amount: computeCartTotals(ctx).tip,
        fulfillment: customerState.checkout.fulfillment,
        scheduled_for: document.getElementById('co-slot')?.value || customerState.checkout.scheduled_for,
        spice_preferences: customerState.spiceChoice,
        addons: ctx.addonsList,
      };
      const res = await api.placeOrder(payload);
      const oid = res.order.order_id;
      ctx.cart = {};
      ctx.addonsList = [];
      ctx.customLines = [];
      customerState.checkout.promo_discount = 0;
      customerState.checkout.promo_message = '';
      customerState.checkout.notes = '';
      customerState.dishNotes = {};
      saveCart();
      const rec = [oid, ...JSON.parse(localStorage.getItem('pl_recent_orders') || '[]').filter((x) => x !== oid)].slice(0, 6);
      localStorage.setItem('pl_recent_orders', JSON.stringify(rec));
      customerState.trackId = oid;
      closeDrawers();
      soundOrderPlaced();
      toast(`Order #${oid} successfully placed!`, 'ok');
      await refreshBootstrap();
      await navigate('track');
      return;
    }

    // Tracking & ratings
    if (act === 'track-lookup') return lookupOrder(document.getElementById('track-input')?.value);
    if (act === 'track-chip') return lookupOrder(actEl.dataset.id);
    if (act === 'track-refresh') return lookupOrder(customerState.trackId);
    if (act === 'reorder') {
      const o = customerState.trackData?.order;
      if (o?.items) {
        Object.entries(o.items).forEach(([id, it]) => { ctx.cart[id] = Number(ctx.cart[id] || 0) + Number(it.quantity || 1); });
        saveCart();
        toast('Items reloaded into your order!', 'ok');
        openCartDrawer();
      }
      return;
    }
    if (act === 'set-rating') { customerState.trackRating = Number(actEl.dataset.val); return renderRoute(); }
    if (act === 'submit-rating') {
      const comment = document.getElementById('rate-comment')?.value || '';
      await api.rateOrder(actEl.dataset.id, { rating: customerState.trackRating, comment });
      toast('Thank you! Your verified review is now live.', 'ok');
      if (document.getElementById('rate-comment')) document.getElementById('rate-comment').value = '';
      await refreshBootstrap();
      return;
    }

    // Operations OS
    if (act === 'ops-login') {
      const pin = document.getElementById('ops-pin-input')?.value || '';
      const res = await api.login(pin);
      setToken(res.token);
      toast('Welcome back to Passline OS.', 'ok');
      await loadOps();
      return renderRoute();
    }
    if (act === 'ops-logout') {
      await api.logout().catch(() => {});
      setToken('');
      opsState.data = null;
      return renderRoute();
    }
    if (act === 'ops-tab') { opsState.tab = actEl.dataset.tab; return renderRoute(); }
    if (act === 'ops-toggle-sound') {
      const on = toggleSfx();
      opsState.soundOn = on;
      toast(on ? 'Kitchen sound effects ON' : 'Kitchen sound effects muted');
      return renderRoute();
    }
    if (act === 'ops-dispatch') { const r = await api.dispatch(); soundOrderConfirmed(); toast(r.message, 'ok'); await loadOps(); return renderRoute(); }
    if (act === 'ops-ready') { const r = await api.markReady(actEl.dataset.id); soundOrderReady(); toast(r.message, 'ok'); await loadOps(); return renderRoute(); }
    if (act === 'task-ready') {
      if (actEl.disabled) return;
      actEl.disabled = true;
      try {
        const tid = actEl.dataset.id;
        const r = await api.markTaskReady(tid);
        delete opsState.stepOverrides[tid];
        delete opsState.taskStartTicks[tid];
        soundServiceBell();
        toast(r.message, 'ok');
        await loadOps();
        return renderRoute();
      } finally {
        actEl.disabled = false;
      }
    }
    if (act === 'ops-complete') { const r = await api.markComplete(actEl.dataset.id); soundOrderCompleted(); toast(r.message, 'ok'); await loadOps(); return renderRoute(); }
    if (act === 'ops-cancel') { const r = await api.cancelOrder(actEl.dataset.id); toast(r.message, 'ok'); await loadOps(); return renderRoute(); }
    if (act === 'ops-simulate-rush') { const r = await api.simulateRush(); soundExpressAlert(); toast(r.message, 'ok'); await refreshBootstrap(); await loadOps(); return renderRoute(); }
    if (act === 'ops-simulate-ten') { const r = await api.simulateTen(); soundExpressAlert(); toast(r.message, 'ok'); await refreshBootstrap(); await loadOps(); return renderRoute(); }
    if (act === 'inv-filter') { opsState.invFilter = actEl.dataset.val; return renderRoute(); }
    if (act === 'inv-group') { opsState.invGroup = actEl.dataset.val; return renderRoute(); }
    if (act === 'inv-view') { opsState.invView = actEl.dataset.val; return renderRoute(); }
    if (act === 'restock') { const r = await api.restock(actEl.dataset.name, Number(actEl.dataset.qty)); toast(r.message, 'ok'); await refreshBootstrap(); await loadOps(); return renderRoute(); }
    if (act === 'open-req-restock') {
      const name = actEl.dataset.name;
      const unit = actEl.dataset.unit || 'units';
      const qty = actEl.dataset.qty || 3;
      openModal(`
        <h3 style="margin-bottom:6px">Request Restock</h3>
        <p class="muted" style="margin:0 0 18px;font-size:.88rem">Flag <strong style="color:var(--ink)">${esc(name)}</strong> directly on the manager restock queue.</p>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
          <div class="pl-field"><label>Quantity (${esc(unit)})</label><input class="pl-input" type="number" step="0.5" min="0.5" id="rq-qty" value="${esc(qty)}"/></div>
          <div class="pl-field"><label>Urgency</label>
            <select class="pl-select" id="rq-urg"><option value="Urgent">Urgent (Service risk)</option><option value="Standard">Standard (Next run)</option></select>
          </div>
        </div>
        <div class="pl-field"><label>Requested by (Chef / Station)</label><input class="pl-input" id="rq-chef" value="Chef Aarav · Hearth"/></div>
        <div class="pl-field"><label>Note (optional)</label><input class="pl-input" id="rq-note" placeholder="e.g. Half prep left before dinner rush"/></div>
        <div style="display:flex;gap:10px;margin-top:10px">
          <button class="btn btn--primary" data-act="submit-req-restock" data-name="${esc(name)}">Send Restock Request</button>
          <button class="btn" data-act="close-drawers">Cancel</button>
        </div>
      `);
      return;
    }
    if (act === 'submit-req-restock') {
      const r = await api.requestRestock({
        name: actEl.dataset.name,
        quantity: Number(document.getElementById('rq-qty').value),
        urgency: document.getElementById('rq-urg').value,
        requested_by: document.getElementById('rq-chef').value,
        note: document.getElementById('rq-note').value,
      });
      closeDrawers();
      toast(r.message, 'ok');
      soundExpressAlert();
      await loadOps();
      return renderRoute();
    }
    if (act === 'fulfill-request') {
      const r = await api.fulfillRestock(actEl.dataset.id);
      toast(r.message, 'ok');
      await refreshBootstrap();
      await loadOps();
      return renderRoute();
    }
    if (act === 'dismiss-request') {
      const r = await api.dismissRestock(actEl.dataset.id);
      toast(r.message, 'ok');
      await loadOps();
      return renderRoute();
    }
    if (act === 'station-pull') {
      const r = await api.stationPull(actEl.dataset.name);
      soundOrderConfirmed();
      toast(r.message, 'ok');
      await loadOps();
      return renderRoute();
    }
    if (act === 'set-step') {
      opsState.stepOverrides[actEl.dataset.id] = Number(actEl.dataset.step);
      opsState.taskStartTicks[actEl.dataset.id] = opsState.tick;
      soundStepTick();
      patchStationsLive();
      return;
    }
    if (act === 'open-add-ingredient') {
      openModal(`
        <h3 style="margin-bottom:16px">Add New Ingredient</h3>
        <div class="pl-field"><label>Ingredient name</label><input class="pl-input" id="ing-name" placeholder="e.g. Saffron Oil"/></div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
          <div class="pl-field"><label>Initial stock</label><input class="pl-input" type="number" step="0.1" id="ing-stock" value="5"/></div>
          <div class="pl-field"><label>Unit</label><input class="pl-input" id="ing-unit" value="kg"/></div>
          <div class="pl-field"><label>Minimum par</label><input class="pl-input" type="number" step="0.1" id="ing-min" value="1"/></div>
          <div class="pl-field"><label>Cost / unit (₹)</label><input class="pl-input" type="number" step="1" id="ing-cost" value="250"/></div>
        </div>
        <div style="display:flex;gap:10px;margin-top:10px">
          <button class="btn btn--primary" data-act="submit-add-ingredient">Save ingredient</button>
          <button class="btn" data-act="close-drawers">Cancel</button>
        </div>
      `);
      return;
    }
    if (act === 'submit-add-ingredient') {
      const r = await api.addIngredient({
        name: document.getElementById('ing-name').value,
        stock: Number(document.getElementById('ing-stock').value),
        unit: document.getElementById('ing-unit').value,
        minimum_stock: Number(document.getElementById('ing-min').value),
        cost_per_unit: Number(document.getElementById('ing-cost').value),
      });
      closeDrawers();
      toast(r.message, 'ok');
      await loadOps();
      return renderRoute();
    }
    if (act === 'open-add-station') {
      openModal(`
        <h3 style="margin-bottom:16px">Add Workstation</h3>
        <div class="pl-field"><label>Station name</label><input class="pl-input" id="st-name" placeholder="Station 5"/></div>
        <div class="pl-field"><label>Specialty</label><input class="pl-input" id="st-spec" value="Cold Bar & Sides"/></div>
        <div class="pl-field"><label>Lead chef</label><input class="pl-input" id="st-chef" value="Chef Vikram"/></div>
        <div style="display:flex;gap:10px;margin-top:10px">
          <button class="btn btn--primary" data-act="submit-add-station">Add station</button>
          <button class="btn" data-act="close-drawers">Cancel</button>
        </div>
      `);
      return;
    }
    if (act === 'submit-add-station') {
      const r = await api.addStation({
        name: document.getElementById('st-name').value,
        specialty: document.getElementById('st-spec').value,
        chef: document.getElementById('st-chef').value,
      });
      closeDrawers();
      toast(r.message, 'ok');
      await loadOps();
      return renderRoute();
    }
    if (act === 'delete-station') {
      const r = await api.deleteStation(actEl.dataset.name);
      toast(r.message, 'ok');
      await loadOps();
      return renderRoute();
    }
    if (act === 'save-settings') {
      await api.updateSettings({
        gst_percent: Number(document.getElementById('set-gst').value),
        express_surcharge_percent: Number(document.getElementById('set-express').value),
        bulk_order_threshold: Number(document.getElementById('set-bulk').value),
        bottleneck_minutes: Number(document.getElementById('set-sla').value),
        currency_symbol: document.getElementById('set-cur').value,
      });
      toast('Settings saved & broadcast live.', 'ok');
      await refreshBootstrap();
      await loadOps();
      return renderRoute();
    }
    if (act === 'ops-reset-demo') {
      await api.resetDemo();
      toast('Demo data reset.', 'ok');
      await refreshBootstrap();
      await loadOps();
      return renderRoute();
    }
  } catch (err) {
    toast(err.message || 'Action failed', 'bad');
  }
});

/* ===== Inputs & File Upload ===== */
document.addEventListener('input', (e) => {
  if (e.target.id === 'menu-search-input') {
    customerState.search = e.target.value;
    const pos = e.target.selectionStart;
    renderRoute();
    const inp = document.getElementById('menu-search-input');
    if (inp) { inp.focus(); inp.setSelectionRange(pos, pos); }
  } else if (e.target.id === 'co-name') {
    customerState.checkout.customer_name = e.target.value;
  } else if (e.target.id === 'co-notes') {
    customerState.checkout.notes = e.target.value;
  } else if (e.target.id === 'dish-custom-note') {
    customerState.dishNotes[e.target.dataset.id] = e.target.value;
  } else if (e.target.id === 'cust-item-note' && ctx.custDraft) {
    ctx.custDraft.note = e.target.value;
  } else if (e.target.id === 'ops-order-search') {
    opsState.orderQuery = e.target.value;
    const pos = e.target.selectionStart;
    renderRoute();
    const inp = document.getElementById('ops-order-search');
    if (inp) { inp.focus(); inp.setSelectionRange(pos, pos); }
  } else if (e.target.id === 'ops-inv-search') {
    opsState.invSearch = e.target.value;
    const pos = e.target.selectionStart;
    renderRoute();
    const inp = document.getElementById('ops-inv-search');
    if (inp) { inp.focus(); inp.setSelectionRange(pos, pos); }
  } else if (e.target.id === 'cmdk-input') {
    renderCmdkList(e.target.value);
  }
});

document.addEventListener('change', async (e) => {
  if (e.target.id === 'co-slot') {
    customerState.checkout.scheduled_for = e.target.value;
  } else if (e.target.id === 'ops-order-status') {
    opsState.orderFilter = e.target.value;
    renderRoute();
  } else if (e.target.dataset.act === 'upload-photo' && e.target.files?.[0]) {
    try {
      const r = await api.uploadPhoto(e.target.dataset.id, e.target.files[0]);
      toast(r.message, 'ok');
      await refreshBootstrap();
      await loadOps();
      renderRoute();
    } catch (err) {
      toast(err.message, 'bad');
    }
  }
});

/* ===== Header & Shortcuts ===== */
document.getElementById('jazz-toggle')?.addEventListener('click', () => {
  const playing = toggleJazz();
  syncJazzButton();
  toast(playing ? 'Now playing: Passline Bistro Jazz' : 'Background jazz paused');
});
document.getElementById('cart-trigger').addEventListener('click', openCartDrawer);
document.getElementById('mobile-cart-pill').addEventListener('click', openCartDrawer);
document.getElementById('cmdk-trigger').addEventListener('click', openCmdk);
document.getElementById('mobile-nav-toggle').addEventListener('click', () => {
  document.getElementById('primary-nav').classList.toggle('is-open');
});
[dishBackdrop, cartBackdrop, modalBackdrop, cmdkBackdrop].forEach((b) => b.addEventListener('click', closeDrawers));

document.addEventListener('keydown', (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault();
    openCmdk();
  } else if (e.key === 'Escape') {
    closeDrawers();
  } else if (e.key === 'Enter' && e.target.id === 'ops-pin-input') {
    document.querySelector('[data-act="ops-login"]')?.click();
  } else if (e.key === 'Enter' && e.target.id === 'track-input') {
    lookupOrder(e.target.value);
  }
});

/* ===== Boot ===== */
async function init() {
  hydrateIcons();
  await refreshBootstrap();
  const initialHash = (window.location.hash || '#menu').replace('#', '');
  ctx.route = ['menu', 'combos', 'track', 'story', 'ops'].includes(initialHash) ? initialHash : 'menu';
  if (ctx.route === 'ops' && getToken()) await loadOps();
  if (ctx.route === 'track' && customerState.trackId) await lookupOrder(customerState.trackId, true);
  renderRoute();
  syncJazzButton();
  opsState.soundOn = audioState.sfxOn;

  // Resume jazz gracefully on first interaction if the user previously turned it on
  if (audioState.musicOn) {
    const resumeOnce = () => { if (audioState.musicOn) startJazz(); syncJazzButton(); };
    document.addEventListener('pointerdown', resumeOnce, { once: true });
  }

  // Zero-flicker live step progression (patches only changed DOM nodes!)
  setInterval(() => {
    if (ctx.route === 'ops' && opsState.tab === 'stations' && getToken() && opsState.data) {
      opsState.tick += 4;
      const hasActive = Object.values(opsState.data.active_item_by_station || {}).some(Boolean);
      if (hasActive) patchStationsLive();
    }
  }, 4000);

  // Live SSE feed for instant cross-tab updates + hospitality audio cues!
  connectEvents(
    async (ev) => {
      await refreshBootstrap();
      if (ev.type === 'order_updated' && ev.data?.order_id === customerState.trackId) {
        if (ev.data.status === 'Preparing') {
          soundOrderConfirmed();
          toast(`Order #${ev.data.order_id} confirmed & on the flame!`, 'ok');
        } else if (ev.data.status === 'Ready') {
          soundOrderReady();
          toast(`Order #${ev.data.order_id} is ready to collect!`, 'ok');
        } else if (ev.data.status === 'Completed') {
          soundOrderCompleted();
        }
      }
      if (ctx.route === 'ops' && getToken()) {
        if (ev.type === 'order_created') {
          if (ev.data?.tier === 'Express') soundExpressAlert();
          else soundOrderConfirmed();
          toast(`New ${ev.data?.tier || ''} order #${ev.data?.order_id} from ${ev.data?.customer}!`, 'ok');
        }
        await loadOps();
      }
      if (ctx.route === 'track' && customerState.trackId && (!ev.data?.order_id || ev.data.order_id === customerState.trackId)) {
        await lookupOrder(customerState.trackId, true);
      } else {
        renderRoute();
      }
    },
    (online) => {
      const badge = document.getElementById('footer-sse-status');
      if (badge) badge.innerHTML = `<i class="pl-dot-live" style="background:${online ? 'var(--ok)' : 'var(--warn)'}"></i> ${online ? 'Live feed connected' : 'Reconnecting…'}`;
    }
  );
}

init();
