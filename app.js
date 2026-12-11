// Рисовалка: изометрия -> список. Расчёт в calc.js, данные в data*.js
'use strict';
const { calc, diff, HANG } = PIPE_CALC;
const SYS = { PE: PIPE_DATA_PE, PPR: PIPE_DATA };
const SYS_NAME = { PE: 'PE + электрофитинги Plasson', PPR: 'PP-R Polyroll (Huliot)' };
const HANG_NAME = { A: 'Юнистрат к существующей опоре', B: 'Новая опора: Т-консоль', C: 'Новая опора: «Г» с диагональю', shared: 'На соседнем юнистрате (общий)', none: 'Без подвеса', M: 'Юнистрат ставлю сам' };
const SUP_NAME = { A: 'К существующей опоре', B: 'Т-консоль', C: '«Г» с диагональю', D: 'Прямо в стену (анкер)' };
const FIX_NAME = { rod: 'На шпильках', flush: 'Вплотную к юнистрату' };
const USE_NAME = { out: 'Просто выход', gauge: 'Часы (манометр)', sensor: 'Датчик' }, USE_MARK = { out: 'В', gauge: 'Ч', sensor: 'Д' };
const END_NAME = { connect: 'Подключение, ничего не нужно', cap: 'Заглушка', valve: 'Кран', thread: 'Переход на резьбу' };
const HANG_FIELDS = [['rodLen', 'Шпилька к шелету, длина, м'], ['rodNut', 'Гаек на шпильку'], ['rodWasher', 'Шайб на шпильку'],
  ['attEvery', 'Юнистрат крепим каждые, м'], ['attRod', 'Шпилька крепления юнистрата, м'], ['attNut', 'Гаек на крепление'], ['attWasher', 'Шайб на крепление'],
  ['strutBar', 'Палка юнистрата, м'], ['tAnchor', 'Т-консоль: анкеров'], ['cAngle', '«Г»: уголков'], ['cNut', '«Г»: винтов с кубиком'],
  ['cStrut', '«Г»: юнистрата на опору, м'], ['cAnchor', '«Г»: анкеров'], ['jointNut', 'Стык юнистрата: винтов с кубиком']];
const $ = id => document.getElementById(id), KEY = 'pipe-calc-v1', U = 56, NS = 'http://www.w3.org/2000/svg';
const uid = () => Math.random().toString(36).slice(2, 9);
const clone = o => JSON.parse(JSON.stringify(o));
const num = s => { const v = parseFloat(String(s).replace(',', '.')); return Number.isFinite(v) ? v : null; };
const fmt = v => (Math.round(v * 100) / 100).toString().replace('.', ',');
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const btn = (text, fn, cls = '') => { const b = el('button', cls, text); b.type = 'button'; b.onclick = fn; return b; };

// ---------- состояние ----------
const newProject = (name, like) => ({ id: uid(), name, system: like?.system || 'PE', nodes: {}, segs: [], ends: {}, manual: [], cross: [], bought: null,
  settings: { dt: 20, smallReserve: 10, stick: like?.settings.stick ?? null, hang: clone(like?.settings.hang || HANG) } });
let app, undoStack = [], lastD = 50, lastHang = 'A', separate = false, strutMode = false, view = { x: 0, y: 0, k: 1 }, selected = null;

// старые сохранения: новые поля подвеса
function upgrade(p) {
  p.cross ||= [];
  for (const x of p.cross) if (x.flush === undefined) x.flush = x.supType === 'D'; // кусочки на стене: труба вплотную
  const h = p.settings.hang;
  for (const k in HANG) if (h[k] === undefined) { h[k] = clone(HANG[k]); if (HANG.assumed.includes(k) && !h.assumed.includes(k)) h.assumed.push(k); }
  return p;
}
const validStrut = z => z && [z.from, z.to].every(Number.isFinite) && z.from >= 0 && z.to > z.from && Array.isArray(z.supports)
  && z.supports.every(u => Number.isFinite(u.at) && SUP_NAME[u.type])
  && (!z.rods || Array.isArray(z.rods) && z.rods.every(r => Number.isFinite(r.at)));
const validCross = x => x && SUP_NAME[x.supType] && Array.isArray(x.hits) && x.hits.every(t => Number.isFinite(t.at)) && Number.isFinite(x.every)
  && Number.isInteger(x.count) && x.count >= 1 && x.count <= 500 && Number.isInteger(x.supN) && x.supN >= 0;
