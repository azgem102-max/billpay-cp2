// BillPay web page. Plain JavaScript, no packages. The API and every data-testid come from docs/contract.md.

const app = document.getElementById('app');
const toasts = document.getElementById('toasts');
const state = { accounts: [], selected: null, draft: null, known: new Map() };

/* ---------- Small helpers ---------- */

const ICONS = {
  home: '<path d="M3 8.6 10 3l7 5.6V17h-4.6v-4.8H7.6V17H3z"/>',
  send: '<path d="M5.5 14.5l9-9M7.5 5.5h7v7"/>',
  receive: '<path d="M14.5 5.5l-9 9M12.5 14.5h-7v-7"/>',
  bill: '<path d="M4.5 2.75h11v14.5l-2.75-1.6L10 17.25l-2.75-1.6-2.75 1.6zM7.5 7h5M7.5 10.5h5"/>',
  repeat: '<path d="M3.5 9V7.5a2 2 0 0 1 2-2h10M13 3l2.5 2.5L13 8M16.5 11v1.5a2 2 0 0 1-2 2h-10M7 17l-2.5-2.5L7 12"/>',
  out: '<path d="M8 3.5H4v13h4M12.5 6.5 16 10l-3.5 3.5M16 10H8"/>',
  down: '<path d="M5.5 8l4.5 4.5L14.5 8"/>',
  check: '<path d="M4.5 10.5l3.7 3.7 7.3-8"/>',
  trash: '<path d="M3.5 5.5h13M8 5.5V3.25h4V5.5M5.25 5.5l.75 11.25h8l.75-11.25M8.5 8.75v5M11.5 8.75v5"/>',
  eye: '<path d="M1.75 10S4.75 4.5 10 4.5 18.25 10 18.25 10 15.25 15.5 10 15.5 1.75 10 1.75 10z"/><circle cx="10" cy="10" r="2.5"/>',
  power: '<path d="M11 2.5 4.5 11.25H10l-1 6.25 6.5-8.75H10z"/>',
  water: '<path d="M10 2.5s5 5.25 5 9a5 5 0 0 1-10 0c0-3.75 5-9 5-9z"/>',
  phone: '<rect x="5.5" y="2.5" width="9" height="15" rx="2"/><path d="M9 14.75h2"/>',
  net: '<circle cx="10" cy="10" r="7.25"/><path d="M2.75 10h14.5M10 2.75c2.5 2.25 3 4.75 3 7.25s-.5 5-3 7.25c-2.5-2.25-3-4.75-3-7.25s.5-5 3-7.25z"/>',
  city: '<path d="M3 7.5 10 3l7 4.5zM5 7.5V14M8.3 7.5V14M11.7 7.5V14M15 7.5V14M3 17h14M4 14h12"/>',
};

function icon(name) {
  const t = document.createElement('template');
  t.innerHTML = `<svg class="ico" viewBox="0 0 20 20" aria-hidden="true">${ICONS[name]}</svg>`;
  return t.content.firstChild;
}

/** el('div.card.big', { testid, onclick, ... }, ...children). Text is always set as text, never as HTML. */
function el(spec, props = {}, ...kids) {
  const [tag, ...classes] = spec.split('.');
  const node = document.createElement(tag || 'div');
  if (classes.length) node.className = classes.join(' ');
  if (props instanceof Node || Array.isArray(props) || typeof props !== 'object' || props === null) { kids.unshift(props); props = {}; }
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === 'testid') node.dataset.testid = v;
    else if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v === true ? '' : v);
  }
  node.append(...kids.flat().filter((k) => k !== null && k !== undefined && k !== false));
  return node;
}

function svg(tag, attrs = {}, ...kids) {
  const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  node.append(...kids);
  return node;
}

const cents = (n) => Math.round(Number(n) * 100);
const fmt = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const money = (n) => fmt.format(cents(n) / 100);
const group = (iban) => String(iban || '').replace(/\s+/g, '').replace(/(.{4})(?=.)/g, '$1 ');
const clean = (s) => s.replace(/\s+/g, '').toUpperCase();
const sentence = (s) => String(s || '').replace(/^./, (c) => c.toUpperCase());
const ZONE = 'Asia/Riyadh';
const when = (iso) => {
  const d = new Date(iso);
  if (Number.isNaN(+d)) return String(iso || '');
  const day = d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: ZONE });
  return `${day}, ${d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: ZONE })}`;
};
const day = (iso, opts) => new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-GB', { ...opts, timeZone: 'UTC' });
const amountOf = (text) => {
  const t = text.replace(/[,\s]/g, '');
  return /^\d+(\.\d{1,2})?$/.test(t) ? Number(t) : null;
};

/** What is wrong with a typed amount, in the customer's words. Empty when it can be sent. */
const amountProblem = (text) => {
  if (!text.trim()) return 'Enter an amount.';
  if (/^\d+\.\d{3,}$/.test(text.replace(/[,\s]/g, ''))) return 'The amount can have at most 2 decimals.';
  return amountOf(text) > 0 ? '' : 'Enter an amount above zero, like 250.00.';
};

const big = (value, testid) => el('p.big', el('span', { testid }, value), el('span.cur', 'SAR'));

/** A key for one payment. randomUUID is missing on plain http hosts, so there is a fallback. */
function newKey() {
  if (globalThis.crypto?.randomUUID) return crypto.randomUUID();
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6] & 15) | 64; b[8] = (b[8] & 63) | 128;
  const h = [...b].map((x) => x.toString(16).padStart(2, '0')).join('');
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}

/* ---------- Talking to the server ---------- */

