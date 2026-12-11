// Рисовалка: изометрия -> список. Расчёт в calc.js, данные в data*.js
'use strict';
const { calc, diff, HANG } = PIPE_CALC;
const SYS = { PE: PIPE_DATA_PE, PPR: PIPE_DATA };
const SYS_NAME = { PE: 'PE + электрофитинги Plasson', PPR: 'PP-R Polyroll (Huliot)' };
const HANG_NAME = { A: 'Юнистрат к существующей опоре', B: 'Новая опора: Т-консоль', C: 'Новая опора: «Г» с диагональю', shared: 'На соседнем юнистрате (общий)', none: 'Без подвеса' };
const END_NAME = { connect: 'Подключение, ничего не нужно', cap: 'Заглушка', valve: 'Кран', thread: 'Переход на резьбу' };
const HANG_FIELDS = [['rodLen', 'Шпилька к шелету, длина, м'], ['rodNut', 'Гаек на шпильку'], ['rodWasher', 'Шайб на шпильку'],
  ['attEvery', 'Юнистрат крепим каждые, м'], ['attRod', 'Шпилька крепления юнистрата, м'], ['attNut', 'Гаек на крепление'], ['attWasher', 'Шайб на крепление'],
  ['strutBar', 'Палка юнистрата, м'], ['tAnchor', 'Т-консоль: анкеров'], ['cAngle', '«Г»: уголков'], ['cNut', '«Г»: винтов с кубиком'],
  ['cStrut', '«Г»: юнистрата на опору, м'], ['cAnchor', '«Г»: анкеров']];
const $ = id => document.getElementById(id), KEY = 'pipe-calc-v1', U = 56, NS = 'http://www.w3.org/2000/svg';
const uid = () => Math.random().toString(36).slice(2, 9);
const clone = o => JSON.parse(JSON.stringify(o));
const num = s => { const v = parseFloat(String(s).replace(',', '.')); return Number.isFinite(v) ? v : null; };
const fmt = v => (Math.round(v * 100) / 100).toString().replace('.', ',');
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const btn = (text, fn, cls = '') => { const b = el('button', cls, text); b.type = 'button'; b.onclick = fn; return b; };

// ---------- состояние ----------
const newProject = (name, like) => ({ id: uid(), name, system: like?.system || 'PE', nodes: {}, segs: [], ends: {}, manual: [], bought: null,
  settings: { dt: 20, smallReserve: 10, stick: like?.settings.stick ?? null, hang: clone(like?.settings.hang || HANG) } });
let app, undoStack = [], lastD = 50, lastHang = 'A', separate = false, view = { x: 0, y: 0, k: 1 }, selected = null;

function validProject(p) {
  if (!p || typeof p !== 'object' || !Array.isArray(p.segs) || !p.nodes || !SYS[p.system]) return false;
  return Object.values(p.nodes).every(n => [n.x, n.y, n.z].every(Number.isFinite))
    && p.segs.every(s => p.nodes[s.a] && p.nodes[s.b] && SYS[p.system].diameters.includes(s.d) && (s.len === null || s.len > 0));
}
function load() {
  try { app = JSON.parse(localStorage.getItem(KEY)); } catch { app = null; }
  if (!app || !Array.isArray(app.projects) || !app.projects.length || !app.projects.every(validProject)) {
    const broken = localStorage.getItem(KEY);
    if (broken) localStorage.setItem(KEY + '-broken', broken); // не теряем чужие данные молча
    const p = newProject('Объект 1'); app = { projects: [p], current: p.id };
  }
}
const cur = () => app.projects.find(p => p.id === app.current) || app.projects[0];
function save() { try { localStorage.setItem(KEY, JSON.stringify(app)); } catch { toast('Не удалось сохранить! Сделай «Сохранить в файл»'); } }
function remember() { undoStack.push(JSON.stringify(cur())); if (undoStack.length > 60) undoStack.shift(); }
function undo() {
  if (!undoStack.length) return toast('Отменять нечего');
  const old = JSON.parse(undoStack.pop()), i = app.projects.findIndex(p => p.id === old.id);
  if (i >= 0) app.projects[i] = old;
  closeSheet(); changed();
}
function changed() { save(); render(); }
let toastTimer;
function toast(t) { $('toast').textContent = t; $('toast').hidden = false; clearTimeout(toastTimer); toastTimer = setTimeout(() => $('toast').hidden = true, 3500); }

