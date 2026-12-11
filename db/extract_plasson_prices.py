# -*- coding: utf-8 -*-
"""Извлечение прайсов Plasson Israel 2026 / 2025 (PDF) в JSONL. Формат: SCHEMA.md рядом.

Запуск:  python -I -X utf8 extract_plasson_prices.py [--check]
Пишет рядом с собой: plasson_prices.jsonl, plasson_2025_only.jsonl, plasson_price_notes.json
--check: ничего не пишет, только сверка.

Метод: таблицы в PDF нарисованы линиями. Тёмная линия над шапкой (или цветная заливка шапки) даёт
границы таблицы, вертикальные линии - границы колонок. Слова кладутся в колонку по координате x,
в строку - по базовой линии строки מק"ט (допуск 5 pt). Поэтому соседняя таблица не подмешивается.
"""
import sys, os, re, json, glob, collections
import pymupdf

HERE = os.path.dirname(os.path.abspath(__file__))
PDFS = os.path.normpath(os.path.join(HERE, '..', '..', 'plason_pdfs'))
HEB = re.compile('[֐-׿]')
PRICE = re.compile(r'^\d[\d,]*\.\d\d?$')
RED = 0xde2726
LISTS = {
    2026: dict(glob='*2026_09*.pdf', big_text_page=188, sections=[
        (9, 69, 'אביזרים מכניים', 'mech'), (70, 86, 'גלקון בקרי גינון', 'galcon'),
        (87, 126, 'תשתיות ותעשיה', 'infra'), (127, 142, 'אביזרים מיוחדים לתשתיות ותעשיה', 'special'),
        (143, 170, 'אביזרים וברזים U-PVC', 'pvc'), (171, 189, 'POLYPLASS', 'pprct')]),
    2025: dict(glob='*2025_05*.pdf', big_text_page=168, sections=[
        (1, 66, 'אביזרים מכניים', 'mech'), (67, 106, 'תשתיות ותעשיה', 'infra'),
        (107, 122, 'אביזרים מיוחדים לתשתיות ותעשיה', 'special'),
        (123, 150, 'אביזרים וברזים U-PVC', 'pvc'), (151, 170, 'POLYPLASS', 'pprct')]),
}

# ---------------------------------------------------------------- текст
def bidi(chars):
    """[(x0,x1,символ,кегль)] -> строка в логическом порядке (иврит справа налево, числа/латиница слева направо)."""
    cs = sorted(chars, key=lambda c: c[0] + c[1])
    out, prev = [], None
    for x0, x1, c, s in cs:
        if prev is not None and x0 - prev > 0.22 * s and c != ' ' and out and out[-1] != ' ':
            out.append(' ')
        if c == ' ' and out and out[-1] == ' ':
            prev = max(prev, x1)
            continue
        out.append(c)
        prev = x1 if prev is None else max(prev, x1)
    vis = ''.join(out).strip()
    if not HEB.search(vis):
        return re.sub(r'\s+', ' ', vis)
    r = re.sub(r'[0-9A-Za-z](?:[0-9A-Za-z.,/°º+\-x"”“\' ]*[0-9A-Za-z°º])?', lambda m: m.group(0)[::-1], vis[::-1])
    return re.sub(r'\s+', ' ', r).strip()


def page_chars(pg):
    res = []
    for b in pg.get_text('rawdict', flags=pymupdf.TEXTFLAGS_RAWDICT & ~pymupdf.TEXT_PRESERVE_IMAGES)['blocks']:
        for l in b.get('lines', []):
            hor = l['dir'][0] > 0.999  # наклейки «חדש!» повёрнуты - отбрасываем
            for s in l['spans']:
                for c in s['chars']:
                    x0, y0, x1, y1 = c['bbox']
                    if '‎' <= c['c'] <= '‏' or '‪' <= c['c'] <= '‮':
                        continue
                    if hor and not (s['color'] == 0xffffff and s['size'] < 10.4):
                        res.append(dict(x0=x0, x1=x1, y=c['origin'][1], c=c['c'], size=s['size'], color=s['color']))
    return res


def text_lines(chars, tol=2, gap=None):
    rows = []
    for c in sorted(chars, key=lambda c: c['y']):
        if rows and c['y'] - rows[-1][0] <= tol:
            rows[-1][1].append(c)
        else:
            rows.append([c['y'], [c]])
    out = []
    for _, r in rows:
        sp = [c for c in r if not c['c'].strip()]
        r = sorted([c for c in r if c['c'].strip()], key=lambda c: c['x0'])
        if not r:
            continue
        segs = [[r[0]]]
        for c in r[1:]:
            if gap and c['x0'] - max(k['x1'] for k in segs[-1]) > gap:
                segs.append([c])
            else:
                segs[-1].append(c)
        for s in segs:
            a, b = s[0]['x0'], s[-1]['x1']
            out.append(s + [dict(c, c=' ') for c in sp if a < (c['x0'] + c['x1']) / 2 < b])
    return out