const session = {
  get token() { return sessionStorage.getItem('billpay.token'); },
  get name() { return sessionStorage.getItem('billpay.name') || ''; },
  open(token, name) { sessionStorage.setItem('billpay.token', token); sessionStorage.setItem('billpay.name', name); },
  close() { sessionStorage.removeItem('billpay.token'); sessionStorage.removeItem('billpay.name'); },
};

class ApiError extends Error {
  constructor(status, code, message, field) { super(message); Object.assign(this, { status, code, field }); }
}

async function api(path, { method = 'GET', body, headers = {} } = {}) {
  const token = session.token;
  const h = { Accept: 'application/json', ...headers };
  if (token) h.Authorization = `Bearer ${token}`;
  if (body !== undefined) h['Content-Type'] = 'application/json';
  let res;
  try {
    res = await fetch(`/api${path}`, { method, headers: h, body: body === undefined ? undefined : JSON.stringify(body), cache: 'no-store' });
  } catch {
    throw new ApiError(0, 'NETWORK', 'We could not reach the bank. Check your connection and try again.');
  }
  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);
  if (res.ok) return data;
  const e = data?.error || {};
  const err = new ApiError(res.status, e.code || 'ERROR', plain(e.message || 'Something went wrong. Please try again.'), e.field);
  if (res.status === 401 && token) {
    err.handled = true;
    if (session.token === token) { signOut(); showLogin('You were signed out. Please sign in again.'); }
  }
  throw err;
}

/** Some messages start with the API's own field name. On the page that name is the label a person sees. */
const LABELS = { to_iban: 'The IBAN', amount: 'The amount', note: 'The note', from_account: 'The account', pay_day: 'The day', bill_account_no: 'The account number', nickname: 'The name', biller_id: 'The company', saved_biller_id: 'The biller' };
const plain = (message) => message.replace(/^([a-z_]+)(?= )/, (word) => LABELS[word] || word);

const loadAccounts = async () => (state.accounts = await api('/accounts'));

/** Runs one request behind a button: it is busy and disabled until the answer is here. */
async function busy(button, work) {
  if (button.disabled) return;
  button.disabled = true;
  button.setAttribute('aria-busy', 'true');
  try { return await work(); } finally {
    button.disabled = false;
    button.removeAttribute('aria-busy');
  }
}

/* ---------- Form parts ---------- */

let ids = 0;

function field(label, control, { error, hint, optional } = {}) {
  const id = `f${++ids}`;
  const input = control.matches('input, select') ? control : control.querySelector('input, select');
  input.id = id;
  const err = el('p.error', { id: `${id}-e`, testid: error, role: 'alert' });
  if (hint) hint.id = `${id}-h`;
  input.setAttribute('aria-describedby', [hint && `${id}-h`, `${id}-e`].filter(Boolean).join(' '));
  const root = el('div.field', el('label', { for: id }, label, optional && el('span', ' (optional)')), control, hint, err);
  const set = (message) => {
    err.textContent = message || '';
    if (message) input.setAttribute('aria-invalid', 'true'); else input.removeAttribute('aria-invalid');
  };
  input.addEventListener('input', () => err.textContent && set(''));
  return { root, input, set };
}

const textInput = (props) => el('input.input', { type: 'text', autocomplete: 'off', spellcheck: 'false', ...props });
const pick = (props, options) => el('div.pick-box', el('select.pick', props, options.map(([v, t]) => el('option', { value: v }, t))), icon('down'));
const accountOptions = () => state.accounts.map((a) => [a.account_id, `${sentence(a.name)}, ${money(a.balance)} SAR`]);
const accountBy = (id) => state.accounts.find((a) => String(a.account_id) === String(id));
const formBanner = (cls = '') => el(`p.banner${cls}`, { testid: 'form-error', role: 'alert' });

/** Puts a server error next to its field, or in the banner when no field is named. */
function place(err, fields, banner) {
  if (err.handled) return;
  const target = fields[err.field];
  if (target) { target.set(err.message); target.input.focus(); } else banner.textContent = err.message;
}

let toastTimer;
function toast(message, action) {
  clearTimeout(toastTimer);
  const box = el('div.toast', { testid: 'toast' }, icon('check'), el('span', message),
    action && el('button.link', { type: 'button', onclick: () => { box.remove(); action.run(); } }, action.label));
  toasts.replaceChildren(box);
  toastTimer = setTimeout(() => box.remove(), 6000);
}

/* ---------- Shell ---------- */

const PAGES = {
  home: ['Home', 'home', showHome],
  transfer: ['Send money', 'send', () => showTransfer()],
  bills: ['Bills', 'bill', showBills],
  recurring: ['Recurring', 'repeat', showRecurring],
};

function mark() {
  return svg('svg', { class: 'mark', viewBox: '0 0 34 34', 'aria-hidden': 'true' }, svg('path', { d: 'M7.5 23h6.3v-6h6.4v-6h6.3' }));
}

function shell() {
  if (app.querySelector('.wrap')) return;
  const out = el('button.btn-icon', { type: 'button', testid: 'logout', 'aria-label': 'Sign out', title: 'Sign out', onclick: () => busy(out, async () => {
    await api('/logout', { method: 'POST' }).catch(() => {});
    if (session.token) { signOut(); showLogin(); }
  }) }, icon('out'));
  app.replaceChildren(el('div.wrap',
    el('header.top',
      el('span.brand', mark(), 'BillPay'),
      el('nav.nav', { 'aria-label': 'Main' }, Object.entries(PAGES).map(([key, [label, ic]]) =>
        el('button', { type: 'button', testid: `nav-${key}`, 'data-page': key, onclick: () => go(key) }, icon(ic), label))),
      el('div.me', el('span.me-name', { testid: 'user-name', title: session.name }, session.name), out)),
    el('main')));
}