// ---------- изометрия ----------
const C = Math.sqrt(3) / 2;
const iso = p => ({ x: (p.x + p.y) * C * U, y: (p.x - p.y) * 0.5 * U - p.z * U });
const AXES = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]];
const AX_NAME = ['вправо вниз', 'влево вверх', 'вправо вверх', 'влево вниз', 'ВВЕРХ', 'ВНИЗ'];
const unIso = s => { const a = s.x / (C * U), b = s.y / (0.5 * U); return { x: Math.round((a + b) / 2), y: Math.round((a - b) / 2), z: 0 }; };
const toWorld = e => { const r = svg.getBoundingClientRect(); return { x: (e.clientX - r.left - view.x) / view.k, y: (e.clientY - r.top - view.y) / view.k }; };
const same = (a, b) => Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z) < 1e-6;
const mix = (a, b, t) => ({ x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t, z: a.z + (b.z - a.z) * t });
const dirVec = (a, b) => { const v = [b.x - a.x, b.y - a.y, b.z - a.z], n = Math.hypot(...v) || 1; return v.map(c => c / n); };
// доля вдоль отрезка a-b, если точка лежит строго внутри
function inside(p, a, b) {
  const L = Math.hypot(b.x - a.x, b.y - a.y, b.z - a.z), t = ((p.x - a.x) * (b.x - a.x) + (p.y - a.y) * (b.y - a.y) + (p.z - a.z) * (b.z - a.z)) / (L * L);
  return t > 1e-6 && t < 1 - 1e-6 && same(p, mix(a, b, t)) ? t : null;
}
function snapAxis(dx, dy) {
  let best = null;
  AXES.forEach((v, i) => {
    const s = iso({ x: v[0], y: v[1], z: v[2] }), proj = (dx * s.x + dy * s.y) / U;
    if (!best || proj > best.proj) best = { v, i, proj };
  });
  return { ...best, n: Math.max(1, Math.round(best.proj / U)) };
}

// ---------- правка схемы ----------
function hit(w) {
  const p = cur(), rn = 26 / view.k, rs = 18 / view.k;
  let best = null;
  for (const [id, n] of Object.entries(p.nodes)) { const s = iso(n), d = Math.hypot(s.x - w.x, s.y - w.y); if (d < rn && (!best || d < best.d)) best = { node: id, d }; }
  if (best) return best;
  for (const s of p.segs) {
    const a = iso(p.nodes[s.a]), b = iso(p.nodes[s.b]), L2 = (b.x - a.x) ** 2 + (b.y - a.y) ** 2;
    const t = Math.max(0.1, Math.min(0.9, ((w.x - a.x) * (b.x - a.x) + (w.y - a.y) * (b.y - a.y)) / L2));
    const d = Math.hypot(a.x + (b.x - a.x) * t - w.x, a.y + (b.y - a.y) * t - w.y);
    if (d < rs && (!best || d < best.d)) best = { seg: s.id, t: Math.abs(t - 0.5) < 0.15 ? 0.5 : t, d };
  }
  return best;
}
// делит участок, возвращает новый узел и задачу «спросить расстояние»
function split(p, segId, t) {
  const s = p.segs.find(q => q.id === segId), id = uid(), total = s.len;
  p.nodes[id] = mix(p.nodes[s.a], p.nodes[s.b], t);
  const rest = { ...s, id: uid(), a: id, len: null };
  s.b = id; s.len = null; p.segs.push(rest);
  return { node: id, ask: total ? { type: 'split', first: s.id, rest: rest.id, total, from: s.a } : null };
}
function commitLine(start, ax) {
  const p = cur(), asks = []; remember();
  const fail = t => { const old = JSON.parse(undoStack.pop()); app.projects[app.projects.findIndex(q => q.id === old.id)] = old; render(); toast(t); };
  let a;
  if (start.node) a = start.node;
  else if (start.seg) { const r = split(p, start.seg, start.t); a = r.node; if (r.ask) asks.push(r.ask); }
  else { a = uid(); p.nodes[a] = start.point; }
  const A = p.nodes[a], end = { x: A.x + ax.v[0] * ax.n, y: A.y + ax.v[1] * ax.n, z: A.z + ax.v[2] * ax.n };
  const busy = p.segs.some(s => (s.a === a || s.b === a) && dirVec(A, p.nodes[s.a === a ? s.b : s.a]).reduce((m, c, i) => m + c * ax.v[i], 0) > 0.999);
  if (busy) return fail('В эту сторону труба уже идёт. Тяни от её конца');
  for (const n of Object.values(p.nodes)) if (inside(n, A, end) !== null) return fail('На пути есть другая точка. Веди линию до неё');
  let b = Object.keys(p.nodes).find(id => same(p.nodes[id], end));
  if (!b) {
    const s = p.segs.find(q => inside(end, p.nodes[q.a], p.nodes[q.b]) !== null);
    if (s) { const r = split(p, s.id, inside(end, p.nodes[s.a], p.nodes[s.b])); b = r.node; if (r.ask) asks.push(r.ask); }
    else { b = uid(); p.nodes[b] = end; }
  }
  const near = p.segs.find(s => s.a === a || s.b === a), d = SYS[p.system].diameters.includes(lastD) ? lastD : near?.d || 50;
  const seg = { id: uid(), a, b, d, len: null, hang: lastHang };
  p.segs.push(seg); delete p.ends[a]; delete p.ends[b];
  separate = false;
  asks.push({ type: 'seg', id: seg.id, fresh: true });
  changed(); runAsks(asks);
}
function cleanup(p) {
  const used = new Set(p.segs.flatMap(s => [s.a, s.b]));
  for (const id of Object.keys(p.nodes)) if (!used.has(id)) { delete p.nodes[id]; delete p.ends[id]; }
}

