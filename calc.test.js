const test = require('node:test'), assert = require('node:assert');
const DATA = require('./data.js'), { calc, diff, HANG } = require('./calc.js');

// P([[x,y,z],...], [[a,b,d,len,hang],...])
const P = (nodes, segs, extra = {}) => ({
  nodes: Object.fromEntries(nodes.map((n, i) => [i, { x: n[0], y: n[1], z: n[2] }])),
  segs: segs.map(([a, b, d, len, hang], i) => ({ id: 's' + i, a: String(a), b: String(b), d, len, hang: hang || 'A' })),
  ends: {}, manual: [], settings: { dt: 20, smallReserve: 0 }, ...extra });
const run = p => calc(p, DATA);
const q = (r, key) => r.items.find(i => i.key === key)?.qty ?? 0;
const tee = (D, b, D2 = D) => P([[0,0,0],[1,0,0],[2,0,0],[1,1,0]], [[0,1,D,3],[1,2,D2,3],[1,3,b,3]]);

test('контрольный пример', () => {
  const r = run(P([[0,0,0],[3,0,0],[3,0,1],[3,1,1]], [[0,1,63,12],[1,2,63,3],[2,3,63,4]]));
  assert.equal(r.meters[63], 19);
  assert.equal(q(r,'elbow90:63'), 2); assert.equal(q(r,'coupling:63'), 2);
  assert.equal(q(r,'pipe:63'), 6); assert.equal(q(r,'clamp:63'), 16);
  assert.equal(r.incomplete, false);
});
test('тройник равный', () => assert.equal(q(run(tee(63,63)),'tee:63'), 1));
test('тройник 63/32 есть в каталоге', () => {
  const r = run(tee(63,32)); assert.equal(q(r,'teeRed:63x32x63'), 1); assert.equal(q(r,'tee:63'), 0);
});
test('тройник 25x25x20: проход сужается', () => assert.equal(q(run(tee(25,25,20)),'teeRed:25x25x20'), 1));
test('нет тройника 90/40 -> רוכב, труба не режется, предупреждение', () => {
  const r = run(tee(90,40)); assert.equal(q(r,'saddle:90x40'), 1);
  assert.equal(q(r,'coupling:90'), 1); // 6 м одним проходом
  assert.ok(r.warnings.some(w => /проверь/i.test(w.text)));
});
test('нет ни тройника, ни רוכב 90/50 -> тройник + переходы', () => {
  const r = run(tee(90,50)); assert.equal(q(r,'tee:90'), 1);
  assert.equal(q(r,'reducer:90x63') + q(r,'reducer:90x75'), 1);
  assert.equal(q(r,'reducer:63x50') + q(r,'reducer:75x50'), 1);
  assert.ok(r.warnings.length);
});
test('ветка толще прохода', () => {
  const r = run(tee(32,50)); assert.equal(q(r,'tee:50'), 1); assert.equal(q(r,'reducer:50x32'), 2);
});
test('переход на прямой', () => {
  const r = run(P([[0,0,0],[1,0,0],[2,0,0]], [[0,1,63,4],[1,2,50,4]]));
  assert.equal(q(r,'reducer:63x50'), 1); assert.equal(q(r,'elbow90:63'), 0);
});
test('угол со сменой диаметра', () => {
  const r = run(P([[0,0,0],[1,0,0],[1,1,0]], [[0,1,63,4],[1,2,50,4]]));
  assert.equal(q(r,'elbow90:63'), 1); assert.equal(q(r,'reducer:63x50'), 1);
});
test('прямая из двух кусков считается как одна', () => {
  const r = run(P([[0,0,0],[1,0,0],[2,0,0]], [[0,1,63,3],[1,2,63,3]]));
  assert.equal(q(r,'coupling:63'), 1); assert.equal(q(r,'clamp:63'), 5); // ceil(6/1.7)+1
});
test('без длины: неполный, фитинги всё равно считаются', () => {
  const r = run(P([[0,0,0],[1,0,0],[1,1,0]], [[0,1,63,null],[1,2,63,4]]));
  assert.equal(r.incomplete, true); assert.equal(q(r,'elbow90:63'), 1);
});
test('прямая, где один кусок без длины: метры второго не теряются', () => {
  const r = run(P([[0,0,0],[1,0,0],[2,0,0]], [[0,1,63,null],[1,2,63,4]]));
  assert.equal(r.incomplete, true); assert.equal(r.meters[63], 4);
});
test('обрезки: 3 м + 1 м из одной палки', () => {
  const r = run(P([[0,0,0],[1,0,0],[1,1,0]], [[0,1,63,3],[1,2,63,1]]));
  assert.equal(r.sticks[63], 1);
});
test('ΔT между строками берёт строгую; выше 70 предупреждает', () => {
  const p = P([[0,0,0],[1,0,0]], [[0,1,110,12]]);
  p.settings.dt = 22; assert.equal(run(p).spacingCm[110], 200);
  p.settings.dt = 80; const r = run(p); assert.equal(r.spacingCm[110], 160); assert.ok(r.warnings.some(w => /ΔT/.test(w.text)));
});
test('запас на мелочь 10%', () => {
  const p = P([[0,0,0],[1,0,0]], [[0,1,63,12]]); p.settings.smallReserve = 10;
  assert.equal(q(run(p),'clamp:63'), 10);
});
test('свободный конец: предупреждение, заглушка', () => {
  const p = P([[0,0,0],[1,0,0]], [[0,1,63,4]]);
  assert.equal(run(p).warnings.filter(w => w.kind === 'end').length, 2);
  p.ends = { 0: 'cap', 1: 'connect' }; const r = run(p);
  assert.equal(q(r,'cap:63'), 1); assert.equal(r.warnings.filter(w => w.kind === 'end').length, 0);
});
test('4 трубы в точке', () => {
  const r = run(P([[0,0,0],[1,0,0],[-1,0,0],[0,1,0],[0,-1,0]], [[0,1,63,4],[0,2,63,4],[0,3,63,4],[0,4,63,4]]));
  assert.ok(r.warnings.some(w => w.kind === 'node'));
});
test('3 трубы под углами друг к другу: предупреждение', () => {
  const r = run(P([[0,0,0],[1,0,0],[0,1,0],[0,0,1]], [[0,1,63,4],[0,2,63,4],[0,3,63,4]]));
  assert.equal(q(r,'tee:63'), 1); assert.equal(q(r,'elbow90:63'), 1); assert.ok(r.warnings.some(w => w.kind === 'node'));
});
test('кольцо не сходится по размерам', () => {
  const mk = l => P([[0,0,0],[1,0,0],[1,1,0],[0,1,0]], [[0,1,63,4],[1,2,63,3],[2,3,63,l],[3,0,63,3]]);
  assert.ok(run(mk(5)).warnings.some(w => w.kind === 'loop'));
  assert.ok(!run(mk(4)).warnings.some(w => w.kind === 'loop'));
});
test('довезти и лишнее', () => {
  const a = run(P([[0,0,0],[1,0,0]], [[0,1,63,4]])), b = run(tee(63,32));
  const d = diff(b.items, a.items);
  assert.ok(d.need.some(i => i.key === 'teeRed:63x32x63' && i.qty === 1));
  assert.ok(diff(a.items, b.items).extra.some(i => i.key === 'teeRed:63x32x63'));
});
test('ручные позиции', () => {
  const r = run(P([[0,0,0],[1,0,0]], [[0,1,63,4]], { manual: [{ name: 'Кран', qty: 2 }] }));
  assert.equal(q(r,'manual:Кран'), 2);
});
test('пустой объект', () => assert.deepEqual(run(P([], [])).items, []));

