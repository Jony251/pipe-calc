// Собирает data-pe.js (PE + электрофитинги Plasson) из базы parts.js. Запуск: node gen-pe.js
require('./parts.js');
const fam = { elbow90: '490504', elbow45: '490604', tee: '490404', teeRed: '491404', coupling: '490104', reducer: '491104', saddle: '495804', cap: '491204' };
const out = {}, ds = [20, 25, 32, 40, 50, 63, 75, 90, 110, 125, 140, 160, 180, 200, 225, 250, 280, 315];
for (const [t, f] of Object.entries(fam)) {
  out[t] = {};
  for (const p of PARTS) {
    if (!p.sku.startsWith(f) || !/^\d{9,15}[NE]?$/.test(p.sku) || p.system !== 'EF' || p.price_year !== 2026) continue;
    const key = t === 'teeRed' ? `${p.d1}x${p.d2}x${p.d3 ?? p.d1}` : ['reducer', 'saddle'].includes(t) ? `${p.d1}x${p.d2}` : String(p.d1);
    if (!ds.includes(p.d1) || /undefined/.test(key) || (['reducer', 'saddle'].includes(t) && p.sku.replace(/[NE]$/,'').length !== 12)) continue;
    if (t === 'coupling' && p.sku.replace(/[NE]$/,'').length !== 9) continue;
    out[t][key] ??= p.sku;
  }
}
require('fs').writeFileSync(__dirname + '/data-pe.js', `// Создано gen-pe.js из базы (прайс Plasson 2026). Не править руками.
(function (root) {
  const D = ${JSON.stringify({ diameters: ds, ...out, pipe: {} })};
  // по словам пользователя: Ø50 — подвес каждые 50 см. Шаг для других диаметров в файлах не найден
  Object.assign(D, { pipeName: 'Труба PE', pipeHe: 'צינור PE', stick: 6, stickAssumed: true, knownStep: { 50: 50 }, defaultStep: 50 });
  root.PIPE_DATA_PE = D;
  if (typeof module !== 'undefined') module.exports = D;
})(typeof globalThis !== 'undefined' ? globalThis : this);
`);
console.log(Object.fromEntries(Object.entries(out).map(([k, v]) => [k, Object.keys(v).join(' ')])));