// ---------- нижняя карточка ----------
function closeSheet() { $('sheet').hidden = true; $('sheet').replaceChildren(); selected = null; }
function sheet(title, ...kids) {
  const s = $('sheet'); s.replaceChildren(el('h2', '', title), ...kids); s.hidden = false;
  s.querySelector('input')?.focus({ preventScroll: true });
  reveal();
}
// сдвигает рисунок, чтобы карточка не закрыла выбранное место
function reveal() {
  if (!selected) return;
  const p = cur(), q = p.segs.find(x => x.id === selected.seg), ids = q ? [q.a, q.b] : [selected.node];
  const ys = ids.filter(id => p.nodes[id]).map(id => iso(p.nodes[id]).y * view.k + view.y); if (!ys.length) return;
  const r = svg.getBoundingClientRect(), limit = r.height - $('sheet').offsetHeight - 45, over = Math.max(...ys) - limit;
  if (over > 0) { view.y -= over; drawScene(); }
}
function field(label, input) { const l = el('label', 'field'); l.append(el('span', '', label), input); return l; }
function input(value, mode = 'decimal') { const i = el('input'); i.inputMode = mode; i.value = value ?? ''; i.autocomplete = 'off'; return i; }
function select(map, value) { const s = el('select'); for (const [k, v] of Object.entries(map)) s.add(new Option(v, k)); s.value = value; return s; }
const row = (...kids) => { const r = el('div', 'row'); r.append(...kids); return r; };