function go(page, { push = true } = {}) {
  if (!session.token) return showLogin();
  const key = PAGES[page] ? page : 'home';
  toasts.replaceChildren(); // A message belongs to the page where it appeared.
  if (push && location.hash !== `#${key}`) history.pushState(null, '', `#${key}`);
  PAGES[key][2]();
}

/** Swaps the whole screen. A page root exists only while its screen is shown. */
function open(page, testid, title, spec = 'section') {
  shell();
  for (const b of app.querySelectorAll('.nav button')) {
    if (b.dataset.page === page) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
  }
  document.title = `${title} | BillPay`;
  const root = el(spec, { testid });
  app.querySelector('main').replaceChildren(root);
  window.scrollTo(0, 0);
  return root;
}

const heading = (text, extra) => el('div.head', el('h1', { tabindex: '-1' }, text), extra);
const focusTitle = (root) => root.querySelector('h1, h2')?.focus({ preventScroll: true });

/** Fills a page once its data is here. A failure shows one clear message and a way to try again. */
async function fill(root, load, draw, again) {
  try {
    const data = await load();
    if (root.isConnected) { draw(data); focusTitle(root); }
  } catch (err) {
    if (!(err instanceof ApiError)) throw err;
    if (err.handled || !root.isConnected) return;
    root.replaceChildren(el('div.card.oops', el('h1.card-title', { tabindex: '-1' }, 'This page did not load'), el('p.banner', { testid: 'form-error', role: 'alert' }, err.message),
      el('button.btn.btn-main', { type: 'button', onclick: again }, 'Try again')));
  }
}

function signOut() {
  session.close();
  Object.assign(state, { accounts: [], selected: null, draft: null, known: new Map() });
  toasts.replaceChildren();
}

/* ---------- Sign in ---------- */

function showLogin(message = '') {
  history.replaceState(null, '', location.pathname);
  document.title = 'Sign in | BillPay';
  const user = field('Username', textInput({ testid: 'login-username', name: 'username', autocomplete: 'username', autocapitalize: 'none' }));
  const eye = el('button.btn-icon', { type: 'button', 'aria-label': 'Show password', 'aria-pressed': 'false', onclick: () => {
    const show = pass.input.type === 'password';
    pass.input.type = show ? 'text' : 'password';
    eye.setAttribute('aria-pressed', String(show));
  } }, icon('eye'));
  const pass = field('Password', el('div.secret', textInput({ testid: 'login-password', name: 'password', type: 'password', autocomplete: 'current-password' }), eye));
  const error = el('p.banner', { testid: 'login-error', role: 'alert' });
  const submit = el('button.btn.btn-main', { type: 'submit', testid: 'login-submit' }, 'Sign in');
  const form = el('form', { novalidate: true, onsubmit: (e) => {
    e.preventDefault();
    error.textContent = '';
    if (!user.input.value.trim() || !pass.input.value) {
      error.textContent = 'Enter your username and password.';
      (user.input.value.trim() ? pass : user).input.focus();
      return;
    }
    busy(submit, async () => {
      try {
        const me = await api('/login', { method: 'POST', body: { username: user.input.value.trim(), password: pass.input.value } });
        session.open(me.token, me.full_name);
        go('home');
      } catch (err) {
        error.textContent = err.message;
        pass.input.value = '';
        pass.input.focus();
      }
    });
  } }, el('h1', 'Sign in'), el('p.lead', 'Welcome back to BillPay.'), error, user.root, pass.root, submit);

  const steps = [[0, 860], [150, 860], [150, 770], [330, 770], [330, 800], [470, 800], [470, 650], [640, 650], [640, 560], [790, 560], [790, 610], [880, 610], [880, 430], [1000, 430]];
  const poster = el('div.poster', el('p', 'Your money, step by step.'),
    svg('svg', { viewBox: '0 0 1000 1000', preserveAspectRatio: 'none', 'aria-hidden': 'true' },
      svg('g', { class: 'bars' }, ...[[150, 770], [330, 770], [470, 650], [640, 560], [790, 560], [880, 430]].map(([x, y]) => svg('path', { d: `M${x} ${y}V1000` }))),
      svg('path', { class: 'stair', d: `M${steps.map((p) => p.join(' ')).join('L')}` })));
  app.replaceChildren(el('main.login', { testid: 'login-page' },
    el('div.login-side', el('span.brand', mark(), 'BillPay'), form, el('p.fine', 'This is a practice bank. No real money moves here.')), poster));
  if (message) error.textContent = message;
  user.input.focus();
}

/* ---------- Home ---------- */

function accountCard(a, { on = false, tag = 'div', tests = false, ...props } = {}) {
  const active = !a.status || a.status === 'active';
  return el(`${tag}.acct${on ? '.on' : ''}`, { ...props, ...(tests && { testid: 'account-card', 'data-account': a.account_id }) },
    el('span.acct-top', el('span.acct-name', sentence(a.name)), !active && el('span.tag.tag-bad', sentence(a.status))),
    el('span', el('span.acct-bal', el('span', tests ? { testid: 'account-balance' } : { 'data-bal': '' }, money(a.balance)), el('span.cur', 'SAR')), el('span.acct-iban', group(a.iban))));
}