const PE = require('./data-pe.js'), runPE = p => calc(p, PE), line = (d, l, hang) => P([[0,0,0],[1,0,0]], [[0,1,d,l,hang]]);
test('PE 50, 12 м, подвес А как вчера', () => {
  const r = runPE(line(50, 12));
  assert.equal(q(r,'clamp:50'), 25);            // 12 / 0.5 + 1
  assert.equal(q(r,'nut'), 25*2 + 9*2);         // шпильки + 9 креплений юнистрата
  assert.equal(q(r,'washer'), 68); assert.equal(q(r,'strut'), 5); // 4 палки + запас
  assert.ok(Math.abs(q(r,'rod') - 8.9) < 1e-9); // 25*0.3 + 9*0.15 = 8.85
  assert.equal(q(r,'coupling:50'), 1); assert.equal(q(r,'anchor'), 0);
});
test('подвес Б: Т-консоль, 2 анкера', () => { const r = runPE(line(50, 3, 'B')); assert.equal(q(r,'console'), 3); assert.equal(q(r,'anchor'), 6); });
test('подвес В: 3 уголка, 12 кубиков на опору', () => {
  const r = runPE(line(50, 3, 'C')); assert.equal(q(r,'angle'), 9); assert.equal(q(r,'channelNut'), 36);
  assert.equal(q(r,'strut'), 4); // 3 м + 3 x 1.2 м = 3 палки (1 + 2) + запас
});
test('общий юнистрат: шелеты и шпильки есть, юнистрата нет', () => {
  const r = runPE(line(50, 12, 'shared')); assert.equal(q(r,'clamp:50'), 25); assert.equal(q(r,'nut'), 50); assert.equal(q(r,'strut'), 0);
});
test('без подвеса', () => assert.equal(runPE(line(50, 12, 'none')).items.filter(i => i.group === 'Крепёж').length, 0));
test('разный подвес на одной прямой', () => {
  const r = runPE(P([[0,0,0],[1,0,0],[2,0,0]], [[0,1,50,6,'A'],[1,2,50,6,'shared']]));
  assert.equal(q(r,'clamp:50'), 25); assert.equal(q(r,'strut'), 3); // 6 м = 2 + запас
});
test('шаг для другого диаметра помечен, свой шаг снимает пометку', () => {
  const p = line(110, 6); assert.ok(runPE(p).warnings.some(w => w.kind === 'step'));
  p.settings.hang = { ...HANG, steps: { 110: 100 } }; const r = runPE(p);
  assert.ok(!r.warnings.some(w => w.kind === 'step')); assert.equal(q(r,'clamp:110'), 7);
});
test('допущения: шпилька жёлтая, пока не подтверждена', () => {
  const p = line(50, 6); assert.equal(runPE(p).items.find(i => i.key === 'rod').assumed, true);
  p.settings.hang = { ...HANG, assumed: [] }; assert.equal(runPE(p).items.find(i => i.key === 'rod').assumed, false);
});
test('PE: фитинги и мак"т', () => {
  const r = runPE(tee(50, 32)); assert.equal(r.items.find(i => i.key === 'teeRed:50x32x50').sku, '491404050032');
  assert.equal(runPE(tee(90, 50)).items.find(i => i.key === 'saddle:90x50').sku, '495804090050');
});
test('PE: угла 90° на 315 нет, предупреждение', () => {
  const r = runPE(P([[0,0,0],[1,0,0],[1,1,0]], [[0,1,315,4],[1,2,315,4]])); assert.ok(r.warnings.some(w => w.kind === 'catalog'));
});

