"""Собирает единую базу из 4 JSONL: parts.db (SQLite), ../parts.js (для страниц), BUILD_REPORT.txt. Запуск: python -I -X utf8 build.py"""
import json, sqlite3, os, collections, re
H = os.path.dirname(os.path.abspath(__file__))
rd = lambda f: [json.loads(l) for l in open(os.path.join(H, f + '.jsonl'), encoding='utf-8') if l.strip()]
SRC = [('plasson_prices', 'прайс 2026'), ('plasson_catalog', 'каталог Plasson'), ('plasson_2025_only', 'прайс 2025'), ('polyroll', 'каталог Huliot')]
norm = lambda v: re.sub(r'[\s"”″]', '', str(v)).lower()
parts, rep = {}, collections.defaultdict(list)
for f, label in SRC:
    for r in rd(f):
        sku = r['sku']
        # опечатка прайса стр.108: второй 4925N4032010 (внутр. резьба) по серии = 4935N4032010 (исправлено и в каталоге)
        if f == 'plasson_prices' and sku == '4925N4032010' and 'sku_family_mismatch' in r['flags']:
            sku = '4935N4032010'; r['flags'] = ['в прайсе напечатан 4925N4032010, уточни']
        elif sku == '4925N4032010': r['flags'] = [x for x in r['flags'] if not x.startswith('price_conflict')]
        brand = 'Galcon' if 'Galcon' in r['brand'] else r['brand']
        src = {'src': label, 'file': r['file'], 'page': r['page']}
        k = (brand, sku)
        p = parts.get(k)
        if p is None:
            p = parts[k] = {**r, 'sku': sku, 'brand': brand, 'flags': list(r['flags']), 'sources': [src], 'prices': []}
        else:
            p['sources'].append(src)
            if f == 'polyroll': p['flags'].append('один מק"ט у разных деталей')
            for c in ('d1', 'd2', 'd3', 'thread', 'angle'):
                if p[c] is not None and r[c] is not None and norm(p[c]) != norm(r[c]):
                    rep[f'расхождение {c}'].append((sku, p[c], r[c], src['page']))
                    if c in ('d1', 'd2') and label == 'каталог Plasson': p['flags'].append(f'{c}: в прайсе {p[c]}, в каталоге {r[c]}')
            for c, v in r.items():
                if c in ('flags', 'sku', 'brand', 'price_ils', 'price_year'): continue
                if p.get(c) in (None, '', {}) and v not in (None, '', {}): p[c] = v
            p['flags'] += [x for x in r['flags'] if x not in p['flags']]
        if r['price_ils'] is not None and r['price_ils'] not in p['prices']: p['prices'].append(r['price_ils'])
for p in parts.values():
    p['price_ils'] = max(p['prices']) if p['prices'] else None  # при конфликте показываем обе, считаем по большей
    if len(p['prices']) > 1: p['flags'].append('в прайсе разные цены: ' + ' / '.join(map(str, p['prices'])))
L = list(parts.values())

db = os.path.join(H, 'parts.db')
if os.path.exists(db): os.remove(db)
c = sqlite3.connect(db)
cols = ['sku','sku_alt','brand','material','system','type','family','name_ru','name_he','size_raw','d1','d2','d3','thread','thread_kind','angle','sdr','pn','length_m','price_ils','price_year','section']
c.execute(f"create table parts({','.join(x + (' text not null' if x=='sku' else '') for x in cols)}, dims, flags, sources, primary key(brand, sku))")
c.executemany(f"insert into parts values({','.join('?'*(len(cols)+3))})",
    [[p.get(x) for x in cols] + [json.dumps(p[x], ensure_ascii=False) for x in ('dims', 'flags', 'sources')] for p in L])
c.execute('create index i1 on parts(type,d1,d2)')
c.execute('create table engineering(name, json)')
for n in ('polyroll_tables', 'plasson_tables', 'plasson_price_notes'):
    c.execute('insert into engineering values(?,?)', (n, open(os.path.join(H, n + '.json'), encoding='utf-8').read()))
c.commit()
keep = ['sku','brand','material','system','type','name_ru','name_he','size_raw','d1','d2','d3','thread','angle','sdr','length_m','price_ils','price_year','flags']
out = [{**{k: p[k] for k in keep if p.get(k) not in (None, '', [], {})}, 'src': [f"{s['src']}, стр. {s['page']}" for s in p['sources']]} for p in L]
with open(os.path.join(H, '..', 'parts.js'), 'w', encoding='utf-8') as fh:
    fh.write('globalThis.PARTS=' + json.dumps(out, ensure_ascii=False, separators=(',', ':')) + ';\n')
n_in = sum(len(rd(f)) for f, _ in SRC); uniq = len({(('Galcon' if 'Galcon' in r['brand'] else r['brand']), r['sku']) for f, _ in SRC for r in rd(f)})
with open(os.path.join(H, 'BUILD_REPORT.txt'), 'w', encoding='utf-8') as fh:
    fh.write(f'строк в источниках {n_in}, деталей в базе {len(L)}, с ценой {sum(p["price_ils"] is not None for p in L)}\n')
    for k, v in rep.items(): fh.write(f'\n{k}: {len(v)}\n' + '\n'.join(map(str, v)) + '\n')
print('in', n_in, 'uniq', uniq, 'parts', len(L), 'priced', sum(p['price_ils'] is not None for p in L))
print({k: (len(v), v[:6]) for k, v in rep.items()})
print('brands', collections.Counter(p['brand'] for p in L)); print('pipes', collections.Counter((p['brand'], p['material']) for p in L if p['type'] == 'pipe'))
print('conf', sum(len(p['prices']) > 1 for p in L)); print('types', dict(collections.Counter(p['type'] for p in L)))
