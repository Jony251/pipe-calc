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
    const hangers = (d, n, drop, a) => {
      part(`clamp:${d}`, `Шелет (хомут) ${d}`, `שלה / חבק ${d}`, n, a);
      rods(n, drop ?? h.rodLen, a || (drop == null && bad('rodLen')));
      nuts(n * h.rodNut, n * h.rodWasher, a);
    };
    const support = (type, k, rod, a) => {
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
    for (const s of manual) {
      const [step, stepBad] = stepOf(s.d), list = [...(s.struts || [])].sort((a, b) => a.from - b.from);
      const say = text => warn('hang', `Труба Ø${s.d}, ${String(s.len).replace('.', ',')} м: ${text}`, { seg: s.id });
      let end = 0, gap = 0;
      for (const z of list) {
        const L = z.to - z.from;
        if (z.to > s.len + EPS) say('юнистрат длиннее трубы');
        if (z.supports.length < 2) say(`мало опор у юнистрата (${z.supports.length}), нужно хотя бы две`);
        if (z.from - end > step / 100 + EPS) gap += z.from - end;
        end = Math.max(end, z.to);
        layStrut(L, z.joined);
        hangers(s.d, ceil(L * 100 / step) + 1, z.drop > 0 ? z.drop : null, stepBad);
        for (const u of z.supports) support(u.type, 1, u.rod > 0 ? u.rod : null, false);
      }
      if (s.len - end > step / 100 + EPS) gap += s.len - end;
      if (gap > EPS) say(`${String(Math.round(gap * 100) / 100).replace('.', ',')} м без подвеса`);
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