// ---------- юнистрат вручную (hang 'M') ----------
const man = (len, struts, d = 50) => { const p = line(d, len, 'M'); p.segs[0].struts = struts; return p; };
const strutOf = (from, to, sup = [], o = {}) => ({ id: 'z' + from, from, to, joined: true, drop: null, supports: sup.map(([at, type, rod]) => ({ at, type, rod: rod ?? null })), ...o });
test('юнистрат 8 м = 3+3+2: два стыка', () => {
  const r = runPE(man(8, [strutOf(0, 8, [[0,'A'],[4,'A'],[8,'A']])]));
  assert.equal(q(r,'joint'), 2); assert.equal(q(r,'channelNut'), 8);
  assert.equal(q(r,'strut'), 4);                // 3 палки + запас
  assert.equal(q(r,'clamp:50'), 17); assert.equal(q(r,'nut'), 17*2 + 3*2);
});
test('стыки не скрепляем: соединителей нет', () => assert.equal(q(runPE(man(8, [strutOf(0, 8, [[0,'A'],[8,'A']], { joined: false })])),'joint'), 0));
test('авто: стыки тоже считаются', () => assert.equal(q(runPE(line(50, 8)),'joint'), 2));
test('ручные опоры разных типов', () => {
  const r = runPE(man(3, [strutOf(0, 3, [[0,'A'],[1,'B'],[3,'C']])]));
  assert.equal(q(r,'console'), 1); assert.equal(q(r,'angle'), 3); assert.equal(q(r,'channelNut'), 12); assert.equal(q(r,'anchor'), 4);
});
test('опуск 1 м: шпилька и раскрой', () => {
  const r = runPE(man(3, [strutOf(0, 3, [[0,'A',0.5],[3,'A',0.5]], { drop: 1 })]));
  const rod = r.items.find(i => i.key === 'rod');
  assert.ok(Math.abs(rod.qty - (7 + 1)) < 1e-9); assert.equal(rod.assumed, false);
  assert.match(rod.note, /7 × 1 м/); assert.match(rod.note, /2 × 0,5 м/);
});
test('опуск на авто-подвесе', () => {
  const p = line(50, 3); p.segs[0].drop = 1; assert.ok(Math.abs(q(runPE(p),'rod') - (7 + 3*0.15)) < 0.06);
});
test('разный опуск на одной прямой не занижает', () => {
  const p = P([[0,0,0],[1,0,0],[2,0,0]], [[0,1,50,3],[1,2,50,3]]); p.segs[0].drop = 1; p.segs[1].drop = 0.2;
  assert.ok(q(runPE(p),'rod') >= 7*1 + 7*0.2);
});
test('часть трубы без подвеса: предупреждение', () => {
  assert.ok(runPE(man(8, [strutOf(0, 3, [[0,'A'],[3,'A']])])).warnings.some(w => w.kind === 'hang' && /5 м/.test(w.text)));
  assert.ok(!runPE(man(8, [strutOf(0, 8, [[0,'A'],[8,'A']])])).warnings.some(w => w.kind === 'hang'));
});
test('одна опора и юнистрат длиннее трубы: предупреждения', () => {
  assert.ok(runPE(man(3, [strutOf(0, 3, [[1,'A']])])).warnings.some(w => w.kind === 'hang' && /опор/.test(w.text)));
  assert.ok(runPE(man(3, [strutOf(0, 5, [[0,'A'],[5,'A']])])).warnings.some(w => w.kind === 'hang' && /длиннее/.test(w.text)));
});
test('ручной и авто на одной прямой', () => {
  const p = P([[0,0,0],[1,0,0],[2,0,0]], [[0,1,50,3,'A'],[1,2,50,3,'M']]); p.segs[1].struts = [strutOf(0, 3, [[0,'A'],[3,'A']])];
  const r = runPE(p); assert.equal(q(r,'clamp:50'), 14); assert.equal(q(r,'strut'), 3);
});