function showHome() {
  const root = open('home', 'home-page', 'Home', 'section.home');
  root.append(el('div.wait'), el('div.wait'), el('div.wait.low'));
  return fill(root, async () => {
    const accounts = await loadAccounts();
    const chosen = accountBy(state.selected) || accounts[0];
    return { accounts, chosen, moves: await api(`/accounts/${chosen.account_id}/transactions?limit=20`) };
  }, ({ accounts, chosen, moves }) => {
    const total = accounts.reduce((sum, a) => sum + cents(a.balance), 0) / 100;
    const chartSlot = el('figure.chart');
    const movesSlot = el('div.card.moves');
    const cards = el('div.accounts', { role: 'group', 'aria-label': 'Accounts' });

    const show = (account, rows) => {
      state.selected = account.account_id;
      const chart = balanceChart(account, rows, chartSlot);
      movesSlot.replaceChildren(...movements(account, rows, chart));
    };
    const many = accounts.length > 1;
    cards.append(...accounts.map((a) => {
      const card = accountCard(a, { tests: true, on: a === chosen, tag: many ? 'button' : 'div', ...(many && { type: 'button', 'aria-pressed': String(a === chosen), onclick: () => choose(a, card) }) });
      return card;
    }));
    async function choose(a, card) {
      for (const c of cards.children) { c.classList.toggle('on', c === card); c.setAttribute('aria-pressed', String(c === card)); }
      state.selected = a.account_id;
      try {
        const rows = await api(`/accounts/${a.account_id}/transactions?limit=20`);
        if (root.isConnected && state.selected === a.account_id) show(a, rows);
      } catch (err) { if (!err.handled) toast(err.message); }
    }

    root.replaceChildren(
      el('div.card.hero',
        el('div.hero-top',
          el('div', el('h1', { tabindex: '-1' }, 'Total balance'), big(money(total), 'total-balance')),
          el('div.hero-actions',
            el('button.btn.btn-quiet', { type: 'button', onclick: () => go('bills') }, 'Pay a bill'),
            el('button.btn.btn-main', { type: 'button', onclick: () => go('transfer') }, 'Send money'))),
        chartSlot),
      cards, movesSlot);
    show(chosen, moves);
  }, showHome);
}

function movements(account, rows, chart) {
  const head = el('div.moves-head', el('h2.card-title', 'Latest movements'), rows.length > 0 && el('p', sentence(account.name)));
  if (!rows.length) {
    return [head, el('div.empty', { testid: 'tx-empty' }, el('span.chip', icon('bill')),
      el('div', el('strong', 'Nothing here yet'), el('p', 'Send money or pay a bill and it will show up here.')))];
  }
  const kind = { transfer_in: ['receive', 'in'], transfer_out: ['send', ''], bill: ['bill', ''] };
  return [head, el('table',
    el('thead', el('tr', el('th', { scope: 'col' }, 'What'), el('th.c-ref', { scope: 'col' }, 'Reference'), el('th.c-time', { scope: 'col' }, 'When'),
      el('th.num.c-after', { scope: 'col' }, 'Balance after'), el('th.num.c-amt', { scope: 'col' }, 'Amount, SAR'))),
    el('tbody', rows.map((t, i) => {
      const [ic, cls] = kind[t.type] || kind.bill;
      const at = rows.length - 1 - i;
      return el('tr.tx-row', { testid: 'tx-row', 'data-type': t.type, onmouseenter: () => chart.mark(at), onmouseleave: () => chart.mark(null) },
        el('td', el('div.what', el(`span.chip${cls ? `.${cls}` : ''}`, icon(ic)), el('div.what-text', el('strong', { title: t.description }, t.description), el('small.small-only', when(t.posted_at))))),
        el('td.c-ref', t.reference), el('td.c-time', when(t.posted_at)), el('td.num.c-after', money(t.balance_after)),
        el('td.num.amt.c-amt', el(`span${t.amount > 0 ? '.plus' : ''}`, { testid: 'tx-amount' }, money(t.amount))));
    })))];
}

/** The balance after each movement, oldest to newest. A balance stays level and then jumps, so the line is drawn as steps. */
function balanceChart(account, rows, slot) {
  const list = [...rows].reverse();
  const values = list.length ? [money2(list[0].balance_after - list[0].amount), ...list.map((t) => t.balance_after)] : [account.balance];
  const lead = list.length ? `${sentence(account.name)}, balance after ${list.length === 1 ? 'the last movement' : `each of the last ${list.length} movements`}` : 'Your balance line starts with the first movement';
  const right = el('span');
  const caption = el('figcaption.chart-cap', el('span', lead), right);
  const plot = el('div.plot');
  slot.replaceChildren(caption, plot);
  let dots = []; let guide; let xs = []; let last = 0;

  const mark = (i) => {
    dots.forEach((d, n) => d.classList.toggle('on', n === i));
    guide?.classList.toggle('on', i !== null);
    if (i === null) { right.replaceChildren(); return; }
    guide.setAttribute('x1', xs[i]); guide.setAttribute('x2', xs[i]);
    right.replaceChildren(`${when(list[i].posted_at)}  `, el('b', `${money(values[i + 1])} SAR`));
  };

  const draw = (w) => {
    const h = plot.clientHeight; const top = 12; const bottom = h - 10; const end = w - 74;
    let lo = Math.min(...values); let hi = Math.max(...values);
    const pad = hi === lo ? Math.max(hi * 0.1, 1) : 0;
    lo -= pad; hi += pad;
    const step = nice((hi - lo) / 2);
    const from = Math.floor(lo / step) * step; const to = Math.ceil(hi / step) * step;
    const y = (v) => bottom - ((v - from) / (to - from)) * (bottom - top);
    xs = list.map((_, i) => ((i + 1) * end) / (list.length + 1));
    const box = svg('svg', { viewBox: `0 0 ${w} ${h}`, role: 'img', 'aria-label': `${lead}. Now ${money(account.balance)} SAR.` });
    for (let v = from; v <= to + step / 1000; v += step) {
      const text = svg('text', { x: w, y: y(v) + 4, 'text-anchor': 'end' });
      text.textContent = v.toLocaleString('en-US', { maximumFractionDigits: 2 });
      box.append(svg('line', { class: 'rule', x1: 0, x2: end, y1: y(v), y2: y(v) }), text);
    }
    guide = svg('line', { class: 'guide', x1: 0, x2: 0, y1: top, y2: bottom });
    let d = `M0 ${y(values[0])}`;
    xs.forEach((x, i) => { d += `H${x}V${y(values[i + 1])}`; });
    box.append(guide, svg('path', { class: `step${list.length ? '' : ' flat'}`, d: `${d}H${end}` }));
    dots = xs.map((x, i) => svg('circle', { class: 'dot', cx: x, cy: y(values[i + 1]), r: list.length > 12 ? 3 : 4 }));
    box.append(...dots, svg('circle', { class: 'now', cx: end, cy: y(values.at(-1)), r: 6.5 }));
    if (list.length) {
      box.addEventListener('pointermove', (e) => {
        const px = e.clientX - box.getBoundingClientRect().left;
        mark(xs.reduce((best, x, i) => (Math.abs(x - px) < Math.abs(xs[best] - px) ? i : best), 0));
      });
      box.addEventListener('pointerleave', () => mark(null));
    }
    plot.replaceChildren(box);
  };
  new ResizeObserver(([entry]) => {
    const w = Math.round(entry.contentRect.width);
    if (w && w !== last) { last = w; draw(w); }
  }).observe(plot);
  return { mark: (i) => { if (guide) mark(i); } };
}
const money2 = (n) => cents(n) / 100;
const nice = (raw) => {
  const p = 10 ** Math.floor(Math.log10(raw));
  return [1, 2, 2.5, 5, 10].find((m) => m * p >= raw * 0.999) * p;
};

