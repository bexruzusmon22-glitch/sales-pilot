import { useEffect, useState } from 'react';
import { LayoutDashboard, Package, Tags, ClipboardList, Wallet, Users, MessageCircle, Bell, Settings, LogOut, Store, Menu } from 'lucide-react';
import { api } from '../api.js';
import { Dashboard, ProductsPage, CategoriesPage } from './CatalogAdmin.jsx';
import { OrdersPage, PaymentsPage, CustomersPage, ChatsPage, NotificationsPage, SettingsPage } from './OpsAdmin.jsx';

const TOKEN_KEY = 'sp_admin_token';
const PAGES = [
  ['dashboard', 'Dashboard', LayoutDashboard, Dashboard],
  ['products', 'Mahsulotlar', Package, ProductsPage],
  ['categories', 'Kategoriyalar', Tags, CategoriesPage],
  ['orders', 'Buyurtmalar', ClipboardList, OrdersPage],
  ['payments', 'To‘lovlar', Wallet, PaymentsPage],
  ['customers', 'Mijozlar', Users, CustomersPage],
  ['chats', 'Chatlar', MessageCircle, ChatsPage],
  ['notifications', 'Bildirishnomalar', Bell, NotificationsPage],
  ['settings', 'Sozlamalar', Settings, SettingsPage],
];

export default function AdminApp() {
  const [token, setToken] = useState(() => { try { return sessionStorage.getItem(TOKEN_KEY) || ''; } catch { return ''; } });
  const [page, setPage] = useState('dashboard');
  const [toast, setToast] = useState('');
  const [navOpen, setNavOpen] = useState(false);

  const notify = (text) => {
    setToast(text);
    setTimeout(() => setToast(''), 3500);
  };

  const logout = async () => {
    try { if (token) await api('/admin/logout', { method: 'POST', admin: token }); } catch { /* ignore */ }
    try { sessionStorage.removeItem(TOKEN_KEY); } catch { /* ignore */ }
    setToken('');
  };

  // Every admin call goes through here: an expired session sends the seller back to login.
  const call = async (path, opts = {}) => {
    try {
      return await api(path, { ...opts, admin: token });
    } catch (e) {
      if (e.status === 401) {
        try { sessionStorage.removeItem(TOKEN_KEY); } catch { /* ignore */ }
        setToken('');
        throw new Error('Sessiya tugadi. Qayta kiring.');
      }
      throw e;
    }
  };
  const ctx = { call, notify };

  if (!token) return <Login onToken={(t) => { try { sessionStorage.setItem(TOKEN_KEY, t); } catch { /* ignore */ } setToken(t); }} />;

  const current = PAGES.find(([id]) => id === page) || PAGES[0];
  const Page = current[3];

  return (
    <div className="admin">
      <aside className={navOpen ? 'open' : ''}>
        <div className="brand">✦ SalesPilot</div>
        {PAGES.map(([id, label, Icon]) => (
          <button key={id} className={`side ${page === id ? 'active' : ''}`}
            onClick={() => { setPage(id); setNavOpen(false); }}>
            <Icon size={17} />{label}
          </button>
        ))}
        <div className="grow" />
        <button className="side" onClick={() => { location.hash = ''; }}><Store size={17} />Mini App</button>
        <button className="side" onClick={logout}><LogOut size={17} />Chiqish</button>
      </aside>
      <section className="adminbody">
        <header>
          <button className="menubtn" aria-label="Menyu" onClick={() => setNavOpen((v) => !v)}><Menu size={20} /></button>
          <h2>{current[1]}</h2>
          <span className="muted">Admin</span>
        </header>
        <Page {...ctx} />
      </section>
      {toast && <div className="toast" role="status">{toast}</div>}
    </div>
  );
}

function Login({ onToken }) {
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => { document.title = 'SalesPilot Admin'; }, []);

  async function submit(e) {
    e.preventDefault();
    if (!password || busy) return;
    setBusy(true); setError('');
    try {
      const r = await api('/admin/login', { method: 'POST', body: { password } });
      onToken(r.token);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="login">
      <div className="brand">✦ SalesPilot AI</div>
      <h1>Admin panel</h1>
      <p className="muted">Do‘kon boshqaruviga kirish</p>
      <form onSubmit={submit}>
        <label className="field">
          <span>Admin paroli</span>
          <input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        {error && <p className="warn">{error}</p>}
        <button className="primary wide" disabled={busy}>{busy ? 'Tekshirilmoqda…' : 'Kirish'}</button>
      </form>
      <button className="ghost wide" onClick={() => { location.hash = ''; }}>Do‘konga qaytish</button>
    </main>
  );
}