// ---------- свои шпильки и общий юнистрат ----------
test('свои шпильки: считаются ровно они', () => {
  const r = runPE(man(3, [strutOf(0, 3, [[0,'A'],[3,'A']], { rods: [{ at: 0, len: 1 }, { at: 0.5, len: 0.4 }, { at: 1, len: null }] })]));
  assert.equal(q(r,'clamp:50'), 3); assert.match(r.items.find(i => i.key === 'rod').note, /1 × 1 м.*1 × 0,4 м.*1 × 0,3 м/);
  assert.ok(r.warnings.some(w => w.kind === 'hang' && /2 м без/.test(w.text)));
});
const two = (hostId, extra = {}) => { const p = P([[0,0,0],[1,0,0],[0,1,0],[1,1,0]], [[0,1,50,3,'M'],[2,3,32,3,'M']]);
  p.segs[0].struts = [strutOf(0, 3, [[0,'A'],[3,'A']], { id: 'h' })]; p.segs[1].struts = [strutOf(0, 3, [[0,'A'],[3,'A']], { id: 'k', host: hostId, ...extra })]; return p; };
test('две линии на одном юнистрате: юнистрат и опоры один раз', () => {
  const r = runPE(two('h')), own = runPE(two(null));
  assert.equal(q(r,'strut'), 2); assert.equal(q(own,'strut'), 3);
  assert.equal(q(r,'clamp:50'), 7); assert.equal(q(r,'clamp:32'), 7); assert.equal(q(r,'nut'), 14*2 + 2*2);
});
test('общий юнистрат исчез: считаем свой', () => assert.equal(q(runPE(two('нет такого')),'strut'), 3));
test('общий юнистрат короче: предупреждение', () => {
  const p = two('h'); p.segs[1].len = 5; p.segs[1].struts[0].to = 5; assert.ok(runPE(p).warnings.some(w => /короче/.test(w.text)));
});
const crossP = x => { const p = P([[0,0,0],[1,0,0],[0,1,0],[1,1,0]], [[0,1,50,2,'M'],[2,3,32,2,'M']]);
  p.cross = [{ id: 'x', len: 0.6, supType: 'B', supN: 2, supRod: null, count: 5, every: 0.5, hits: [{ seg: 's0', at: 0, len: 0.5 }, { seg: 's1', at: 0, len: null }], ...x }]; return p; };
test('поперечный юнистрат x5 под двумя линиями', () => {
  const r = runPE(crossP()); assert.equal(q(r,'clamp:50'), 5); assert.equal(q(r,'clamp:32'), 5);
  assert.equal(q(r,'console'), 10); assert.equal(q(r,'strut'), 2); // 5 x 0.6 = 1 палка + запас
  assert.ok(!r.warnings.some(w => w.kind === 'hang'));
});
test('поперечный без длины и за краем трубы: предупреждения', () => {
  assert.equal(runPE(crossP({ len: null })).incomplete, true);
  assert.ok(runPE(crossP({ count: 9 })).warnings.some(w => /за краем/.test(w.text)));
});

