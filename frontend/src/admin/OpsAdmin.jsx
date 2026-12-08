import { useEffect, useState, useRef } from 'react';
import { Eye, Check, X, RefreshCw } from 'lucide-react';
import { money, fmtDateTime, fmtTime, STATUS_LABEL, PAY_LABEL } from '../api.js';

const STATUS_OPTIONS = Object.entries(STATUS_LABEL);

export function OrdersPage({ call, notify }) {
  const [orders, setOrders] = useState(null);
  const [status, setStatus] = useState('');
  const [payment, setPayment] = useState('');
  const [q, setQ] = useState('');
  const [open, setOpen] = useState(null);
  const load = () => {
    const qs = new URLSearchParams();
    if (status) qs.set('status', status);
    if (payment) qs.set('payment', payment);
    if (q.trim()) qs.set('q', q.trim());
    return call(`/admin/orders?${qs}`).then(setOrders).catch((e) => notify(e.message));
  };
  useEffect(() => { load(); }, [status, payment]);

  return (
    <>
      <div className="toolbar wrap">
        <input placeholder="Ism, telefon yoki № (SP000001)" value={q} onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && load()} />
        <select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Holat">
          <option value="">Barcha holatlar</option>
          {STATUS_OPTIONS.map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <select value={payment} onChange={(e) => setPayment(e.target.value)} aria-label="To‘lov">
          <option value="">Barcha to‘lovlar</option>
          {Object.entries(PAY_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <button className="ghost" onClick={load}><RefreshCw size={15} /> Yangilash</button>
      </div>
      {!orders ? <div className="empty">Yuklanmoqda…</div> : orders.length === 0 ? <div className="empty">Buyurtma topilmadi</div> : (
        <div className="tablewrap">
          <table>
            <thead><tr><th>№</th><th>Mijoz</th><th>Summa</th><th>Holat</th><th>To‘lov</th><th>Sana</th><th></th></tr></thead>
            <tbody>
              {orders.map((o) => (
                <tr key={o.id} onClick={() => setOpen(o.id)} className="clickable">
                  <td><b>{o.order_number}</b></td>
                  <td>{o.customer_name}<small className="block muted">{o.phone}</small></td>
                  <td>{money(o.total)}</td>
                  <td><span className={`pill st-${o.status}`}>{STATUS_LABEL[o.status]}</span></td>
                  <td><span className={`pill pay-${o.payment_status}`}>{PAY_LABEL[o.payment_status]}</span></td>
                  <td>{fmtDateTime(o.created_at)}</td>
                  <td><Eye size={16} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {open && <OrderModal id={open} call={call} notify={notify} onClose={() => setOpen(null)} onChanged={load} />}
    </>
  );
}

export function PaymentsPage({ call, notify }) {
  const [orders, setOrders] = useState(null);
  const [open, setOpen] = useState(null);
  const load = () => call('/admin/orders?payment=review').then(setOrders).catch((e) => notify(e.message));
  useEffect(() => { load(); }, []);
  if (!orders) return <div className="empty">Yuklanmoqda…</div>;
  return (
    <>
      <p className="muted">Mijozlar yuborgan cheklar. Chekni ko‘ring va tasdiqlang yoki sabab bilan rad eting.</p>
      {orders.length === 0 ? <div className="empty">Tekshiriladigan chek yo‘q</div> : (
        <div className="adminlist">
          {orders.map((o) => (
            <div className="row" key={o.id}>
              <div className="grow"><b>{o.order_number}</b> · {o.customer_name}<small className="block muted">{money(o.total)} · {fmtDateTime(o.created_at)}</small></div>
              <button className="secondary small-btn" onClick={() => setOpen(o.id)}>Chekni ko‘rish</button>
            </div>
          ))}
        </div>
      )}
      {open && <OrderModal id={open} call={call} notify={notify} onClose={() => setOpen(null)} onChanged={load} />}
    </>
  );
}

function OrderModal({ id, call, notify, onClose, onChanged }) {
  const [o, setO] = useState(null);
  const [eta, setEta] = useState('');
  const [status, setStatus] = useState('');
  const [reason, setReason] = useState('');
  const [receiptUrl, setReceiptUrl] = useState('');
  const [busy, setBusy] = useState(false);
  const urlRef = useRef('');

  const load = () => call(`/admin/orders/${id}`).then((data) => {
    setO(data); setEta(data.eta_text || ''); setStatus(data.status);
  }).catch((e) => notify(e.message));
  useEffect(() => { load(); return () => { if (urlRef.current) URL.revokeObjectURL(urlRef.current); }; }, [id]);

  // Receipts are private: fetched with the admin token and shown from a local blob URL.
  async function showReceipt() {
    try {
      const res = await call(`/admin/orders/${id}/receipt`, { raw: true });
      if (urlRef.current) URL.revokeObjectURL(urlRef.current);
      urlRef.current = URL.createObjectURL(await res.blob());
      setReceiptUrl(urlRef.current);
    } catch (e) { notify(e.message); }
  }

  async function patch(body, okText) {
    if (busy) return;
    setBusy(true);
    try {
      await call(`/admin/orders/${id}`, { method: 'PATCH', body });
      notify(okText);
      await load();
      onChanged();
    } catch (e) { notify(e.message); }
    finally { setBusy(false); }
  }

  if (!o) return <Modal onClose={onClose}><div className="empty">Yuklanmoqda…</div></Modal>;
  const finished = o.status === 'delivered' || o.status === 'cancelled';
  const mapLink = o.latitude != null ? `https://maps.google.com/?q=${o.latitude},${o.longitude}` : '';

  return (
    <Modal onClose={onClose} wide>
      <h3>{o.order_number} · {o.customer_name}</h3>
      <div className="twocol">
        <div>
          <p><b>Telefon:</b> <a href={`tel:${o.phone}`}>{o.phone}</a></p>
          <p><b>Manzil:</b> {o.address} {mapLink && <a href={mapLink} target="_blank" rel="noreferrer">xaritada</a>}</p>
          {o.customer_note && <p><b>Izoh:</b> {o.customer_note}</p>}
          <p><b>Sana:</b> {fmtDateTime(o.created_at)}</p>
          <h4>Mahsulotlar</h4>
          {o.items.map((l, i) => <div className="sumrow" key={i}><span>{l.name} × {l.quantity}</span><b>{money(l.price * l.quantity)}</b></div>)}
          <div className="sumrow"><span>Yetkazib berish</span><b>{money(o.delivery_fee)}</b></div>
          <div className="total"><span>Jami</span><b>{money(o.total)}</b></div>
        </div>
        <div>
          <h4>Chek</h4>
          {o.receipt_path ? (
            receiptUrl ? (
              o.receipt_path.endsWith('.pdf')
                ? <iframe className="receipt" title="Chek" src={receiptUrl} />
                : <img className="receipt" src={receiptUrl} alt="To‘lov cheki" />
            ) : <button className="secondary" onClick={showReceipt}><Eye size={16} /> Chekni ochish</button>
          ) : <p className="muted">Chek yuklanmagan</p>}

          <h4>To‘lov: <span className={`pill pay-${o.payment_status}`}>{PAY_LABEL[o.payment_status]}</span></h4>
          {o.payment_status === 'rejected' && <p className="warn">Sabab: {o.payment_reject_reason}</p>}
          {o.payment_status !== 'approved' && !finished && o.receipt_path && (
            <>
              <button className="primary" disabled={busy} onClick={() => patch({ payment_status: 'approved' }, 'To‘lov tasdiqlandi')}>
                <Check size={16} /> Tasdiqlash
              </button>
              <label className="field">
                <span>Rad etish sababi</span>
                <input value={reason} maxLength={300} onChange={(e) => setReason(e.target.value)} placeholder="Masalan: summa to‘g‘ri emas" />
              </label>
              <button className="danger-btn" disabled={busy || !reason.trim()}
                onClick={() => patch({ payment_status: 'rejected', reject_reason: reason.trim() }, 'Chek rad etildi')}>
                <X size={16} /> Rad etish
              </button>
            </>
          )}

          <h4>Holat va yetkazib berish</h4>
          <label className="field"><span>Holat</span>
            <select value={status} disabled={finished} onChange={(e) => setStatus(e.target.value)}>
              {STATUS_OPTIONS.map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
          <label className="field"><span>Taxminiy yetib borish (ETA)</span>
            <input value={eta} disabled={finished} maxLength={120} placeholder="Masalan: 1-2 soat" onChange={(e) => setEta(e.target.value)} />
          </label>
          {!finished && (
            <button className="primary" disabled={busy} onClick={() => patch({ status, eta_text: eta }, 'Saqlandi')}>Saqlash</button>
          )}
          {finished && <p className="muted small">Bu buyurtma yakunlangan.</p>}
          {!finished && o.status !== 'cancelled' && (
            <button className="ghost danger-text" disabled={busy}
              onClick={() => confirm('Buyurtma bekor qilinsinmi? Mahsulot qoldig‘i qaytariladi.') && patch({ status: 'cancelled' }, 'Bekor qilindi')}>
              Buyurtmani bekor qilish
            </button>
          )}
        </div>
      </div>
    </Modal>
  );
}

function Modal({ children, onClose, wide }) {
  return (
    <div className="modalback" onClick={onClose}>
      <div className={`modal ${wide ? 'modal-wide' : ''}`} role="dialog" aria-modal="true" onClick={(e) => e.stopPropagation()}>
        <button className="close" aria-label="Yopish" onClick={onClose}><X size={18} /></button>
        {children}
      </div>
    </div>
  );
}

export function CustomersPage({ call, notify }) {
  const [rows, setRows] = useState(null);
  useEffect(() => { call('/admin/customers').then(setRows).catch((e) => notify(e.message)); }, []);
  if (!rows) return <div className="empty">Yuklanmoqda…</div>;
  if (rows.length === 0) return <div className="empty">Mijozlar hali yo‘q</div>;
  return (
    <div className="tablewrap">
      <table>
        <thead><tr><th>Ism</th><th>Telegram ID</th><th>Buyurtmalar</th><th>Jami xarid</th><th>So‘nggi faollik</th></tr></thead>
        <tbody>
          {rows.map((c) => (
            <tr key={c.telegram_id}>
              <td><b>{c.first_name || '—'}</b></td>
              <td>{c.telegram_id || 'preview'}</td>
              <td>{c.orders_count}</td>
              <td>{money(c.spent)}</td>
              <td>{fmtDateTime(c.last_seen)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ChatsPage({ call, notify }) {
  const [threads, setThreads] = useState(null);
  const [active, setActive] = useState(null);
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState('');
  const loadThreads = () => call('/admin/chats').then(setThreads).catch((e) => notify(e.message));
  const openThread = (tg) => {
    setActive(tg);
    call(`/admin/chats/${tg}`).then(setMsgs).catch((e) => notify(e.message));
    loadThreads();
  };
  useEffect(() => { loadThreads(); const t = setInterval(loadThreads, 20000); return () => clearInterval(t); }, []);

  async function reply() {
    const body = text.trim();
    if (!body) return;
    try {
      await call(`/admin/chats/${active}`, { method: 'POST', body: { body } });
      setText('');
      openThread(active);
    } catch (e) { notify(e.message); }
  }

  if (!threads) return <div className="empty">Yuklanmoqda…</div>;
  return (
    <div className="chatlayout">
      <div className="threads">
        {threads.length === 0 && <div className="empty">Xabarlar yo‘q</div>}
        {threads.map((t) => (
          <button key={t.telegram_user_id} className={`thread ${active === t.telegram_user_id ? 'active' : ''}`} onClick={() => openThread(t.telegram_user_id)}>
            <b>{t.first_name || `ID ${t.telegram_user_id}`}</b>
            <small className="block muted">{t.last_body}</small>
            {t.unread > 0 && <span className="pill unread">{t.unread}</span>}
          </button>
        ))}
      </div>
      <div className="threadview">
        {!active ? <div className="empty">Suhbatni tanlang</div> : (
          <>
            <div className="chat">
              {msgs.map((m) => (
                <div key={m.id} className={`bubble ${m.sender === 'admin' ? 'me' : 'them'}`}>
                  <p>{m.body}</p><small>{fmtTime(m.created_at)}</small>
                </div>
              ))}
            </div>
            <div className="chatinput">
              <input value={text} maxLength={1000} placeholder="Javob yozing…" onChange={(e) => setText(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && reply()} />
              <button className="primary" onClick={reply} disabled={!text.trim()}>Yuborish</button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

export function NotificationsPage({ call, notify }) {
  const [rows, setRows] = useState(null);
  const [busy, setBusy] = useState(false);
  const load = () => call('/admin/notifications').then(setRows).catch((e) => notify(e.message));
  useEffect(() => { load(); }, []);
  async function retry() {
    setBusy(true);
    try {
      const r = await call('/admin/notifications/retry', { method: 'POST' });
      notify(`Yuborildi: ${r.sent}, xato: ${r.failed}`);
      load();
    } catch (e) { notify(e.message); }
    finally { setBusy(false); }
  }
  if (!rows) return <div className="empty">Yuklanmoqda…</div>;
  const failed = rows.filter((r) => r.status === 'failed' || r.status === 'pending').length;
  return (
    <>
      <div className="toolbar">
        <span className="muted">{failed ? `Kutilmoqda yoki xato: ${failed}` : 'Hammasi yuborilgan'}</span>
        <button className="primary" onClick={retry} disabled={busy}><RefreshCw size={15} /> {busy ? 'Yuborilmoqda…' : 'Qayta yuborish'}</button>
      </div>
      {rows.length === 0 ? <div className="empty">Bildirishnomalar yo‘q</div> : (
        <div className="tablewrap">
          <table>
            <thead><tr><th>Vaqt</th><th>Holat</th><th>Xabar</th><th>Xato</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  <td>{fmtDateTime(r.created_at)}</td>
                  <td><span className={`pill n-${r.status}`}>{r.status}</span></td>
                  <td className="pre">{r.message.slice(0, 160)}</td>
                  <td className="muted small">{r.last_error}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

export function SettingsPage({ call, notify }) {
  const [f, setF] = useState(null);
  useEffect(() => { call('/admin/settings').then((s) => setF({ ...s, delivery_fee: String(s.delivery_fee) })).catch((e) => notify(e.message)); }, []);
  if (!f) return <div className="empty">Yuklanmoqda…</div>;
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function save() {
    try {
      await call('/admin/settings', { method: 'PUT', body: { ...f, delivery_fee: Number(f.delivery_fee) || 0 } });
      notify('Sozlamalar saqlandi');
    } catch (e) { notify(e.message); }
  }

  return (
    <div className="card formgrid">
      <label className="field"><span>Do‘kon nomi</span><input value={f.store_name} onChange={set('store_name')} /></label>
      <label className="field"><span>Yetkazib berish narxi ({f.currency})</span><input type="number" min="0" value={f.delivery_fee} onChange={set('delivery_fee')} /></label>
      <label className="field"><span>Telefon</span><input value={f.contact_phone} onChange={set('contact_phone')} /></label>
      <label className="field"><span>Ish vaqti</span><input placeholder="09:00 – 21:00" value={f.working_hours} onChange={set('working_hours')} /></label>
      <label className="field wide"><span>To‘lov yo‘riqnomasi</span><textarea value={f.payment_instructions} onChange={set('payment_instructions')} /></label>
      <p className="muted small wide">Telegram bot tokeni va sotuvchi chat ID faqat serverdagi <code>.env</code> faylida saqlanadi.</p>
      <div className="formactions wide"><button className="primary" onClick={save}>Saqlash</button></div>
    </div>
  );
}
