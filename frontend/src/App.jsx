import { useEffect, useState } from 'react';
import ShopApp from './shop/ShopApp.jsx';
import AdminApp from './admin/AdminApp.jsx';

// Same build serves both: the Mini App at "/" and the seller panel.
// Telegram replaces the URL fragment with its own data when opening a Mini App, so the panel
// is also selected by the query string "?admin=1" (the bot uses that link).
const isAdminUrl = () => location.hash === '#admin' || new URLSearchParams(location.search).get('admin') === '1';

export default function App() {
  const [mode, setMode] = useState(() => (isAdminUrl() ? 'admin' : 'shop'));
  useEffect(() => {
    const onHash = () => setMode(isAdminUrl() ? 'admin' : 'shop');
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);
  return mode === 'admin' ? <AdminApp /> : <ShopApp />;
}