// ---------- рокевим и крепление к стене ----------
require('./data-taps.js');
const tapP = (taps, d = 50) => { const p = line(d, 6); p.segs[0].taps = taps; return p; };
test('рокев 1/2" на трубе 50 с часами и краном', () => {
  const r = runPE(tapP([{ id: 't', at: 2, sku: '160760050005', use: 'gauge', valve: true }]));
  const i = r.items.find(i => i.sku === '160760050005'); assert.equal(i.qty, 1); assert.match(i.name, /50.*1\/2"/);
  assert.ok(r.items.some(i => /Манометр/.test(i.name) && i.qty === 1)); assert.ok(r.items.some(i => /Кран.*1\/2"/.test(i.name)));
  assert.equal(q(r,'tee:50'), 0); assert.equal(q(r,'coupling:50'), 0); // труба не режется
});
test('два одинаковых рокева складываются', () => assert.equal(runPE(tapP([1,2].map(at => ({ id: 't'+at, at, sku: '160760050005', use: 'out' })))).items.find(i => i.sku === '160760050005').qty, 2));
test('рокев не от этого диаметра: предупреждение, не молчим', () => {
  const r = runPE(tapP([{ id: 't', at: 2, sku: '160760050005', use: 'out' }], 63));
  assert.ok(r.warnings.some(w => w.kind === 'tap')); assert.ok(r.items.some(i => /Рокев 63/.test(i.name)));
});
test('рокев за концом трубы', () => assert.ok(runPE(tapP([{ id: 't', at: 9, sku: '160760050005', use: 'out' }])).warnings.some(w => /за концом/.test(w.text))));
test('рокев на трубе без длины всё равно в списке', () => {
  const p = tapP([{ id: 't', at: 0, sku: '160760050005', use: 'out' }]); p.segs[0].len = null; assert.ok(runPE(p).items.some(i => i.sku === '160760050005'));
});
test('опора прямо в стену: 1 анкер, без шпильки крепления', () => {
  const r = runPE(crossP({ supType: 'D', count: 1 })); assert.equal(q(r,'anchor'), 2); assert.equal(q(r,'nut'), 4); assert.equal(q(r,'console'), 0);
});
test('две трубы вверх 3 м, кусочки 0.7 м каждые 0.5 м', () => {
  const p = P([[0,0,0],[0,0,1],[0,1,0],[0,1,1]], [[0,1,50,3,'M'],[2,3,50,3,'M']]);
  p.cross = [{ id: 'x', len: 0.7, supType: 'D', supN: 2, supRod: null, count: 7, every: 0.5, hits: [{ seg: 's0', at: 0 }, { seg: 's1', at: 0 }] }];
  const r = runPE(p); assert.equal(q(r,'clamp:50'), 14); assert.equal(q(r,'anchor'), 14); assert.equal(q(r,'strut'), 3); // 7 x 0.7: 4 из палки = 2 палки + запас
  assert.ok(!r.warnings.some(w => w.kind === 'hang'));
});

// ---------- шелет вплотную к юнистрату ----------
test('поперечный вплотную: другой шелет, без шпилек, гаек и шайб', () => {
  const r = runPE(crossP({ supType: 'D', flush: true }));
  assert.equal(q(r,'flush:50'), 5); assert.equal(q(r,'flush:32'), 5); assert.equal(q(r,'anchor'), 10);
  for (const k of ['clamp:50', 'clamp:32', 'rod', 'nut', 'washer']) assert.equal(q(r, k), 0, k);
  assert.ok(!r.warnings.some(w => w.kind === 'hang'));
});
test('продольный вплотную: шпильки только у опор', () => {
  const r = runPE(man(3, [strutOf(0, 3, [[0,'A'],[3,'A']], { flush: true })]));
  assert.equal(q(r,'flush:50'), 7); assert.equal(q(r,'clamp:50'), 0); assert.equal(q(r,'nut'), 4);
});
test('оба вида шелетов в одном объекте не смешиваются', () => {
  const p = crossP({ flush: true, supType: 'D' }); p.segs[0].struts = [strutOf(0, 2, [[0,'A'],[2,'A']])];
  const r = runPE(p); assert.equal(q(r,'clamp:50'), 5); assert.equal(q(r,'flush:50'), 5);
});
