/* Passline OS API client, SSE live stream, and Web Audio pass-bell chime. */

const TOKEN_KEY = 'passline_ops_token';

export function getToken() {
  return localStorage.getItem(TOKEN_KEY) || '';
}
export function setToken(t) {
  if (t) localStorage.setItem(TOKEN_KEY, t);
  else localStorage.removeItem(TOKEN_KEY);
}

async function req(url, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (options.auth) headers['Authorization'] = `Bearer ${getToken()}`;
  if (options.body && !(options.body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(options.body);
  }
  const res = await fetch(url, { ...options, headers });
  const isJson = (res.headers.get('content-type') || '').includes('application/json');
  const data = isJson ? await res.json() : await res.text();
  if (!res.ok) {
    const err = new Error((data && data.detail) || res.statusText || 'Request failed');
    err.status = res.status;
    throw err;
  }
  return data;
}

export const api = {
  bootstrap: () => req('/api/bootstrap'),
  previewPromo: (code, subtotal, requested_service) =>
    req('/api/promo/preview', { method: 'POST', body: { code, subtotal, requested_service } }),
  placeOrder: (payload) => req('/api/orders', { method: 'POST', body: payload }),
  getOrder: (id) => req(`/api/orders/${encodeURIComponent(id)}`),
  rateOrder: (id, payload) => req(`/api/orders/${encodeURIComponent(id)}/rate`, { method: 'POST', body: payload }),

  login: (pin) => req('/api/manager/login', { method: 'POST', body: { pin } }),
  logout: () => req('/api/manager/logout', { method: 'POST', auth: true }),
  opsState: () => req('/api/manager/state', { auth: true }),
  dispatch: () => req('/api/manager/dispatch', { method: 'POST', auth: true }),
  markReady: (id) => req(`/api/manager/orders/${encodeURIComponent(id)}/ready`, { method: 'POST', auth: true }),
  markTaskReady: (taskId) => req(`/api/manager/tasks/${encodeURIComponent(taskId)}/ready`, { method: 'POST', auth: true }),
  markComplete: (id) => req(`/api/manager/orders/${encodeURIComponent(id)}/complete`, { method: 'POST', auth: true }),
  cancelOrder: (id) => req(`/api/manager/orders/${encodeURIComponent(id)}/cancel`, { method: 'POST', auth: true }),
  restock: (name, quantity) => req('/api/manager/inventory/restock', { method: 'POST', auth: true, body: { name, quantity } }),
  requestRestock: (payload) => req('/api/manager/inventory/restock-request', { method: 'POST', auth: true, body: payload }),
  fulfillRestock: (id) => req(`/api/manager/inventory/restock-request/${encodeURIComponent(id)}/fulfill`, { method: 'POST', auth: true }),
  dismissRestock: (id) => req(`/api/manager/inventory/restock-request/${encodeURIComponent(id)}`, { method: 'DELETE', auth: true }),
  stationPull: (name) => req(`/api/manager/stations/${encodeURIComponent(name)}/pull`, { method: 'POST', auth: true }),
  setStock: (name, quantity) => req('/api/manager/inventory/set', { method: 'POST', auth: true, body: { name, quantity } }),
  addIngredient: (payload) => req('/api/manager/inventory/add', { method: 'POST', auth: true, body: payload }),
  saveMenu: (payload) => req('/api/manager/menu', { method: 'POST', auth: true, body: payload }),
  deleteMenu: (id) => req(`/api/manager/menu/${encodeURIComponent(id)}`, { method: 'DELETE', auth: true }),
  uploadPhoto: (id, file) => {
    const fd = new FormData();
    fd.append('file', file);
    return req(`/api/manager/menu/${encodeURIComponent(id)}/photo`, { method: 'POST', auth: true, body: fd });
  },
  addStation: (payload) => req('/api/manager/stations', { method: 'POST', auth: true, body: payload }),
  deleteStation: (name) => req(`/api/manager/stations/${encodeURIComponent(name)}`, { method: 'DELETE', auth: true }),
  updateSettings: (payload) => req('/api/manager/settings', { method: 'PATCH', auth: true, body: payload }),
  simulateRush: () => req('/api/manager/simulate-rush', { method: 'POST', auth: true }),
  simulateTen: () => req('/api/manager/simulate-ten', { method: 'POST', auth: true }),
  resetDemo: () => req('/api/manager/reset-demo', { method: 'POST', auth: true }),
};

export function connectEvents(onEvent, onStatus) {
  const es = new EventSource('/api/events');
  es.onopen = () => onStatus && onStatus(true);
  es.onerror = () => onStatus && onStatus(false);
  es.onmessage = (ev) => {
    try {
      const parsed = JSON.parse(ev.data);
      if (parsed.type !== 'connected') onEvent(parsed);
    } catch {}
  };
  return es;
}

/* Subtle metallic kitchen pass bell using Web Audio API (no external audio assets). */
export function playPassBell(urgent = false) {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(urgent ? 1046 : 880, ctx.currentTime);
    osc.frequency.exponentialRampToValueAtTime(urgent ? 1318 : 660, ctx.currentTime + 0.14);
    gain.gain.setValueAtTime(0.08, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.45);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.48);
  } catch {}
}

export function esc(val) {
  return String(val ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export function money(val, cur = '₹') {
  return `${cur}${Number(val || 0).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
}
