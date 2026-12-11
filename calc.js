// Чистый расчёт: схема -> список материалов. Без интерфейса.
(function (root) {
  const EPS = 1e-6;
  // Подвес. Со слов пользователя (11.12.2026): юнистрат 3 м вдоль трубы, шпилька + 2 гайки + 2 шайбы + шелет;
  // новая опора: Т-консоль на 2 анкерах или «Г» с диагональю: 3 уголка, 12 винтов с кубиком.
  // assumed = мои допущения, пока пользователь не подтвердит.
  const HANG = { rodLen: 0.3, rodNut: 2, rodWasher: 2, attEvery: 1.5, attRod: 0.15, attNut: 2, attWasher: 2, strutBar: 3,
    tAnchor: 2, cAngle: 3, cNut: 12, cStrut: 1.2, cAnchor: 2, jointNut: 4, steps: {},
    assumed: ['rodLen', 'attEvery', 'attRod', 'cStrut', 'cAnchor', 'jointNut'] };
  // сколько палок длиной bar нужно на куски list (обрезки идут в дело)
  function bars(list, bar) {
    const bins = [], pieces = [];
    for (let rest of list) { while (rest > bar + EPS) { pieces.push(bar); rest -= bar; } if (rest > EPS) pieces.push(rest); }
    for (const p of pieces.sort((a, b) => b - a)) {
      const i = bins.findIndex(b => b + EPS >= p);
      if (i < 0) bins.push(bar - p); else bins[i] -= p;
    }
    return bins.length;
  }
  const ceil = v => Math.ceil(v - EPS);
  const dirOf = (p, q) => { // единичное направление p -> q
    const v = [q.x - p.x, q.y - p.y, q.z - p.z], n = Math.hypot(...v) || 1;
    return v.map(c => Math.round(c / n));
  };
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

  function calc(project, DATA) {
    const { nodes, segs } = project, st = project.settings;
    const items = new Map(), warnings = [];
    let incomplete = false;
    const warn = (kind, text, ref = {}) => warnings.push({ kind, text, ...ref });
    const add = (key, group, name, he, qty, o = {}) => {
      const it = items.get(key) || { key, group, name, he, sku: '', unit: 'шт', qty: 0, assumed: false, ...o };
      if (o.assumed) it.assumed = true;
      it.qty += qty; items.set(key, it);
    };
    const fit = (type, name, he, size) => {
      const sku = DATA[type][size];
      add(`${type}:${size}`, 'Фитинги', `${name} ${size}`, `${he} ${size}`, 1, { sku: sku || '' });
      if (!sku) warn('catalog', `${name} ${size}: нет в каталоге, проверь`);
    };
    const elbow = d => fit('elbow90', 'Угол 90°', 'ברך 90°', d);
    const equalTee = d => fit('tee', 'Тройник', 'מסעף', d);

    // самая короткая цепочка переходов D -> d
    function reduce(D, d, node) {
      if (D === d) return;
      if (D < d) [D, d] = [d, D];
      const queue = [[D]], seen = new Set([D]);
      while (queue.length) {
        const path = queue.shift(), cur = path[path.length - 1];
        if (cur === d) {
          for (let i = 1; i < path.length; i++) fit('reducer', 'Переход', 'מצמד מצרה', `${path[i - 1]}x${path[i]}`);
          return;
        }
        for (const next of DATA.diameters)
          if (next < cur && next >= d && !seen.has(next) && DATA.reducer[`${cur}x${next}`]) { seen.add(next); queue.push([...path, next]); }
      }
      warn('catalog', `Переход ${D}→${d}: нет в каталоге, проверь`, { node });
      add(`reducer:${D}x${d}`, 'Фитинги', `Переход ${D}x${d}`, `מצמד מצרה ${D}x${d}`, 1);
    }

    // true = врезан רוכב, основная труба не режется
    function makeTee(D1, D2, b, node) {
      const M = Math.max(D1, D2), m = Math.min(D1, D2);
      if (M === m && b === M) { equalTee(M); return false; }
      if (DATA.teeRed[`${M}x${b}x${m}`]) { fit('teeRed', 'Тройник переходной', 'מסעף מצרה', `${M}x${b}x${m}`); return false; }
      if (M === m && DATA.saddle[`${M}x${b}`]) {
        fit('saddle', 'Врезка (רוכב)', 'רוכב', `${M}x${b}`);
        warn('tee', `Тройника ${M}x${b} нет в каталоге, взял רוכב ${M}/${b}. Проверь`, { node });
        return true;
      }
      if (b > M) { equalTee(b); reduce(b, D1, node); reduce(b, D2, node); }
      else if (DATA.teeRed[`${M}x${b}x${M}`]) { fit('teeRed', 'Тройник переходной', 'מסעף מצרה', `${M}x${b}x${M}`); reduce(M, m, node); }
      else { equalTee(M); reduce(M, b, node); reduce(M, m, node); }
      warn('tee', `Тройника ${M}x${b}x${m} нет в каталоге, собрал из тройника и переходов. Проверь`, { node });
      return false;
    }

    // --- узлы ---
    const at = {};
    for (const s of segs) { (at[s.a] ||= []).push(s); (at[s.b] ||= []).push(s); }
    const parent = Object.fromEntries(segs.map(s => [s.id, s.id])); // слияние кусков в одну прямую
    const find = i => parent[i] === i ? i : (parent[i] = find(parent[i]));
    const join = (s, t) => { if (s.d === t.d) parent[find(s.id)] = find(t.id); };

    for (const [id, list] of Object.entries(at)) {
      const dir = s => dirOf(nodes[id], nodes[s.a === id ? s.b : s.a]);
      const straight = (s, t) => dot(dir(s), dir(t)) === -1;
      if (list.length === 1) {
        const d = list[0].d, e = project.ends[id];
        if (!e) warn('end', 'Свободный конец: что здесь стоит?', { node: id });
        else if (e === 'cap') fit('cap', 'Заглушка', 'פקק סופי', d);
        else if (e === 'valve') add(`valve:${d}`, 'Фитинги', `Кран Ø${d}`, `ברז כדורי ${d}`, 1);
        else if (e === 'thread') add(`thread:${d}`, 'Фитинги', `Переход на резьбу Ø${d} (размер резьбы?)`, `מתאם הברגה ${d}`, 1);
      } else if (list.length === 2) {
        const [s, t] = list;
        if (straight(s, t)) { if (s.d === t.d) join(s, t); else reduce(s.d, t.d, id); }
        else { elbow(Math.max(s.d, t.d)); reduce(s.d, t.d, id); }
      } else if (list.length === 3) {
        let run = null;
        for (const [i, j, k] of [[0, 1, 2], [0, 2, 1], [1, 2, 0]]) if (straight(list[i], list[j])) run = [list[i], list[j], list[k]];
        if (run) { if (makeTee(run[0].d, run[1].d, run[2].d, id)) join(run[0], run[1]); }
        else {
          const [a, b, c] = [...list].sort((x, y) => y.d - x.d);
          makeTee(a.d, b.d, c.d, id); elbow(b.d);
          warn('node', 'Три трубы под углом друг к другу: посчитал тройник + угол. Проверь', { node: id });
        }
      } else warn('node', `В одной точке ${list.length} трубы: фитинг не посчитан, раздели на тройники`, { node: id });
    }

    // --- прямые: труба, муфты, подвес ---
    const h = { ...HANG, ...(st.hang || {}) }, bad = k => h.assumed.includes(k);
    const stick = st.stick > 0 ? st.stick : DATA.stick, dt = st.dt;
    let row = null;
    if (DATA.spacing) {
      const rows = Object.keys(DATA.spacing).map(Number).sort((a, b) => a - b);
      row = rows.find(r => r >= dt);
      if (row === undefined) { row = rows[rows.length - 1]; warn('dt', `ΔT ${dt}° больше таблицы каталога (70°), взял шаг для 70°. Проверь`); }
    }
    const stepOf = d => {
      if (h.steps[d] > 0) return [h.steps[d], false];
      if (row !== null) return [DATA.spacing[row][DATA.diameters.indexOf(d)], false];
      return DATA.knownStep[d] ? [DATA.knownStep[d], false] : [DATA.defaultStep, true];
    };
    const meters = {}, pieces = {}, spacingCm = {}, runs = {}, manual = [], cuts = new Map();
    for (const s of segs) {
      if (!(s.len > 0)) { incomplete = true; warn('len', `Участок Ø${s.d} без длины`, { seg: s.id }); continue; }
      const r = runs[find(s.id)] ||= { d: s.d, len: 0, modes: {}, parts: [], manual: 0 };
      r.len += s.len;
      const mode = s.hang || 'A';
      if (mode === 'M') { r.manual += s.len; manual.push(s); }
      else { r.modes[mode] = (r.modes[mode] || 0) + s.len; if (mode !== 'none') r.parts.push({ len: s.len, drop: s.drop > 0 ? s.drop : null }); }
      meters[s.d] = (meters[s.d] || 0) + s.len;
    }
    const G = 'Крепёж', small = 1 + (st.smallReserve || 0) / 100, tally = new Map(), strut = [];
    let strutBad = false;
    const part = (key, name, he, qty, assumed, unit = 'шт') => {
      if (!(qty > 0)) return;
      const t = tally.get(key) || { name, he, qty: 0, assumed: false, unit };
      t.qty += qty; t.assumed ||= assumed; tally.set(key, t);
    };
    const nuts = (n, w, a) => { part('nut', 'Гайка', 'אום', n, a); part('washer', 'Шайба', 'דיסקית', w, a); };
    // шпильки: n штук длиной len
    const rods = (n, len, a) => {
      part('rod', 'Шпилька', 'מוט הברגה', n * len, a, 'м');
      const c = Math.round(len * 100) / 100; cuts.set(c, (cuts.get(c) || 0) + n);
    };
    const hangers = (d, n, drop, a, flush) => {
      // хомут прижимает трубу прямо к юнистрату: шпильки, гайки и шайбы не нужны
      if (flush) { part(`flush:${d}`, `Шелет вплотную к юнистрату ${d}`, `שלה צמודה ליוניסטרט ${d}`, n, a); return; }
      part(`clamp:${d}`, `Шелет (хомут) ${d}`, `שלה / חבק ${d}`, n, a);
      rods(n, drop ?? h.rodLen, a || (drop == null && bad('rodLen')));
      nuts(n * h.rodNut, n * h.rodWasher, a);
    };
    const support = (type, k, rod, a) => {
      if (type === 'D') { part('anchor', 'Анкер', "ג'מבו", k, a); return; } // прямо в стену
      rods(k, rod ?? h.attRod, a || (rod == null && bad('attRod')));
      nuts(k * h.attNut, k * h.attWasher, a);
      if (type === 'B') { part('console', 'Т-консоль из юнистрата', 'קונזולה / זרוע', k, a); part('anchor', 'Анкер', "ג'מבו", k * h.tAnchor, a); }
      if (type === 'C') {
        part('angle', 'Уголок для юнистрата', 'זווית ליוניסטרט', k * h.cAngle, a);
        part('channelNut', 'Винт с кубиком', 'בורג + אום תעלה', k * h.cNut, a);
        part('anchor', 'Анкер', "ג'מבו", k * h.cAnchor, a || bad('cAnchor'));
        for (let i = 0; i < k; i++) strut.push(h.cStrut);
        strutBad = true;
      }
    };
    const layStrut = (L, joined) => {
      strut.push(L);
      const n = joined ? ceil(L / h.strutBar) - 1 : 0;
      if (n > 0) { part('joint', 'Соединитель юнистрата', 'מחבר ליוניסטרט', n, false); part('channelNut', 'Винт с кубиком', 'בורג + אום תעלה', n * h.jointNut, bad('jointNut')); }
    };
    for (const r of Object.values(runs)) {
      const { d, len } = r, joints = ceil(len / stick) - 1;
      if (joints > 0) add(`coupling:${d}`, 'Фитинги', `Муфта ${d}`, `מצמד ${d}`, joints, { sku: DATA.coupling[d] || '', assumed: !st.stick && !!DATA.stickAssumed });
      (pieces[d] ||= []).push(len);
      const [step, stepBad] = stepOf(d); spacingCm[d] = step;
      if (stepBad && !warnings.some(w => w.kind === 'step' && w.d === d)) warn('step', `Шаг подвеса для Ø${d} не задан, принял ${step} см. Проверь`, { d });
      const hung = len - (r.modes.none || 0) - r.manual;
      if (hung > EPS) {
        const drops = new Set(r.parts.map(p => p.drop));
        if (drops.size === 1) hangers(d, ceil(hung * 100 / step) + 1, [...drops][0], stepBad);
        else for (const p of r.parts) hangers(d, ceil(p.len * 100 / step) + 1, p.drop, stepBad);
      }
      for (const m of ['A', 'B', 'C']) {
        const L = r.modes[m]; if (!L) continue;
        layStrut(L, true);
        support(m, ceil(L / h.attEvery) + 1, null, bad('attEvery'));
      }
    }
    // юнистрат, который пользователь разложил сам
    const m2 = v => String(Math.round(v * 100) / 100).replace('.', ',');
    const byId = new Map(segs.map(s => [s.id, s])), hosts = new Map(), covered = {};
    for (const s of segs) if (s.hang === 'M') for (const z of s.struts || []) hosts.set(z.id, z);
    for (const s of manual) {
      const [step, stepBad] = stepOf(s.d);
      const say = text => warn('hang', `Труба Ø${s.d}, ${m2(s.len)} м: ${text}`, { seg: s.id });
      for (const z of s.struts || []) {
        const L = z.to - z.from, host = z.host && z.host !== z.id && hosts.get(z.host), shared = host && !host.host;
        if (z.to > s.len + EPS) say('юнистрат длиннее трубы');
        if (shared) { if (L > host.to - host.from + EPS) say('общий юнистрат короче, чем нужно этой трубе'); }
        else {
          if (z.supports.length < 2) say(`мало опор у юнистрата (${z.supports.length}), нужно хотя бы две`);
          layStrut(L, z.joined);
          for (const u of z.supports) support(u.type, 1, u.rod > 0 ? u.rod : null, false);
        }
        const drop = z.drop > 0 ? z.drop : null, cov = covered[s.id] ||= [];
        if (z.rods) for (const r of z.rods) { hangers(s.d, 1, r.len > 0 ? r.len : drop, false, z.flush); cov.push(r.at); }
        else {
          const n = ceil(L * 100 / step);
          hangers(s.d, n + 1, drop, stepBad, z.flush);
          for (let i = 0; i <= n; i++) cov.push(z.from + L * i / n);
        }
      }
    }
    // поперечный юнистрат под несколькими линиями
    for (const x of project.cross || []) {
      const ref = { cross: x.id }, hits = x.hits.filter(t => byId.has(t.seg));
      if (!hits.length) continue;
      if (!(x.len > 0)) { incomplete = true; warn('cross', 'Поперечный юнистрат без длины', ref); }
      const first = byId.get(hits[0].seg), vec = s => dirOf(nodes[s.a], nodes[s.b]);
      let out = 0;
      for (let i = 0; i < x.count; i++) {
        if (x.len > 0) layStrut(x.len, true);
        support(x.supType, x.supN, x.supRod > 0 ? x.supRod : null, false);
        for (const t of hits) {
          const s = byId.get(t.seg), at = t.at + i * x.every * (dot(vec(first), vec(s)) < 0 ? -1 : 1);
          hangers(s.d, 1, t.len > 0 ? t.len : null, false, x.flush);
          (covered[s.id] ||= []).push(at);
          if (s.len > 0 && (at < -EPS || at > s.len + EPS)) out++;
        }
      }
      if (out) warn('cross', `Поперечный юнистрат: ${out} шпилек за краем трубы. Уменьши количество или шаг`, ref);
    }
    for (const s of manual) {
      const [step] = stepOf(s.d), pts = [...(covered[s.id] || [])].sort((a, b) => a - b);
      let gap = 0, last = 0;
      for (const v of [...pts, s.len]) { if (v - last > step / 100 + 0.011) gap += v - last; last = Math.max(last, v); }
      if (gap > EPS) warn('hang', `Труба Ø${s.d}, ${m2(s.len)} м: ${m2(gap)} м без подвеса`, { seg: s.id });
    }
    const sticks = {};
    for (const [d, list] of Object.entries(pieces)) {
      sticks[d] = bars(list, stick);
      add(`pipe:${d}`, 'Трубы', `${DATA.pipeName} ${d} (палки по ${stick} м)`, `${DATA.pipeHe} ${d}`, ceil(sticks[d] * 1.05),
        { sku: DATA.pipe[d] || '', assumed: !st.stick && !!DATA.stickAssumed });
    }
    if (DATA.spacing && pieces[125]) warn('pipe', 'Труба 125: длина палки в каталоге не указана, принял 4 м. Проверь');
    if (strut.length) add('strut', G, `Юнистрат (палки по ${h.strutBar} м)`, 'יוניסטרט', ceil(bars(strut, h.strutBar) * 1.05), { assumed: strutBad });
    for (const [key, t] of tally) {
      const v = t.qty * small;
      add(key, G, t.name, t.he, t.unit === 'м' ? ceil(v * 10) / 10 : ceil(v), { unit: t.unit, assumed: t.assumed,
        ...(key === 'rod' && { note: 'нарезать: ' + [...cuts].sort((a, b) => b[0] - a[0]).map(([c, n]) => `${n} × ${String(c).replace('.', ',')} м`).join(', ') }) });
    }

    // --- рокевим (седла с резьбой): труба не режется ---
    const USE = { gauge: ['Манометр (часы)', 'שעון לחץ'], sensor: ['Датчик', 'חיישן'] };
    for (const s of segs) for (const t of s.taps || []) {
      const f = (DATA.taps?.[s.d] || []).find(x => x.sku === t.sku), th = f?.thread || '';
      if (f) add(`tap:${f.sku}`, 'Фитинги', `Рокев (седло) ${s.d} x ${th}, ${f.kind}`, `רוכב ${s.d} x ${th}`, 1, { sku: f.sku });
      else {
        add(`tap:${s.d}`, 'Фитинги', `Рокев ${s.d} (выбери какой)`, `רוכב ${s.d}`, 1, { assumed: true });
        warn('tap', `Рокев на трубе Ø${s.d}: выбери подходящий`, { seg: s.id, tap: t.id });
      }
      if (USE[t.use]) add(`${t.use}:${th}`, 'Фитинги', `${USE[t.use][0]} ${th}`.trim(), USE[t.use][1], 1);
      if (t.valve) add(`tapvalve:${th}`, 'Фитинги', `Кран на рокев ${th}`.trim(), `ברז ${th}`, 1);
      if (s.len > 0 && t.at > s.len + EPS) warn('tap', `Рокев на трубе Ø${s.d} стоит за концом трубы`, { seg: s.id, tap: t.id });
    }

    // --- кольца: сходятся ли размеры ---
    const pos = {};
    for (const start of Object.keys(at)) {
      if (pos[start]) continue;
      pos[start] = [0, 0, 0];
      const queue = [start];
      while (queue.length) {
        const id = queue.shift();
        for (const s of at[id]) {
          if (!(s.len > 0)) continue;
          const other = s.a === id ? s.b : s.a, v = dirOf(nodes[id], nodes[other]);
          const p = pos[id].map((c, i) => c + v[i] * s.len);
          if (!pos[other]) { pos[other] = p; queue.push(other); }
          else if (Math.hypot(...p.map((c, i) => c - pos[other][i])) > 0.01 && !warnings.some(w => w.kind === 'loop'))
            warn('loop', 'Кольцо не сходится по размерам: проверь длины', { seg: s.id });
        }
      }
    }

    for (const m of project.manual) if (m.name && m.qty > 0) add(`manual:${m.name}`, 'Добавлено вручную', m.name, '', m.qty);

    const order = ['Трубы', 'Фитинги', 'Крепёж', 'Добавлено вручную'];
    const list = [...items.values()].sort((a, b) => order.indexOf(a.group) - order.indexOf(b.group)
      || a.key.localeCompare(b.key, 'en', { numeric: true }));
    return { items: list, warnings, incomplete, meters, sticks, spacingCm };
  }

  // что довезти / что лишнее относительно купленного
  function diff(now, bought) {
    const need = [], extra = [], old = new Map(bought.map(i => [i.key, i])), seen = new Set();
    const round = v => Math.round(v * 100) / 100;
    for (const i of now) {
      seen.add(i.key);
      const d = round(i.qty - (old.get(i.key)?.qty ?? 0));
      if (d > 0) need.push({ ...i, qty: d });
      if (d < 0) extra.push({ ...i, qty: -d });
    }
    for (const i of bought) if (!seen.has(i.key)) extra.push({ ...i });
    return { need, extra };
  }

  const api = { calc, diff, HANG };
  root.PIPE_CALC = api;
  if (typeof module !== 'undefined') module.exports = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