function runAsks(list) {
  const next = list.shift();
  if (!next) { closeSheet(); render(); return; }
  if (next.type === 'split') askSplit(next, () => runAsks(list)); else editSeg(next.id, next.fresh, () => runAsks(list));
}
function askSplit(q, done) {
  const p = cur(); selected = { node: q.from }; render();
  const i = input(''), err = el('p', 'err');
  const ok = () => {
    const v = num(i.value);
    if (!(v > 0 && v < q.total)) { err.textContent = `Нужно число больше 0 и меньше ${fmt(q.total)}`; return; }
    p.segs.find(s => s.id === q.first).len = v; p.segs.find(s => s.id === q.rest).len = Math.round((q.total - v) * 1000) / 1000;
    changed(); done();
  };
  i.onkeydown = e => { if (e.key === 'Enter') ok(); };
  sheet(`Эта труба ${fmt(q.total)} м. Где врезка?`, field('Метров от синей точки до врезки', i), err,
    row(btn('Готово', ok, 'main'), btn('Не знаю', done), btn('Отменить линию', undo)));
}
function editSeg(id, fresh, done = closeAndRender) {
  const p = cur(), s = p.segs.find(q => q.id === id); if (!s) return done();
  selected = { seg: id }; render();
  const D = SYS[p.system], len = input(s.len ? fmt(s.len) : ''), err = el('p', 'err');
  const dia = select(Object.fromEntries(D.diameters.map(d => [d, 'Ø ' + d])), s.d), hang = select(HANG_NAME, s.hang || 'A');
  const ok = () => {
    const v = num(len.value);
    if (len.value.trim() && !(v > 0)) { err.textContent = 'Длина: число в метрах, например 3,5'; return; }
    if (!fresh) remember();
    s.len = v > 0 ? v : null; s.d = lastD = +dia.value; s.hang = lastHang = hang.value;
    changed(); done();
  };
  len.onkeydown = e => { if (e.key === 'Enter') ok(); };
  const del = btn(fresh ? 'Отменить линию' : 'Удалить', fresh ? undo : () => { remember(); p.segs = p.segs.filter(q => q.id !== id); cleanup(p); closeSheet(); changed(); }, 'danger');
  sheet(fresh ? 'Новая труба' : 'Труба', row(field('Длина, м', len), field('Диаметр', dia)), field('Подвес', hang), err, row(btn('Готово', ok, 'main'), del));
}
function closeAndRender() { closeSheet(); render(); }
function editNode(id) {
  const p = cur(), list = p.segs.filter(s => s.a === id || s.b === id);
  if (list.length !== 1) return toast(list.length === 2 ? 'Угол или стык. Размеры меняй на самой трубе' : 'Здесь соединение');
  selected = { node: id }; render();
  sheet('Конец трубы: что здесь?', ...Object.entries(END_NAME).map(([k, v]) =>
    btn((p.ends[id] === k ? '✓ ' : '') + v, () => { remember(); p.ends[id] = k; closeSheet(); changed(); }, 'wide')), btn('Закрыть', closeAndRender, 'wide'));
}

