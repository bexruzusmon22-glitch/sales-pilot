import { useEffect, useState } from 'react';
import { Edit3, Trash2, Plus, Image as ImageIcon } from 'lucide-react';
import { money, imageUrl, STOCK_LABEL } from '../api.js';

const EMPTY_PRODUCT = { name: '', brand: '', gender: 'unisex', description: '', notes_top: '', notes_heart: '', notes_base: '', category_id: '', stock_status: 'available', restock_date: '', image_url: '', active: true };

export function Dashboard({ call, notify }) {
  const [s, setS] = useState(null);
  const [error, setError] = useState('');
  useEffect(() => { call('/admin/summary').then(setS).catch((e) => setError(e.message)); }, []);
  if (error) return <div className="empty">{error}</div>;
  if (!s) return <div className="empty">Yuklanmoqda…</div>;
  return (
    <>
      <div className="stats">
        <Stat label="Jami buyurtmalar" value={s.orders} />
        <Stat label="Bugungi buyurtmalar" value={s.today_orders} />
        <Stat label="Daromad" value={money(s.revenue)} />
        <Stat label="Bugungi savdo" value={money(s.today_sales)} />
        <Stat label="Yangi buyurtmalar" value={s.pending} accent={s.pending > 0} />
        <Stat label="Chek tekshiruvi" value={s.payment_review} accent={s.payment_review > 0} />
        <Stat label="Mahsulotlar" value={s.products} />
        <Stat label="Mijozlar" value={s.customers} />
      </div>
      <h3>Kam qolgan / tugagan mahsulotlar</h3>
      {s.low_stock.length === 0 ? <div className="empty">Hammasi yetarli</div> : (
        <div className="adminlist">
          {s.low_stock.map((p) => (
            <div className="row" key={p.id}><span>{p.name}</span><b>{p.stock_qty} dona</b><span className={`pill s-${p.stock_status}`}>{STOCK_LABEL[p.stock_status]}</span></div>
          ))}
        </div>
      )}
    </>
  );
}

function Stat({ label, value, accent }) {
  return <div className={`statcard ${accent ? 'accent' : ''}`}><small>{label}</small><b>{value}</b></div>;
}

