import { useMemo, useState } from 'react';
import { Search, Minus, Plus, Sparkles, ChevronRight } from 'lucide-react';
import { money, imageUrl } from '../api.js';

export const GENDER_LABEL = { male: 'Мужской', female: 'Женский', unisex: 'Унисекс' };
const GENDER_TABS = [['', 'Все'], ['male', 'Мужские'], ['female', 'Женские'], ['unisex', 'Унисекс']];
const SORTS = [['popular', 'По популярности'], ['new', 'Новинки'], ['price_asc', 'Сначала дешевле'], ['price_desc', 'Сначала дороже']];

const splitNotes = (s) => (s || '').split(',').map((x) => x.trim()).filter(Boolean);

export function ProductCard({ p, cur, onOpen }) {
  return (
    <button className="pc-card" onClick={() => onOpen(p)} aria-label={p.name}>
      <span className="pc-img">
        {p.image_url ? <img src={imageUrl(p.image_url)} alt="" loading="lazy" /> : <span className="pc-noimg">✦</span>}
        {!p.in_stock && <span className="pc-out">Нет в наличии</span>}
      </span>
      <small className="pc-brand">{p.brand || GENDER_LABEL[p.gender]}</small>
      <b className="pc-name">{p.name}</b>
      <span className="pc-price">от {money(p.min_price, cur)}</span>
    </button>
  );
}

function Row({ title, items, cur, onOpen }) {
  if (!items.length) return null;
  return (
    <section className="pc-section">
      <h3>{title}</h3>
      <div className="pc-row">
        {items.map((p) => <ProductCard key={p.id} p={p} cur={cur} onOpen={onOpen} />)}
      </div>
    </section>
  );
}

function StateBox({ loading, error, retry }) {
  if (loading) return <div className="state">Yuklanmoqda…</div>;
  if (error) return <div className="state">{error} <button className="textbtn" onClick={retry}>Qayta urinish</button></div>;
  return null;
}

export function HomeScreen({ store, products, loading, error, retry, onOpen, onQuiz, onInfo, cur }) {
  const popular = useMemo(() => [...products].sort((a, b) => b.views - a.views || b.id - a.id).slice(0, 10), [products]);
  const fresh = useMemo(() => [...products].sort((a, b) => b.id - a.id).slice(0, 10), [products]);
  return (
    <main className="page">
      <StateBox loading={loading} error={error} retry={retry} />
      <section className="pc-hero">
        <p className="eyebrow">{store?.store_name || 'Parfyum do‘koni'}</p>
        <h1>Ароматы на любой вкус</h1>
        <p>Оригинальная парфюмерия. Покупайте полный флакон или распив — 2, 5 или 10 мл.</p>
        <div className="pc-hero-actions">
          <button className="primary" onClick={onInfo}>Что такое распив?</button>
        </div>
      </section>
      <button className="pc-quiz" onClick={onQuiz}>
        <Sparkles size={20} />
        <span><b>Персональный подбор</b><small>Ответьте на 3 вопроса — подберём аромат</small></span>
        <ChevronRight size={18} />
      </button>
      <Row title="Самые популярные" items={popular} cur={cur} onOpen={onOpen} />
      <Row title="Новинки" items={fresh} cur={cur} onOpen={onOpen} />
    </main>
  );
}