// ---------- рисование ----------
const svg = $('svg'), world = $('world');
const S = (tag, attrs, parent = world) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); parent.append(e); return e; };
let preview = null;
function drawScene() {
  const p = cur(); world.replaceChildren();
  world.setAttribute('transform', `translate(${view.x} ${view.y}) scale(${view.k})`);
  $('grid').setAttribute('patternTransform', `translate(${view.x} ${view.y}) scale(${view.k})`);
  for (const s of p.segs) {
    const a = iso(p.nodes[s.a]), b = iso(p.nodes[s.b]), no = !(s.len > 0);
    S('line', { x1: a.x, y1: a.y, x2: b.x, y2: b.y, class: 'pipe' + (no ? ' nolen' : '') + (selected?.seg === s.id ? ' sel' : ''), 'stroke-width': Math.min(14, 4 + s.d / 25) });
  }
  const deg = {}; for (const s of p.segs) for (const n of [s.a, s.b]) deg[n] = (deg[n] || 0) + 1;
  for (const [id, n] of Object.entries(p.nodes)) {
    const c = iso(n), open = deg[id] === 1 && !p.ends[id];
    S('circle', { cx: c.x, cy: c.y, r: deg[id] >= 3 ? 7 : 6, class: 'node' + (open ? ' open' : '') + (selected?.node === id ? ' selnode' : '') });
  }
  // подписи: ищем место, где они не закрывают друг друга и точки
  const count = {}; for (const s of p.segs) count[s.d] = (count[s.d] || 0) + 1;
  const main = +Object.keys(count).sort((a, b) => count[b] - count[a])[0], boxes = Object.values(p.nodes).map(n => { const c = iso(n); return { x: c.x - 9, y: c.y - 9, w: 18, h: 18 }; });
  for (const s of p.segs) {
    const text = `${s.len > 0 ? fmt(s.len) + ' м' : '? м'}${s.d === main ? '' : ' Ø' + s.d}`, w = text.length * 9 + 6, h = 20;
    const vert = Math.abs(p.nodes[s.a].z - p.nodes[s.b].z) > 1e-6;
    let best = null;
    for (const t of [0.5, 0.35, 0.65, 0.2, 0.8]) for (const side of [1, -1]) {
      const m = iso(mix(p.nodes[s.a], p.nodes[s.b], t)), cx = vert ? m.x + side * (12 + w / 2) : m.x + side * 8, cy = vert ? m.y : m.y - side * 20;
      const b = { x: cx - w / 2, y: cy - h / 2, w, h, cx, cy };
      const bad = boxes.reduce((sum, o) => sum + Math.max(0, Math.min(b.x + w, o.x + o.w) - Math.max(b.x, o.x)) * Math.max(0, Math.min(b.y + h, o.y + o.h) - Math.max(b.y, o.y)), 0);
      if (!best || bad < best.bad) best = { ...b, bad };
    }
    boxes.push(best);
    S('text', { x: best.cx, y: best.cy + 5, class: 'lbl' + (s.len > 0 ? '' : ' red'), 'text-anchor': 'middle' }).textContent = text;
  }
  if (preview) { S('line', { x1: preview.a.x, y1: preview.a.y, x2: preview.b.x, y2: preview.b.y, class: 'prev' }); }
  $('hint').hidden = p.segs.length > 0 || !!preview;
}
const pointers = new Map(); let drag = null, pinch = null;
svg.addEventListener('pointerdown', e => {
  if (e.button > 0) return;
  svg.setPointerCapture(e.pointerId); pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
  if (pointers.size === 2) { const [a, b] = [...pointers.values()]; pinch = { d: Math.hypot(a.x - b.x, a.y - b.y), k: view.k }; drag = null; preview = null; return; }
  if (pointers.size > 2) return;
  const w = toWorld(e), h = hit(w), p = cur();
  let start = h;
  if (!h && (separate || !p.segs.length)) start = { point: unIso(w) };
  drag = { sx: e.clientX, sy: e.clientY, vx: view.x, vy: view.y, start: separate && h ? null : start, hit: h, moved: false };
});
svg.addEventListener('pointermove', e => {
  if (!pointers.has(e.pointerId)) return;
  pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
  if (pinch && pointers.size === 2) { const [a, b] = [...pointers.values()]; zoom(pinch.k * Math.hypot(a.x - b.x, a.y - b.y) / pinch.d / view.k, (a.x + b.x) / 2, (a.y + b.y) / 2); return; }
  if (!drag) return;
  const dx = e.clientX - drag.sx, dy = e.clientY - drag.sy;
  if (Math.hypot(dx, dy) > 12) drag.moved = true;
  if (!drag.moved) return;
  if (!drag.start) { view.x = drag.vx + dx; view.y = drag.vy + dy; drawScene(); return; }
  const p = cur(), st = drag.start;
  const A = st.node ? p.nodes[st.node] : st.seg ? (s => mix(p.nodes[s.a], p.nodes[s.b], st.t))(p.segs.find(s => s.id === st.seg)) : st.point;
  const ax = drag.ax = snapAxis(dx / view.k, dy / view.k);
  preview = { a: iso(A), b: iso({ x: A.x + ax.v[0] * ax.n, y: A.y + ax.v[1] * ax.n, z: A.z + ax.v[2] * ax.n }) };
  $('dir').textContent = AX_NAME[ax.i]; $('dir').hidden = false;
  drawScene();
});
function up(e, cancel) {
  pointers.delete(e.pointerId); if (pointers.size < 2) pinch = null;
  const g = drag; drag = null; preview = null; $('dir').hidden = true;
  if (!g || cancel) return drawScene();
  if (g.moved && g.start && g.ax) { closeSheet(); return commitLine(g.start, g.ax); }
  if (!g.moved && g.hit) return g.hit.node ? editNode(g.hit.node) : editSeg(g.hit.seg);
  if (!g.moved) closeSheet();
  drawScene();
}
svg.addEventListener('pointerup', e => up(e)); svg.addEventListener('pointercancel', e => up(e, true));
function zoom(f, cx, cy) {
  const r = svg.getBoundingClientRect(), x = (cx ?? r.left + r.width / 2) - r.left, y = (cy ?? r.top + r.height / 2) - r.top;
  const k = Math.max(0.15, Math.min(4, view.k * f)); view.x = x - (x - view.x) * k / view.k; view.y = y - (y - view.y) * k / view.k; view.k = k; drawScene();
}
svg.addEventListener('wheel', e => { e.preventDefault(); zoom(e.deltaY < 0 ? 1.12 : 1 / 1.12, e.clientX, e.clientY); }, { passive: false });
function fit() {
  const r = svg.getBoundingClientRect(), pts = Object.values(cur().nodes).map(iso);
  if (!pts.length) { view = { x: r.width * 0.35, y: r.height * 0.5, k: 1 }; return drawScene(); }
  const xs = pts.map(q => q.x), ys = pts.map(q => q.y), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const k = Math.min(1.4, (r.width - 110) / Math.max(1, x1 - x0), (r.height - 130) / Math.max(1, y1 - y0));
  view = { k, x: r.width / 2 - (x0 + x1) / 2 * k, y: r.height / 2 - (y0 + y1) / 2 * k }; drawScene();
}