/* ---------- Transfer: details, review, receipt ---------- */

function stepper(now) {
  return el('ol.steps', { 'aria-label': 'Steps' }, ['Details', 'Review', 'Receipt'].map((name, i) =>
    el(`li${i === now ? '.now' : i < now ? '.done' : ''}`, { 'aria-current': i === now ? 'step' : null }, el('i', { 'aria-hidden': 'true' }, i < now ? icon('check') : String(i + 1)), name)));
}

/** The blue account card beside the form, with what is left after this transfer. */
function sidePanel() {
  const slot = el('div');
  const sending = el('dd'); const left = el('dd');
  const card = el('aside.side', { 'aria-label': 'Account' }, slot, el('dl.card.sums', el('div', el('dt', 'This transfer'), sending), el('div', el('dt', 'Left after'), left),
    el('div.note', 'Up to 20,000.00 SAR in one transfer and 50,000.00 SAR in one day.')));
  const update = (id, amount) => {
    const a = accountBy(id);
    if (!a) return;
    if (slot.dataset.for !== `${id}:${a.balance}`) { slot.replaceChildren(accountCard(a, { on: true })); slot.dataset.for = `${id}:${a.balance}`; }
    const rest = cents(a.balance) - cents(amount || 0);
    sending.textContent = money(amount || 0);
    left.textContent = rest < 0 ? 'Not enough money' : money(rest / 100);
    left.className = rest < 0 ? 'short' : '';
  };
  return { card, update };
}

function showTransfer({ draft, error } = {}) {
  const root = open('transfer', 'transfer-page', 'Send money');
  root.append(heading('Send money', stepper(0)), el('div.grid', el('div.wait'), el('div.wait.low')));
  return fill(root, loadAccounts, (accounts) => {
    const d = draft || { from: accountBy(state.selected)?.account_id ?? accounts[0].account_id, iban: '', amount: '', note: '' };
    const side = sidePanel();
    const banner = formBanner();

    const amountId = 'transfer-amount-input';
    const amountInput = el('input', { id: amountId, type: 'text', inputmode: 'decimal', autocomplete: 'off', placeholder: '0.00', testid: 'transfer-amount', 'aria-describedby': `${amountId}-e` });
    const amountError = el('p.error', { id: `${amountId}-e`, testid: 'error-amount', role: 'alert' });
    const amount = { input: amountInput, set: (m) => { amountError.textContent = m || ''; if (m) amountInput.setAttribute('aria-invalid', 'true'); else amountInput.removeAttribute('aria-invalid'); } };
    amountInput.value = d.amount;

    const read = el('span'); const count = el('span');
    const iban = field('To IBAN', textInput({ testid: 'transfer-iban', placeholder: 'SA', autocapitalize: 'characters', maxlength: 40 }), { error: 'error-to_iban', hint: el('p.hint', read, count) });
    iban.input.value = d.iban;
    const own = accounts.length > 1;
    const from = field('From', pick({ testid: 'transfer-from' }, accountOptions()), { error: 'error-from_account' });
    from.input.value = d.from;
    const note = field('Note', textInput({ testid: 'transfer-note', maxlength: 140 }), { error: 'error-note', optional: true });
    note.input.value = d.note;

    const sync = () => {
      const v = clean(iban.input.value);
      read.textContent = v ? group(v) : 'SA and 22 digits';
      count.textContent = v ? `${v.length} of 24` : '';
      side.update(from.input.value, amountOf(amountInput.value));
    };
    amountInput.addEventListener('input', () => { if (amountError.textContent) amount.set(''); sync(); });
    iban.input.addEventListener('input', sync);
    from.input.addEventListener('change', sync);

    const form = el('form.card.stack', { novalidate: true, onsubmit: (e) => {
      e.preventDefault();
      banner.textContent = '';
      const value = amountOf(amountInput.value); const to = clean(iban.input.value);
      amount.set(amountProblem(amountInput.value));
      iban.set(!to ? 'Enter the IBAN to send to.' : !/^SA\d{22}$/.test(to) ? 'This IBAN is not complete. It is SA and 22 digits.' : '');
      const wrong = [amountInput, iban.input].find((i) => i.hasAttribute('aria-invalid'));
      if (wrong) { wrong.focus(); return; }
      showReview({ from: from.input.value, iban: to, amount: amountInput.value.trim(), value, note: note.input.value.trim() });
    } },
    banner,
    el('div', el('div.amount-box', el('label', { for: amountId }, 'Amount'), el('div.amount-line', amountInput, el('span.cur', 'SAR'))), amountError),
    iban.root,
    el('div.two', from.root, note.root),
    el('div.actions', el('button.btn.btn-main', { type: 'submit', testid: 'transfer-continue' }, 'Continue')));

    if (own) {
      const fillOwn = el('button.link', { type: 'button', onclick: () => {
        const other = accounts.find((a) => String(a.account_id) !== from.input.value);
        iban.input.value = group(other.iban); iban.set(''); sync();
      } }, 'Use my other account');
      const label = iban.root.querySelector('label');
      const row = el('div.label-row');
      label.replaceWith(row); row.append(label, fillOwn);
    }
    sync();
    root.replaceChildren(heading('Send money', stepper(0)), el('div.grid', form, side.card));
    if (error) place(error, { amount, to_iban: iban, from_account: from, note }, banner);
  }, () => showTransfer({ draft, error })).then(() => { if (error && root.isConnected) root.querySelector('[aria-invalid]')?.focus(); });
}

