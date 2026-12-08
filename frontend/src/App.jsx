import { useEffect, useState } from 'react';
import ShopApp from './shop/ShopApp.jsx';
import AdminApp from './admin/AdminApp.jsx';

// Same build serves both: the Mini App at "/" and the seller panel at "/#admin".
export default function App() {
  const [mode, setMode] = useState(() => (location.hash === '#admin' ? 'admin' : 'shop'));
  useEffect(() => {
    const onHash = () => setMode(location.hash === '#admin' ? 'admin' : 'shop');
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);
  return mode === 'admin' ? <AdminApp /> : <ShopApp />;
}