// ---------- список ----------
let tab = 'all';
const qty = i => `${fmt(i.qty)} ${i.unit}`;
function render() {
  const p = cur(); drawScene();
  const sel = $('proj'); sel.replaceChildren(...app.projects.map(q => new Option(q.name, q.id))); sel.value = p.id;
  $('separate').setAttribute('aria-pressed', separate);
  const r = calc(p, SYS[p.system]), box = $('list'); box.replaceChildren();
  $('listBtn').textContent = `Список (${r.items.length})`;
  box.append(el('h2', '', p.name), el('p', 'mute', `${SYS_NAME[p.system]}${p.segs.length ? ' · Ø ' + [...new Set(p.segs.map(q => q.d))].join(', ') : ''} · ${new Date().toLocaleDateString('ru')}`));
  if (!p.segs.length && !p.manual.length) { box.append(el('p', '', 'Нарисуй первую трубу, и здесь появится список.')); return; }
  if (r.incomplete) box.append(el('p', 'alert', 'Список НЕПОЛНЫЙ: есть трубы без длины (красные).'));
  const warn = r.warnings.filter(w => w.kind !== 'end' && w.kind !== 'len'), ends = r.warnings.filter(w => w.kind === 'end').length;
  const links = [...r.warnings.filter(w => w.kind === 'len'), ...warn];
  if (ends) links.push({ text: `Не указано, что на концах трубы: ${ends}. Нажми на оранжевую точку`, node: r.warnings.find(w => w.kind === 'end').node });
  for (const w of links) {
    const go = w.node || w.seg ? () => { document.body.classList.remove('showlist'); w.seg ? editSeg(w.seg) : (selected = { node: w.node }, drawScene(), editNode(w.node)); } : null;
    const b = btn('⚠ ' + w.text, go, 'warn noprint-btn'); b.disabled = !go; box.append(b);
  }
  if (p.bought) {
    const t = row(btn('Весь список', () => { tab = 'all'; render(); }, tab === 'all' ? 'main' : ''), btn('Довезти', () => { tab = 'need'; render(); }, tab === 'need' ? 'main' : ''));
    t.classList.add('np'); box.append(t);
  } else tab = 'all';
  const table = (title, items) => {
    if (!items.length) return;
    box.append(el('h3', '', title));
    for (const i of items) {
      const d = el('div', 'item' + (i.assumed ? ' yellow' : '')), l = el('div'), he = el('div', 'mute', i.he); he.dir = 'rtl';
      l.append(el('b', '', i.name)); if (i.sku) l.append(el('span', 'sku', i.sku)); if (i.he) l.append(he);
      d.append(l, el('div', 'qty', qty(i))); box.append(d);
    }
  };
  if (tab === 'need') {
    const d = diff(r.items, p.bought); table('Довезти', d.need); table('Лишнее', d.extra);
    if (!d.need.length && !d.extra.length) box.append(el('p', '', 'Всё уже куплено.'));
  } else for (const g of ['Трубы', 'Фитинги', 'Крепёж', 'Добавлено вручную']) table(g, r.items.filter(i => i.group === g));
  if (r.items.some(i => i.assumed)) box.append(el('p', 'mute', 'Жёлтое посчитано по предположениям. Проверь их в «Настройках».'));
  if (r.items.length) box.append(el('p', 'mute', `Запас: трубы и юнистрат +5%, крепёж +${p.settings.smallReserve}%. Краны, фланцы и углы 45° добавь вручную.`));
  const name = input('', 'text'), n = input('1'); name.placeholder = 'Кран 50, фланец…'; name.setAttribute('list', 'presets');
  const addRow = row(field('Добавить вручную', name), field('Штук', n)); addRow.classList.add('np');
  const addBtn = btn('+ Добавить', () => {
    const v = num(n.value), t = name.value.trim(); if (!t || !(v > 0)) return toast('Нужно название и количество');
    remember(); const old = p.manual.find(m => m.name === t); if (old) old.qty += v; else p.manual.push({ name: t, qty: v }); changed();
  }, 'np');
  box.append(addRow, addBtn);
  for (const m of p.manual) box.append(btn(`✕ Убрать: ${m.name}`, () => { remember(); p.manual = p.manual.filter(q => q !== m); changed(); }, 'np'));
  const acts = row(btn('Копировать для WhatsApp', () => copyList(r), 'main'), btn('Печать', () => print()),
    btn(p.bought ? 'Обновить «куплено»' : 'Материал куплен', () => { remember(); p.bought = clone(r.items); tab = 'need'; changed(); toast('Запомнил. Дальше покажу, что довезти'); }));
  acts.classList.add('np'); box.append(acts);
}
function copyList(r) {
  const p = cur(), out = [`*${p.name}*`];
  if (r.incomplete) out.push('⚠ СПИСОК НЕПОЛНЫЙ');
  const put = (t, items) => { if (items.length) out.push('', `*${t}*`, ...items.map(i => `${i.name}${i.he ? ' / ' + i.he : ''}: ${qty(i)}${i.sku ? ` (${i.sku})` : ''}${i.assumed ? ' (примерно)' : ''}`)); };
  if (tab === 'need' && p.bought) put('Довезти', diff(r.items, p.bought).need);
  else for (const g of ['Трубы', 'Фитинги', 'Крепёж', 'Добавлено вручную']) put(g, r.items.filter(i => i.group === g));
  const notes = r.warnings.filter(w => !['end', 'len'].includes(w.kind)); if (notes.length) out.push('', ...notes.map(w => '⚠ ' + w.text));
  const text = out.join('\n'), old = () => { const t = el('textarea'); t.value = text; document.body.append(t); t.select(); const ok = document.execCommand('copy'); t.remove(); toast(ok ? 'Скопировано' : 'Не получилось скопировать'); };
  navigator.clipboard ? navigator.clipboard.writeText(text).then(() => toast('Скопировано'), old) : old();
}

