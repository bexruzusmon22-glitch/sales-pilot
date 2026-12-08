import { useState } from 'react';
import { api } from '../api.js';
import { ProductCard } from './CatalogScreens.jsx';

const GENDERS = [['female', 'Женский'], ['male', 'Мужской'], ['unisex', 'Унисекс']];
const MOODS = [['fresh', 'Свежий, цитрусовый'], ['sweet', 'Сладкий, ванильный'], ['woody', 'Древесный'],
  ['floral', 'Цветочный'], ['spicy', 'Пряный']];
const BUDGETS = [[0, 'Не важно'], [200000, 'До 200 000 so‘m'], [400000, 'До 400 000 so‘m'], [800000, 'До 800 000 so‘m']];

/** Three-question picker. Rule-based (no AI): it filters by gender and budget and ranks by notes. */
export function QuizScreen({ onBack, onOpen, cur }) {
  const [step, setStep] = useState(0);
  const [answers, setAnswers] = useState({ gender: '', mood: '', max_price: 0 });
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const answer = async (patch) => {
    const next = { ...answers, ...patch };
    setAnswers(next);
    if (step < 2) return setStep(step + 1);
    setLoading(true);
    setError('');
    try {
      const qs = new URLSearchParams({ gender: next.gender, mood: next.mood, max_price: next.max_price });
      setResult(await api(`/recommend?${qs}`));
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };
  const restart = () => { setStep(0); setResult(null); setAnswers({ gender: '', mood: '', max_price: 0 }); };

  const questions = [
    ['Для кого аромат?', GENDERS.map(([id, l]) => [{ gender: id }, l])],
    ['Какой характер нравится?', MOODS.map(([id, l]) => [{ mood: id }, l])],
    ['Какой бюджет?', BUDGETS.map(([id, l]) => [{ max_price: id }, l])],
  ];

  return (
    <main className="page">
      <button className="backbtn" onClick={onBack}>← Назад</button>
      <h2>Персональный подбор</h2>
      {loading && <div className="state">Подбираем…</div>}
      {error && <div className="state">{error}</div>}
      {!loading && result && (
        <>
          <p className="muted">{result.length ? 'Вот что мы подобрали для вас:' : 'По этим параметрам ничего не нашлось. Попробуйте другие ответы.'}</p>
          <div className="pc-grid">
            {result.map((p) => <ProductCard key={p.id} p={p} cur={cur} onOpen={onOpen} />)}
          </div>
          <button className="secondary wide" onClick={restart}>Пройти заново</button>
        </>
      )}
      {!loading && !result && (
        <>
          <p className="muted">Вопрос {step + 1} из 3</p>
          <h3>{questions[step][0]}</h3>
          <div className="pc-answers">
            {questions[step][1].map(([patch, label]) => (
              <button key={label} className="secondary" onClick={() => answer(patch)}>{label}</button>
            ))}
          </div>
          {step > 0 && <button className="textbtn" onClick={() => setStep(step - 1)}>← Предыдущий вопрос</button>}
        </>
      )}
    </main>
  );
}

export function InfoScreen({ onBack }) {
  return (
    <main className="page">
      <button className="backbtn" onClick={onBack}>← Назад</button>
      <h2>Что такое распив?</h2>
      <p>Распив — это продажа парфюма по миллилитрам. Вы выбираете объём <b>2, 5 или 10 мл</b> и платите только за него.</p>
      <p>Так можно попробовать аромат, прежде чем покупать полный флакон. Продукция оригинальная, из проверенных источников.</p>
      <h3>Доставка</h3>
      <ul className="pc-list">
        <li><b>Yandex (Toshkent)</b> — доставка по городу, стоимость указана при оформлении.</li>
        <li><b>BTS (viloyatlar)</b> — отправка в регионы. Стоимость доставки оплачивается при получении.</li>
      </ul>
      <h3>Оплата</h3>
      <p>Карта, Click или Payme. Для Click и Payme менеджер отправит ссылку на оплату в чат.</p>
    </main>
  );
}

export function ContactsScreen({ store, onBack }) {
  const tg = (u) => (u ? `https://t.me/${u}` : '');
  const links = [
    store?.instagram_url && ['Instagram', store.instagram_url],
    store?.channel_url && ['Telegram-канал', store.channel_url],
    store?.support_username && ['Поддержка в Telegram', tg(store.support_username)],
  ].filter(Boolean);
  return (
    <main className="page">
      <button className="backbtn" onClick={onBack}>← Назад</button>
      <h2>Контакты</h2>
      {store?.contact_phone && <p>Телефон: <b>{store.contact_phone}</b></p>}
      {store?.working_hours && <p>Часы работы: {store.working_hours}</p>}
      <div className="pc-links">
        {links.map(([label, href]) => (
          <a key={label} className="secondary" href={href} target="_blank" rel="noopener noreferrer">{label}</a>
        ))}
        {!links.length && <p className="muted">Контакты пока не указаны.</p>}
      </div>
    </main>
  );
}

