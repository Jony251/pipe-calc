// Собирает data-taps.js (рокевим с резьбой) из базы parts.js. Цены не выгружаем: файл публичный. Запуск: node gen-taps.js
require('./parts.js');
const KIND = [
  ['PE', /^רוכב עם טבעת חיזוק נירוסטה$/, 'зажимной, с кольцом'], ['PE', /^רוכב ללא טבעת חיזוק נירוסטה$/, 'зажимной, без кольца'],
  ['PE', /^רוכב כפול עם טבעת/, 'зажимной двойной, с кольцом'], ['PE', /^רוכב כפול ללא טבעת/, 'зажимной двойной, без кольца'],
  ['PE', /^רוכב מחוזק$/, 'зажимной усиленный'], ['PE', /^PLASSADDLE הברגה$/, 'PLASSADDLE'], ['PE', /^רוכב דקר יציאת תבריג$/, 'с врезкой под давлением'],
  ['PE', /^רוכב מעבר הברגה פנימית - PE$/, 'EF, внутренняя резьба'], ['PE', /^רוכב מעבר הברגה פנימית - פליז$/, 'EF, латунь, внутренняя резьба'], ['PE', /אוניברסלי.*חיישנים/, 'EF для датчиков, нержавейка'],
  ['PPR', /^רוכב לריתוך \/ הברגה פולירול תבריג פנימי/, 'Aquatherm, внутренняя резьба'], ['PPR', /^רוכב ריתוך ?\/ ?הברגה תבריג פנים/, 'Heliroma, внутренняя резьба'], ['PPR', /^רוכב ריתוך ?\/ ?הברגה תבריג חוץ/, 'Heliroma, наружная резьба'],
];
const DS = { PE: [20,25,32,40,50,63,75,90,110,125,140,160,180,200,225,250,280,315], PPR: [20,25,32,40,50,63,75,90,110,125] }, out = { PE: {}, PPR: {} };
for (const [sys, re, kind] of KIND) for (const p of PARTS) {
  if (p.type !== 'saddle_thread' || p.price_year === 2025 || !p.thread || !re.test(p.name_he)) continue;
  if (sys === 'PPR' ? !p.brand.startsWith('Huliot') : p.brand !== 'Plasson' || !['mechanical', 'EF'].includes(p.system)) continue;
  let ds = [p.d1];
  const range = /d (\d+)-(\d+)/.exec(p.size_raw), list = /^((?:\d+-)+\d+)x/.exec(p.size_raw.replace(/\s/g, ''));
  if (range) ds = DS[sys].filter(d => d >= +range[1] && d <= +range[2]); else if (list) ds = list[1].split('-').map(Number);
  for (const d of ds) if (DS[sys].includes(d)) (out[sys][d] ||= []).push({ sku: p.sku, thread: p.thread, kind });
}
require('fs').writeFileSync(__dirname + '/data-taps.js', `// Создано gen-taps.js из базы. Не править руками.
(function (root) {
  const T = ${JSON.stringify(out)};
  if (root.PIPE_DATA) root.PIPE_DATA.taps = T.PPR;
  if (root.PIPE_DATA_PE) root.PIPE_DATA_PE.taps = T.PE;
  if (typeof module !== 'undefined') module.exports = T;
})(typeof globalThis !== 'undefined' ? globalThis : this);
`);
for (const s in out) console.log(s, Object.entries(out[s]).map(([d, l]) => d + ':' + l.length).join(' '));
console.log(out.PE[50].map(t => t.sku + ' ' + t.thread + ' ' + t.kind).join('\n'));