// ---------- настройки и файлы ----------
function settings() {
  const p = cur(), st = p.settings, h = st.hang, d = $('dlg'); let before = JSON.stringify(p);
  const commit = () => { if (JSON.stringify(p) !== before) { undoStack.push(before); before = JSON.stringify(p); changed(); } };
  const name = input(p.name, 'text'); name.onchange = () => { p.name = name.value.trim() || p.name; commit(); };
  const sys = select(SYS_NAME, p.system);
  sys.onchange = () => {
    if (p.segs.some(s => !SYS[sys.value].diameters.includes(s.d))) { sys.value = p.system; return toast('В этой системе нет некоторых твоих диаметров'); }
    p.system = sys.value; commit(); settings();
  };
  const D = SYS[p.system], stick = input(st.stick ?? ''); stick.placeholder = String(D.stick) + (D.stickAssumed ? ' (предположение)' : '');
  stick.onchange = () => { const v = num(stick.value); st.stick = v > 0 ? v : null; commit(); };
  const res = input(st.smallReserve); res.onchange = () => { const v = num(res.value); if (v >= 0) st.smallReserve = v; commit(); };
  const body = [field('Название объекта', name), field('Система', sys), field('Палка трубы, м', stick), field('Запас крепежа, %', res)];
  if (D.spacing) { const dt = input(st.dt); dt.onchange = () => { const v = num(dt.value); if (v >= 0) st.dt = v; commit(); }; body.push(field('Разница температур ΔT, °', dt)); }
  body.push(el('h3', '', 'Подвес'), el('p', 'mute', 'Жёлтое — мои предположения. Исправь или подтверди галочкой.'));
  for (const s of [...new Set(p.segs.map(q => q.d))].sort((a, b) => a - b)) {
    const i = input(h.steps[s] ?? ''); i.placeholder = D.knownStep?.[s] ? String(D.knownStep[s]) : D.spacing ? 'по таблице каталога' : `${D.defaultStep} (предположение)`;
    i.onchange = () => { const v = num(i.value); if (v > 0) h.steps[s] = v; else delete h.steps[s]; commit(); }; body.push(field(`Шаг шелетов Ø${s}, см`, i));
  }
  for (const [k, label] of HANG_FIELDS) {
    const i = input(h[k]), f = field(label, i);
    const sure = () => { h.assumed = h.assumed.filter(q => q !== k); f.classList.remove('yellow'); commit(); };
    if (h.assumed.includes(k)) { f.classList.add('yellow'); const ok = btn('✓ верно', () => { sure(); ok.remove(); }); f.append(ok); }
    i.onchange = () => { const v = num(i.value); if (v > 0 || v === 0 && !['attEvery', 'strutBar'].includes(k)) { h[k] = v; sure(); } else i.value = h[k]; };
    body.push(f);
  }
  body.push(el('h3', '', 'Объекты и файлы'),
    btn('+ Новый объект', () => { const q = newProject('Объект ' + (app.projects.length + 1), p); app.projects.push(q); app.current = q.id; undoStack = []; d.close(); closeSheet(); tab = 'all'; changed(); fit(); }, 'wide'),
    btn('Сохранить в файл', () => { const a = el('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(p)], { type: 'application/json' })); a.download = p.name.replace(/[\\/:*?"<>|]/g, '_') + '.json'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); }, 'wide'),
    btn('Открыть из файла', () => $('file').click(), 'wide'));
  if (app.projects.length > 1) {
    let armed = false; const del = btn('Удалить этот объект', () => {
      if (!armed) { armed = true; del.textContent = 'Нажми ещё раз: удалить насовсем'; return; }
      app.projects = app.projects.filter(q => q.id !== p.id); app.current = app.projects[0].id; undoStack = []; d.close(); closeSheet(); changed(); fit();
    }, 'wide danger'); body.push(del);
  }
  body.push(btn('Готово', () => d.close(), 'main wide'));
  d.replaceChildren(el('h2', '', 'Настройки'), ...body); if (!d.open) d.showModal();
}
$('file').onchange = async e => {
  const f = e.target.files[0]; e.target.value = ''; if (!f) return;
  try {
    const p = JSON.parse(await f.text()); if (!validProject(p)) throw 0;
    const base = newProject(String(p.name || 'Объект'), null);
    const q = { ...base, system: p.system, nodes: p.nodes, segs: p.segs, ends: p.ends || {}, manual: Array.isArray(p.manual) ? p.manual : [], bought: Array.isArray(p.bought) ? p.bought : null,
      settings: { ...base.settings, ...p.settings, hang: { ...base.settings.hang, ...p.settings?.hang } } };
    calc(q, SYS[q.system]); app.projects.push(q); app.current = q.id; undoStack = []; $('dlg').close(); changed(); fit();
  } catch { toast('Это не файл объекта'); }
};

// ---------- запуск ----------
$('proj').onchange = e => { app.current = e.target.value; undoStack = []; tab = 'all'; closeSheet(); changed(); fit(); };
$('undo').onclick = undo; $('fit').onclick = fit; $('in').onclick = () => zoom(1.25); $('out').onclick = () => zoom(0.8); $('set').onclick = settings;
$('separate').onclick = () => { separate = !separate; render(); if (separate) toast('Нарисуй новую линию на пустом месте'); };
$('listBtn').onclick = () => document.body.classList.add('showlist'); $('back').onclick = () => { document.body.classList.remove('showlist'); drawScene(); };
addEventListener('keydown', e => { if ((e.ctrlKey || e.metaKey) && e.key === 'z' && !/INPUT|SELECT/.test(document.activeElement.tagName)) { e.preventDefault(); undo(); } });
addEventListener('resize', drawScene);
load(); render(); fit();