export function CatalogScreen({ products, loading, error, retry, onOpen, cur }) {
  const [gender, setGender] = useState('');
  const [q, setQ] = useState('');
  const [sort, setSort] = useState('popular');
  const list = useMemo(() => {
    const needle = q.trim().toLowerCase();
    const rows = products.filter((p) => (!gender || p.gender === gender)
      && (!needle || `${p.name} ${p.brand} ${p.description}`.toLowerCase().includes(needle)));
    const by = {
      popular: (a, b) => b.views - a.views,
      new: (a, b) => b.id - a.id,
      price_asc: (a, b) => a.min_price - b.min_price,
      price_desc: (a, b) => b.min_price - a.min_price,
    }[sort];
    return [...rows].sort(by);
  }, [products, gender, q, sort]);

  return (
    <main className="page">
      <h2>Каталог</h2>
      <label className="pc-search">
        <Search size={18} />
        <input type="search" placeholder="Поиск по названию или бренду" value={q} onChange={(e) => setQ(e.target.value)} />
      </label>
      <div className="pc-chips" role="tablist" aria-label="Пол">
        {GENDER_TABS.map(([id, label]) => (
          <button key={id} role="tab" aria-selected={gender === id} className={gender === id ? 'chosen' : ''}
            onClick={() => setGender(id)}>{label}</button>
        ))}
      </div>
      <label className="pc-sort">
        <span>Сортировка</span>
        <select value={sort} onChange={(e) => setSort(e.target.value)}>
          {SORTS.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
        </select>
      </label>
      <StateBox loading={loading} error={error} retry={retry} />
      {!loading && !error && list.length === 0 && <div className="empty">Ничего не найдено</div>}
      <div className="pc-grid">
        {list.map((p) => <ProductCard key={p.id} p={p} cur={cur} onOpen={onOpen} />)}
      </div>
    </main>
  );
}

/** Product detail as a bottom sheet. Volumes are the variants: each has its own price and stock. */
export function ProductSheet({ product: p, cur, onAdd }) {
  const variants = p.variants || [];
  const firstAvail = variants.find((v) => v.stock_qty > 0) || variants[0];
  const [vid, setVid] = useState(firstAvail?.id);
  const [qty, setQty] = useState(1);
  const v = variants.find((x) => x.id === vid) || firstAvail;
  const max = v ? Math.min(99, v.stock_qty) : 0;
  const canBuy = p.stock_status === 'available' && v && v.stock_qty > 0;
  const pick = (id) => { setVid(id); setQty(1); };

  return (
    <div className="pc-sheet">
      <div className="pc-sheet-img">
        {p.image_url ? <img src={imageUrl(p.image_url)} alt={p.name} /> : <span className="pc-noimg">✦</span>}
      </div>
      <small className="pc-brand">{p.brand || GENDER_LABEL[p.gender]}{p.gender ? ` · ${GENDER_LABEL[p.gender]}` : ''}</small>
      <h2>{p.name}</h2>
      {p.description && <p className="muted">{p.description}</p>}

      <NotesBlock title="Верхние ноты" value={p.notes_top} />
      <NotesBlock title="Ноты сердца" value={p.notes_heart} />
      <NotesBlock title="Базовые ноты" value={p.notes_base} />

      <h4>Объём</h4>
      <div className="pc-vols" role="radiogroup" aria-label="Объём">
        {variants.map((x) => (
          <button key={x.id} role="radio" aria-checked={x.id === v?.id} disabled={x.stock_qty <= 0}
            className={x.id === v?.id ? 'chosen' : ''} onClick={() => pick(x.id)}>
            <b>{x.volume_ml ? `${x.volume_ml} мл` : 'Полный'}</b>
            <span>{money(x.price, cur)}</span>
            {x.stock_qty <= 0 && <small>нет</small>}
          </button>
        ))}
      </div>

      <div className="pc-buyrow">
        <div className="qty big">
          <button aria-label="Kamaytirish" disabled={qty <= 1} onClick={() => setQty((n) => Math.max(1, n - 1))}><Minus size={16} /></button>
          <span>{qty}</span>
          <button aria-label="Ko‘paytirish" disabled={qty >= max} onClick={() => setQty((n) => Math.min(max, n + 1))}><Plus size={16} /></button>
        </div>
        <button className="primary wide" disabled={!canBuy} onClick={() => onAdd(v, qty)}>
          {canBuy ? `В корзину · ${money(v.price * qty, cur)}` : 'Нет в наличии'}
        </button>
      </div>
      {v && v.stock_qty > 0 && v.stock_qty <= 3 && <p className="warn">Осталось {v.stock_qty} шт.</p>}
    </div>
  );
}

function NotesBlock({ title, value }) {
  const items = splitNotes(value);
  if (!items.length) return null;
  return (
    <div className="pc-notes">
      <h4>{title}</h4>
      <div>{items.map((n) => <span key={n}>{n}</span>)}</div>
    </div>
  );
}
