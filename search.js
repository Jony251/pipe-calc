// Поиск по базе деталей: русский, иврит, מק"ט, размеры
(function (root) {
  const TYPES = { pipe: 'Труба', elbow90: 'Угол 90°', elbow45: 'Угол 45°', elbow_other: 'Угол другой', elbow_thread: 'Угол с резьбой', tee: 'Тройник', tee_reducing: 'Тройник переходной', tee_thread: 'Тройник с резьбой', cross: 'Крестовина', coupling: 'Муфта', reducer: 'Переход', adapter_thread: 'Переход на резьбу', union: 'Разборное соединение (рекорд)', saddle: 'Седло, врезка (рокев)', saddle_thread: 'Седло с резьбой (рокев)', cap: 'Заглушка', flange: 'Фланец', flange_adapter: 'Втулка под фланец', gasket: 'Прокладка', valve_ball: 'Кран шаровой', valve_check: 'Обратный клапан', valve_other: 'Кран / клапан другой', air_valve: 'Воздушный клапан', filter: 'Фильтр', manifold: 'Коллектор', clamp_support: 'Опора, хомут (шелет)', repair: 'Ремонтное', tool: 'Инструмент', spare_part: 'Запчасть', irrigation_controller: 'Контроллер полива', meter: 'Счётчик', other: 'Прочее' };
  const SYSTEMS = { socket: 'Раструбная сварка', EF: 'Электрофитинг (EF)', BW: 'Стык (BW)', mechanical: 'Зажимной', thread: 'Резьба', flange: 'Фланец', solvent: 'Клей', none: 'Без соединения', other: 'Другое' };
  const SYN = [[/^(колен|отвод|зави|זווית|ברך)/, 'угол'], [/^(тавр|т-)/, 'тройник'], [/^(хомут|шел)/, 'шелет'], [/^(рок|седл|врезк)/, 'рокев'], [/^(редук)/, 'переход'], [/^(пробк)/, 'заглушка'], [/^(вентил)/, 'кран'], [/^(электро|эф$)/, 'ef']];
  const clean = s => String(s ?? '').toLowerCase().replace(/ё/g, 'е').replace(/[״”“"'׳″]/g, '').trim();
  const stem = w => /^[а-я]{6,}$/.test(w) ? w.slice(0, -2) : /^[а-я]{5}$/.test(w) ? w.slice(0, -1) : w;

  function prepare(parts) {
    for (const p of parts) {
      p.ds = [p.d1, p.d2, p.d3].filter(v => v != null);
      p.hay = clean([p.sku, TYPES[p.type], p.name_ru, p.name_he, p.brand, SYSTEMS[p.system], p.material === 'PPR' ? 'PPR PP-R' : p.material, p.size_raw].join(' '));
      p.skuL = clean(p.sku);
    }
    return parts;
  }
  function find(parts, query, f = {}) {
    const words = clean(query).replace(/[×х*](?=\s*\d)/g, 'x').replace(/(\d)\s*x\s*(?=\d)/g, '$1x').replace(/[øо°](?=\d|\s|$)/g, m => m === 'о' ? m : '').split(/\s+/).filter(Boolean);
    const out = [];
    for (const p of parts) {
      if (f.brand && p.brand !== f.brand || f.type && p.type !== f.type || f.system && p.system !== f.system || f.material && p.material !== f.material || f.priced && p.price_ils == null) continue;
      let score = 0, ok = true;
      for (let w of words) {
        if (/^\d{2,3}$/.test(w)) {
          const n = +w;
          if (p.d1 === n) score += p.ds.every(d => d === n) && !p.thread ? 6 : 5;
          else if (p.ds.includes(n)) score += 2;
          else if (p.angle === n) score += 1;
          else { ok = false; break; }
        } else if (/^\d+(x\d+)+$/.test(w)) {
          const ns = w.split('x').map(Number);
          if (ns.every((n, i) => p.ds[i] === n)) score += 5;
          else if (ns.every(n => p.ds.includes(n))) score += 2;
          else { ok = false; break; }
        } else {
          for (const [re, to] of SYN) if (re.test(w)) { w = to; break; }
          const s = stem(w);
          if (p.skuL.startsWith(w)) score += 8;
          else if (!p.hay.includes(s)) { ok = false; break; }
        }
      }
      if (ok) out.push([score, p]);
    }
    const rank = { pipe: 0, elbow90: 1, elbow45: 2, tee: 3, tee_reducing: 4, coupling: 5, reducer: 6 };
    return out.sort((a, b) => b[0] - a[0] || (rank[a[1].type] ?? 9) - (rank[b[1].type] ?? 9) || (a[1].d1 ?? 1e4) - (b[1].d1 ?? 1e4)).map(x => x[1]);
  }
  // та же деталь в другой системе / у другого производителя
  const same = (parts, p) => p.d1 == null ? [] : parts.filter(q => q !== p && q.type === p.type && q.d1 === p.d1 && (q.d2 ?? null) === (p.d2 ?? null) && (q.d3 ?? null) === (p.d3 ?? null) && (q.thread ?? null) === (p.thread ?? null));
  root.PIPE_SEARCH = { prepare, find, same, TYPES, SYSTEMS };
  if (typeof module !== 'undefined') module.exports = root.PIPE_SEARCH;
})(typeof globalThis !== 'undefined' ? globalThis : this);