export function ProductsPage({ call, notify }) {
  const [products, setProducts] = useState(null);
  const [cats, setCats] = useState([]);
  const [editing, setEditing] = useState(null); // null | {…product} | 'new'
  const [filter, setFilter] = useState('');
  const [error, setError] = useState('');

  const load = () => Promise.all([call('/admin/products'), call('/admin/categories')])
    .then(([p, c]) => { setProducts(p); setCats(c); })
    .catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);

  async function archive(p) {
    if (!confirm(`“${p.name}” do‘kondan olib tashlansinmi? Eski buyurtmalar saqlanib qoladi.`)) return;
    try { await call(`/admin/products/${p.id}`, { method: 'DELETE' }); notify('Arxivlandi'); load(); }
    catch (e) { notify(e.message); }
  }

  if (error) return <div className="empty">{error}</div>;
  if (!products) return <div className="empty">Yuklanmoqda…</div>;
  const shown = products.filter((p) => !filter || p.stock_status === filter);

  return (
    <>
      <div className="toolbar">
        <select value={filter} onChange={(e) => setFilter(e.target.value)} aria-label="Holat filtri">
          <option value="">Barcha holatlar</option>
          {Object.entries(STOCK_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <button className="primary" onClick={() => setEditing('new')}><Plus size={16} /> Mahsulot qo‘shish</button>
      </div>

      {shown.length === 0 ? <div className="empty">Mahsulot yo‘q</div> : (
        <div className="tablewrap">
          <table>
            <thead><tr><th>Rasm</th><th>Nomi</th><th>Kategoriya</th><th>Narx</th><th>Qoldiq</th><th>Holat</th><th></th></tr></thead>
            <tbody>
              {shown.map((p) => (
                <tr key={p.id} className={p.active ? '' : 'archived'}>
                  <td>{p.image_url ? <img className="mini" src={imageUrl(p.image_url)} alt="" /> : <span className="mini ph"><ImageIcon size={14} /></span>}</td>
                  <td><b>{p.name}</b>{!p.active && <small> · arxiv</small>}</td>
                  <td>{cats.find((c) => c.id === p.category_id)?.name || '—'}</td>
                  <td>{money(p.price)}</td>
                  <td>{p.stock_qty}</td>
                  <td><span className={`pill s-${p.stock_status}`}>{STOCK_LABEL[p.stock_status]}</span></td>
                  <td className="actions">
                    <button className="iconbtn-plain" aria-label="Tahrirlash" onClick={() => setEditing(p)}><Edit3 size={16} /></button>
                    {p.active && <button className="iconbtn-plain danger" aria-label="Arxivlash" onClick={() => archive(p)}><Trash2 size={16} /></button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {editing && (
        <ProductForm key={editing === 'new' ? 'new' : editing.id} initial={editing === 'new' ? EMPTY_PRODUCT : editing}
          cats={cats} call={call} notify={notify}
          onClose={() => setEditing(null)} onSaved={() => { setEditing(null); load(); }} />
      )}
    </>
  );
}

function ProductForm({ initial, cats, call, notify, onClose, onSaved }) {
  const [f, setF] = useState({ gender: 'unisex', brand: '', notes_top: '', notes_heart: '', notes_base: '',
    ...initial, category_id: initial.category_id ?? '' });
  // Each volume (2, 5, 10 ml...) is a variant with its own price and stock.
  const [variants, setVariants] = useState(() => (initial.variants?.length
    ? initial.variants.map((v) => ({ ...v, price: String(v.price), stock_qty: String(v.stock_qty) }))
    : [{ volume_ml: 5, price: '', stock_qty: '0', active: true }]));
  const [id, setId] = useState(initial.id || null);
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState({});
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value });

  const setV = (i, k) => (e) => setVariants((old) => old.map((v, j) => (j === i
    ? { ...v, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value } : v)));
  const addV = () => setVariants((old) => [...old, { volume_ml: 10, price: '', stock_qty: '0', active: true }]);
  const dropV = (i) => setVariants((old) => old.map((v, j) => (j === i ? { ...v, active: false } : v)));

  function validate() {
    const e = {};
    if (!f.name.trim()) e.name = 'Nomini kiriting';
    if (!variants.some((v) => v.active)) e.variants = 'Kamida bitta faol hajm kerak';
    if (variants.some((v) => v.active && (v.price === '' || Number(v.price) < 0))) e.variants = 'Har bir hajmga narx kiriting';
    if (variants.some((v) => v.active && Number(v.stock_qty) < 0)) e.variants = 'Qoldiq manfiy bo‘lmasin';
    if (f.stock_status === 'coming_soon' && !/^\d{4}-\d{2}-\d{2}$/.test(f.restock_date || '')) e.restock_date = 'Sana: YYYY-MM-DD';
    setErrors(e);
    return !Object.keys(e).length;
  }

  async function save() {
    if (busy || !validate()) return;
    setBusy(true);
    const body = {
      name: f.name, brand: f.brand || '', gender: f.gender || 'unisex', description: f.description || '',
      notes_top: f.notes_top || '', notes_heart: f.notes_heart || '', notes_base: f.notes_base || '',
      stock_status: f.stock_status, restock_date: f.restock_date || '', image_url: f.image_url || '',
      category_id: f.category_id ? Number(f.category_id) : null, active: !!f.active,
      variants: variants.map((v) => ({
        ...(v.id ? { id: v.id } : {}), volume_ml: Number(v.volume_ml) || 0, price: Number(v.price) || 0,
        stock_qty: Number(v.stock_qty) || 0, active: !!v.active,
      })),
    };
    try {
      if (id) await call(`/admin/products/${id}`, { method: 'PUT', body });
      else { const r = await call('/admin/products', { method: 'POST', body }); setId(r.id); }
      notify('Saqlandi');
      onSaved();
    } catch (e) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function uploadImage(e) {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    if (!id) return notify('Avval mahsulotni saqlang, so‘ng rasm yuklang');
    const fd = new FormData();
    fd.append('file', file);
    try {
      const r = await call(`/admin/products/${id}/image`, { method: 'POST', body: fd, isForm: true });
      setF((old) => ({ ...old, image_url: r.image_url }));
      notify('Rasm yuklandi');
    } catch (err) { notify(err.message); }
  }

  return (
    <div className="modalback" onClick={onClose}>
      <div className="modal" role="dialog" aria-modal="true" onClick={(e) => e.stopPropagation()}>
        <h3>{id ? 'Mahsulotni tahrirlash' : 'Yangi mahsulot'}</h3>
        <div className="formgrid">
          <Field label="Nomi" error={errors.name}><input value={f.name} onChange={set('name')} /></Field>
          <Field label="Brend"><input value={f.brand || ''} onChange={set('brand')} /></Field>
          <Field label="Для кого">
            <select value={f.gender || 'unisex'} onChange={set('gender')}>
              <option value="male">Мужской</option>
              <option value="female">Женский</option>
              <option value="unisex">Унисекс</option>
            </select>
          </Field>
          <Field label="Kategoriya">
            <select value={f.category_id} onChange={set('category_id')}>
              <option value="">— yo‘q —</option>
              {cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </Field>
          <Field label="Holat">
            <select value={f.stock_status} onChange={set('stock_status')}>
              {Object.entries(STOCK_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </Field>
          <Field label="Qayta kelish sanasi" error={errors.restock_date}><input placeholder="YYYY-MM-DD" value={f.restock_date} onChange={set('restock_date')} /></Field>
          <Field label="Верхние ноты (через запятую)" wide><input value={f.notes_top || ''} onChange={set('notes_top')} /></Field>
          <Field label="Ноты сердца (через запятую)" wide><input value={f.notes_heart || ''} onChange={set('notes_heart')} /></Field>
          <Field label="Базовые ноты (через запятую)" wide><input value={f.notes_base || ''} onChange={set('notes_base')} /></Field>
          <Field label="Hajmlar va narxlar" wide error={errors.variants}>
            <div className="variants">
              {variants.map((v, i) => (!v.active ? null : (
                <div className="variant-row" key={v.id || `new${i}`}>
                  <input type="number" min="0" aria-label="Hajm, ml" value={v.volume_ml} onChange={setV(i, 'volume_ml')} placeholder="ml" />
                  <input type="number" min="0" aria-label="Narxi" value={v.price} onChange={setV(i, 'price')} placeholder="Narx" />
                  <input type="number" min="0" aria-label="Qoldiq" value={v.stock_qty} onChange={setV(i, 'stock_qty')} placeholder="Qoldiq" />
                  <button type="button" className="ghost" onClick={() => dropV(i)} aria-label="O‘chirish">✕</button>
                </div>
              )))}
              <button type="button" className="secondary small-btn" onClick={addV}>+ Hajm qo‘shish</button>
              <small className="muted">0 ml = standart (to‘liq flakon). Har bir hajmning narxi va qoldig‘i alohida.</small>
            </div>
          </Field>
          <Field label="Tavsif" wide><textarea value={f.description} onChange={set('description')} /></Field>
          <Field label="Faol (do‘konda ko‘rinadi)" wide>
            <input type="checkbox" checked={!!f.active} onChange={set('active')} />
          </Field>
          <Field label="Rasm" wide>
            <div className="imgrow">
              {f.image_url ? <img className="mini" src={imageUrl(f.image_url)} alt="" /> : <span className="mini ph"><ImageIcon size={14} /></span>}
              <label className="secondary small-btn">Rasm tanlash
                <input type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={uploadImage} />
              </label>
            </div>
          </Field>
        </div>
        <div className="formactions">
          <button className="ghost" onClick={onClose}>Bekor qilish</button>
          <button className="primary" onClick={save} disabled={busy}>{busy ? 'Saqlanmoqda…' : 'Saqlash'}</button>
        </div>
      </div>
    </div>
  );
}

function Field({ label, error, wide, children }) {
  return (
    <label className={`field ${wide ? 'wide' : ''}`}>
      <span>{label}</span>
      {children}
      {error && <em className="fielderr">{error}</em>}
    </label>
  );
}

export function CategoriesPage({ call, notify }) {
  const [cats, setCats] = useState(null);
  const [form, setForm] = useState(null); // {id?, name, description, active}
  const load = () => call('/admin/categories').then(setCats).catch((e) => notify(e.message));
  useEffect(() => { load(); }, []);

  async function save() {
    if (!form.name.trim()) return notify('Nomini kiriting');
    try {
      const body = { name: form.name, description: form.description, active: form.active };
      if (form.id) await call(`/admin/categories/${form.id}`, { method: 'PUT', body });
      else await call('/admin/categories', { method: 'POST', body });
      setForm(null); notify('Saqlandi'); load();
    } catch (e) { notify(e.message); }
  }
  async function remove(c) {
    if (!confirm(`“${c.name}” kategoriyasi o‘chirilsinmi? Mahsulotlar kategoriyasiz qoladi.`)) return;
    try { await call(`/admin/categories/${c.id}`, { method: 'DELETE' }); notify('O‘chirildi'); load(); }
    catch (e) { notify(e.message); }
  }

  if (!cats) return <div className="empty">Yuklanmoqda…</div>;
  return (
    <>
      <div className="toolbar">
        <button className="primary" onClick={() => setForm({ name: '', description: '', active: true })}><Plus size={16} /> Kategoriya qo‘shish</button>
      </div>
      {cats.length === 0 ? <div className="empty">Kategoriyalar yo‘q</div> : (
        <div className="adminlist">
          {cats.map((c) => (
            <div className="row" key={c.id}>
              <div className="grow"><b>{c.name}</b><small className="block muted">{c.description || '—'}{!c.active && ' · yashirin'}</small></div>
              <button className="iconbtn-plain" aria-label="Tahrirlash" onClick={() => setForm(c)}><Edit3 size={16} /></button>
              <button className="iconbtn-plain danger" aria-label="O‘chirish" onClick={() => remove(c)}><Trash2 size={16} /></button>
            </div>
          ))}
        </div>
      )}
      {form && (
        <div className="modalback" onClick={() => setForm(null)}>
          <div className="modal" role="dialog" aria-modal="true" onClick={(e) => e.stopPropagation()}>
            <h3>{form.id ? 'Kategoriyani tahrirlash' : 'Yangi kategoriya'}</h3>
            <label className="field"><span>Nomi</span><input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></label>
            <label className="field"><span>Tavsif</span><input value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></label>
            <label className="field inline-check"><input type="checkbox" checked={form.active} onChange={(e) => setForm({ ...form, active: e.target.checked })} /><span>Do‘konda ko‘rsatilsin</span></label>
            <div className="formactions">
              <button className="ghost" onClick={() => setForm(null)}>Bekor qilish</button>
              <button className="primary" onClick={save}>Saqlash</button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
