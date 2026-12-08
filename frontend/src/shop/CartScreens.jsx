import { useRef, useState } from 'react';
import { Minus, Plus, MapPin, Trash2, ShoppingBag } from 'lucide-react';
import { api, money, imageUrl } from '../api.js';

const newKey = () => (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random().toString(36).slice(2));
const DELIVERY = [['yandex', 'Yandex (Toshkent)'], ['bts', 'BTS (viloyatlar)']];
const PAYMENT = [['card', 'Карта'], ['click', 'Click'], ['payme', 'Payme']];

export function CartScreen({ cart, setCart, subtotal, store, notify, onOrdered, onBrowse }) {
  const [form, setForm] = useState({ customer_name: '', phone: '', address: '', customer_note: '' });
  const [delivery, setDelivery] = useState('yandex');
  const [payment, setPayment] = useState('card');
  const [loc, setLoc] = useState(null);
  const [errors, setErrors] = useState({});
  const [sending, setSending] = useState(false);
  // One key per checkout attempt: a double tap or retry reuses it, so the server creates one order.
  const idemRef = useRef(newKey());
  const cur = store?.currency || 'UZS';
  const fee = delivery === 'yandex' ? (store?.delivery_fee || 0) : 0;
  const total = subtotal + (cart.length ? fee : 0);
  const key = (l) => `${l.variant_id}`;

  const setQty = (vid, delta) => setCart((old) => old.map((l) => {
    if (key(l) !== vid) return l;
    const qty = Math.min(l.stock_qty || 99, Math.max(1, l.qty + delta));
    if (qty === l.qty && delta > 0) notify(`Qoldiq: ${l.stock_qty} dona`);
    return { ...l, qty };
  }));
  const remove = (vid) => setCart((old) => old.filter((l) => key(l) !== vid));

  const locate = () => {
    if (!navigator.geolocation) return notify('Joylashuvni aniqlab bo‘lmaydi');
    navigator.geolocation.getCurrentPosition(
      (pos) => { setLoc({ latitude: pos.coords.latitude, longitude: pos.coords.longitude }); notify('Joylashuv olindi'); },
      () => notify('Joylashuvga ruxsat berilmadi. Manzilni qo‘lda yozing.'),
      { enableHighAccuracy: true, timeout: 10000 },
    );
  };

  const validate = () => {
    const e = {};
    if (form.customer_name.trim().length < 2) e.customer_name = 'Ismingizni kiriting';
    if (form.phone.replace(/\D/g, '').length < 9) e.phone = 'Telefon raqamini to‘g‘ri kiriting';
    if (form.address.trim().length < 5) e.address = delivery === 'bts' ? 'Viloyat, shahar va manzilni yozing' : 'Manzilni batafsil yozing';
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const submit = async () => {
    if (!cart.length) return notify('Savat bo‘sh');
    if (!validate()) return notify('Maydonlarni to‘ldiring');
    setSending(true);
    try {
      const order = await api('/orders', {
        method: 'POST',
        headers: { 'Idempotency-Key': idemRef.current },
        body: {
          ...form,
          ...(loc || {}),
          delivery_method: delivery,
          payment_method: payment,
          items: cart.map((l) => ({ variant_id: l.variant_id, quantity: l.qty })),
        },
      });
      idemRef.current = newKey();
      onOrdered(order);
    } catch (e) {
      notify(e.message);
    } finally {
      setSending(false);
    }
  };

  if (!cart.length) {
    return (
      <main className="page empty">
        <ShoppingBag size={40} />
        <p>Savat bo‘sh</p>
        <button className="primary" onClick={onBrowse}>Katalogga o‘tish</button>
      </main>
    );
  }

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  return (
    <main className="page">
      <h2>Корзина</h2>
      {cart.map((l) => (
        <div className="cartitem" key={key(l)}>
          <div className="thumb">{l.image_url ? <img src={imageUrl(l.image_url)} alt="" /> : '✦'}</div>
          <div className="grow">
            <b>{l.name}</b>
            <small className="muted">{l.volume_ml ? `${l.volume_ml} мл` : 'Полный флакон'} · {money(l.price, cur)}</small>
            <div className="qty">
              <button aria-label="Kamaytirish" onClick={() => setQty(key(l), -1)}><Minus size={14} /></button>
              <span>{l.qty}</span>
              <button aria-label="Ko‘paytirish" onClick={() => setQty(key(l), 1)}><Plus size={14} /></button>
            </div>
          </div>
          <div className="endcol">
            <b>{money(l.price * l.qty, cur)}</b>
            <button className="iconbtn-plain danger" aria-label="O‘chirish" onClick={() => remove(key(l))}><Trash2 size={16} /></button>
          </div>
        </div>
      ))}

      <div className="sumrow"><span>Товары</span><span>{money(subtotal, cur)}</span></div>
      <div className="sumrow"><span>Доставка</span><span>{delivery === 'yandex' ? money(fee, cur) : 'Оплата при получении'}</span></div>
      <div className="sumrow total"><span>Итого</span><span>{money(total, cur)}</span></div>

      <h3>Оформление</h3>
      <label className="field"><span>Имя</span><input value={form.customer_name} onChange={set('customer_name')} autoComplete="name" />
        {errors.customer_name && <em className="fielderr">{errors.customer_name}</em>}</label>
      <label className="field"><span>Телефон</span><input value={form.phone} onChange={set('phone')} inputMode="tel" autoComplete="tel" placeholder="+998" />
        {errors.phone && <em className="fielderr">{errors.phone}</em>}</label>

      <fieldset className="pc-fieldset">
        <legend>Доставка</legend>
        {DELIVERY.map(([id, label]) => (
          <label key={id} className="pc-radio"><input type="radio" name="delivery" checked={delivery === id} onChange={() => setDelivery(id)} /> {label}</label>
        ))}
      </fieldset>
      <label className="field"><span>{delivery === 'bts' ? 'Регион, город и адрес отделения' : 'Адрес'}</span>
        <input value={form.address} onChange={set('address')} autoComplete="street-address" />
        {errors.address && <em className="fielderr">{errors.address}</em>}</label>
      {delivery === 'yandex' && (
        <button className="secondary wide" type="button" onClick={locate}><MapPin size={16} /> {loc ? 'Joylashuv olindi' : 'Joylashuvimni yuborish'}</button>
      )}

      <fieldset className="pc-fieldset">
        <legend>Оплата</legend>
        {PAYMENT.map(([id, label]) => (
          <label key={id} className="pc-radio"><input type="radio" name="payment" checked={payment === id} onChange={() => setPayment(id)} /> {label}</label>
        ))}
        <small className="muted">{payment === 'card' ? (store?.payment_instructions || 'Менеджер пришлёт реквизиты.') : 'Менеджер отправит ссылку на оплату в чат.'}</small>
      </fieldset>

      <label className="field"><span>Комментарий (необязательно)</span><textarea rows={2} value={form.customer_note} onChange={set('customer_note')} /></label>
      <button className="primary wide" disabled={sending} onClick={submit}>{sending ? 'Отправка…' : `Оформить · ${money(total, cur)}`}</button>
    </main>
  );
}