function showReview(d) {
  const key = newKey(); // One key for this review. Pressing twice or trying again can never pay twice.
  const root = open('transfer', 'review-page', 'Review');
  const account = accountBy(d.from);
  const mine = state.accounts.find((a) => clean(a.iban) === d.iban);
  const name = mine ? `Your ${mine.name.toLowerCase()}` : state.known.get(d.iban);
  const side = sidePanel();
  side.update(d.from, d.value);
  const banner = formBanner();
  const back = el('button.btn.btn-quiet', { type: 'button', testid: 'review-back', onclick: () => showTransfer({ draft: d }) }, 'Back');
  const confirm = el('button.btn.btn-main', { type: 'button', testid: 'review-confirm', onclick: () => busy(confirm, async () => {
    banner.textContent = '';
    back.disabled = true;
    try {
      const body = { from_account: Number(d.from), to_iban: d.iban, amount: d.value };
      if (d.note) body.note = d.note;
      const done = await api('/transfers', { method: 'POST', body, headers: { 'Idempotency-Key': key } });
      state.known.set(d.iban, done.to_name);
      if (root.isConnected) showReceipt(done);
    } catch (err) {
      if (err.handled || !root.isConnected) return;
      if (err.status === 0 || err.status >= 500) banner.textContent = `${err.message} Trying again here will not pay twice.`;
      else showTransfer({ draft: d, error: err });
    } finally { back.disabled = false; }
  }) }, 'Send now');
  root.append(heading('Check and send', stepper(1)), el('div.grid', el('div.card.review', banner,
    el('p.review-label', 'You are sending'), big(money(d.value), 'review-amount'),
    el('dl.facts',
      el('div', el('dt', 'To'), el('dd', el('span', { testid: 'review-to' }, group(d.iban)), name && el('small', name))),
      el('div', el('dt', 'From'), el('dd', sentence(account?.name), el('small', group(account?.iban)))),
      d.note && el('div', el('dt', 'Note'), el('dd', d.note))),
    el('div.actions', back, confirm)), side.card));
  focusTitle(root);
}

function showReceipt(t) {
  const root = open('transfer', 'receipt-page', 'Receipt');
  const from = accountBy(t.from_account);
  root.append(heading('Send money', stepper(2)), el('div.ticket',
    el('div.ticket-main', el('span.tick', icon('check')), el('h2', { tabindex: '-1' }, 'Money sent'), big(money(t.amount), 'receipt-amount'),
      el('p.ticket-to', 'To ', el('b', { testid: 'receipt-to' }, t.to_name)),
      el('div.actions',
        el('button.btn.btn-main', { type: 'button', testid: 'receipt-done', onclick: () => go('home') }, 'Done'),
        el('button.btn.btn-quiet', { type: 'button', onclick: () => showTransfer() }, 'Send another'))),
    el('div.tear'),
    el('dl.facts',
      el('div', el('dt', 'Reference'), el('dd', { testid: 'receipt-reference' }, t.reference)),
      el('div', el('dt', 'Sent'), el('dd', when(t.created_at))),
      el('div', el('dt', 'To IBAN'), el('dd', group(t.to_iban))),
      t.note && el('div', el('dt', 'Note'), el('dd', t.note)),
      el('div', el('dt', `Balance now, ${from ? from.name.toLowerCase() : 'your account'}`), el('dd', el('span', { testid: 'receipt-balance' }, money(t.balance_after)), el('span.cur', ' SAR'))))));
  root.querySelector('h2').focus({ preventScroll: true });
}

/* ---------- Bills ---------- */

const billerIcon = (name = '') => (/electric/i.test(name) ? 'power' : /water/i.test(name) ? 'water' : /internet/i.test(name) ? 'net' : /municip/i.test(name) ? 'city' : /tele/i.test(name) ? 'phone' : 'bill');