def txt(seg): return bidi([(c['x0'], c['x1'], c['c'], c['size']) for c in seg])
def mid(k): return (k['x0'] + k['x1']) / 2
def yof(s): return sorted(k['y'] for k in s)[len(s) // 2]
def bbox(s): return min(c['x0'] for c in s), min(c['y'] for c in s), max(c['x1'] for c in s)
def is_sku_hdr(h): return 'מק' in h and 'ט' in h
def is_price_hdr(h): return 'מחיר' in h or '₪' in h


STRIP = "*׳' "


def is_sku(t):
    t = t.strip(STRIP)
    return bool(re.match(r'^[0-9A-Z][0-9A-Za-z.,/\- ]{3,}$', t)
                and (sum(c.isdigit() for c in t) >= 4 or re.match(r'^GA[A-Z0-9]{8,}$', t))
                and 'SDR' not in t and not t.startswith('PN'))


# ---------------------------------------------------------------- таблицы
def grid(pg):
    H, V, T = [], [], []
    for g in pg.get_drawings():
        r = g['rect']
        if g['type'] == 's' and r.height < .5 and r.width > 8 and .7 <= (g.get('width') or 0) <= 1.6:
            T.append(dict(y=r.y0, x0=r.x0, x1=r.x1, segs=[(r.x0, r.x1)]))
        if g['type'] == 's' and r.width < .5 and r.height > 3:
            V.append((r.x0, r.y0, r.y1))
        f = g.get('fill')
        if f and r.width > 150 and r.height < 45 and max(f) - min(f) > .04 and min(f) > .8:
            H.append(dict(y=r.y0, x0=r.x0, x1=r.x1, segs=[], hy=r.y1))
    ch = True
    while ch:
        ch = False
        for i in range(len(T)):
            for j in range(i + 1, len(T)):
                a, b = T[i], T[j]
                if abs(a['y'] - b['y']) < 1.5 and a['x0'] <= b['x1'] + 3 and a['x1'] >= b['x0'] - 3:
                    a['segs'] += b['segs']
                    a['x0'] = min(a['x0'], b['x0'])
                    a['x1'] = max(a['x1'], b['x1'])
                    del T[j]
                    ch = True
                    break
            if ch:
                break
    T += H
    for t in T:
        xs = {round(x) for x, y0, y1 in V if t['x0'] + 5 < x < t['x1'] - 5 and y0 < t['y'] + 45 and y1 > t['y'] + 2}
        xs |= {round(x) for s in t['segs'] for x in s if t['x0'] + 5 < x < t['x1'] - 5}
        u = []
        for x in sorted(xs):
            if not u or x - u[-1] > 4:
                u.append(x)
        t['cols'] = list(zip([t['x0'] - 8] + u, u + [t['x1'] + 8]))
    return T


def page_tables(pg, pno, big_text_page):
    chars = page_chars(pg)
    lim = 12.5 if pno == big_text_page else 10.4
    heads_all = [l for l in text_lines([c for c in chars if c['size'] >= lim], tol=4, gap=25)
                 if not re.search('מק.ט|מחיר ב|תחום עבודה', txt(l))]
    T = []
    for t in grid(pg):
        top, hb = t['y'], t.get('hy') or t['y'] + 30
        t['hb'] = hb
        t['hdr'] = []
        for a, b in t['cols']:
            c = [k for k in chars if top - 1 < k['y'] < hb and a <= mid(k) < b and 7.2 <= k['size'] < 14]
            t['hdr'].append(' / '.join(txt(s) for s in text_lines(c, tol=3)))
        if any(is_sku_hdr(h) for h in t['hdr']):
            T.append(t)

    def over(u, t): return u['x0'] < t['x1'] and u['x1'] > t['x0']
    for t in T:
        top, hb, hdr = t['y'], t['hb'], t['hdr']
        bot = min([812] + [u['y'] for u in T if u['y'] > top + 20 and over(u, t)])
        prevy = max([0] + [u['y'] for u in T if u['y'] < top - 20 and over(u, t)])
        heads = []
        for s in heads_all:
            b = bbox(s)
            if b[1] > hb + 5 and b[0] < t['x1'] and b[2] > t['x0']:
                bot = min(bot, b[1] - 14)
            if prevy + 20 < b[1] < top and b[1] > 48 and b[0] < t['x1'] + 25 and b[2] > t['x0'] - 25:
                heads.append(dict(size=max(k['size'] for k in s), y=b[1],
                                  gray=txt([k for k in s if k['color'] != RED]),
                                  red=txt([k for k in s if k['color'] == RED])))
        above = [txt(l) for l in text_lines([c for c in chars if prevy + 20 < c['y'] < top and t['x0'] - 25 < mid(c) < t['x1'] + 25 and c['color'] != RED])]
        inner = [k for k in chars if hb < k['y'] < bot and t['x0'] - 9 <= mid(k) < t['x1'] + 9 and k['size'] < lim]
        desc = any(re.search('תיאור|תאור|תכולה|שם המוצר|תחום', h) for h in hdr)
        notes, cellch, groups = [], [], []
        for s in text_lines(inner):
            tx = txt(s)
            skus = any(is_sku(txt([k for k in s if a <= mid(k) < b])) for (a, b), h in zip(t['cols'], hdr) if is_sku_hdr(h))
            ink = [k for k in s if k['c'].strip()]
            allred = sum(k['color'] == RED for k in ink) >= .9 * len(ink)
            if not skus:
                if allred and re.search('[א-ת]{2}|BS', tx):
                    notes.append((yof(s), tx))
                    continue
                if not desc and re.search('[א-ת]{3,}.*[א-ת]{3,}', tx) and not re.search('מחיר|הזמנה|עמוד', tx) \
                        and not re.match(r'^ *\d', tx):
                    notes.append((yof(s), tx))
                    continue
                if not desc and not HEB.search(tx) and re.search(r'PN ?\d|SDR|CLIMATEC|WATERTEC', tx):
                    groups.append((yof(s), tx))
                    continue
            cellch += s
        cells = [[(yof(s), txt(s)) for s in text_lines([k for k in cellch if a <= mid(k) < b])] for a, b in t['cols']]
        sc = [i for i, h in enumerate(hdr) if is_sku_hdr(h)]
        rows, left = [], []
        for i in sc:
            for y, tx in cells[i]:
                if is_sku(tx):
                    rows.append(dict(y=y, sc=i, sku=tx, cells={}))
                else:
                    left.append((round(y), hdr[i], tx))
        wide = desc or len(rows) <= 2 or t['x1'] - t['x0'] > 235
        for i, cl in enumerate(cells):
            if i in sc:
                continue
            price = is_price_hdr(hdr[i])
            lim_y = 5 if price or not wide else 35 if any('שם המוצר' in h for h in hdr) else 21
            for y, tx in cl:
                m = min([abs(r['y'] - y) for r in rows] or [999])
                if m > lim_y:
                    left.append((round(y), hdr[i], tx))
                    continue
                for r in rows:
                    if abs(abs(r['y'] - y) - m) < .6:
                        if len(sc) > 1 and price and r['sc'] != i + 1:
                            continue
                        r['cells'].setdefault(i, []).append(tx)
        for r in rows:
            r['groups'] = [g for gy, g in groups if gy < r['y']]
        rows.sort(key=lambda r: (r['y'], -r['sc']))
        t.update(heads=heads, rows=rows, left=left, notes=[n for n in above if 'עד גמר המלאי' in n] + [n for _, n in sorted(notes)], sc=sc, desc=desc)
    T.sort(key=lambda t: (t['x0'] + t['x1'] < 590, t['y']))  # сначала правая колонка, потом левая
    return T


# ---------------------------------------------------------------- названия
def tidy(h):
    h = re.sub(r'\)([A-Z\-]+)\(', r'(\1)', h)
    h = re.sub(r'[º°]+\s*(PA|PE) (90|45)', r'\1 \2°', h)
    h = re.sub(r'[º°]\s*(22\.5|180|90|45)', r'\1°', h)
    h = re.sub(r'(22\.5|180|90|45)\s*[º°]', r'\1°', h)
    h = re.sub(r'(?<![\d.\-])(22\.5|180|90|60|45|30)(?![\d.°/])(?!\s*[מס]\S?[”“״\"׳’])(?=\s|[א-ת]|$)', r'\1°', h)
    h = re.sub(r'°(?=[א-ת])', '° ', h)
    h = re.sub(r'\.R\.T', 'R.T.', h)
    h = re.sub(r'\.R\.C', 'R.C.', h)
    h = re.sub(r'(SDR\d+) ,PP-RCT', r'PP-RCT, \1', h)
    h = h.replace('SW ,PP-RCT', 'PP-RCT, SW')
    h = re.sub(r'\s+([,:])', r'\1', h)
    h = re.sub(r',(?=0\d{5})', ', ', h)
    h = re.sub(r'\s*\(המשך\)', '', h)
    h = h.replace('QT(', 'QT)').replace('PT(', 'PT)').replace('("1/2)', '(1/2")')
    return re.sub(r'\s+', ' ', h).strip(' -')


# (regex по названию на иврите, type, русское имя). Первое совпадение выигрывает.
RULES = [(re.compile(a), b, c) for a, b, c in [
    ('דיסק און קי', 'tool', 'USB-накопитель для сварочных аппаратов'), ('(להב|סכין).*(מגרד|סכין)', 'tool', 'Нож (лезвие) для скребка'),
    ('בקר ריתוך', 'tool', 'Сварочный аппарат электромуфтовый'), (r'מכונ.*ריתוך|BW \d+ PFS', 'tool', 'Сварочная машина'),
    ('ערכת ריתוך', 'tool', 'Набор для раструбной сварки'), ('שולחן', 'tool', 'Стол для сварочной машины'),
    ('סט גירוד', 'tool', 'Набор скребков с дрелью'), ('סכין ל?מגרד', 'tool', 'Нож для скребка'), ('סכין להסרת', 'tool', 'Нож для снятия слоя с труб'),
    ('מגרד', 'tool', 'Скребок (зачистка трубы)'), ('מותחן|מותחנים', 'tool', 'Натяжитель и запчасти'), ('אוחז', 'tool', 'Позиционер-держатель труб'),
    ('קיט חיבור למעגל', 'tool', 'Крепёж для хомута-центратора'), ('מעגל', 'tool', 'Скругляющий хомут для трубы'), ('כבל לרתכת', 'tool', 'Кабель сварочного аппарата 5 м'),
    ('מתאמים וטרמינלים', 'tool', 'Клеммы для сварочного кабеля'), ('חסם מים', 'tool', 'Пережим трубы (squeeze)'), ('חומר ניקוי', 'other', 'Очиститель изопропанол IPA 4 л'),
    ('עיפרון', 'tool', 'Карандаш разметочный'), ('בוקסה|בוקסת', 'tool', 'Ключ-головка'), ('דיסק און קי', 'tool', 'USB-накопитель для сварочных аппаратов'),
    ('ערכת חביקה|מכלול קומפלט', 'tool', 'Комплект прижима и сверления для седёлок'), ('ערכות קידוח', 'tool', 'Комплект сверления для седёлок'),
    ('מקדחי כוס', 'tool', 'Коронка'), ('מקדח', 'tool', 'Сверло / оснастка'), ('מחדד', 'tool', 'Фаскосниматель для труб'), ('מפתח אלומיניום|מפתח לאביזרי', 'tool', 'Ключ для фитингов'),
    ('שבלונה', 'tool', 'Шаблон разметки'), ('תותבים ל(ריתוך|תיקון)', 'tool', 'Насадки сварочные'), ('^דבק', 'other', 'Клей ПВХ'), ('פריימר', 'other', 'Праймер ПВХ'),
    ('סליל טפלון', 'other', 'Лента ФУМ'),
    ('ברגים ואומים', 'spare_part', 'Крепёж для седёлок'), ('אטמי רוכבים', 'gasket', 'Прокладка для седёлки'), ('אטם מעבר לכבלים', 'gasket', 'Уплотнение прохода кабеля'),
    ('אטם שטוח|גומיה שטוחה', 'gasket', 'Прокладка плоская для фланца'), ('סט אטמים|סט גומיות', 'gasket', 'Комплект уплотнений для крана'),
    ('^אטם|^גומיה', 'gasket', 'Уплотнение'), ('^אום', 'spare_part', 'Гайка'), ('טבעת נירוסטה|דיסקית נירוסטה', 'spare_part', 'Кольцо нержавеющее усиливающее'),
    (r'^\*?טבעת', 'spare_part', 'Кольцо зажимное/упорное'), ('תותב PE ספיגוט', 'spare_part', 'Втулка ПЭ для крана ПВХ'), ('^תותב', 'spare_part', 'Втулка для фитинга'),
    ('צוואר ה|צוארון', 'spare_part', 'Втулка-горловина'), ('ידית', 'spare_part', 'Ручка крана'), ('קיט לרקורד', 'spare_part', 'Комплект разъёма (американка)'),
    ('קיט מתאם', 'spare_part', 'Комплект адаптера под трубу ПВХ'), ('מוט מגולוון', 'spare_part', 'Шток крана телескопический оцинк.'),
    ('סט מתאם מפעיל', 'spare_part', 'Адаптер привода крана'), ('חבק למפעיל', 'spare_part', 'Хомут привода с болтами'),
    ('חבק לצינור', 'clamp_support', 'Клипса/хомут для трубы'), ('פקק ריתוך', 'repair', 'Пробка для заделки отверстий'),
    ('ערכת הפחתת קוטר', 'reducer', 'Комплект уменьшения диаметра'), ('סעפת', 'manifold', 'Коллектор водяной'),
    ('מעבר אומגה', 'other', 'Обвод (омега)'), ('צינור (CLIMATEC|WATERTEC|ECONTEC|CYCLETEC)', 'pipe', 'Труба'),
    ('רוכב תיקון', 'repair', 'Седёлка ремонтная'), ('רוכב ביוב', 'saddle', 'Седёлка'), ('רוכב.*(הברגה|תבריג)|PLASSADDLE', 'saddle_thread', 'Седёлка с резьбой'),
    ('רוכב דקר', 'saddle', 'Седёлка с фрезой (врезная)'), ('רוכב.*טבעת חיזוק|רוכב מחוזק', 'saddle_thread', 'Седёлка с резьбой'), ('רוכב', 'saddle', 'Седёлка с отводом'),
    ('ברז פרפר', 'valve_other', 'Затвор поворотный (баттерфляй)'), ('ברז כדורי', 'valve_ball', 'Кран шаровой'), ('ברז קידוח', 'valve_other', 'Кран врезной'),
    ('ברז קו', 'valve_other', 'Кран линейный'), ('ברז 1/4 סיבוב', 'valve_other', 'Кран четвертьоборотный'),
    ('שסתום אל-חוזר|^אל-חוזר', 'valve_check', 'Обратный клапан'), ('שסתום אלכסוני', 'valve_other', 'Вентиль косой'), ('שסתום לחיבור מהיר', 'valve_other', 'Клапан быстросъёмный'),
    ('זקף עם סגר', 'other', 'Стояк-ключ для быстросъёмного клапана'), ('ווסת לחץ', 'valve_other', 'Регулятор давления'), ('גז סטופ', 'valve_other', 'Газ-стоп (EFV)'),
    ('מתאם אוגן|מחבר אוגן|מעבר אוגן|אוגן מעבר', 'flange_adapter', 'Втулка под фланец'), ('מפתח לאוגן', 'tool', 'Ключ для поворотного фланца'), ('אוגן עיוור', 'flange', 'Фланец глухой'), ('(?<!מ)אוגן', 'flange', 'Фланец'),
    ('זוית רקורד|רקורד זוית', 'elbow_thread', 'Угольник с разъёмом'),
    ('הסתעפות.*אל-חוזר', 'tee', 'Тройник с обратным клапаном'), ('הסתעפות.*(מסנן|לשסתום)|^מסעף 45', 'tee_thread', 'Тройник с резьбой'),
    ('^צלב|מסעף צלב', 'cross', 'Крестовина'), ('הסתעפות.*(הברגה|תבריג)|כיווני עם זקף', 'tee_thread', 'Тройник с резьбой'),
    ('הסתעפות מעבר 2 יציאות', 'tee_reducing', 'Тройник переходной с 2 отводами'), ('הסתעפות.*(מעבר|מגדיל)', 'tee_reducing', 'Тройник переходной'),
    ('הסתעפות.*מאוגן', 'tee', 'Тройник с фланцевым отводом'), ('הסתעפות', 'tee', 'Тройник'),
    ('(זוית|זווית|קשת).*(הברגה|תבריג|לקיר)|זוית 45°? ?חוץ', 'elbow_thread', 'Угольник с резьбой'), ('(זוית|זווית).*כדורית', 'elbow_other', 'Отвод шаровой (регулируемый)'),
    ('זוית|זווית|קשת', 'ELBOW', 'Отвод'),
    ('רקורד', 'union', 'Разъёмное соединение (американка)'),
    ('מתאם פקק', 'cap', 'Адаптер-заглушка'), ('מתאם עם ונטיל', 'other', 'Адаптер с ниппелем подкачки'), ('אביזר ל?קצה צינור עם|אביזר קצה קו עם', 'cap', 'Заглушка с выходом/ниппелем'),
    ('אביזר ל?קצה|קצה קו|פקק|כובע|כיפה', 'cap', 'Заглушка'),
    ('מפחת Y', 'other', 'Переход Y на 2 отвода'), ('מחבר יציאה ממיכל', 'adapter_thread', 'Ввод в бак'),
    ('מעבר עיגון', 'other', 'Патрубок анкерный (проход стены)'), ('מחבר ריתוך לעיגון', 'other', 'Муфта анкерная Flex Restraint'),
    ('מתאם שוחת', 'other', 'Ввод в бетонный колодец'), ('מתאם (כדורי )?(PE|PVC) ל', 'coupling', 'Переход ПЭ/ПВХ'),
    ('בושינג', 'BUSH', 'Втулка переходная'), ('ניפל', 'adapter_thread', 'Ниппель'), ('^זקף', 'adapter_thread', 'Ниппель-стояк'),
    ('נחושת לריתוך|מצופה לריתוך', 'other', 'Переход ПЭ/металл под сварку'),
    ('מופה.*(הברגה|תבריג)|מצמד.*(הברגה|תבריג)|מעבר.*(הברגה|תבריג)|מתאם.*(הברגה|תבריג)|מתאם זכר|מתאם לצינור מתכת|מחבר צינור גמיש - הברגה|אביזר מעבר', 'adapter_thread', 'Муфта с резьбой'),
    ('אביזר תיקון|מחבר תיקון', 'repair', 'Муфта ремонтная'), ('^מתאם לצינור נחושת', 'other', 'Вставка-адаптер под медь'),
    ('מצמד מתאם', 'coupling', 'Муфта-адаптер'),
    ('מצמד מעבר|מופה מעבר|מעבר', 'reducer', 'Переход'), ('מצמד|מופה|דו.?כיווני|מחבר|מתאם', 'coupling', 'Муфта'),
]]
QUALS = [('פליז', 'латунь'), ('נירוסטה|\\(SS\\)', 'нерж.'), ('מגולוון|גלוון', 'оцинк.'), ('ניילון', 'нейлон PA'), ('NBR', 'NBR'), ('EPDM', 'EPDM'), ('FPM', 'FPM/витон'),
         ('ספיגוט', 'спигот'), ('סגמנטים|סיגמנטים', 'сегментный'), ('ארוך|מוארך', 'удлинённый'), (' קל( |$)', 'лёгкий'), ('גדולים', 'большие диаметры'),
         ('מאוגן|כולל אוגן|SF קומפלט', 'с фланцем'), ('לריתוך פנים| BW', 'стыковая сварка'), ('אלקטרופיוז', 'EF'), ('PP-RCT', 'PP-RCT'), ('מודולארי|מודולרי', 'модульный'),
         ('מושלם', 'полный комплект'), ('נחושת', 'медь'), ('PVC', 'ПВХ'), ('2 רקורד', '2 разъёма'), ('1 רקורד', '1 разъём'), ('כפול (ללא|עם)', 'двойная'),
         ('ללא טבעת חיזוק', 'без усил. кольца'), ('עם טבעת חיזוק', 'с усил. кольцом'), ('אקספרס פלוס', 'Express Plus'), ('70 סמ', '70 см'), ('100 סמ', '100 см'),
         ('\\(עם ניקוז', 'с дренажем'), ('\\(ללא ניקוז', 'без дренажа'), ('ביוב', 'канализация'), ('עם פאזה', 'с фаской'), ('ISO/DIN', 'ISO/DIN'), ('ASA', 'ASA 150'),
         ('DIGIMATIC', 'DIGIMATIC'), ('POLYCODE', 'POLYCODE'), ('POLYCONTROL', 'POLYCONTROL PLUS')]


def classify(name, sec):
    """-> (type, name_ru)"""
    if sec == 'galcon':
        if 'בקר +' in name and 'סדרת' not in name:
            return 'irrigation_controller', 'Контроллер полива Galcon (комплект)'
        if 'ברז' in name and 'בקר' not in name and 'דיאפרגמה' not in name and 'סדרת' not in name:
            return 'valve_other', 'Клапан электрический Galcon'
        if 'סדרת' in name:
            kit = re.search(r'\+ ?\d? ?(ברזים|אביזרים)', name)
            return 'irrigation_controller', 'Контроллер полива Galcon' + (' (комплект)' if kit else '')
        for a, b in (('סולונואיד (DC|AC)', 'Соленоид'), ('סט הידראולי', 'Гидравлический набор под соленоиды'), ('קופסת הגנה', 'Защитный бокс'), ('שנאי', 'Трансформатор AC'),
                     ('דיאפרגמה', 'Мембрана клапана'), ('מחבר בטרי', 'Разъём батареи'), ('מחברים אטומים', 'Соединители проводов герметичные, 100 шт.'), ('ערכת חלפים', 'Ремкомплект контроллера')):
            if re.search(a, name):
                return 'spare_part', b + ' Galcon'
        return 'spare_part', 'Комплектующие Galcon'
    for rx, ty, ru in RULES:
        if rx.search(name):
            break
    else:
        return 'other', 'Прочее'
    m = re.search(r'(22\.5|180|90|60|45|30)°', name)
    ang = float(m.group(1)) if m else None
    if ty == 'ELBOW':
        ty = {90.0: 'elbow90', 45.0: 'elbow45'}.get(ang, 'elbow_other')
    if ty == 'BUSH':
        ty = 'adapter_thread' if 'הברגה' in name else 'reducer'
    q = []
    if ang:
        q.append('%g°' % ang)
    if ty not in ('tool', 'spare_part', 'gasket', 'other', 'clamp_support', 'manifold'):
        if re.search('חוץ/פנים', name) and 'הדבקה' not in name:
            q.append('НР/ВР')
        elif 'חוץ/חוץ' in name:
            q.append('НР/НР')
        elif re.search('(הברגה|תבריג) (פנימית|פנים)|פנימית', name):
            q.append('ВР')
        elif re.search('(הברגה|תבריג) (חיצונית|חוץ)|חיצונית', name):
            q.append('НР')
        for a, b in (('הדבקה/הברגה|הברגה/הדבקה', 'клей/резьба'), ('הדבקה', 'клей'), ('- הברגה$', 'резьба')):
            if re.search(a, name):
                q.append(b)
                break
    for a, b in QUALS:
        if re.search(a, name) and b not in ru and not any(b in x for x in q):
            q.append(b)
    m = re.search(r'SDR ?([\d.]+)', name)
    if m:
        q.append('SDR' + m.group(1))
    m = re.search(r'PN ?([\d./]+)', name)
    if m and ty != 'tool':
        q.append('PN' + m.group(1))
    if ty == 'tool':
        m = re.search(r'BW \d+ PFS', name)
        if m:
            q = [m.group(0)]
    return ty, ru + (', ' + ', '.join(q) if q else '')


def system_of(ty, name, fam, sec, lab, sku):
    key = fam or sku
    if ty in ('tool', 'spare_part', 'gasket', 'pipe', 'clamp_support', 'irrigation_controller'):
        return 'none'
    if re.search('^דבק |פריימר|טפלון|חומר ניקוי', name):
        return 'none'
    if ty == 'flange':
        return 'flange'
    if sec == 'galcon':
        return 'thread'
    if sec == 'mech':
        if 'ממיכל' in name:
            return 'thread'
        if lab and not re.search(r'(^|[^A-Za-z])d', lab) and re.search(r'\b(R|G|Rp|RC|Rp1|G1)\b', lab):
            return 'thread'
        return 'mechanical'
    if sec == 'special':
        return 'BW'
    if sec == 'infra':
        if re.match(r'^(2916|4927|477207|VA4928U7)', key) or sku.startswith('477207'):
            return 'BW'
        if 'שוחת' in name:
            return 'other'
        f6 = re.match(r'^4\d{3}([0-9A-Z]{2})', sku) or re.match(r'^4\d{3}([0-9A-Z]{2})', fam or '')
        if f6 and not sku.startswith('49009'):
            return 'BW' if f6.group(1)[-1] in '78' else 'EF'
        return 'EF' if sku.startswith('49009') else 'other'
    if sec == 'pvc':
        if 'הדבקה' in name or ty == 'reducer':
            return 'solvent'
        return 'thread' if 'הברגה' in name else 'other'
    if sec == 'pprct':
        if 'EF' in name:
            return 'EF'
        if 'BW' in name:
            return 'BW'
        return 'other' if 'NUPI' in name or 'תיקון' in name else 'socket'
    return 'other'


def material_of(ty, name, sec):
    if ty in ('tool', 'irrigation_controller', 'gasket') or sec == 'galcon' or re.search('^דבק |פריימר|טפלון|חומר ניקוי', name):
        return 'other'
    if ty == 'flange' and sec in ('mech', 'infra', 'pprct'):
        return 'metal'
    if re.search('ברגים ואומים|טבעת נירוסטה|דיסקית נירוסטה|מוט מגולוון', name) and ty == 'spare_part':
        return 'metal'
    if sec == 'pprct':
        return 'PPR' if ty != 'clamp_support' else 'other'
    if sec in ('infra', 'special'):
        return 'PE'
    if sec == 'pvc':
        return 'PE' if 'תותב PE ספיגוט' in name else 'PVC'
    return 'PVC' if 'CPVC' in name else 'PP'


# ---------------------------------------------------------------- размеры
FRAC = {'½': '1/2', '¼': '1/4', '¾': '3/4', '⅜': '3/8'}
THREAD_LETTERS = ('R', 'G', 'Rp', 'RC', 'Rc', 'R1', 'G1', 'Rp1')


def norm_size(s):
    s = re.sub('[”“″]', '"', s).replace('⁄', '/').replace('’', "'").replace("''", '"')
    s = re.sub(r'(?<![\d.])(\d) (\d/\d)', r'\1.\2', s)
    s = re.sub(r'(\d)([½¼¾⅜])', lambda m: m.group(1) + '.' + FRAC[m.group(2)], s)
    return re.sub('[½¼¾⅜]', lambda m: FRAC[m.group(0)], s).strip()


def thr(p):
    m = re.match(r'^(?:B |V )?(\d+(?:\.\d+/\d+|/\d+)?)$', p.strip().strip('"').strip())
    return m.group(1) + '"' if m else None


def num(p): return float(p) if '.' in p else int(p)


def empty(): return dict(d1=None, d2=None, d3=None, thread=None, dims={}, kinds=[])


def parse_size(label, size, ty):
    """-> (поля размера, удалось ли разобрать целиком)"""
    o = empty()
    if not size or size == '-':
        return o, True
    s = re.sub(r'ASA 150|ISO/DIN|PN ?\d+|PVC|\((ZL|D/Z)\)|^EFV |\*|\bBS\b', ' ', norm_size(size)).strip()
    s = re.sub(r'^E\s*(?=\d)', '', s)
    lab = [x for x in re.split(r'\s*[xX]\s*', re.sub(r'[^A-Za-z0-9 xX\-]', ' ', label)) if re.search('[A-Za-z]', x)]
    s = re.sub(r'\(חרוט\)|לקוטר|- תותב.*|מ["״]מ', ' ', s).strip()
    m = re.match(r'^(0\.\d+|1\.\d+) - (\d\.\d+)$', s)
    if m:  # телескопический шток, метры
        o['dims'].update(length_m_min=float(m.group(1)), length_m_max=float(m.group(2)))
        return o, True
    m = re.match(r'^(\d+)-(\d+) \((\S+)-(\S+)\)$', s)
    if m:  # запчасть на несколько размеров крана: "16-20 (3/8"-1/2")"
        o['dims'].update(d1_min=int(m.group(1)), d1_max=int(m.group(2)), thread_min=m.group(3), thread_max=m.group(4))
        return o, True
    m = re.match(r'^(\d+)\s*-\s*([\d./]+)"$', s)
    if m:
        o['d1'], o['thread'], o['kinds'] = int(m.group(1)), m.group(2) + '"', [None]
        return o, True
    parts = [p.strip() for p in re.split(r'\s*[xX]\s*', s)]
    if len(parts) == 1 and (len(lab) >= 2 or 'd1-d2' in label.lower()):
        parts = re.split(r'\s*-\s*', parts[0]) if re.match(r'^\d+(-\d+)+$', parts[0]) else re.split(r'\s*-\s*', parts[0], maxsplit=1)
    if 'd x d x G' in label and len(parts) == 2 and re.match(r'^\d+-\d+$', parts[0]):  # "20-20 X 3/4"
        parts = parts[0].split('-') + [parts[1]]
    ok, diam, threads = True, [], []
    for i, p in enumerate(parts):
        l = re.sub(r'\W', '', lab[i]) if len(lab) == len(parts) else ''
        isthr = ('"' in p or bool(re.match(r'^(\d+\.)?\d/\d$', p)) or l in THREAD_LETTERS) and not re.match(r'^\d\d+$', p)
        if l == 'DN' and re.match(r'^\d+', p) and '/' not in p:
            o['dims']['DN'] = int(re.match(r'^\d+', p).group(0))
            m = re.search(r'\(([\d./]+)"\)', p)
            if m:
                o['dims']['flange_inch'] = m.group(1) + '"'
            continue
        if l == 'E':
            o['dims']['hose_mm'] = p
            continue
        m = re.match(r'^(\d+(?:\.\d+)?)(?:\s*מ״מ)?$', p)
        if not isthr and m:
            diam.append(num(m.group(1)))
            continue
        m = re.match(r'^(\d+)\s*\((\d+)\)$', p)
        if m:
            diam.append(int(m.group(1)))
            o['dims']['d_alt'] = int(m.group(2))
            continue
        m = re.match(r'^(\d+)\s*[-/]\s*(\d+)$', p)
        if m and not isthr and int(m.group(2)) > 8:
            k = len(diam) + 1
            o['dims']['d%d_min' % k], o['dims']['d%d_max' % k] = int(m.group(1)), int(m.group(2))
            diam.append(None)
            continue
        if isthr and thr(p):
            threads.append(thr(p))
            o['kinds'].append('female' if l in ('Rp', 'Rp1', 'RC', 'Rc') else 'male' if l in ('R', 'R1') else None)
            continue
        ok = False
    if threads:
        if ty in ('flange', 'flange_adapter') or label.strip() == 'd x G x d' and 'DNFLANGE' in ty:
            o['dims']['flange_inch'] = threads[0]
        else:
            o['thread'] = ' x '.join(threads)
    if len(diam) == 4:
        diam, o['dims']['d2_second'] = [diam[0], diam[1], diam[3]], diam[2]
    elif len(diam) > 4:
        o['dims']['ports'] = diam
        diam = diam[:2]
    if ty.startswith('tee') and threads and len(diam) == 2:  # проход x резьба x проход
        diam = [diam[0], None, diam[1]]
    for k, v in zip(('d1', 'd2', 'd3'), diam):
        o[k] = v
    return o, ok


# ---------------------------------------------------------------- сноски -> flags
NOTE_FLAGS = [('עד גמר המלא', 'until_stock_ends'), ('BS.*3|3.*BS', 'fits_BS_3in'), ('בהזמנה מיוחדת', 'special_order'), ('אינו במלאי', 'not_in_stock_to_order'),
              ('בקטרים המסומנים בכוכבית', 'for_old_models'), ('לברז חדש', 'for_new_valve_model'), ('KIT בקטרים', 'supplied_as_2_parts'), ('לחצי אוגן', 'price_per_half_flange'),
              ('מבוסס על אביזר 20', 'based_on_20mm_with_ring'), ('מורכבים מ-אביזר', 'fitting_plus_reduction_kit'), ('נדרש זוג', 'pair_required'), ('SW בלבד', 'only_for_SW_flange_adapters'),
              ('נדרש ציוד (חביקה|קידוח)', 'needs_special_tooling'), ('מותנה בהתייעצות', 'consult_supplier'), ('בגרביטציה', 'gravity_only_no_pressure'), ('לא מתאים לשימוש בגז טבעי', 'not_for_natural_gas'),
              ('לקבלת (המחירים|הצעת מחיר)', 'price_on_request'), ('לשימוש בכימיקלים', 'for_chemicals'), ('ייצור מיוחד', 'special_production'), (r'\* *מעבר מלא', 'full_bore')]


def note_flags(t, row):
    s = row['sku'].replace(' ', '')
    cells = ''.join(''.join(c) for i, c in row['cells'].items() if not is_price_hdr(t['hdr'][i]))
    stars = re.match(r'^(\**)', s).group(1) or re.search(r'(\**)$', s).group(1) or ''.join(re.findall(r'\*', cells))
    star_rows = any('*' in r['sku'] + ''.join(''.join(c) for i, c in r['cells'].items() if not is_price_hdr(t['hdr'][i])) for r in t['rows'])
    own = [n for n in t['notes'] if stars and re.match(r'^' + re.escape(stars) + r'(?!\*)', n)]
    out = []
    for n in t['notes']:
        m = re.match(r'^(\*+)', n)
        for rx, fl in NOTE_FLAGS:
            if re.search(rx, n):
                if fl == 'special_order' and 'קטרים' in n:
                    continue  # «диаметры 315-500 под заказ» - не про напечатанные строки
                if fl == 'full_bore' and not stars:
                    continue
                if m and star_rows and m.group(1) != stars:
                    continue
                out.append(fl)
    if stars and not own:
        if not out:
            out.append('asterisk_unexplained')
    elif stars and not out:
        out.append('asterisk_note: ' + own[0].lstrip('* '))
    return out


# ---------------------------------------------------------------- сборка записей
def build(year):
    cfg = LISTS[year]
    path = glob.glob(os.path.join(PDFS, cfg['glob']))[0]
    doc = pymupdf.open(path)
    recs, audit = [], {}
    prev_head, sub, lastsec = None, '', None
    for pno in range(1, len(doc) + 1):
        pg = doc[pno - 1]
        sect = next((s for s in cfg['sections'] if s[0] <= pno <= s[1]), None)
        T = page_tables(pg, pno, cfg['big_text_page'])
        words = [w[4] for w in pg.get_text('words')]
        a = audit[pno] = dict(price_words=sum(bool(PRICE.match(w)) for w in words), sku_words=collections.Counter(w.strip(STRIP) for w in words if is_sku(w)),
                              rows=0, priced=0, left=[], prices=collections.Counter(w for w in words if PRICE.match(w)))
        if not sect:
            continue
        sec = sect[3]
        if sec != lastsec:
            sub, lastsec, prev_head = '', sec, None
        for t in T:
            hdr, notes = t['hdr'], t['notes']
            small = [h for h in t['heads'] if h['size'] <= 15.9]
            big = [h for h in t['heads'] if h['size'] > 15.9]
            if big:
                sub = tidy(' '.join((h['gray'] + ' ' + h['red']).strip() for h in big))
            heads = [h for h in small if not re.match('^המשך', h['gray'])]
            if heads:
                if sec == 'galcon':
                    name, famtok = ' '.join((h['gray'] + ' ' + h['red']).strip() for h in heads), []
                else:
                    name = ' '.join(h['gray'] for h in heads if h['gray'])
                    famtok = [x for h in heads for x in re.findall(r'[0-9A-Z][0-9A-Za-z.]{3,}', h['red'])]
                prev_head = (name, famtok)
            elif sec == 'galcon':
                name, famtok = '', []
            else:
                name, famtok = prev_head or ('', [])
            inherited = not heads and sec != 'galcon'
            if sec == 'galcon':
                name = (sub if re.search('סדרת', sub) else '' if name else 'אביזרים') + ' ' + name
            name = tidy(name)
            extra = [m for h in hdr for m in re.findall(r'(?:70|100) סמ׳|(?:עם|ללא) ניקוז', h)][:1]
            szc = [i for i, h in enumerate(hdr) if not is_sku_hdr(h) and not is_price_hdr(h)
                   and not re.search('תיאור|תאור|תכולה|שם המוצר|תחום|^PN$|BT|חוטים', h)]
            dsc = [i for i, h in enumerate(hdr) if re.search('תיאור|תאור|תכולה|שם המוצר|תחום', h)]
            pnc = [i for i, h in enumerate(hdr) if h == 'PN']
            pco = [i for i, h in enumerate(hdr) if is_price_hdr(h)]
            split_hdr = len(szc) > 1 and not all('קוטר' in hdr[i] for i in szc)  # одна колонка размера, разрезанная линией
            lab = ''
            if szc:
                lab = re.sub(r'[֐-׿״"׳*()]|(?<=[A-Za-z])/', ' ', ' '.join(hdr[i] for i in sorted(szc)).replace(' / ', ' '))
                lab = re.sub(r'\s+', ' ', re.sub(r'\bD d x', 'D x', re.sub(r'\bd d1 x', 'd x', re.sub(r'\s+', ' ', lab)))).strip()
            allreq = any(re.search('לקבלת|פנה לצוות|מחיר', x[2]) for x in t['left'] if is_price_hdr(x[1])) or any('לצוות' in n for n in notes) \
                or any(re.search('מחיר|לקבלת', x) for r in t['rows'] for i in pco for x in r['cells'].get(i, []))
            for r in t['rows']:
                sku, fl = r['sku'].strip(STRIP), []
                pi = r['sc'] - 1 if len(t['sc']) > 1 else pco[0]
                ptxt = ' '.join(r['cells'].get(pi, []))
                price = float(ptxt.replace(',', '')) if PRICE.match(ptxt) else None
                if price is None:
                    if 'בהזמנה' in ptxt:
                        fl += ['special_order', 'price_on_request']
                    else:
                        fl.append('price_on_request' if ptxt or allreq else 'price_missing')
                dtx = ' '.join(x for i in dsc for x in r['cells'].get(i, []))
                nm = (name + (' (' + extra[0] + ')' if extra else '') + (' - ' + dtx if dtx else '')).strip(' -')
                nm = nm.replace('QT(', 'QT)').lstrip('*')
                ty, ru = classify(nm, sec)
                cell = lambda i: ' '.join(r['cells'].get(i, []))
                if split_hdr or len(szc) <= 1:
                    size = ' '.join(cell(i) for i in sorted(szc)).strip()
                    size = re.sub(r'^x\s*', '', size)
                    o, ok = parse_size(lab, size.replace('מעבר גדול', '').strip(), ty)
                else:
                    size = ' | '.join(re.sub(r'\s+', ' ', re.sub('קוטר|/', '', hdr[i])).strip() + ' ' + cell(i) for i in sorted(szc, reverse=True) if cell(i))
                    o, ok, th = empty(), True, []
                    for i in sorted(szc, reverse=True):
                        m = re.match(r'^(\d+)-(\d+)$', cell(i))
                        if m:
                            o['dims']['d1_min'], o['dims']['d1_max'] = int(m.group(1)), int(m.group(2))
                        elif thr(norm_size(cell(i))):
                            th.append(thr(norm_size(cell(i))))
                    o['thread'] = ' x '.join(th) or None
                if '499404' in famtok:  # тройник с фланцевым отводом: дюймы - это фланец, не резьба
                    o['dims']['flange_inch'], o['thread'] = o['thread'], None
                if '4959X4' in famtok or '495903' in famtok or 'ברז פרפר' in nm:
                    if o['thread']:
                        o['dims']['flange_inch'], o['thread'] = o['thread'], None
                    elif o['d2'] and o['d2'] <= 16:
                        o['dims']['flange_inch'], o['d2'] = '%d"' % o['d2'], None
                if ty == 'flange' and o['d2'] and o['d2'] <= 40:  # "500 X 20" - дюймы без кавычек
                    o['dims']['flange_inch'], o['d2'] = '%d"' % o['d2'], None
                if year == 2026 and 'תותבים לריתוך רוכבים' in nm:  # стр.187: пять цен повторяются по кругу независимо от размера
                    fl.append('source_price_pattern_suspicious')
                if sku in SIZE_VS_SKU:
                    fl.append('size_disagrees_with_sku')
                if '498204' in famtok:
                    o['thread'] = '2"'
                if ty == 'saddle_thread' and not o['thread'] and o['d2'] and o['d2'] <= 6:
                    o['thread'], o['d2'] = '%d"' % o['d2'], None
                if re.match(r'^\d\d"$', o['thread'] or ''):  # 110x90" - опечатка прайса
                    o['thread'] = None
                    fl.append('size_odd_as_printed')
                if ty == 'adapter_thread' and not o['thread'] and 'size_odd_as_printed' not in fl:
                    fl.append('thread_size_not_stated')
                if '2929' in famtok and dtx:
                    m = re.search(r'(\d+)(?: / (\d+))?', dtx)
                    if m.group(2):
                        o['dims']['d1_min'], o['dims']['d1_max'] = sorted(map(int, m.groups()))
                    else:
                        o['d1'] = int(m.group(1))
                sdr = pn = None
                if ty != 'tool':
                    for src in (r['groups'][-1:] + [hdr[r['sc']], nm]):
                        m = re.search(r'SDR ?([\d.]+)', src)
                        if m and sdr is None:
                            sdr = num(m.group(1))
                    m = re.search(r'PN ?(\d+(?:\.\d+)?)(?![\d.]|/\d)', r['groups'][-1] if r['groups'] else '') or re.search(r'PN ?(\d+(?:\.\d+)?)(?![\d.]|/\d)', nm)
                    if m:
                        pn = num(m.group(1))
                if pnc:
                    v = cell(pnc[0])
                    if re.match(r'^\d+$', v):
                        pn = int(v)
                    elif v:
                        o['dims']['PN'], pn = v, None
                m = re.match(r'^29\d\d\.\S+PN(\d+)$', sku)
                if m:
                    pn = int(m.group(1))
                fam = next((f for f in famtok if sku.startswith(f)), famtok[0] if len(famtok) == 1 else None)
                if fam == sku or re.match(r'^P0\d{5}$', fam or ''):
                    fam = None
                if fam and not sku.startswith(fam) and any(sku.startswith(f) for u in T for h in u['heads'] for f in re.findall(r'[0-9A-Z]{6,}', h['red'])):
                    fl.append('sku_family_mismatch')
                m = re.search(r'(22\.5|180|90|60|45|30)°', nm)
                ang = num(m.group(1)) if m and re.match('elbow|tee|saddle', ty) else None
                if ty == 'tee' and o['d1'] and o['d2'] and o['d1'] != o['d2']:
                    ty, ru = 'tee_reducing', ru.replace('Тройник', 'Тройник переходной', 1)
                if ty == 'elbow_thread' and not o['thread'] and o['d2'] and 'הברגה' not in nm:
                    ty = 'elbow90' if ang == 90 else 'elbow_other'
                tk = None
                if o['thread'] and not re.search('חוץ/פנים', nm):
                    if re.search('(הברגה|תבריג) (פנימית|פנים)|הברגה, פנימית', nm):
                        tk = 'female'
                    elif re.search('(הברגה|תבריג) (חיצונית|חוץ)|חוץ/חוץ|זכר|45° חוץ', nm):
                        tk = 'male'
                    elif len(set(o['kinds'])) == 1:
                        tk = o['kinds'][0]
                if not ok:
                    fl.append('size_unparsed')
                if ty in ('saddle', 'repair', 'reducer') and o['d1'] and o['d2'] and o['d1'] < o['d2']:
                    fl.append('size_order_unclear')
                if ',' in sku:
                    fl.append('two_skus_one_price')
                elif sku.endswith('x') or ' ' in sku:
                    fl.append('sku_looks_odd')
                if '*' in size:
                    fl.append('asterisk_in_size')
                if ty == 'pipe':
                    fl.append('price_unit_not_stated')
                if inherited and not extra and not t['desc'] and len(small) == 0:
                    fl.append('heading_inherited')
                fl += note_flags(t, r)
                if 'price_on_request' in fl and 'price_missing' in fl:
                    fl.remove('price_missing')
                if 'price_on_request' in fl and price is not None:
                    fl = [x for x in fl if x != 'price_on_request']
                sysn = system_of(ty, nm, fam, sec, lab, sku)
                if ty == 'manifold':
                    ru = 'Коллектор водяной' + (' (комплект)' if sku.endswith('KIT') else ', деталь')
                if sec == 'galcon':
                    wires = ' '.join(x for i, h in enumerate(hdr) if 'חוטים' in h for x in r['cells'].get(i, []))
                    bt = sku.endswith('BT') or sku[3:5] in ('EB', '4B', '8B', '9B', 'FB', '1B', '2B') or sku in ('GAJF5I001P0', 'GAKTSPT01P0', 'GAKTSPL01P0')
                    if ty == 'irrigation_controller':
                        m, mm = re.search(r'(?:סדרת|בקר) (\d+)', nm), re.search(r'\b(DC\d+|AC\d+)\b', nm)
                        ru += (' серия ' + m.group(1) if m else '') + (' ' + mm.group(1) if mm else '') + (', Bluetooth' if bt else '')
                    if wires.isdigit():
                        o['dims']['wires'] = int(wires)
                    size = '' if size == '-' else size
                    o['thread'] = thr(norm_size(size)) if size else None
                o['dims'] = {k: v for k, v in o['dims'].items() if v is not None}
                recs.append(dict(
                    sku=sku, sku_alt=None, brand='Galcon' if sec == 'galcon' else 'Plasson', material=material_of(ty, nm, sec), system=sysn, type=ty,
                    family=fam, name_he=nm, name_ru=ru, size_raw=size, d1=o['d1'], d2=o['d2'], d3=o['d3'], thread=o['thread'], thread_kind=tk,
                    angle=ang, sdr=sdr, pn=pn, length_m=None, dims=o['dims'], pack_bag=None, pack_carton=None, weight_kg=None, price_ils=price, price_year=year,
                    price_vat=None, section=sect[2] + (' / ' + sub if sub else ''), file=os.path.basename(path), page=pno, flags=list(dict.fromkeys(fl))))
                a['rows'] += 1
                a['priced'] += price is not None
                if price is not None:
                    a['prices'][ptxt] -= 1
                a['sku_words'].pop(sku, None)
            a['left'] += t['left']
    return recs, audit, path


def dedupe(recs):
    """Один SKU = одна строка, если цена совпадает. При разных ценах остаются все варианты с флагом price_conflict."""
    g = {}
    for r in recs:
        g.setdefault(r['sku'], []).append(r)
    out, merged, conflicts = [], 0, {}
    for s, L in g.items():
        L = sorted(L, key=lambda r: r['type'] == 'manifold')  # «родная» таблица важнее строки в наборе коллектора
        pr = {r['price_ils'] for r in L if r['price_ils'] is not None}
        keep = []
        for r in L:
            if (r['price_ils'] is None and pr) or any(x['price_ils'] == r['price_ils'] for x in keep):
                merged += 1
            else:
                keep.append(r)
        pages = sorted({r['page'] for r in L})
        for k in keep:
            oth = [p for p in pages if p != k['page']]
            if oth:
                k['flags'].append('also_on_page:' + ','.join(map(str, oth)))
        if len(pr) > 1:
            conflicts[s] = [(r['page'], r['price_ils']) for r in keep]
            for k in keep:
                k['flags'].append('price_conflict:' + ';'.join('p%d=%.2f' % x for x in conflicts[s]))
        out += keep
    out.sort(key=lambda r: r['page'])
    return out, merged, conflicts


# размер напечатан не тот, что закодирован в самом SKU (опечатки прайса, найдены сверкой размер/SKU по всем строкам)
SIZE_VS_SKU = {'1011U0063040', '4927.207.0075065', '4927.208.0110100', '4959X4225150T'}
NOTES = {
    "files": {"2026": "Plasson Israel, מחירון 2026 (192 стр.)", "2025": "Plasson Israel, מחירון 2025 (172 стр.)"},
    "vat": {"stated": False, "note": "Ни в одном из двух прайсов нет слов מע\"מ / VAT: включён ли НДС, не указано. В записях price_vat = null. До расчётов уточнить у Plasson или по счёту."},
    "currency": {"value": "ILS", "source": "В шапке каждой таблицы: מחיר ב-₪", "pages_2026": "24-188"},
    "price_date": {"printed_2026": "только год «2026» на обложке (стр.1)", "pdf_created_2026": "2026-09-16 (метаданные файла)", "printed_2025": "только год «2025» (стр.1)", "pdf_created_2025": "2025-04-27 (метаданные файла)",
                   "validity_period": "не указан"},
    "discounts": {"stated": False, "note": "Скидки, условия оплаты, индексация и цена доставки не упомянуты. Похоже на каталожную (розничную) цену, но в файле это не сказано."},
    "terms": [
        {"list": 2026, "page": 192, "text_he": "החברה שומרת לעצמה את הזכויות לשנות את מפרטי המוצרים ללא הודעה מראש. ט.ל.ח", "ru": "Компания вправе менять характеристики без предупреждения; возможны опечатки."},
        {"list": 2025, "page": 172, "text_he": "החברה שומרת לעצמה את הזכויות לשנות את מפרטי המוצרים ללא הודעה מראש. ט.ל.ח", "ru": "То же."},
        {"list": 2026, "page": 72, "text_he": "מינימום כמות להזמנה", "ru": "Galcon, минимальный заказ: контроллеры 9000/11000 - 10 шт.; 7000 (3/4\" и 1\") - 10; DC 2/4/6 и AC 2/4 - 10; комплекты DC 2/4/6 и AC 4/6 - 5; клапаны 3/4\" и 1\" - 20; балконный набор - 5."},
        {"list": 2026, "page": 32, "text_he": "לקבלת המחירים ותנאי המכירה - נא לפנות למשרד המכירות", "ru": "056290xx (прокладки фланцев): цена в отделе продаж. Но на стр.162 у большинства этих SKU цена напечатана, взята она."},
        {"list": 2026, "page": 38, "text_he": "המחירים בטבלה הם לחצי אוגן", "ru": "07006 (фланец 125/160): цена за ПОЛОВИНУ фланца, на фланец нужно 2 шт. Флаг price_per_half_flange."},
        {"list": 2026, "page": 49, "text_he": "כל פריט יוזמן בנפרד", "ru": "Болты и гайки седёлок: каждая позиция заказывается отдельно."},
        {"list": 2026, "page": 118, "text_he": "נדרש זוג", "ru": "29010003, 29010020 (натяжители): нужна пара, цена за 1 шт. Флаг pair_required."},
        {"list": 2026, "page": 124, "text_he": "לפי הצעת מחיר", "ru": "Сварочные машины BW 800 PFS и BW 1000 PFS: без SKU и цены (*** / по запросу), в базу не внесены."},
        {"list": 2026, "page": 185, "text_he": "אינו במלאי, מוזמן לפי דרישה", "ru": "Не на складе, под заказ. Флаг not_in_stock_to_order."},
        {"list": 2026, "page": "183-185", "text_he": "קטרים 315-500 בהזמנה מיוחדת", "ru": "PP-RCT 315-500 мм: только спецзаказ."},
        {"list": 2026, "page": "130-140", "text_he": "בהזמנה מיוחדת", "ru": "Часть сегментных фитингов: спецзаказ, цена не напечатана."}],
    "price_unit": {"note": "Единица цены труб PP-RCT (2026 стр.176, 183; 2025 стр.156, 163) не указана: метр или хлыст. Флаг price_unit_not_stated. Остальное - за штуку (по смыслу, в файле прямо не сказано)."},
    "price_change_2025_2026": "По 5000+ общим SKU медиана 2026/2025 = 1.09; у ~88% позиций рост ровно 9%.",
    "flags_legend": {"price_on_request": "цена не напечатана, по запросу", "price_conflict:...": "один SKU напечатан с разными ценами, сохранены обе записи", "price_vs_2025:+NN%": "сдвиг цены к 2025 больше 40%, проверить",
                     "sku_family_mismatch": "SKU принадлежит семье соседней таблицы, вероятная опечатка прайса", "also_on_page:N": "тот же SKU и цена (или без цены) ещё и на стр. N", "until_stock_ends": "до исчерпания склада",
                     "renamed_in_2026:SKU": "вероятный преемник SKU в прайсе 2026 (тот же код + E/N)", "size_disagrees_with_sku": "напечатанный размер не совпадает с кодом SKU, вероятная опечатка", "two_skus_one_price": "одна цена за комплект из двух SKU", "price_per_half_flange": "цена за половину фланца", "source_price_pattern_suspicious": "цены в самом прайсе (стр.187) повторяются по кругу независимо от размера, вероятен сдвиг у издателя", "asterisk_unexplained": "звёздочка у SKU без сноски"},
}


def main():
    check = '--check' in sys.argv
    R = {}
    for y in (2026, 2025):
        recs, audit, path = build(y)
        uniq, merged, conf = dedupe(recs)
        R[y] = dict(recs=recs, uniq=uniq, audit=audit, conf=conf)
        print(f'== {y}: строк {len(recs)}, записей {len(uniq)}, слито дублей {merged}, конфликтов цены {len(conf)}, без цены {sum(r["price_ils"] is None for r in uniq)}')
        for s, v in conf.items():
            print('   конфликт', s, v)
        for p, a in audit.items():
            lost = {k: v for k, v in a['prices'].items() if v}
            junk = [x for x in a['left'] if x[2] not in ('-', '***')]
            if lost or junk or (a['sku_words'] and a['price_words']):
                print(f'   стр.{p}: чисел вида цены {a["price_words"]}, строк {a["rows"]}, с ценой {a["priced"]}; не использовано: {lost} {junk[:4]}; sku-подобные вне строк: {list(a["sku_words"])[:8]}')
    p25 = {r['sku']: r['price_ils'] for r in R[2025]['uniq']}
    n = 0
    for r in R[2026]['uniq']:
        a, b = r['price_ils'], p25.get(r['sku'])
        if a and b:
            n += 1
            if not .6 <= a / b <= 1.4:
                r['flags'].append('price_vs_2025:%+d%%' % round((a / b - 1) * 100))
    idx = {r['sku']: r for r in R[2026]['uniq']}
    for s, r in idx.items():  # SDR17 намного дороже SDR11 того же размера - вероятная опечатка самого прайса
        q = idx.get('46' + s[2:]) if s.startswith('49') and len(s) >= 9 else None
        if q and r['price_ils'] and q['price_ils'] and q['price_ils'] > 1.5 * r['price_ils']:
            for z in (r, q):
                z['flags'].append('sdr17_dearer_than_sdr11_as_printed')
    only25 = [r for r in R[2025]['uniq'] if r['sku'] not in idx]
    for r in only25:  # новое обозначение того же изделия: суффикс E / N
        new = [r['sku'] + x for x in 'EN' if r['sku'] + x in idx]
        if new:
            r['flags'].append('renamed_in_2026:' + new[0])
    print('сравнено с 2025:', n, '; только в 2025:', len(only25))
    if not check:
        for name, L in (('plasson_prices.jsonl', R[2026]['uniq']), ('plasson_2025_only.jsonl', only25)):
            with open(os.path.join(HERE, name), 'w', encoding='utf8', newline='\n') as f:
                f.writelines(json.dumps(r, ensure_ascii=False) + '\n' for r in L)
        with open(os.path.join(HERE, 'plasson_price_notes.json'), 'w', encoding='utf8', newline='\n') as f:
            json.dump(NOTES, f, ensure_ascii=False, indent=1)
    return R, only25


if __name__ == '__main__':
    main()
