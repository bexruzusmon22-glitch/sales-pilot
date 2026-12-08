import { useEffect, useMemo, useRef, useState } from 'react';
import { Home, Grid2x2, ShoppingBag, ClipboardList, User, X } from 'lucide-react';
import { api, telegram } from '../api.js';
import { HomeScreen, CatalogScreen, ProductSheet } from './CatalogScreens.jsx';
import { CartScreen } from './CartScreens.jsx';
import { OrdersScreen, OrderDetail, ProfileScreen } from './AccountScreens.jsx';
import { QuizScreen, InfoScreen, ContactsScreen } from './InfoScreens.jsx';

const CART_KEY = 'sp_cart';

/** Old carts (before volumes existed) have no variant_id; they are dropped instead of breaking checkout. */
function loadCart() {
  try {
    return JSON.parse(localStorage.getItem(CART_KEY) || '[]').filter((l) => l && l.variant_id);
  } catch { return []; }
}

export default function ShopApp() {
  const [tab, setTab] = useState('home');
  const [page, setPage] = useState(null); // 'quiz' | 'info' | 'contacts' | null (full-screen pages)
  const [store, setStore] = useState(null);
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [cart, setCart] = useState(loadCart);
  const [selected, setSelected] = useState(null);
  const [openOrder, setOpenOrder] = useState(null);
  const [toast, setToast] = useState('');
  const toastTimer = useRef(null);
  const cur = store?.currency || 'UZS';

  const notify = (text) => {
    setToast(text);
    clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToast(''), 3000);
  };

  const loadCatalog = async () => {
    setLoading(true);
    setLoadError('');
    try {
      const [s, p] = await Promise.all([api('/store'), api('/products?limit=200')]);
      setStore(s);
      setProducts(p);
    } catch (e) {
      setLoadError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCatalog();
    // Stops the Mini App from closing when the user drags on the sheet (Telegram gesture).
    try { telegram?.disableVerticalSwipes?.(); } catch { /* older Telegram clients */ }
  }, []);
  useEffect(() => {
    try { localStorage.setItem(CART_KEY, JSON.stringify(cart)); } catch { /* storage blocked */ }
  }, [cart]);

  const cartCount = cart.reduce((n, l) => n + l.qty, 0);
  const subtotal = useMemo(() => cart.reduce((s, l) => s + l.price * l.qty, 0), [cart]);

  const openProduct = (p) => {
    setSelected(p);
    api(`/products/${p.id}`).catch(() => {}); // counts a view for the popularity ranking
  };

  const addToCart = (p, v, qty = 1) => {
    if (p.stock_status !== 'available') return notify('Bu mahsulot hozir sotuvda emas');
    setCart((old) => {
      const found = old.find((l) => l.variant_id === v.id);
      const current = found ? found.qty : 0;
      if (current + qty > v.stock_qty) {
        notify(`Qoldiq: ${v.stock_qty} dona`);
        return old;
      }
      if (found) return old.map((l) => (l.variant_id === v.id ? { ...l, qty: l.qty + qty } : l));
      return [...old, {
        variant_id: v.id, product_id: p.id, name: p.name, volume_ml: v.volume_ml, price: v.price,
        image_url: p.image_url, stock_qty: v.stock_qty, qty,
      }];
    });
    notify('Savatga qo‘shildi');
  };

  const fullPage = page === 'quiz' ? (
    <QuizScreen cur={cur} onBack={() => setPage(null)} onOpen={openProduct} />
  ) : page === 'info' ? (
    <InfoScreen onBack={() => setPage(null)} />
  ) : page === 'contacts' ? (
    <ContactsScreen store={store} onBack={() => setPage(null)} />
  ) : null;

  const screen = fullPage || (openOrder ? (
    <OrderDetail orderId={openOrder} onBack={() => setOpenOrder(null)} notify={notify} currency={cur} />
  ) : tab === 'home' ? (
    <HomeScreen store={store} products={products} loading={loading} error={loadError} retry={loadCatalog}
      onOpen={openProduct} onQuiz={() => setPage('quiz')} onInfo={() => setPage('info')} cur={cur} />
  ) : tab === 'catalog' ? (
    <CatalogScreen products={products} loading={loading} error={loadError} retry={loadCatalog}
      onOpen={openProduct} cur={cur} />
  ) : tab === 'cart' ? (
    <CartScreen cart={cart} setCart={setCart} subtotal={subtotal} store={store} notify={notify}
      onOrdered={(order) => { setCart([]); setOpenOrder(order.id); notify('Buyurtma yaratildi'); }}
      onBrowse={() => setTab('catalog')} />
  ) : tab === 'orders' ? (
    <OrdersScreen onOpen={setOpenOrder} currency={cur} />
  ) : (
    <ProfileScreen notify={notify} onContacts={() => setPage('contacts')} onInfo={() => setPage('info')} />
  ));

  const goTab = (id) => { setPage(null); setOpenOrder(null); setTab(id); };

  return (
    <div className="shop">
      <header className="shophead">
        <div className="brand">✦ {store?.store_name || 'Aromastilist'}</div>
        {telegram?.initDataUnsafe?.user ? null : <span className="badge-muted">Preview</span>}
      </header>

      {screen}

      {selected && (
        <div className="modalback" onClick={() => setSelected(null)}>
          <div className="modal pc-modal" onClick={(e) => e.stopPropagation()}>
            <button className="close" aria-label="Yopish" onClick={() => setSelected(null)}><X size={18} /></button>
            <ProductSheet product={selected} cur={cur}
              onAdd={(v, qty) => { addToCart(selected, v, qty); setSelected(null); }} />
          </div>
        </div>
      )}

      <nav className="bottomnav" aria-label="Asosiy menyu">
        {[
          ['home', 'Главная', Home],
          ['catalog', 'Каталог', Grid2x2],
          ['cart', 'Корзина', ShoppingBag],
          ['orders', 'Заказы', ClipboardList],
          ['profile', 'Профиль', User],
        ].map(([id, label, Icon]) => (
          <button key={id} className={tab === id && !openOrder && !page ? 'active' : ''} onClick={() => goTab(id)}>
            <span className="navicon">
              <Icon size={20} />
              {id === 'cart' && cartCount > 0 && <b className="navbadge">{cartCount}</b>}
            </span>
            <small>{label}</small>
          </button>
        ))}
      </nav>

      {toast && <div className="toast" role="status">{toast}</div>}
    </div>
  );
}