function showBills() {
  const root = open('bills', 'bills-page', 'Bills');
  root.append(heading('Bills'), el('div.grid', el('div.wait'), el('div.wait')));
  return fill(root, () => Promise.all([api('/billers'), api('/saved-billers'), loadAccounts()]), ([billers, saved]) => {
    const banner = formBanner('.page-banner');
    const list = el('ul');
    const empty = el('div.empty', el('span.chip', icon('bill')), el('div', el('strong', 'No saved billers yet'), el('p', 'Add one with the form and pay it here.')));
    const refresh = () => { empty.hidden = list.children.length > 0; empty.classList.toggle('gone', empty.hidden); };
    let openBox = null;
    const closeBox = () => { openBox?.close(); openBox = null; };

    const row = (b) => {
      const item = el('li.item', { testid: 'saved-biller', 'data-id': b.saved_biller_id });
      const payBtn = el('button.btn.btn-soft.btn-small', { type: 'button', testid: 'biller-pay', 'aria-expanded': 'false', 'aria-label': `Pay ${b.nickname}`, onclick: () => {
        const wasOpen = item.classList.contains('open');
        closeBox();
        if (!wasOpen) openPay();
      } }, 'Pay');
      const del = el('button.btn-icon', { type: 'button', testid: 'biller-delete', 'aria-label': `Remove ${b.nickname}`, title: 'Remove', onclick: () => busy(del, async () => {
        banner.textContent = '';
        try {
          await api(`/saved-billers/${b.saved_biller_id}`, { method: 'DELETE' });
          if (item.classList.contains('open')) closeBox();
          item.remove(); refresh();
          toast(`${b.nickname} removed`, { label: 'Undo', run: async () => {
            try {
              const again = await api('/saved-billers', { method: 'POST', body: { biller_id: b.biller_id, bill_account_no: b.bill_account_no, nickname: b.nickname } });
              if (root.isConnected) { list.append(row(again)); refresh(); }
            } catch (err) { if (!err.handled) banner.textContent = err.message; }
          } });
        } catch (err) { if (!err.handled) banner.textContent = err.message; }
      }) }, icon('trash'));

      function openPay() {
        const amount = field('Amount, SAR', textInput({ testid: 'pay-amount', inputmode: 'decimal', placeholder: '0.00' }));
        const from = field('From', pick({ testid: 'pay-from' }, accountOptions()));
        if (accountBy(state.selected)) from.input.value = state.selected;
        const error = el('p.error', { testid: 'pay-error', role: 'alert' });
        amount.input.addEventListener('input', () => { error.textContent = ''; });
        const confirm = el('button.btn.btn-main', { type: 'submit', testid: 'pay-confirm' }, 'Pay now');
        const box = el('form.pay', { novalidate: true, 'aria-label': `Pay ${b.nickname}`, onsubmit: (e) => {
          e.preventDefault();
          error.textContent = '';
          const value = amountOf(amount.input.value);
          error.textContent = amountProblem(amount.input.value);
          if (error.textContent) { amount.input.focus(); return; }
          busy(confirm, async () => {
            try {
              const done = await api('/bill-payments', { method: 'POST', body: { from_account: Number(from.input.value), saved_biller_id: b.saved_biller_id, amount: value } });
              const a = accountBy(done.from_account);
              if (a) a.balance = done.balance_after;
              if (root.isConnected) closeBox();
              toast(`Paid ${money(done.amount)} SAR to ${done.biller_name}, reference ${done.reference}`);
            } catch (err) { if (!err.handled) error.textContent = err.message; }
          });
        } }, el('div.pay-line', amount.root, from.root, confirm), error);
        item.append(box);
        item.classList.add('open'); payBtn.setAttribute('aria-expanded', 'true'); payBtn.textContent = 'Close';
        payBtn.setAttribute('aria-label', `Close payment to ${b.nickname}`);
        openBox = { close: () => { box.remove(); item.classList.remove('open'); payBtn.setAttribute('aria-expanded', 'false'); payBtn.textContent = 'Pay'; payBtn.setAttribute('aria-label', `Pay ${b.nickname}`); } };
        amount.input.focus();
      }
      item.append(el('div.item-line', el('span.chip', icon(billerIcon(b.biller_name))),
        el('div.what-text', el('strong', { title: b.nickname }, b.nickname), el('small', `${b.biller_name}, ${b.bill_account_no}`)), payBtn, del));
      return item;
    };
    list.append(...saved.map(row)); refresh();

    const biller = field('Company', pick({ testid: 'biller-select' }, billers.map((b) => [b.biller_id, b.name])), { error: 'error-biller_id' });
    const number = field('Account number', textInput({ testid: 'biller-account', placeholder: 'E-123456', maxlength: 20 }), { error: 'error-bill_account_no' });
    const nick = field('Name for you', textInput({ testid: 'biller-nickname', placeholder: 'Home electricity', maxlength: 40 }), { error: 'error-nickname' });
    const save = el('button.btn.btn-main', { type: 'submit', testid: 'biller-save' }, 'Save biller');
    const form = el('form.card.form', { novalidate: true, onsubmit: (e) => {
      e.preventDefault();
      banner.textContent = '';
      [biller, number, nick].forEach((f) => f.set(''));
      busy(save, async () => {
        try {
          const item = await api('/saved-billers', { method: 'POST', body: { biller_id: Number(biller.input.value), bill_account_no: number.input.value.trim(), nickname: nick.input.value.trim() } });
          if (!root.isConnected) return;
          list.append(row(item)); refresh();
          number.input.value = ''; nick.input.value = '';
          toast(`${item.nickname} saved`);
        } catch (err) { place(err, { biller_id: biller, bill_account_no: number, nickname: nick }, banner); }
      });
    } }, el('h2.card-title', 'Add a biller'), biller.root, number.root, nick.root, save);
    root.replaceChildren(heading('Bills'), banner, el('div.grid', el('div.card.list', el('h2.card-title', 'Saved billers'), list, empty), form));
  }, showBills);
}

/* ---------- Recurring payments ---------- */

