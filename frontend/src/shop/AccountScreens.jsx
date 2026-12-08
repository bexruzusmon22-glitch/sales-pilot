import { useEffect, useRef, useState } from 'react';
import { CheckCircle2, Circle, ClipboardList, Upload, Send, ArrowLeft } from 'lucide-react';
import { api, money, telegram, fmtDateTime, fmtTime, STATUS_LABEL, PAY_LABEL, ORDER_FLOW } from '../api.js';

function Loading({ text = 'Yuklanmoqda…' }) {
  return <main className="page state" aria-busy="true"><p className="muted">{text}</p></main>;
}

export function OrdersScreen({ onOpen, currency }) {
  const [list, setList] = useState(null);
  const [error, setError] = useState('');
  const load = () => api('/orders').then(setList).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);
  if (error) return <main className="page state"><p>{error}</p><button className="primary" onClick={load}>Qayta urinish</button></main>;
  if (!list) return <Loading />;
  return (
    <main className="page">
      <h2>Buyurtmalarim</h2>
      {list.length === 0 ? (
        <div className="empty"><ClipboardList size={28} /><p>Hozircha buyurtmalar yo‘q</p></div>
      ) : list.map((o) => (
        <button key={o.id} className="order listcard" onClick={() => onOpen(o.id)}>
          <div>
            <b>{o.order_number}</b>
            <small>{fmtDateTime(o.created_at)}</small>
          </div>
          <div className="endcol">
            <b>{money(o.total, currency)}</b>
            <span className={`pill st-${o.status}`}>{STATUS_LABEL[o.status]}</span>
          </div>
        </button>
      ))}
    </main>
  );
}

export function OrderDetail({ orderId, onBack, notify, currency }) {
  const [o, setO] = useState(null);
  const [error, setError] = useState('');
  const [uploading, setUploading] = useState(false);
  const load = () => api(`/orders/${orderId}`).then(setO).catch((e) => setError(e.message));
  useEffect(() => { load(); }, [orderId]);

  async function uploadReceipt(e) {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) return notify('Chek hajmi 5 MB dan oshmasligi kerak');
    const fd = new FormData();
    fd.append('file', file);
    setUploading(true);
    try {
      await api(`/orders/${orderId}/receipt`, { method: 'POST', body: fd, isForm: true });
      notify('Chek yuborildi. Tekshirilmoqda.');
      load();
    } catch (err) {
      notify(err.message);
    } finally {
      setUploading(false);
    }
  }

  if (error) return <main className="page state"><p>{error}</p><button className="secondary" onClick={onBack}>Orqaga</button></main>;
  if (!o) return <Loading />;

  const cancelled = o.status === 'cancelled';
  const stepIndex = ORDER_FLOW.indexOf(o.status);
  const canUpload = !cancelled && o.status !== 'delivered' && o.payment_status !== 'approved';

  return (
    <main className="page">
      <button className="backbtn" onClick={onBack}><ArrowLeft size={18} /> Buyurtmalar</button>
      <div className="success">
        <CheckCircle2 size={40} />
        <h2>{o.order_number}</h2>
        <span className={`pill st-${o.status}`}>{STATUS_LABEL[o.status]}</span>
      </div>

      {!cancelled && (
        <ol className="timeline">
          {ORDER_FLOW.map((s, i) => (
            <li key={s} className={i <= stepIndex ? 'done' : ''}>
              {i <= stepIndex ? <CheckCircle2 size={18} /> : <Circle size={18} />}
              <span>{STATUS_LABEL[s]}</span>
            </li>
          ))}
        </ol>
      )}
      {o.eta_text && !cancelled && o.status !== 'delivered' && (
        <div className="eta"><b>Taxminiy yetib borish:</b> {o.eta_text} <small>(kafolat emas)</small></div>
      )}

      <h3>To‘lov</h3>
      <div className="card">
        <p><b>{PAY_LABEL[o.payment_status]}</b></p>
        {o.payment_status === 'rejected' && (
          <p className="warn">Sabab: {o.payment_reject_reason}. Iltimos, to‘g‘ri chekni qayta yuboring.</p>
        )}
        {o.payment_status !== 'approved' && (
          <p className="muted small">{notePayment(o)}</p>
        )}
        {canUpload && (
          <label className={`upload ${uploading ? 'busy' : ''}`}>
            <Upload size={18} /> {uploading ? 'Yuklanmoqda…' : o.receipt_path ? 'Chekni qayta yuklash' : 'Chek rasmini yuklash'}
            <input type="file" accept="image/jpeg,image/png,image/webp,application/pdf" disabled={uploading} onChange={uploadReceipt} />
          </label>
        )}
        <p className="muted small">JPG, PNG, WEBP yoki PDF, 5 MB gacha. Chek sotuvchi tomonidan qo‘lda tekshiriladi.</p>
      </div>

      <h3>Mahsulotlar</h3>
      <div className="card">
        {o.items.map((l, i) => (
          <div className="sumrow" key={i}><span>{l.name} × {l.quantity}</span><b>{money(l.price * l.quantity, currency)}</b></div>
        ))}
        <div className="sumrow"><span>Yetkazib berish</span><b>{o.delivery_fee ? money(o.delivery_fee, currency) : 'Bepul'}</b></div>
        <div className="total"><span>Jami</span><b>{money(o.total, currency)}</b></div>
      </div>
      <div className="card small">
        <p><b>Manzil:</b> {o.address}</p>
        <p><b>Telefon:</b> {o.phone}</p>
      </div>
    </main>
  );
}