function validProject(p) {
  if (!p || typeof p !== 'object' || !Array.isArray(p.segs) || !p.nodes || !SYS[p.system]) return false;
  return Object.values(p.nodes).every(n => [n.x, n.y, n.z].every(Number.isFinite))
    && p.segs.every(s => p.nodes[s.a] && p.nodes[s.b] && SYS[p.system].diameters.includes(s.d) && (s.len === null || s.len > 0)
      && (!s.hang || HANG_NAME[s.hang]) && (!s.taps || Array.isArray(s.taps) && s.taps.every(t => Number.isFinite(t.at) && USE_NAME[t.use]))
      && (!s.struts || Array.isArray(s.struts) && s.struts.every(validStrut)))
    && (!p.cross || Array.isArray(p.cross) && p.cross.every(validCross));
}
function load() {
  try { app = JSON.parse(localStorage.getItem(KEY)); } catch { app = null; }
  if (!app || !Array.isArray(app.projects) || !app.projects.length || !app.projects.every(validProject)) {
    const broken = localStorage.getItem(KEY);
    if (broken) localStorage.setItem(KEY + '-broken', broken); // не теряем чужие данные молча
    const p = newProject('Объект 1'); app = { projects: [p], current: p.id };
  }
  app.projects.forEach(upgrade);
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
  const s = p.segs.find(q => q.id === segId), id = uid(), total = s.len, struts = s.struts || [], taps = s.taps || [];
  p.nodes[id] = mix(p.nodes[s.a], p.nodes[s.b], t);
  const rest = { ...s, id: uid(), a: id, len: null, struts: [], taps: [] };
  s.b = id; s.len = null; p.segs.push(rest);
  return { node: id, ask: total ? { type: 'split', first: s.id, rest: rest.id, total, from: s.a, struts, taps } : null };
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
  const alive = new Set(p.segs.map(s => s.id)), zs = new Set(p.segs.flatMap(s => (s.struts || []).map(z => z.id)));
  p.cross = (p.cross || []).map(x => ({ ...x, hits: x.hits.filter(t => alive.has(t.seg)) })).filter(x => x.hits.length);
  for (const s of p.segs) for (const z of s.struts || []) if (z.host && !zs.has(z.host)) z.host = null;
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
const shiftStrut = (z, v) => ({ ...z, from: z.from - v, to: z.to - v, supports: z.supports.map(u => ({ ...u, at: u.at - v })), rods: z.rods ? z.rods.map(r => ({ ...r, at: r.at - v })) : z.rods });
function askSplit(q, done) {
  const p = cur(); selected = { node: q.from }; render();
  const i = input(''), err = el('p', 'err');
  const ok = () => {
    const v = num(i.value);
    if (!(v > 0 && v < q.total)) { err.textContent = `Нужно число больше 0 и меньше ${fmt(q.total)}`; return; }
    p.segs.find(s => s.id === q.first).len = v; p.segs.find(s => s.id === q.rest).len = Math.round((q.total - v) * 1000) / 1000;
    const A = [], B = []; // юнистрат режется вместе с трубой
    for (const z of q.struts) {
      if (z.to <= v) A.push(z);
      else if (z.from >= v) B.push(shiftStrut(z, v));
      else { const part = f => ({ supports: z.supports.filter(u => f(u.at)), rods: z.rods ? z.rods.filter(r => f(r.at)) : z.rods }); A.push({ ...z, to: v, ...part(m => m <= v) }); B.push(shiftStrut({ ...z, id: uid(), from: v, ...part(m => m > v) }, v)); }
    }
    p.segs.find(s => s.id === q.first).struts = A; p.segs.find(s => s.id === q.rest).struts = B;
    p.segs.find(s => s.id === q.first).taps = q.taps.filter(t => t.at <= v); p.segs.find(s => s.id === q.rest).taps = q.taps.filter(t => t.at > v).map(t => ({ ...t, at: r2(t.at - v) }));
    // поперечные: повторы раскладываем по одному и переносим на нужный кусок трубы
    p.cross = p.cross.flatMap(x => {
      if (!x.hits.some(t => t.seg === q.first)) return [x];
      const base = p.segs.find(g => g.id === x.hits[0].seg), dir = g => dirVec(p.nodes[g.a], p.nodes[g.b]);
      return Array.from({ length: x.count }, (_, i) => ({ ...x, id: i ? uid() : x.id, count: 1, hits: x.hits.map(t => {
        const g = p.segs.find(k => k.id === t.seg), sign = dir(base).reduce((m, c, j) => m + c * dir(g)[j], 0) < 0 ? -1 : 1, at = r2(t.at + i * x.every * sign);
        return t.seg === q.first && at > v ? { ...t, seg: q.rest, at: r2(at - v) } : { ...t, at };
      }) }));
    });
    changed(); done();
  };
  i.onkeydown = e => { if (e.key === 'Enter') ok(); };
  sheet(`Эта труба ${fmt(q.total)} м. Где врезка?`, field('Метров от синей точки до врезки', i), err,
    row(btn('Готово', ok, 'main'), btn('Не знаю', done), btn('Отменить линию', undo)));
}
const snapTap = (m, len) => Math.max(0, Math.min(len, Math.round(m * 10) / 10));
function addTap(p, s, m) {
  const t = { id: uid(), at: snapTap(m, s.len), sku: (SYS[p.system].taps?.[s.d] || [])[0]?.sku || null, use: 'out', valve: false };
  remember(); (s.taps ||= []).push(t); changed(); editTap(s.id, t.id);
}
function editTap(id, tid) {
  const p = cur(), s = p.segs.find(q => q.id === id), t = s?.taps?.find(q => q.id === tid); if (!t) return closeAndRender();
  selected = { seg: id, tap: tid }; render();
  const list = SYS[p.system].taps?.[s.d] || [], at = input(fmt(t.at)), use = select(USE_NAME, t.use), err = el('p', 'err');
  const threads = [...new Set(list.map(x => x.thread))], now = list.find(x => x.sku === t.sku), th = select(Object.fromEntries(threads.map(x => [x, x])), now?.thread || threads[0] || '');
  const sku = el('select'), fill = keep => { sku.replaceChildren(...list.filter(x => x.thread === th.value).map(x => new Option(`${x.kind} · ${x.sku}`, x.sku))); if (keep && now) sku.value = now.sku; };
  fill(true); th.onchange = () => fill(false);
  const valve = el('input'); valve.type = 'checkbox'; valve.checked = t.valve; const vl = el('label', 'check'); vl.append(valve, 'Поставить кран на выход');
  const ok = () => {
    const v = num(at.value); if (!(v >= 0 && (!s.len || v <= s.len))) return err.textContent = `Место: от 0 до ${fmt(s.len || 0)} м`;
    remember(); Object.assign(t, { at: v, use: use.value, sku: sku.value || null, valve: valve.checked }); changed(); closeAndRender();
  };
  sheet(`Рокев (седло) на трубе Ø${s.d}`, row(field('Место от начала трубы, м', at), field('Для чего', use)),
    ...(list.length ? [row(field('Резьба выхода', th), field('Какой рокев', sku))] : [el('p', 'err', `Рокевим с резьбой для Ø${s.d} в каталоге нет`)]), vl, err,
    row(btn('Готово', ok, 'main'), btn('Удалить', () => { remember(); s.taps = s.taps.filter(q => q !== t); closeSheet(); changed(); }, 'danger')));
}
function editSeg(id, fresh, done = closeAndRender, m = null) {
  const p = cur(), s = p.segs.find(q => q.id === id); if (!s) return done();
  selected = { seg: id }; render();
  const D = SYS[p.system], len = input(s.len ? fmt(s.len) : ''), err = el('p', 'err');
  const dia = select(Object.fromEntries(D.diameters.map(d => [d, 'Ø ' + d])), s.d), hang = select(HANG_NAME, s.hang || 'A'), drop = input(s.drop ? fmt(s.drop) : '');
  drop.placeholder = `${fmt(p.settings.hang.rodLen)} (обычная)`;
  const ok = () => {
    const v = num(len.value);
    if (len.value.trim() && !(v > 0)) { err.textContent = 'Длина: число в метрах, например 3,5'; return; }
    if (!fresh) remember();
    s.len = v > 0 ? v : null; s.d = lastD = +dia.value; s.hang = hang.value; if (s.hang !== 'M') lastHang = s.hang; s.drop = num(drop.value) > 0 ? num(drop.value) : null;
    changed(); done();
  };
  len.onkeydown = e => { if (e.key === 'Enter') ok(); };
  const del = btn(fresh ? 'Отменить линию' : 'Удалить', fresh ? undo : () => { remember(); p.segs = p.segs.filter(q => q.id !== id); cleanup(p); closeSheet(); changed(); }, 'danger');
  sheet(fresh ? 'Новая труба' : 'Труба', row(field('Длина, м', len), field('Диаметр', dia)), field('Подвес', hang), field('Опуск: длина шпильки от юнистрата до трубы, м', drop), err, row(btn('Готово', ok, 'main'), del),
    ...(fresh ? [] : [...(s.taps || []).map(t => btn(`◉ Рокев на ${fmt(t.at)} м: ${USE_NAME[t.use].toLowerCase()}`, () => editTap(id, t.id), 'wide')),
      btn('+ Рокев (седло): выход, часы, датчик', () => { ok(); if (err.textContent) return; if (!(s.len > 0)) { editSeg(id); return toast('Сначала впиши длину трубы'); } addTap(p, s, (m ?? 0.5) * s.len); }, 'wide'),
      btn('Юнистрат и опоры на этой трубе', () => { ok(); if (p.segs.some(q => q.id === id) && !err.textContent) editHang(id); }, 'wide')]));
}
const r2 = v => Math.round(v * 100) / 100;
function evenSupports(from, to, every, type) {
  const n = Math.ceil((to - from) / every - 1e-6); return Array.from({ length: n + 1 }, (_, i) => ({ at: r2(from + (to - from) * i / n), type, rod: null }));
}
// авто-подвес -> такие же куски, но их можно править
function toManual(p, s) {
  if (s.hang === 'M') return;
  const type = { A: 'A', B: 'B', C: 'C' }[s.hang || 'A'];
  s.struts = type ? [{ id: uid(), from: 0, to: s.len, joined: true, drop: s.drop || null, supports: evenSupports(0, s.len, p.settings.hang.attEvery, type) }] : [];
  s.hang = 'M';
}
function editHang(id) {
  const p = cur(), s = p.segs.find(q => q.id === id); if (!s) return closeAndRender();
  selected = { seg: id }; render();
  if (!(s.len > 0)) return editSeg(id);
  const kids = [];
  if (!p.cross.some(x => x.hits.some(t => t.seg === id))) kids.push(btn('Кусочки поперёк на всю длину', () => crossAlong(id), 'wide'));
  for (const x of p.cross) if (x.hits.some(t => t.seg === id)) kids.push(btn(`▬ Поперечный юнистрат: ${x.count} шт`, () => editCross(x.id), 'wide'));
  if (s.hang !== 'M') {
    kids.push(el('p', '', `Сейчас: ${HANG_NAME[s.hang || 'A']}.`),
      btn('Править расстановку самому', () => { remember(); toManual(p, s); changed(); editHang(id); }, 'main wide'),
      btn('Очистить и поставить с нуля', () => { remember(); s.hang = 'M'; s.struts = []; changed(); editHang(id); }, 'wide'));
  } else {
    for (const z of s.struts || []) kids.push(btn(`▬ Юнистрат ${fmt(z.from)}–${fmt(z.to)} м · опор: ${z.supports.length}`, () => editStrut(id, z.id), 'wide'));
    if (!s.struts?.length) kids.push(el('p', '', 'Юнистрата пока нет. Проведи линию вдоль трубы или добавь кнопкой.'));
    kids.push(btn('+ Добавить юнистрат', () => {
      const free = gaps(s)[0]; if (!free) return toast('Труба уже вся на юнистрате');
      remember(); editStrut(id, addStrut(p, s, free[0], free[1]));
    }, 'main wide'), btn('Вернуть автоматический подвес', () => { remember(); s.hang = 'A'; s.struts = []; changed(); editHang(id); }, 'wide'));
  }
  sheet(`Подвес: труба ${fmt(s.len)} м`, ...kids, btn('Готово', closeAndRender, 'wide'));
}
function gaps(s) {
  const out = []; let end = 0;
  for (const z of [...(s.struts || [])].sort((a, b) => a.from - b.from)) { if (z.from - end > 0.01) out.push([end, z.from]); end = Math.max(end, z.to); }
  if (s.len - end > 0.01) out.push([end, s.len]); return out;
}
function addStrut(p, s, from, to) {
  const z = { id: uid(), from: r2(from), to: r2(to), joined: true, drop: s.drop || null, supports: evenSupports(r2(from), r2(to), p.settings.hang.attEvery, 'A') };
  (s.struts ||= []).push(z); changed(); return z.id;
}
let rodsOpen = false;
function stepM(p, s) { // шаг шелетов, м
  const D = SYS[p.system], h = p.settings.hang, rows = D.spacing ? Object.keys(D.spacing).map(Number).sort((x, y) => x - y) : [];
  return (h.steps[s.d] || (D.spacing ? D.spacing[rows.find(r => r >= p.settings.dt) ?? rows.at(-1)][D.diameters.indexOf(s.d)] : D.knownStep[s.d] || D.defaultStep)) / 100;
}
function editCross(id) {
  const p = cur(), x = p.cross.find(q => q.id === id); if (!x) return closeAndRender();
  selected = { cross: id }; render();
  const len = input(x.len ? fmt(x.len) : ''), type = select(SUP_NAME, x.supType), n = input(x.supN), rod = input(x.supRod ? fmt(x.supRod) : ''), count = input(x.count), every = input(fmt(x.every)), err = el('p', 'err');
  rod.placeholder = fmt(p.settings.hang.attRod);
  const lines = x.hits.map(t => {
    const s = p.segs.find(q => q.id === t.seg), at = input(fmt(t.at)), l = input(t.len ? fmt(t.len) : ''); l.placeholder = fmt(p.settings.hang.rodLen);
    const r = row(field(`Труба Ø${s.d} ${fmt(s.len || 0)} м: место, м`, at), ...(x.flush ? [] : [field('Шпилька, м', l)]));
    if (x.hits.length > 1) { const del = btn('✕', () => { remember(); x.hits = x.hits.filter(q => q !== t); changed(); editCross(id); }, 'danger'); del.style.flex = '0 0 46px'; del.style.alignSelf = 'end'; del.setAttribute('aria-label', 'Снять трубу'); r.append(del); }
    return { t, s, at, l, r };
  });
  const ok = () => {
    const L = num(len.value), N = num(n.value), K = num(count.value), E = num(every.value);
    if (len.value.trim() && !(L > 0)) return err.textContent = 'Длина: число в метрах';
    if (!(N >= 0 && N <= 50 && Number.isInteger(N))) return err.textContent = 'Опор: целое число';
    if (!(K >= 1 && K <= 500 && Number.isInteger(K))) return err.textContent = 'Сколько таких: целое число от 1 до 500';
    if (K > 1 && !(E >= 0.1)) return err.textContent = 'Через сколько метров повторять: не меньше 0,1';
    for (const q of lines) { const v = num(q.at.value); if (!(v >= 0 && (!q.s.len || v <= q.s.len))) return err.textContent = `Место на трубе Ø${q.s.d}: от 0 до ${fmt(q.s.len)} м`; }
    remember(); Object.assign(x, { len: L > 0 ? L : null, supType: type.value, supN: N, supRod: num(rod.value) > 0 ? num(rod.value) : null, count: K, every: E > 0 ? E : 1 });
    for (const q of lines) { q.t.at = num(q.at.value); q.t.len = num(q.l.value) > 0 ? num(q.l.value) : null; }
    changed(); closeAndRender();
  };
  const fix = select(FIX_NAME, x.flush ? 'flush' : 'rod'); fix.onchange = () => { remember(); x.flush = fix.value === 'flush'; changed(); editCross(id); };
  const A = p.segs.find(q => q.id === x.hits[0].seg), more = p.segs.filter(q => q.len > 0 && !x.hits.some(t => t.seg === q.id) && parallel(p, A, q));
  const add = more.length ? [field('Добавить ещё трубу', (() => { const sel = select({ '': 'Выбери…', ...Object.fromEntries(more.map(q => [q.id, `Ø${q.d}, ${fmt(q.len)} м`])) }, ''); sel.onchange = () => {
    const q = more.find(k => k.id === sel.value); if (!q) return; remember(); if (q.hang !== 'M') { q.hang = 'M'; q.struts = []; }
    const u = dirVec(p.nodes[A.a], p.nodes[A.b]), rev = dirVec(p.nodes[q.a], p.nodes[q.b]).reduce((m, c, i) => m + c * u[i], 0) < 0;
    x.hits.push({ seg: q.id, at: rev ? q.len : Math.min(x.hits[0].at, q.len), len: null }); if (x.len === 0.3) x.len = 0.7; changed(); editCross(id); }; return sel; })())] : [];
  const full = btn('На всю длину труб', () => { const E = num(every.value); if (!(E >= 0.1)) return err.textContent = 'Сначала впиши, через сколько метров'; remember(); x.every = E; if (num(len.value) > 0) x.len = num(len.value); x.supType = type.value; fillCross(p, x); changed(); editCross(id); });
  sheet(`Поперечный юнистрат: линий ${x.hits.length}`, field('Как держится труба', fix), field('Длина одного кусочка, м', len), ...lines.map(q => q.r),
    row(field('Опора', type), field('Опор на один', n), ...(x.supType === 'D' ? [] : [field('Шпилька опоры, м', rod)])), row(field('Сколько таких', count), field('Через, м', every), full), ...add, err,
    row(btn('Готово', ok, 'main'), btn('Удалить', () => { remember(); p.cross = p.cross.filter(q => q !== x); closeSheet(); changed(); }, 'danger')));
}
// кусочки на всю длину труб с шагом x.every
function fillCross(p, x) {
  const seg = t => p.segs.find(q => q.id === t.seg), dir = s => dirVec(p.nodes[s.a], p.nodes[s.b]), d0 = dir(seg(x.hits[0]));
  for (const t of x.hits) { const s = seg(t); t.at = dir(s).reduce((m, c, i) => m + c * d0[i], 0) < 0 ? s.len : 0; }
  x.count = Math.min(500, Math.floor(Math.min(...x.hits.map(t => seg(t).len)) / x.every + 1e-6) + 1);
}
function crossAlong(id) { // кнопка на одной трубе
  const p = cur(), s = p.segs.find(q => q.id === id); remember(); s.hang = 'M'; s.struts = [];
  const x = { id: uid(), len: 0.3, supType: Math.abs(dirVec(p.nodes[s.a], p.nodes[s.b])[2]) > 0.9 ? 'D' : 'A', supN: 2, supRod: null, count: 1, every: stepM(p, s), flush: Math.abs(dirVec(p.nodes[s.a], p.nodes[s.b])[2]) > 0.9, hits: [{ seg: id, at: 0, len: null }] };
  fillCross(p, x); p.cross.push(x); changed(); editCross(x.id);
}
function commitCross(g) {
  const p = cur(), A = p.segs.find(q => q.id === g.seg), B = p.segs.find(q => q.id === g.other.seg);
  const at = (s, t) => mix(p.nodes[s.a], p.nodes[s.b], t), P = at(A, g.from), Q = at(B, g.other.t), w = { x: Q.x - P.x, y: Q.y - P.y, z: Q.z - P.z }, hits = [];
  for (const s of p.segs) { // все линии, через которые прошёл юнистрат
    if (!parallel(p, A, s)) continue;
    for (let k = 0; k <= 40; k++) {
      const c = mix(P, Q, k / 40), a = p.nodes[s.a], b = p.nodes[s.b], L2 = (b.x - a.x) ** 2 + (b.y - a.y) ** 2 + (b.z - a.z) ** 2;
      const t = Math.max(0, Math.min(1, ((c.x - a.x) * (b.x - a.x) + (c.y - a.y) * (b.y - a.y) + (c.z - a.z) * (b.z - a.z)) / L2)), q = mix(a, b, t);
      if (s === A || s === B || Math.hypot(q.x - c.x, q.y - c.y, q.z - c.z) < 0.15) { hits.push({ s, t: s === A ? g.from : s === B ? g.other.t : t }); break; }
    }
  }
  if (hits.some(h => !(h.s.len > 0))) { editSeg(hits.find(h => !(h.s.len > 0)).s.id); return toast('Сначала впиши длину трубы'); }
  remember();
  const auto = hits.filter(h => h.s.hang !== 'M'); for (const h of auto) { h.s.hang = 'M'; h.s.struts = []; }
  const x = { id: uid(), len: null, supType: 'A', supN: 2, supRod: null, count: 1, every: stepM(p, A), flush: false, hits: hits.map(h => ({ seg: h.s.id, at: snapM(h.t * h.s.len, h.s.len), len: null })) };
  x.len = hits.length > 1 ? 0.7 : 0.3;
  if (Math.abs(dirVec(p.nodes[A.a], p.nodes[A.b])[2]) > 0.9) { x.supType = 'D'; x.flush = true; fillCross(p, x); }
  p.cross.push(x); changed(); editCross(x.id);
  if (auto.length) toast('Автоматический подвес на этих трубах выключен');
}
// параллельны, но не на одной прямой
function parallel(p, s, t) {
  const u = dirVec(p.nodes[s.a], p.nodes[s.b]), v = dirVec(p.nodes[t.a], p.nodes[t.b]), dot = (a, b) => a.reduce((m, c, i) => m + c * b[i], 0);
  return s === t || Math.abs(dot(u, v)) > 0.999 && !(same(p.nodes[s.a], p.nodes[t.a]) || Math.abs(dot(u, dirVec(p.nodes[s.a], p.nodes[t.a]))) > 0.999);
}
function editStrut(id, zid) {
  const p = cur(), s = p.segs.find(q => q.id === id), z = s?.struts?.find(q => q.id === zid); if (!z) return editHang(id);
  selected = { seg: id, strut: zid }; render();
  const bar = p.settings.hang.strutBar, from = input(fmt(z.from)), to = input(fmt(z.to)), drop = input(z.drop ? fmt(z.drop) : ''), err = el('p', 'err'), cutsTxt = el('p', 'mute');
  drop.placeholder = `${fmt(p.settings.hang.rodLen)} (обычная)`;
  const L = z.to - z.from, parts = []; for (let r = L; r > 1e-6; r -= bar) parts.push(fmt(Math.min(r, bar)));
  const joints = parts.length - 1; cutsTxt.textContent = `Длина ${fmt(L)} м` + (joints ? `: куски ${parts.join(' + ')} м, стыков ${joints}` : '');
  const apply = () => {
    const a = num(from.value), b = num(to.value);
    if (!(a >= 0 && b > a && b <= s.len + 1e-6)) return err.textContent = `От и до: внутри трубы, от 0 до ${fmt(s.len)} м`;
    if (s.struts.some(q => q !== z && a < q.to - 0.005 && b > q.from + 0.005)) return err.textContent = 'Здесь уже лежит другой юнистрат';
    const dv = drop.value.trim() ? num(drop.value) : null; if (dv !== null && !(dv > 0)) return err.textContent = 'Опуск: число в метрах';
    const lost = z.host ? 0 : z.supports.filter(u => u.at < a || u.at > b).length;
    if (a !== z.from || b !== z.to || dv !== z.drop) {
      remember(); z.from = a; z.to = b; z.drop = dv; z.supports = z.supports.filter(u => u.at >= a && u.at <= b); if (z.rods) z.rods = z.rods.filter(r => r.at >= a && r.at <= b); changed();
      if (lost) toast(`Опор за краем убрано: ${lost}`);
      editStrut(id, zid);
    }
  };
  from.onchange = to.onchange = drop.onchange = apply;
  const join = el('input'); join.type = 'checkbox'; join.checked = z.joined; join.onchange = () => { remember(); z.joined = join.checked; changed(); };
  const joinL = el('label', 'check'); joinL.append(join, 'Скрепить стыки соединителями');
  const sups = [...z.supports].sort((a, b) => a.at - b.at).map(u => {
    const at = input(fmt(u.at)), type = select(SUP_NAME, u.type), rod = input(u.rod ? fmt(u.rod) : ''); rod.placeholder = fmt(p.settings.hang.attRod);
    at.setAttribute('aria-label', 'Место опоры, м'); type.setAttribute('aria-label', 'Тип опоры'); rod.setAttribute('aria-label', 'Шпилька опоры, м');
    at.onchange = () => { const v = num(at.value); if (!(v >= z.from && v <= z.to)) { at.value = fmt(u.at); return toast(`Опора должна быть на юнистрате: ${fmt(z.from)}–${fmt(z.to)} м`); } remember(); u.at = v; changed(); editStrut(id, zid); };
    type.onchange = () => { remember(); u.type = type.value; changed(); };
    rod.onchange = () => { remember(); u.rod = num(rod.value) > 0 ? num(rod.value) : null; changed(); };
    const x = btn('✕', () => { remember(); z.supports = z.supports.filter(q => q !== u); changed(); editStrut(id, zid); }, 'danger'); x.setAttribute('aria-label', 'Убрать опору');
    const line = el('div', 'sup'); line.append(at, type, rod, x); return line;
  });
  // чей юнистрат
  const own = dirVec(p.nodes[s.a], p.nodes[s.b]), free = p.segs.filter(g => g !== s && g.hang === 'M' && Math.abs(dirVec(p.nodes[g.a], p.nodes[g.b]).reduce((m, c, i) => m + c * own[i], 0)) > 0.999)
    .flatMap(g => (g.struts || []).filter(k => !k.host).map(k => [k.id, `С трубой Ø${g.d} ${fmt(g.len || 0)} м: юнистрат ${fmt(k.from)}–${fmt(k.to)} м`]));
  const used = p.segs.some(g => (g.struts || []).some(k => k.host === z.id)), host = select({ '': 'Свой', ...Object.fromEntries(free) }, z.host || '');
  host.onchange = () => { remember(); z.host = host.value || null; changed(); editStrut(id, zid); };
  const fix = select(FIX_NAME, z.flush ? 'flush' : 'rod'); fix.onchange = () => { remember(); z.flush = fix.value === 'flush'; changed(); editStrut(id, zid); };
  // шпильки
  const step = stepM(p, s), rodsNow = () => z.rods || evenSupports(z.from, z.to, step, 'A').map(u => ({ at: u.at, len: null }));
  const setRods = f => { remember(); z.rods = f(rodsNow().map(r => ({ ...r }))).sort((a, b) => a.at - b.at); changed(); rodsOpen = true; editStrut(id, zid); };
  const rods = [...rodsNow()].sort((a, b) => a.at - b.at), box = el('details'); box.open = rodsOpen; box.ontoggle = () => rodsOpen = box.open;
  box.append(el('summary', '', `${z.flush ? 'Шелеты вплотную' : 'Шпильки и шелеты'}: ${rods.length}${z.rods ? ', расставлены вручную' : `, каждые ${fmt(step)} м`}`));
  const rh = el('div', 'sup rodrow mute'); rh.append(el('span', '', 'Место, м'), el('span', '', z.flush ? '' : 'Длина, м'), el('span')); box.append(rh);
  rods.forEach((r, i) => {
    const at = input(fmt(r.at)), len = input(r.len ? fmt(r.len) : ''); len.placeholder = fmt(z.drop || p.settings.hang.rodLen);
    at.setAttribute('aria-label', 'Место шпильки, м'); len.setAttribute('aria-label', 'Длина шпильки, м');
    at.onchange = () => { const v = num(at.value); if (!(v >= z.from && v <= z.to)) { at.value = fmt(r.at); return toast(`Шпилька должна быть на юнистрате: ${fmt(z.from)}–${fmt(z.to)} м`); } setRods(l => (l[i].at = v, l)); };
    len.onchange = () => setRods(l => (l[i].len = num(len.value) > 0 ? num(len.value) : null, l));
    const x = btn('✕', () => setRods(l => l.filter((_, k) => k !== i)), 'danger'); x.setAttribute('aria-label', 'Убрать шпильку');
    const line = el('div', 'sup rodrow'); line.append(at, z.flush ? el('span', 'mute', 'вплотную') : len, x); box.append(line);
  });
  const rAt = input(''), rEvery = input(fmt(step)); rAt.placeholder = 'место';
  box.append(row(field('Новая шпилька на, м', rAt), btn('+ Шпилька', () => { const v = num(rAt.value); if (!(v >= z.from && v <= z.to)) return toast(`Впиши место: ${fmt(z.from)}–${fmt(z.to)} м`); setRods(l => [...l, { at: v, len: null }]); })),
    row(field('Расставить каждые, м', rEvery), btn('Расставить', () => { const v = num(rEvery.value); if (!(v >= 0.1)) return toast('Шаг: не меньше 0,1 м'); setRods(() => evenSupports(z.from, z.to, v, 'A').map(u => ({ at: u.at, len: null }))); })),
    ...(z.rods ? [btn('Вернуть автоматические шпильки', () => { remember(); z.rods = null; changed(); editStrut(id, zid); }, 'wide')] : []));
  const every = input(fmt(p.settings.hang.attEvery)), all = select(SUP_NAME, z.supports[0]?.type || 'A');
  const head = el('div', 'sup mute'); head.append(el('span', '', 'Место, м'), el('span', '', 'Опора'), el('span', '', 'Шпилька, м'), el('span'));
  sheet('Юнистрат', row(field('От, м', from), field('До, м', to), ...(z.flush ? [] : [field('Опуск до трубы, м', drop)])), err, cutsTxt, field('Как держится труба', fix),
    ...(free.length && !used ? [field('На каком юнистрате висит эта труба', host)] : []), ...(used ? [el('p', 'mute', 'На этом юнистрате висит ещё одна труба.')] : []), box,
    ...(z.host ? [] : [...(joints ? [joinL] : []),
    el('h3', '', `Опоры: ${z.supports.length}`), ...(sups.length ? [head, ...sups] : []),
    btn('+ Добавить опору', () => {
      const pts = [z.from, ...z.supports.map(u => u.at).sort((a, b) => a - b), z.to]; let best = z.from, g = -1;
      if (!z.supports.some(u => u.at === z.from)) best = z.from; else if (!z.supports.some(u => u.at === z.to)) best = z.to;
      else pts.slice(1).forEach((v, i) => { if (v - pts[i] > g) { g = v - pts[i]; best = r2((v + pts[i]) / 2); } });
      remember(); z.supports.push({ at: best, type: all.value, rod: null }); changed(); editStrut(id, zid);
    }, 'wide'),
    row(field('Расставить каждые, м', every), field('Тип', all), btn('Расставить', () => { const v = num(every.value); if (!(v >= 0.1)) return toast('Шаг: не меньше 0,1 м'); remember(); z.supports = evenSupports(z.from, z.to, v, all.value); changed(); editStrut(id, zid); }))]),
    row(btn('Готово', closeAndRender, 'main'), btn(z.host ? 'Убрать подвес' : 'Удалить юнистрат', () => { remember(); s.struts = s.struts.filter(q => q !== z); cleanup(p); changed(); editHang(id); }, 'danger')));
  if (document.activeElement && $('sheet').contains(document.activeElement)) document.activeElement.blur();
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
// поперечные юнистраты: отрезки на экране
function crossLines(p, x) {
  const hits = x.hits.map(t => ({ t, s: p.segs.find(q => q.id === t.seg) })).filter(q => q.s && q.s.len > 0); if (!hits.length) return [];
  const dir = s => dirVec(p.nodes[s.a], p.nodes[s.b]), d0 = dir(hits[0].s), vert = Math.abs(d0[2]) > 0.9, o = x.flush ? { x: 0, y: 0 } : vert ? { x: 26, y: 0 } : { x: 0, y: -26 }, out = [];
  for (let i = 0; i < x.count; i++) {
    const pts = hits.map(({ t, s }) => { const sign = dir(s).reduce((m, c, k) => m + c * d0[k], 0) < 0 ? -1 : 1, m = (t.at + i * x.every * sign) / s.len; return m < -1e-6 || m > 1 + 1e-6 ? null : iso(mix(p.nodes[s.a], p.nodes[s.b], m)); }).filter(Boolean);
    if (!pts.length) continue;
    const top = pts.map(q => ({ x: q.x + o.x, y: q.y + o.y })); let a = top[0], b = top[0], far = -1;
    for (const u of top) for (const v of top) { const d = Math.hypot(u.x - v.x, u.y - v.y); if (d > far) { far = d; a = u; b = v; } }
    const ux = far > 1 ? (b.x - a.x) / far : 1, uy = far > 1 ? (b.y - a.y) / far : 0;
    out.push({ vert, pts, top, a: { x: a.x - ux * 14, y: a.y - uy * 14 }, b: { x: b.x + ux * 14, y: b.y + uy * 14 }, o });
  }
  return out;
}
function drawCross(p, x) {
  const g = S('g', { class: 'hang' + (selected?.cross === x.id ? ' zsel' : '') });
  for (const l of crossLines(p, x)) {
    if (!x.flush) l.pts.forEach((q, i) => { S('line', { x1: q.x, y1: q.y, x2: l.top[i].x, y2: l.top[i].y, class: 'rod own' }, g); S('circle', { cx: q.x, cy: q.y, r: 3, class: 'rodend' }, g); });
    S('line', { x1: l.a.x, y1: l.a.y, x2: l.b.x, y2: l.b.y, class: 'strut' + (x.len > 0 ? '' : ' nolen') }, g);
    const n = Math.min(x.supN, 6), d = l.vert ? [1, 0] : [0, -1];
    for (let i = 0; i < n; i++) { const k = n === 1 ? 0.5 : i / (n - 1), c = { x: l.a.x + (l.b.x - l.a.x) * k, y: l.a.y + (l.b.y - l.a.y) * k }; S('path', { d: supPath(x.supType, c, d), class: 'sup' + x.supType }, g); }
    if (x.flush) for (const c of l.pts) S('path', { d: `M${c.x - 6} ${c.y - 6}h12v12h-12z`, class: 'flush' }, g);
  }
}
function tapPos(p, s, t) {
  const vert = Math.abs(p.nodes[s.a].z - p.nodes[s.b].z) > 1e-6, c = iso(mix(p.nodes[s.a], p.nodes[s.b], s.len > 0 ? Math.max(0, Math.min(1, t.at / s.len)) : 0.5));
  return { c, e: { x: c.x - (vert ? 30 : 0), y: c.y + (vert ? 0 : 30) } };
}
function drawTap(p, s, t) {
  const { c, e } = tapPos(p, s, t), g = S('g', { class: 'tap' + (selected?.tap === t.id ? ' tsel' : '') });
  S('line', { x1: c.x, y1: c.y, x2: e.x, y2: e.y }, g); S('circle', { cx: c.x, cy: c.y, r: 5, class: 'dot' }, g); S('circle', { cx: e.x, cy: e.y, r: 11 }, g);
  S('text', { x: e.x, y: e.y + 5, 'text-anchor': 'middle' }, g).textContent = USE_MARK[t.use];
}
function hitTap(w) {
  const p = cur();
  for (const s of p.segs) for (const t of s.taps || []) { const { c, e } = tapPos(p, s, t); if (Math.hypot(e.x - w.x, e.y - w.y) < 20 / view.k + 4 || Math.hypot(c.x - w.x, c.y - w.y) < 8 / view.k) return { s: s.id, t: t.id }; }
  return null;
}
function hitCross(w) {
  const p = cur();
  for (const x of p.cross) for (const { a, b } of crossLines(p, x)) {
    const L2 = (b.x - a.x) ** 2 + (b.y - a.y) ** 2, t = Math.max(0, Math.min(1, ((w.x - a.x) * (b.x - a.x) + (w.y - a.y) * (b.y - a.y)) / L2));
    if (Math.hypot(a.x + (b.x - a.x) * t - w.x, a.y + (b.y - a.y) * t - w.y) < 12 / view.k) return x.id;
  }
  return null;
}
function supPath(type, c, d) {
  const e = [d[1], -d[0]], P = (k, w) => `${c.x + d[0] * k + e[0] * w} ${c.y + d[1] * k + e[1] * w}`;
  return { A: `M${P(0, 0)}L${P(14, 0)}M${P(14, -6)}L${P(14, 6)}`, B: `M${P(0, 0)}L${P(16, 0)}M${P(16, -9)}L${P(16, 9)}M${P(20, -9)}L${P(20, 9)}`, C: `M${P(0, 0)}L${P(17, 0)}L${P(17, 13)}Z`, D: `M${P(-5, -5)}L${P(5, 5)}M${P(-5, 5)}L${P(5, -5)}` }[type];
}
const strutOff = (p, z) => z.flush ? 9 : 16 + Math.min(40, (z.drop || p.settings.hang.rodLen) * 24);
// юнистрат, шпильки и опоры одного участка. Расстановка условная: масштаб рисунка не точный
function hangLayout(p, s) {
  const h = p.settings.hang;
  if (!(s.len > 0)) return [];
  if (s.hang === 'M') return (s.struts || []).map(z => ({ ...z, manual: true }));
  const m = s.hang || 'A'; if (m === 'none') return [];
  return [{ id: null, from: 0, to: s.len, joined: true, drop: s.drop || null, shared: m === 'shared', supports: m === 'shared' ? [] : evenSupports(0, s.len, h.attEvery, m) }];
}
function drawHang(p, s) {
  const a = iso(p.nodes[s.a]), b = iso(p.nodes[s.b]), vert = Math.abs(p.nodes[s.a].z - p.nodes[s.b].z) > 1e-6, L = Math.hypot(b.x - a.x, b.y - a.y);
  const h = p.settings.hang, step = stepM(p, s);
  for (const z of hangLayout(p, s)) {
    const off = strutOff(p, z), ox = vert ? off : 0, oy = vert ? 0 : -off;
    const at = (m, k = 1) => { const t = Math.max(0, Math.min(1, m / s.len)); return { x: a.x + (b.x - a.x) * t + ox * k, y: a.y + (b.y - a.y) * t + oy * k }; };
    const g = S('g', { class: 'hang' + (z.manual ? '' : ' auto') + (z.shared ? ' shared' : '') + (selected?.strut && selected.strut === z.id ? ' zsel' : '') });
    const hs = z.host && p.segs.find(q => q !== s && (q.struts || []).some(k => k.id === z.host && !k.host)), hz = hs?.struts.find(k => k.id === z.host);
    // верх шпильки: на своём юнистрате или на соседнем
    const top = m => {
      if (!hs) return at(m);
      const A = p.nodes[hs.a], B = p.nodes[hs.b], Q = mix(p.nodes[s.a], p.nodes[s.b], m / s.len), L2 = (B.x - A.x) ** 2 + (B.y - A.y) ** 2 + (B.z - A.z) ** 2;
      const m2 = Math.max(hz.from, Math.min(hz.to, hs.len * ((Q.x - A.x) * (B.x - A.x) + (Q.y - A.y) * (B.y - A.y) + (Q.z - A.z) * (B.z - A.z)) / L2));
      const c = iso(mix(A, B, m2 / hs.len)), o = strutOff(p, hz); return { x: c.x + (vert ? o : 0), y: c.y - (vert ? 0 : o) };
    };
    const clip = (c, v) => S('path', { d: `M${c.x - 6} ${c.y - 6}h12v12h-12z`, class: 'flush' }, g);
    if (z.flush) for (const m of z.rods ? z.rods.map(r => r.at) : evenSupports(z.from, z.to, Math.max(step, 13 * s.len / L), 'A').map(u => u.at)) clip(at(m, hs ? 0 : 0.5));
    else if (z.rods) for (const r of z.rods) { const u = top(r.at), v = at(r.at, 0); S('line', { x1: u.x, y1: u.y, x2: v.x, y2: v.y, class: 'rod own' }, g); S('circle', { cx: v.x, cy: v.y, r: 3, class: 'rodend' }, g); }
    const n = z.rods || z.flush ? -1 : Math.min(Math.ceil((z.to - z.from) / step - 1e-6), Math.max(1, Math.floor(L * (z.to - z.from) / s.len / 9)));
    for (let i = 0; i <= n; i++) { const m = z.from + (z.to - z.from) * i / n, u = top(m), v = at(m, 0); S('line', { x1: u.x, y1: u.y, x2: v.x, y2: v.y, class: 'rod' }, g); }
    if (hs) continue;
    const u = at(z.from), v = at(z.to); S('line', { x1: u.x, y1: u.y, x2: v.x, y2: v.y, class: 'strut' }, g);
    if (z.joined && !z.shared) for (let m = z.from + h.strutBar; m < z.to - 1e-6; m += h.strutBar) { const j = at(m); S('rect', { x: j.x - 5, y: j.y - 5, width: 10, height: 10, transform: `rotate(45 ${j.x} ${j.y})`, class: 'joint' }, g); }
    for (const q of z.supports) {
      S('path', { d: supPath(q.type, at(q.at), vert ? [1, 0] : [0, -1]), class: 'sup' + q.type }, g);
    }
    if (z.drop && !z.flush) { const c = at(z.to, 0.5), t = S('text', { x: c.x + 6, y: c.y + 4, class: 'lbl drop' }, g); t.textContent = `↕ ${fmt(z.drop)} м`; }
  }
}
function drawScene() {
  const p = cur(); world.replaceChildren();
  world.setAttribute('transform', `translate(${view.x} ${view.y}) scale(${view.k})`);
  $('grid').setAttribute('patternTransform', `translate(${view.x} ${view.y}) scale(${view.k})`);
  for (const s of p.segs) {
    const a = iso(p.nodes[s.a]), b = iso(p.nodes[s.b]), no = !(s.len > 0);
    S('line', { x1: a.x, y1: a.y, x2: b.x, y2: b.y, class: 'pipe' + (no ? ' nolen' : '') + (selected?.seg === s.id ? ' sel' : ''), 'stroke-width': Math.min(14, 4 + s.d / 25) });
  }
  for (const s of p.segs) drawHang(p, s);
  for (const x of p.cross) drawCross(p, x);
  for (const s of p.segs) for (const t of s.taps || []) drawTap(p, s, t);
  const deg = {}; for (const s of p.segs) for (const n of [s.a, s.b]) deg[n] = (deg[n] || 0) + 1;
  for (const [id, n] of Object.entries(p.nodes)) {
    const c = iso(n), open = deg[id] === 1 && !p.ends[id];
    S('circle', { cx: c.x, cy: c.y, r: deg[id] >= 3 ? 7 : 6, class: 'node' + (open ? ' open' : '') + (selected?.node === id ? ' selnode' : '') });
  }
  // подписи: ищем место, где они не закрывают друг друга и точки
  const count = {}; for (const s of p.segs) count[s.d] = (count[s.d] || 0) + 1;
  const main = +Object.keys(count).sort((a, b) => count[b] - count[a])[0], boxes = [...Object.values(p.nodes).map(iso), ...p.segs.flatMap(s => (s.taps || []).map(t => tapPos(p, s, t).e))].map(c => ({ x: c.x - 11, y: c.y - 11, w: 22, h: 22 }));
  for (const s of p.segs) {
    const text = `${s.len > 0 ? fmt(s.len) + ' м' : '? м'}${s.d === main ? '' : ' Ø' + s.d}`, w = text.length * 9 + 6, h = 20;
    const vert = Math.abs(p.nodes[s.a].z - p.nodes[s.b].z) > 1e-6;
    let best = null;
    for (const t of [0.5, 0.35, 0.65, 0.2, 0.8]) for (const side of [-1, 1]) {
      const m = iso(mix(p.nodes[s.a], p.nodes[s.b], t)), cx = vert ? m.x + side * (12 + w / 2) : m.x + side * 8, cy = vert ? m.y : m.y - side * 20;
      const b = { x: cx - w / 2, y: cy - h / 2, w, h, cx, cy };
      const bad = boxes.reduce((sum, o) => sum + Math.max(0, Math.min(b.x + w, o.x + o.w) - Math.max(b.x, o.x)) * Math.max(0, Math.min(b.y + h, o.y + o.h) - Math.max(b.y, o.y)), 0);
      if (!best || bad < best.bad) best = { ...b, bad };
    }
    boxes.push(best);
    S('text', { x: best.cx, y: best.cy + 5, class: 'lbl' + (s.len > 0 ? '' : ' red'), 'text-anchor': 'middle' }).textContent = text;
  }
  if (preview) { S('line', { x1: preview.a.x, y1: preview.a.y, x2: preview.b.x, y2: preview.b.y, class: 'prev' + (preview.strut ? ' pstrut' : '') }); }
  $('hangKey').hidden = !p.segs.some(s => hangLayout(p, s).length) && !p.cross.length;
  $('hint').hidden = p.segs.length > 0 || !!preview;
}
// место вдоль участка: 0..1
function along(segId, w) {
  const p = cur(), s = p.segs.find(q => q.id === segId), a = iso(p.nodes[s.a]), b = iso(p.nodes[s.b]);
  return Math.max(0, Math.min(1, ((w.x - a.x) * (b.x - a.x) + (w.y - a.y) * (b.y - a.y)) / ((b.x - a.x) ** 2 + (b.y - a.y) ** 2)));
}
const snapM = (m, len) => m < len * 0.06 ? 0 : m > len * 0.94 ? len : r2(Math.round(m * 2) / 2); // по 0,5 м, у краёв прилипает
function hitPipe(w) { // труба или её юнистрат рядом
  const p = cur(); let best = null;
  for (const s of p.segs) {
    const vert = Math.abs(p.nodes[s.a].z - p.nodes[s.b].z) > 1e-6, a = iso(p.nodes[s.a]), b = iso(p.nodes[s.b]);
    for (const off of [0, ...hangLayout(p, s).map(z => strutOff(p, z))]) {
      const q = { x: w.x - (vert ? off : 0), y: w.y + (vert ? 0 : off) }, t = along(s.id, q), d = Math.hypot(a.x + (b.x - a.x) * t - q.x, a.y + (b.y - a.y) * t - q.y);
      if (d < 24 / view.k && (!best || d < best.d)) best = { seg: s.id, d };
    }
  }
  return best;
}
function tapHang(g) {
  const s = cur().segs.find(q => q.id === g.seg), m = g.from * s.len, z = s.hang === 'M' && s.struts?.find(q => m >= q.from && m <= q.to);
  z ? editStrut(s.id, z.id) : editHang(s.id);
}
function commitStrut(g) {
  const p = cur(), s = p.segs.find(q => q.id === g.seg);
  if (!(s.len > 0)) { editSeg(s.id); return toast('Сначала впиши длину трубы'); }
  const [from, to] = [snapM(g.from * s.len, s.len), snapM((g.to ?? g.from) * s.len, s.len)].sort((a, b) => a - b);
  if (to - from < 0.05) { drawScene(); return toast('Слишком короткий кусок. Проведи длиннее'); }
  const auto = s.hang !== 'M';
  if (!auto && s.struts?.some(z => from < z.to - 0.005 && to > z.from + 0.005)) { drawScene(); return toast('Здесь уже лежит юнистрат. Нажми на него, чтобы изменить'); }
  remember(); if (auto) { s.hang = 'M'; s.struts = []; }
  editStrut(s.id, addStrut(p, s, from, to));
  if (auto) toast('Автоматический подвес на этой трубе выключен: теперь ставишь сам');
}
const pointers = new Map(); let drag = null, pinch = null;
svg.addEventListener('pointerdown', e => {
  if (e.button > 0) return;
  svg.setPointerCapture(e.pointerId); pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
  if (pointers.size === 2) { const [a, b] = [...pointers.values()]; pinch = { d: Math.hypot(a.x - b.x, a.y - b.y), k: view.k }; drag = null; preview = null; return; }
  if (pointers.size > 2) return;
  const w = toWorld(e), h = hit(w), p = cur();
  if (strutMode) {
    const xid = hitCross(w); if (xid) { drag = { sx: e.clientX, sy: e.clientY, vx: view.x, vy: view.y, strut: { cross: xid }, moved: false }; return; }
    const z = h?.seg ? { seg: h.seg } : hitPipe(w);
    drag = { sx: e.clientX, sy: e.clientY, vx: view.x, vy: view.y, strut: z && { seg: z.seg, from: along(z.seg, w) }, moved: false }; return;
  }
  let start = h;
  if (!h && (separate || !p.segs.length)) start = { point: unIso(w) };
  drag = { sx: e.clientX, sy: e.clientY, vx: view.x, vy: view.y, start: separate && h ? null : start, hit: h, w, tap: hitTap(w), moved: false };
});
svg.addEventListener('pointermove', e => {
  if (!pointers.has(e.pointerId)) return;
  pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
  if (pinch && pointers.size === 2) { const [a, b] = [...pointers.values()]; zoom(pinch.k * Math.hypot(a.x - b.x, a.y - b.y) / pinch.d / view.k, (a.x + b.x) / 2, (a.y + b.y) / 2); return; }
  if (!drag) return;
  const dx = e.clientX - drag.sx, dy = e.clientY - drag.sy;
  if (Math.hypot(dx, dy) > 12) drag.moved = true;
  if (!drag.moved) return;
  if (drag.strut?.cross) return;
  if (drag.strut) {
    const over = hitPipe(toWorld(e)), p0 = cur(), S0 = p0.segs.find(q => q.id === drag.strut.seg), T0 = over && p0.segs.find(q => q.id === over.seg);
    drag.strut.other = T0 && T0 !== S0 && parallel(p0, S0, T0) ? { seg: T0.id, t: along(T0.id, toWorld(e)) } : null;
    if (drag.strut.other) {
      const pt = (q, t) => iso(mix(p0.nodes[q.a], p0.nodes[q.b], t));
      preview = { a: pt(S0, drag.strut.from), b: pt(T0, drag.strut.other.t), strut: true }; $('dir').textContent = 'Поперечный юнистрат'; $('dir').hidden = false; drawScene(); return;
    }
    const s = cur().segs.find(q => q.id === drag.strut.seg), q = cur().nodes, t = drag.strut.to = along(s.id, toWorld(e)), a = iso(q[s.a]), b = iso(q[s.b]), P = k => ({ x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k });
    preview = { a: P(drag.strut.from), b: P(t), strut: true }; $('dir').textContent = s.len > 0 ? `Юнистрат ${fmt(Math.abs(snapM(t * s.len, s.len) - snapM(drag.strut.from * s.len, s.len)))} м` : 'Сначала впиши длину трубы'; $('dir').hidden = false; drawScene(); return;
  }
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
  if (g.strut?.cross) { drawScene(); if (!g.moved) editCross(g.strut.cross); return; }
  if (g.strut && g.moved && g.strut.other) return commitCross(g.strut);
  if (g.strut) { if (!g.moved) { drawScene(); return tapHang(g.strut); } return commitStrut(g.strut); }
  if (g.moved && g.start && g.ax) { closeSheet(); return commitLine(g.start, g.ax); }
  if (!g.moved && g.tap) return editTap(g.tap.s, g.tap.t);
  if (!g.moved && g.hit) return g.hit.node ? editNode(g.hit.node) : editSeg(g.hit.seg, false, closeAndRender, along(g.hit.seg, g.w));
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
  $('separate').setAttribute('aria-pressed', separate); $('strutBtn').setAttribute('aria-pressed', strutMode);
  const r = calc(p, SYS[p.system]), box = $('list'); box.replaceChildren();
  $('listBtn').textContent = `Список (${r.items.length})`;
  box.append(el('h2', '', p.name), el('p', 'mute', `${SYS_NAME[p.system]}${p.segs.length ? ' · Ø ' + [...new Set(p.segs.map(q => q.d))].join(', ') : ''} · ${new Date().toLocaleDateString('ru')}`));
  if (!p.segs.length && !p.manual.length) { box.append(el('p', '', 'Нарисуй первую трубу, и здесь появится список.')); return; }
  if (r.incomplete) box.append(el('p', 'alert', 'Список НЕПОЛНЫЙ: есть трубы без длины (красные).'));
  const warn = r.warnings.filter(w => w.kind !== 'end' && w.kind !== 'len'), ends = r.warnings.filter(w => w.kind === 'end').length;
  const links = [...r.warnings.filter(w => w.kind === 'len'), ...warn];
  if (ends) links.push({ text: `Не указано, что на концах трубы: ${ends}. Нажми на оранжевую точку`, node: r.warnings.find(w => w.kind === 'end').node });
  for (const w of links) {
    const go = w.node || w.seg || w.cross ? () => { document.body.classList.remove('showlist'); w.tap ? editTap(w.seg, w.tap) : w.cross ? editCross(w.cross) : w.kind === 'hang' ? editHang(w.seg) : w.seg ? editSeg(w.seg) : (selected = { node: w.node }, drawScene(), editNode(w.node)); } : null;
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
      l.append(el('b', '', i.name)); if (i.sku) l.append(el('span', 'sku', i.sku)); if (i.he) l.append(he); if (i.note) l.append(el('div', 'mute', i.note));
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
  const put = (t, items) => { if (items.length) out.push('', `*${t}*`, ...items.map(i => `${i.name}${i.he ? ' / ' + i.he : ''}: ${qty(i)}${i.sku ? ` (${i.sku})` : ''}${i.assumed ? ' (примерно)' : ''}${i.note ? ` [${i.note}]` : ''}`)); };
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
    const q = { ...base, system: p.system, nodes: p.nodes, segs: p.segs, ends: p.ends || {}, manual: Array.isArray(p.manual) ? p.manual : [], cross: p.cross || [], bought: Array.isArray(p.bought) ? p.bought : null,
      settings: { ...base.settings, ...p.settings, hang: { ...base.settings.hang, ...p.settings?.hang } } };
    upgrade(q); calc(q, SYS[q.system]); app.projects.push(q); app.current = q.id; undoStack = []; $('dlg').close(); changed(); fit();
  } catch { toast('Это не файл объекта'); }
};

// ---------- запуск ----------
$('proj').onchange = e => { app.current = e.target.value; undoStack = []; tab = 'all'; closeSheet(); changed(); fit(); };
$('undo').onclick = undo; $('fit').onclick = fit; $('in').onclick = () => zoom(1.25); $('out').onclick = () => zoom(0.8); $('set').onclick = settings;
const showHang = on => { document.body.classList.toggle('nohang', !on); $('hangKey').setAttribute('aria-pressed', on); $('hangTog').textContent = on ? 'Скрыть подвес' : 'Показать подвес'; };
$('hangKey').onclick = () => showHang(document.body.classList.contains('nohang'));
$('strutBtn').onclick = () => { strutMode = !strutMode; separate = false; if (strutMode) showHang(true); closeSheet(); render(); if (strutMode) toast('Проведи вдоль трубы или от одной трубы к другой. Нажми на юнистрат, чтобы менять шпильки и опоры'); };
$('separate').onclick = () => { separate = !separate; strutMode = false; render(); if (separate) toast('Нарисуй новую линию на пустом месте'); };
$('listBtn').onclick = () => document.body.classList.add('showlist'); $('back').onclick = () => { document.body.classList.remove('showlist'); drawScene(); };
addEventListener('keydown', e => { if ((e.ctrlKey || e.metaKey) && e.key === 'z' && !/INPUT|SELECT/.test(document.activeElement.tagName)) { e.preventDefault(); undo(); } });
addEventListener('resize', drawScene);
load(); render(); fit();