function showRecurring() {
  const root = open('recurring', 'recurring-page', 'Recurring payments');
  root.append(heading('Recurring payments'), el('div.grid', el('div.wait'), el('div.wait')));
  return fill(root, () => Promise.all([api('/recurring-payments'), api('/saved-billers'), loadAccounts()]), ([plans, saved]) => {
    const banner = formBanner('.page-banner');
    const list = el('ul');
    const empty = el('div.empty', el('span.chip', icon('repeat')), el('div', el('strong', 'No recurring payments yet'), el('p', 'Set one up with the form and it pays itself every month.')));
    const refresh = () => { empty.hidden = list.children.length > 0; empty.classList.toggle('gone', empty.hidden); };

    const row = (p) => {
      const on = p.status !== 'cancelled';
      const item = el(`li.item.recur${on ? '' : '.off'}`, { testid: 'recurring-row', 'data-id': p.schedule_id, 'data-status': p.status });
      const next = on && p.next_run_date;
      const stop = on && el('button.btn.btn-quiet.btn-small', { type: 'button', testid: 'recurring-cancel', 'aria-label': `Cancel ${p.nickname || p.biller_name}`, onclick: () => {
        stop.hidden = true;
        const yes = el('button.btn.btn-main.btn-small', { type: 'button', testid: 'cancel-confirm', onclick: () => busy(yes, async () => {
          banner.textContent = '';
          try {
            await api(`/recurring-payments/${p.schedule_id}`, { method: 'DELETE' });
            item.replaceWith(row({ ...p, status: 'cancelled' }));
            toast(`${p.nickname || p.biller_name} cancelled`);
          } catch (err) { if (!err.handled) { banner.textContent = err.message; ask.remove(); stop.hidden = false; } }
        }) }, 'Yes, cancel it');
        const ask = el('div.ask', 'Stop this payment for good?', el('span', el('button.btn.btn-quiet.btn-small', { type: 'button', onclick: () => { ask.remove(); stop.hidden = false; stop.focus(); } }, 'Keep it'), yes));
        item.append(ask);
        yes.focus();
      } }, 'Cancel');
      item.append(el('div.item-line',
        el('span.day', { 'aria-hidden': 'true' }, el('b', String(next ? Number(next.slice(8, 10)) : p.pay_day)), el('span', next ? day(next, { month: 'short' }) : 'Day')),
        el('div.what-text', el('strong', { title: p.nickname }, p.nickname || p.biller_name),
          el('small', next ? 'Next on ' : '', next ? el('time', { testid: 'recurring-next', datetime: next }, day(next, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })) : el('span', { testid: 'recurring-next' }, 'No next payment'))),
        el('div.item-end', el('span.item-amt', money(p.amount), el('span.cur', ' SAR')),
          el(`span.tag.${p.status === 'active' ? 'tag-good' : 'tag-off'}`, { testid: 'recurring-status' }, sentence(p.status))),
        el('span.item-act', stop)));
      return item;
    };
    list.append(...plans.map(row)); refresh();

    const biller = field('Biller', pick({ testid: 'recurring-biller' }, saved.map((b) => [b.saved_biller_id, `${b.nickname}, ${b.bill_account_no}`])), { error: 'error-saved_biller_id' });
    const from = field('From', pick({ testid: 'recurring-from' }, accountOptions()), { error: 'error-from_account' });
    const amount = field('Amount, SAR', textInput({ testid: 'recurring-amount', inputmode: 'decimal', placeholder: '0.00' }), { error: 'error-amount' });
    const payDay = field('Day of the month', textInput({ testid: 'recurring-day', inputmode: 'numeric', placeholder: '1 to 31', maxlength: 4 }),
      { error: 'error-pay_day', hint: el('p.hint', 'In a short month it pays on the last day. If that is a Friday or Saturday, it pays the business day before.') });
    const save = el('button.btn.btn-main', { type: 'submit', testid: 'recurring-save' }, 'Set up payment');
    const form = el('form.card.form', { novalidate: true, onsubmit: (e) => {
      e.preventDefault();
      banner.textContent = '';
      const value = amountOf(amount.input.value); const d = payDay.input.value.trim();
      amount.set(amountProblem(amount.input.value));
      payDay.set(/^-?\d+$/.test(d) ? '' : 'Enter a day from 1 to 31.');
      const wrong = [amount, payDay].find((f) => f.input.hasAttribute('aria-invalid'));
      if (wrong) { wrong.input.focus(); return; }
      busy(save, async () => {
        try {
          const item = await api('/recurring-payments', { method: 'POST', body: { from_account: Number(from.input.value), saved_biller_id: Number(biller.input.value), amount: value, pay_day: Number(d) } });
          if (!root.isConnected) return;
          list.prepend(row(item)); refresh();
          amount.input.value = ''; payDay.input.value = '';
          toast(`${item.nickname || item.biller_name} will be paid every month`);
        } catch (err) { place(err, { amount, pay_day: payDay, saved_biller_id: biller, from_account: from }, banner); }
      });
    } }, el('h2.card-title', 'New recurring payment'), biller.root, from.root, el('div.two', amount.root, payDay.root), save);
    const hint = payDay.root.querySelector('.hint');
    save.before(hint);
    const need = el('div.card.form', el('h2.card-title', 'New recurring payment'), el('p.fine', 'Save a biller first. Then you can pay it every month from here.'), el('button.btn.btn-main', { type: 'button', onclick: () => go('bills') }, 'Go to bills'));
    root.replaceChildren(heading('Recurring payments'), banner, el('div.grid', el('div.card.list', el('h2.card-title', 'Your payments'), list, empty), saved.length ? form : need));
  }, showRecurring);
}

/* ---------- Start ---------- */

const current = () => location.hash.slice(1) || 'home';
window.addEventListener('popstate', () => go(current(), { push: false }));
if (session.token) go(current(), { push: false }); else showLogin();
