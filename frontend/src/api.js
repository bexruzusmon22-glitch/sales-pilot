export const API = import.meta.env.VITE_API_URL || 'http://localhost:8000/api';

const tg = window.Telegram?.WebApp;
export const telegram = tg;
try { tg?.ready(); tg?.expand(); } catch { /* not inside Telegram */ }

export const money = (n, cur = 'UZS') =>
  new Intl.NumberFormat('uz-UZ').format(Number(n) || 0) + ' ' + (cur === 'UZS' ? 'so‘m' : cur);

/**
 * Single request helper.
 * - Customer calls send the Telegram initData (verified server-side).
 * - Admin calls send the session token from /admin/login.
 * Errors are thrown as Error with a readable (Uzbek) message from the backend.
 */
export async function api(path, { method = 'GET', body, admin, headers = {}, isForm = false, raw = false } = {}) {
  const h = { ...headers };
  if (tg?.initData) h['X-Telegram-Init-Data'] = tg.initData;
  if (admin) h['X-Admin-Token'] = admin;
  if (body !== undefined && !isForm) h['Content-Type'] = 'application/json';
  let res;
  try {
    res = await fetch(API + path, {
      method,
      headers: h,
      body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
    });
  } catch {
    throw new Error('Serverga ulanib bo‘lmadi. Internetni tekshiring.');
  }
  if (!res.ok) {
    let detail = 'Xatolik yuz berdi';
    try {
      const data = await res.json();
      if (typeof data.detail === 'string') detail = data.detail;
      else if (Array.isArray(data.detail)) detail = data.detail.map((d) => d.msg).join(', ');
    } catch { /* keep default */ }
    const err = new Error(detail);
    err.status = res.status;
    throw err;
  }
  if (raw) return res;
  return res.json();
}

/** Loads a private file (receipt) with the admin token and returns an object URL. */
export async function adminBlobUrl(path, token) {
  const res = await api(path, { admin: token, raw: true });
  return URL.createObjectURL(await res.blob());
}

export const imageUrl = (u) => (!u ? '' : u.startsWith('http') ? u : API.replace(/\/api$/, '') + u);

export const STATUS_LABEL = {
  new: 'Yangi', confirmed: 'Tasdiqlandi', preparing: 'Tayyorlanmoqda',
  on_the_way: 'Yo‘lda', delivered: 'Yetkazildi', cancelled: 'Bekor qilindi',
};
export const PAY_LABEL = { pending: 'To‘lov kutilmoqda', review: 'Chek tekshirilmoqda', approved: 'To‘landi', rejected: 'Rad etildi' };
export const STOCK_LABEL = { available: 'Mavjud', out_of_stock: 'Tugagan', coming_soon: 'Tez kunda' };
export const ORDER_FLOW = ['new', 'confirmed', 'preparing', 'on_the_way', 'delivered'];

/** SQLite stores UTC as "YYYY-MM-DD HH:MM:SS"; turn it into a Date the browser parses reliably. */
export function parseDbTime(s) {
  if (!s) return null;
  const d = new Date(String(s).replace(' ', 'T') + 'Z');
  return isNaN(d) ? null : d;
}
export const fmtDateTime = (s) => {
  const d = parseDbTime(s);
  return d ? d.toLocaleString('uz-UZ', { dateStyle: 'short', timeStyle: 'short' }) : '—';
};
export const fmtTime = (s) => {
  const d = parseDbTime(s);
  return d ? d.toLocaleTimeString('uz-UZ', { hour: '2-digit', minute: '2-digit' }) : '';
};