function notePayment(o) {
  if (o.payment_status === 'review') return 'Chekingiz qabul qilindi. Sotuvchi tekshirmoqda.';
  return 'To‘lov yo‘riqnomasi do‘kon sahifasida. To‘lovdan so‘ng chekni yuklang.';
}

export function ProfileScreen({ notify, onContacts, onInfo }) {
  const user = telegram?.initDataUnsafe?.user;
  const [messages, setMessages] = useState([]);
  const [text, setText] = useState('');
  const [sending, setSending] = useState(false);
  const endRef = useRef(null);

  const load = () => api('/messages').then(setMessages).catch(() => {});
  useEffect(() => {
    load();
    const t = setInterval(load, 20000);
    return () => clearInterval(t);
  }, []);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth' }); }, [messages.length]);

  async function send() {
    const body = text.trim();
    if (!body || sending) return;
    setSending(true);
    try {
      await api('/messages', { method: 'POST', body: { body } });
      setText('');
      load();
    } catch (e) {
      notify(e.message);
    } finally {
      setSending(false);
    }
  }

  return (
    <main className="page">
      <h2>Профиль</h2>
      <div className="pc-profile-links">
        <button className="secondary" onClick={onInfo}>Что такое распив?</button>
        <button className="secondary" onClick={onContacts}>Контакты</button>
      </div>
      <div className="profilecard">
        <b>👋 {user?.first_name || 'Mehmon'}</b>
        <p>{user ? 'Telegram orqali kirgansiz' : 'Preview rejimi (Telegram tashqarisida)'}</p>
      </div>

      <h3>Do‘kon bilan chat</h3>
      <div className="chat" aria-live="polite">
        {messages.length === 0 && <p className="muted small">Savolingizni yozing. Sotuvchi Telegram orqali javob beradi.</p>}
        {messages.map((m) => (
          <div key={m.id} className={`bubble ${m.sender === 'customer' ? 'me' : 'them'}`}>
            <p>{m.body}</p>
            <small>{fmtTime(m.created_at)}</small>
          </div>
        ))}
        <div ref={endRef} />
      </div>
      <div className="chatinput">
        <input placeholder="Xabar yozing…" maxLength={1000} value={text}
          onChange={(e) => setText(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && send()} />
        <button className="sendbtn" aria-label="Yuborish" onClick={send} disabled={sending || !text.trim()}><Send size={18} /></button>
      </div>
    </main>
  );
}
