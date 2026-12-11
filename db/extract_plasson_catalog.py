# -*- coding: utf-8 -*-
"""Каталог Plasson United-Catalog-FS-2026-27 -> plasson_catalog.jsonl + plasson_tables.json
Запуск: python -I -X utf8 extract_plasson_catalog.py [папка_вывода] [-v]   (нужен только pymupdf)"""
import sys,json
import pymupdf,glob,re
from collections import Counter,defaultdict
CAT=glob.glob('E:/.IDEAS/plason_pdfs/*United-Catalog*')[0]
def grey(c): return c and max(c)-min(c)<.035 and .38<c[0]<.9
def prim(pg):
    H,V,T=[],[],[]
    for g in pg.get_drawings():
        if g['type']=='f': continue
        r=g['rect'];c=g.get('color')
        v=r.width<1.5 and r.height>4; h=r.height<1.5 and r.width>4
        if grey(c):
            if v: V.append((r.x0,r.y0,r.y1))
            elif h: H.append((r.x0,r.x1,r.y0))
        if c and h and ((abs(c[0]-.25)<.02 and max(c)<.28) or abs(c[0]-.45)<.006): T.append((r.x0,r.x1,r.y0))
    return H,V,T
HEB='\u0590-\u05ff'
def isheb(s): return bool(re.search(f'[{HEB}]',s))
def clean(s):
    s=re.sub(f'([{HEB}]) ?(["״”\']{{1,2}}) ([{HEB}])(?![{HEB}]*["״])',lambda m:m[1]+m[2]+m[3],s)
    s=re.sub(f"([{HEB}]) (['׳]) ?([{HEB}])",r"\1\2\3",s)
    d=0;bad=False
    for ch in s:
        if ch=='(':d+=1
        elif ch==')':
            d-=1
            if d<0: bad=True;break
    if bad and s.count('(')==s.count(')'): 
        t=s.translate(str.maketrans('()',')('))
        s=t
    s=re.sub(r'\( +','(',s);s=re.sub(r' +\)',')',s);s=re.sub(r' +',' ',s)
    s=re.sub(f'([{HEB}]) / ([{HEB}])',r'\1/\2',s)
    return s.strip()
def lines_of(ws):
    ws=sorted(ws,key=lambda w:(w[1]+w[3])/2);L=[]
    for w in ws:
        cy=(w[1]+w[3])/2
        if L:
            p=L[-1];pc=sum((q[1]+q[3])/2 for q in p)/len(p)
            if abs(cy-pc)<max(3,(w[3]-w[1])*.45): p.append(w);continue
        L.append([w])
    return L
def rtl(words):
    out=[]
    for l in lines_of(words):
        l=sorted(l,key=lambda w:-w[0])
        if not any(isheb(w[4]) for w in l): out.append(' '.join(w[4] for w in reversed(l))); continue
        res=[];run=[]
        for w in l:
            t=w[4]
            if not isheb(t) and re.search(r'[0-9A-Za-z]',t): run.append(t)
            elif run and re.fullmatch(r'[-–xX/+&.,"”״\']+',t): run.append(t)
            else:
                tail=[]
                while run and re.fullmatch(r'[-–/+&.,״]+',run[-1]): tail.insert(0,run.pop())
                res+=run[::-1]+tail;run=[];res.append(t)
        tail=[]
        while run and re.fullmatch(r'[-–/+&.,״]+',run[-1]): tail.insert(0,run.pop())
        res+=run[::-1]+tail
        out.append(' '.join(res))
    return clean(' '.join(out))
def anchors(W):
    a=[]
    for l in lines_of(W):
        l=sorted(l,key=lambda w:-w[0])
        for i,w in enumerate(l):
            if re.fullmatch('מק["״”\']{1,2}ט',w[4]): a.append(w[:5])
            elif w[4]=='מק' and i+2<len(l) and l[i+2][4]=='ט' and w[0]-l[i+2][0]<20:
                z=l[i+2];a.append((z[0],w[1],w[2],w[3],'מק"ט'))
    return a
def chain(H,y,cx):
    seg=sorted(h for h in H if abs(h[2]-y)<1.3);cur=None
    for h in seg:
        if cur and h[0]-cur[1]<5: cur[1]=max(cur[1],h[1])
        else:
            if cur and cur[0]-1<=cx<=cur[1]+1: return cur
            cur=[h[0],h[1]]
    return cur if cur and cur[0]-1<=cx<=cur[1]+1 else None
def split_words(pg,W,tabs):
    chars=None;res=list(W);done=[]
    for t in tabs:
        for w in W:
            cy=(w[1]+w[3])/2
            if not(t['bot']<cy<t['end'] and w[0]>t['x0']-3 and w[2]<t['x1']+3) or isheb(w[4]) or len(w[4])<2: continue
            xs=[x for x in t['cols'][1:-1] if w[0]+3<x<w[2]-3]
            if not xs or w in done: continue
            if chars is None:
                chars=[(c['bbox'],c['c']) for b in pg.get_text('rawdict')['blocks'] for l in b.get('lines',[]) for sp in l['spans'] for c in sp['chars']]
            cs=sorted([(b,c) for b,c in chars if abs((b[1]+b[3])/2-cy)<2.5 and w[0]-.5<=(b[0]+b[2])/2<=w[2]+.5 and c.strip()],key=lambda q:q[0][0])
            done.append(w);res.remove(w);ed=[-1]+xs+[9999]
            for a,b in zip(ed,ed[1:]):
                g=[q for q in cs if a<=(q[0][0]+q[0][2])/2<b]
                if g: res.append((g[0][0][0],w[1],g[-1][0][2],w[3],''.join(q[1] for q in g)))
    return res,done
def tables(pg,W=None):
    H,V,T=prim(pg);W=W or pg.get_text('words')
    out=[];errs=[]
    for a in sorted(anchors(W),key=lambda w:(w[1],-w[0])):
        cx,cy=(a[0]+a[2])/2,(a[1]+a[3])/2
        if any(b['x0']<=cx<=b['x1'] and b['top']<=cy<=b['bot'] for b in out): continue
        hv=[v for v in V if v[1]-1<cy<v[2]+1 and v[2]-v[1]<60]
        tops=[h[2] for h in H if h[0]-1<=cx<=h[1]+1 and 0<cy-h[2]<45]
        bots=[h[2] for h in H if h[0]-1<=cx<=h[1]+1 and 0<h[2]-cy<45]
        near=sorted(hv,key=lambda v:abs(v[0]-cx))[:1]
        if not (tops and bots) and (not near or abs(near[0][0]-cx)>170): errs.append(a);continue
        top=max(tops) if tops else near[0][1]; bot=min(bots) if bots else near[0][2]
        es=[e for e in (chain(H,top,cx),chain(H,bot,cx)) if e]
        if not es: errs.append(a);continue
        out.append(dict(top=top,bot=bot,x0=min(e[0] for e in es),x1=max(e[1] for e in es)))
    GG=[t for t in out]
    for t in out:
        x0,x1,top,bot=t['x0'],t['x1'],t['top'],t['bot']
        lim=min([o['top'] for o in out if o['top']>bot and o['x0']<x1-5 and o['x1']>x0+5]+[q[2]-20 for q in T if q[2]>bot+5 and q[0]<x1 and q[1]>x0]+[pg.rect.height-35])
        vs=[v for v in V if x0+3<v[0]<x1-3 and v[1]>=bot-2 and v[2]<=lim+3]
        hv=[v for v in V if x0+3<v[0]<x1-3 and v[1]<(top+bot)/2<v[2]]
        ms=[]
        for b in sorted(set((round(v[1],1),round(v[2],1)) for v in vs)):
            if ms and abs(b[0]-ms[-1][0])<3: ms[-1]=(min(ms[-1][0],b[0]),max(ms[-1][1],b[1]))
            else: ms.append(b)
        y=bot;rows=[]
        for b in ms:
            if b[0]-y>30: break
            rows.append(b);y=b[1]
        t['rows']=rows;t['end']=y;t['lim']=lim
        cols=[]
        for x in sorted([v[0] for v in vs if v[2]<=y+1]+[v[0] for v in hv]):
            if not cols or x-cols[-1]>2.5: cols.append(x)
        keep=[]
        for x in cols:
            hl=any(abs(v[0]-x)<2.5 for v in hv)
            n=sum(1 for r in rows if any(abs(v[0]-x)<2.5 and v[1]<(r[0]+r[1])/2<v[2] for v in vs))
            if hl or n==len(rows): keep.append(x)
        t['cols']=[x0]+keep+[x1]
        C=list(zip(t['cols'],t['cols'][1:]))
        inx=lambda w,a,b:a<=(w[0]+w[2])/2<b
        hw=[w for w in W if top-1<=(w[1]+w[3])/2<=bot+1]
        hdr=[rtl([w for w in hw if inx(w,a,b)]) for a,b in C]
        # upper header band (e.g. SDR11 / SDR17)
        up=[]
        ups=[h for h in H if 8<top-h[2]<32 and h[0]<x1 and h[1]>x0]
        for a,b in C:
            m=(a+b)/2;c=[h for h in ups if h[0]-1<=m<=h[1]+1]
            if c:
                yy=max(h[2] for h in c); cc=min(c,key=lambda h:h[1]-h[0])
                seg=chain([h for h in H],yy,m) if False else cc
                up.append(rtl([w for w in W if yy-1<(w[1]+w[3])/2<top and seg[0]-2<=(w[0]+w[2])/2<=seg[1]+2]))
            else: up.append('')
        t['hdr']=hdr;t['up']=up;t['C']=C
        tl=[q for q in T if q[2]<top+1 and q[0]<x1 and q[1]>x0]
        ty=max((q[2] for q in tl),default=None)
        t['title']=t['code']=None;t['ty']=ty
        if ty:
            m=(x0+x1)/2
            e=chain(T,ty,m) or [x0-10,x1+10]
            share=[o for o in out if o is not t and abs(o['top']-top)<3 and e[0]-5<(o['x0']+o['x1'])/2<e[1]+5]
            a,b=(x0-8,x1+8) if share and not up[0] else (e[0]-12,e[1]+12)
            tw=[w for w in W if ty-30<(w[1]+w[3])/2<ty+1 and a<(w[0]+w[2])/2<b and 'חדש' not in w[4] and w[4]!='!']
            hb=[w for w in tw if isheb(w[4])]
            if hb:
                mn=min(w[0] for w in hb)
                # code words: left of leftmost hebrew with gap
                cw=sorted([w for w in tw if w[2]<=mn+1],key=lambda w:w[0])
                code=[];prev=None
                for w in cw:
                    if prev is not None and w[0]-prev>9: break
                    if not re.search(r'\d',w[4]) and w[4]!='/' : break
                    code.append(w);prev=w[2]
                # adjacency to hebrew
                if code and not re.match(r'[0-9V]',code[0][4]): code=[]
                if code and mn-code[-1][2]<4 and len(cw)==len(code) : pass
                t['code']=' '.join(w[4] for w in code) or None
                t['title']=rtl([w for w in tw if w not in code])
            else: t['title']=rtl(tw)
    W,_=split_words(pg,W,out)
    return out,errs,W,H,V,T

# ======================= 2. Разбор строк в записи SCHEMA.md =======================
SKU_HDR=re.compile('מק ?["״”\'] ?ט')
def sec(p):
    R=[(1,13,'אביזרים מכניים','מפרט טכני'),(14,27,'אביזרים מכניים','תוכן עניינים'),(28,51,'אביזרים מכניים','סדרה 7 שחורים'),(52,57,'אביזרים מכניים','אביזרים מודולריים'),(58,60,'אביזרים מכניים','מחברי 160 מ"מ'),(61,65,'אביזרים מכניים','חלקי חילוף סדרה 7 שחורים'),(66,67,'אביזרים מכניים','חלקי חילוף לאביזרי אקספרס פלוס'),(68,69,'אביזרים מכניים','סעפת פלסאון לחיסכון'),(70,75,'אביזרים מכניים','אביזרי תבריג PP (סדרה 5)'),(76,82,'אביזרים מכניים','ברזים ושסתומים'),(83,92,'אביזרים מכניים','רוכבים'),(93,95,'אביזרים מכניים','כלי עזר ואביזרים מיוחדים'),(96,101,'אביזרים מכניים','מחבר יציאה ממיכל'),(102,103,'אביזרים מכניים','ווסת לחץ לשימוש כללי'),(104,118,'אביזרים מכניים','אביזרי סילבר'),(119,121,'אביזרים מכניים','מחברי PLASSCOM'),(122,125,'אביזרים מכניים','אביזרים חומים M16'),(126,146,'אביזרים מכניים','סדרה 1'),(147,155,'סעפות / מניפולדים לחקלאות',''),(156,184,'גלקון בקרי גינון',''),(185,226,'תשתיות ותעשיה','אביזרים EF'),(227,242,'תשתיות ותעשיה','אביזרי מעבר לתבריג'),(243,249,'תשתיות ותעשיה','אביזרי ספיגוט'),(250,253,'תשתיות ותעשיה','אוגנים'),(254,256,'תשתיות ותעשיה','אוגן מעבר ארוך SF קומפלט'),(257,265,'תשתיות ותעשיה','ציוד התקנה'),(266,271,'תשתיות ותעשיה','אביזרי PE לריתוך פנים (BW)'),(272,273,'תשתיות ותעשיה','ציוד לריתוך פנים (BW)'),(274,278,'תשתיות ותעשיה','אביזרים וציוד לביוב'),(279,312,'אביזרים מיוחדים לתשתיות ותעשיה','אביזרי סיגמנטים'),(313,343,'אביזרים וברזים U-PVC','אביזרים'),(344,347,'אביזרים וברזים U-PVC','חלקי חילוף - אביזרים'),(348,356,'אביזרים וברזים U-PVC','ברזים ושסתומים'),(357,360,'אביזרים וברזים U-PVC','חלקי חילוף ברזים'),(361,364,'אביזרים וברזים U-PVC','דבקים')]
    for a,b,m,s in R:
        if a<=p<=b: return m+(' / '+s if s else '')
def num(s):
    s=(s or '').strip()
    if re.fullmatch(r'-?\d{1,3}(,\d{3})+',s): s=s.replace(',','')
    elif re.fullmatch(r'\d+,\d+',s): s=s.replace(',','.')
    if re.fullmatch(r'-?\d+(\.\d+)?',s):
        f=float(s); return int(f) if f==int(f) else f
    return None
DASH=re.compile(r'^[-–—]+$')
INCH='["”“″״]'
def has(t,*a): return any(x in t for x in a)
def parse_size(raw,hdr,page):
    """-> diam list, thread list, range or None, unparsed flag"""
    s=re.sub(r'\((חרוט|\d+|\d+[”"])\)',' ',raw)
    s=re.sub('[א-ת][א-ת"״\']*',' ',s)
    s=re.sub(r"''",'"',s)
    s=s.replace('11⁄4','1.1/4').replace('⁄','/')
    for a,b in (('¼','1/4'),('½','1/2'),('¾','3/4')): s=re.sub(r'(?<=\d)'+a,'.'+b,s).replace(a,b)
    s=re.sub(r'ISO/DIN|ASA ?150|PN ?\d+|\(ZL\)|cable|[*!]',' ',s);s=re.sub(r'\s-\s*$','',s).strip()
    if page in(358,359): s=re.sub(r'\(.*?\)','',s).strip()
    seps=r'\s*[xX×]\s*'
    toks=[t.strip() for t in re.split(seps,s) if t.strip()]
    if len(toks)==1 and re.fullmatch(r'\d+ ?- ?\S+',toks[0]) and (page==216 or 292<=page<=297 or page in(68,69,234,235,353)):
        toks=[t.strip() for t in toks[0].split('-',1)]
        if page in(68,69): toks=[re.sub('^ ','',q) for q in toks]
    elif len(toks)==1 and page in(347,358,359) and re.fullmatch('[0-9]+ ?- ?[0-9][0-9./]*'+INCH,toks[0]): toks=toks[0].split('-',1)
    elif len(toks)==1 and re.search(INCH+r'\s*-\s*\d',toks[0]): toks=[t.strip() for t in toks[0].split('-',1)]
    d=[];th=[];rng=None;bad=False
    for i,t in enumerate(toks):
        t=re.sub(r'^(E|PL|B|V|EFV)\s*(?=\d)','',t)
        t=re.sub(r'\s*\((D/Z)\)','',t).strip()
        m=re.fullmatch(r'(\d+(?:\.\d+/\d+)?(?:\.\d+)?(?:/\d+)?)\s*'+INCH+r'?\s*(BS)?',t)
        isin=bool(re.search(INCH,t)) or bool(re.fullmatch(r'\d(\.\d)?/\d',t))
        if re.fullmatch(r'\d+\s*[-/]\s*\d+',t) and not isin:
            a,b=[int(q) for q in re.split(r'\s*[-/]\s*',t)]
            if a>=10 and b>=10: rng=(min(a,b),max(a,b));d.append(max(a,b));continue
        if isin:
            m2=re.search(r'(\d+(?:\.\d+)?(?:/\d+)?)',t)
            if m2: th.append(m2[1]+'"');continue
        n=num(t)
        if n is not None:
            if (n<12 or page in(218,251,252) and n<100) and d and len(toks)>1: th.append(str(n)+'"');continue
            if n>0: d.append(n);continue
        bad=True
    return d,th,rng,bad
def base_type(t,hdr_size,page,thr):
    """t = ивритский заголовок"""
    if 257<=page<=264 or page in (272,): return 'tool'
    if page==94: return 'other' if 'טפלון' in t else 'tool'
    if page in (99,): return 'tool'
    if t.startswith('ברז כדורי'): return 'valve_ball'
    if page==143 and has(t,'מפתח','מחדד'): return 'tool'
    if page==276 and 'מכלול' in t: return 'tool'
    if has(t,'זוג רגלים'): return 'clamp_support'
    if 148<=page<=154 and 'יציאות' in t: return 'manifold'
    if t.startswith('טי מאוגן'): return 'tee'
    if has(t,'סעפת','מניפולד','חליל','דישון','רגל גמל'): return 'manifold'
    if has(t,'זוג רגלים'): return 'clamp_support'
    if re.match('(סט )?(אטם|אטמי|גומי)',t): return 'gasket'
    if has(t,'ברגים','תותב','טבעת לבנה','טבעת לאביזר','טבעת CPVC','טבעת צהובה','טבעת חצויה','טבעת אחיזה','טבעת נירוסטה לחיזוק','דיסקית','צוואר','ידית','צוארון','מוט מגולוון','קיט','סט מתאם','חבק למפעיל') : return 'spare_part'
    if t.startswith('אום') : return 'spare_part'
    if has(t,'צוואר','כדור לברז','כוש','גוף לברז','קפיץ מצופה/'): return 'spare_part'
    if has(t,'מתאם אוגן','מחבר אוגן','אוגן מעבר','מעבר אוגן'): return 'flange_adapter'
    if t.startswith('אוגן') : return 'flange'
    if 'רוכב' in t:
        if 'תיקון' in t: return 'repair'
        return 'saddle_thread' if (thr or 'הברגה' in t or 'תבריג' in t) and 'מאוגן' not in t else 'saddle'
    if 'PLASSADDLE' in t: return 'saddle_thread'
    if re.search('אל ?- ?חוזר',t) and 'רקורד' not in t: return 'valve_check'
    if 'לשסתום אוויר' not in t and 'ברז גן' not in t and not t.startswith('הסתעפות'):
        if 'ברז' in t: return 'valve_ball' if 'כדורי' in t else 'valve_other'
        if 'שסתום' in t: return 'valve_other'
    if has(t,'ווסת','גז סטופ'): return 'valve_other'
    if t.startswith('* הסתעפות'): return 'tee'
    if 'צלב' in t: return 'cross'
    if has(t,'זקף') and 'דו כיווני' not in t: return 'adapter_thread'
    if 'דו כיווני עם זקף' in t: return 'tee_thread'
    if has(t,'הסתעפות','מפחת Y') or t.startswith('מסעף'):
        if 'מאוגן' in t: return 'tee'
        if thr: return 'tee_thread'
        return 'tee_reducing' if has(t,'מעבר','מגדיל','מפחת') else 'tee'
    if has(t,'זוית','זווית','קשת'):
        if thr or 'הברגה' in t: return 'elbow_thread'
        if '22.5' in t or '180' in t or 'כדורית' in t or re.search('(30|60)[º°]',t): return 'elbow_other'
        return 'elbow45' if re.search('45',t) else 'elbow90'
    if has(t,'פקק','כובע','לקצה צינור','קצה קו','קצה צינור'): return 'cap'
    if has(t,'ערכת הפחתת','מצמד מעבר -') and not thr: return 'reducer'
    if has(t,'ערכת הפחתת','בושינג'): return 'reducer'
    if has(t,'אביזר תיקון','מחבר תיקון'): return 'repair'
    if 'רקורד' in t: return 'union'
    if 'חבק לצינור' in t: return 'clamp_support'
    if 'יציאה ממיכל' in t: return 'adapter_thread'
    if 'ניפל' in t: return 'adapter_thread'
    if 'חוץ/פנים' in t: return 'reducer' if 'מעבר' in t else 'adapter_thread'
    if has(t,'עיגון','שוחת','פריימר') or t.startswith('דבק'): return 'other'
    if 'מופה' in t:
        if 'מעבר' in t: return 'reducer'
        return 'coupling' if not (thr and 'הדבקה' in t) else 'adapter_thread'
    if 'לצינור מתכת' in t or 'צינור מתכת מצופה לריתוך' in t: return 'coupling' if 'לריתוך' in t else 'adapter_thread'
    if thr and has(t,'הברגה','תבריג','מצמד','מתאם','מחבר','מעבר'): return 'adapter_thread'
    if has(t,'מעבר'):
        if 'מתכת' in t or 'נחושת' in t: return 'coupling'
        return 'reducer'
    if has(t,'מצמד','דו כיווני','מתאם','מחבר'): return 'coupling'
    return 'other'
def sysmat(t,sku,code,page,typ,d,th):
    mat='PP';S='mechanical';fl=[]
    if page<=155 or page in range(1,156):
        if 70<=page<=75: S='thread'
        elif 76<=page<=81: S='mechanical' if d else 'thread'
        elif typ in('spare_part','gasket','tool'): S='none'
        elif page in(98,99,100,102): S='thread'
        elif th and not d and typ!='flange': S='thread'
        elif typ=='flange': S='flange';mat='metal'
        if page==143 and 'אלומיניום' in t: mat='metal'
        if typ=='gasket': mat='other'
        if has(t,'נירוסטה לחיזוק','דיסקית נירוסטה','ברגים'): mat='metal'
        if 'CPVC' in t: mat='other'
        if typ=='tool': mat='other'
        if 'טפלון' in t: mat='other';S='none'
        if 148<=page<=154:
            S='flange' if has(t,'אוגן','מאוגנ') else 'thread'
            mat='PP' if page in(152,153) or sku.endswith('PP') else 'PE'
            if typ=='clamp_support': S='none'
        if page==102: mat='PP'
        return S,mat,fl
    if page<=184: return 'none','other',fl
    if page<=312:
        mat='PE'
        if 257<=page<=264 or page==272 or typ=='tool': return 'none','other',fl
        if typ=='flange':
            return 'flange','metal',fl
        if 266<=page<=271 or 288<=page<=310:
            if page>=288: fl.append('spigot_bw_or_ef_coupler')
            return 'BW',mat,fl
        if page==212: return ('none' if sku.startswith('29') else 'EF'),('other' if sku.startswith('29') else 'PE'),fl
        if page==254: fl.append('spigot_bw_or_ef_coupler');return 'BW',mat,fl
        if sku.startswith('37'): return 'other',mat,fl
        if sku.startswith('300860'): return 'none','metal',fl
        if re.match(r'(4927|2916|VA4928|436|4362)',sku) or re.match(r'\d{4}[0-9A-Z]7',sku):
            fl.append('spigot_bw_or_ef_coupler');return 'BW',mat,fl
        if sku=='4701V4160' : return 'EF',mat,fl
        return 'EF',mat,fl
    mat='PVC'
    if typ in('gasket','spare_part'):
        return 'none',('other' if typ=='gasket' or 'אטמים' in t or 'PE' in t else 'PVC'),fl
    if page==361: return 'solvent','other',fl
    if 'הדבקה' in t: S='solvent'
    elif 'הברגה' in t: S='thread'
    elif 'פרפר' in t: S='flange'
    elif typ=='flange': S='flange'
    elif typ=='clamp_support': S='none'
    elif page==356 and typ=='valve_check': S='flange';fl.append('system_uncertain')
    elif '11379' in sku: S='mechanical'
    elif '11148' in sku: S='BW';fl.append('spigot_bw_or_ef_coupler')
    elif '053602' in sku: S='thread'
    else: S='other'
    return S,mat,fl

# ---------------- русские названия ----------------
RU=[('מפתח לאוגן','Ключ для фланца Quick Twist'),('^קוטר 110 מ"מ','Манифольд PP'),('מוט מגולוון','Шток телескопический для шарового крана'),('זוג רגלים','Пара опор для манифольда'),
('סעפת.*קומפלט','Коллектор водомерный в сборе'),('סעפת מים','Узел водомерного коллектора (состав)'),
('אוגן מתכוונן|מתאם אוגן מתכוונן','Фланец регулируемый (поворотный) Quick Twist'),('מפתח לאוגן','Ключ для фланца Quick Twist'),
('מניפולד חליל','Манифольд-гребёнка («флейта»)'),('מניפולד','Манифольд'),('קטע דישון','Вставка для внесения удобрений, фланцевая'),('רגל גמל','Отвод «верблюжья нога», фланцевый'),('זוג רגלים','Пара опор для манифольда'),('טי מאוגן','Тройник фланцевый'),('זוית מאוגנת','Угол фланцевый'),
('^רקורד הברגה|^רקורד - |מתאם רקורד','Американка (разъёмное соединение)'),
('אום לרקורד','Гайка для американки'),('תותב הדבקה לרקורד','Втулка клеевая для американки'),('תותב הברגה לרקורד','Втулка резьбовая для американки'),('צוארון','Воротник (буртик) для американки'),('גומיה לרקורד','Кольцо резиновое для американки'),
('רקורד זוית|זוית רקורד','Угол-американка (разъёмный)'),('רקורד למד מים','Сгон (американка) для водомера'),('רקורד דו','Муфта-американка (разъёмная)'),('קיט לרקורד','Комплект для разъёмного соединения'),('רקורד PE','Американка ПЭ-латунь/металл'),('מעבר רקורד','Переход-американка ПЭ'),('זקף רקורד','Стояк-американка (ниппель)'),('רקורד לצינור גמיש','Американка для шланга'),
('^ברז כדורי','Кран шаровой'),('ברז 1/4','Кран четвертьоборотный'),('ברז קו','Кран линейный'),('ברז פרפר','Затвор дисковый (бабочка)'),('הסתעפות.*אל ?- ?חוזר','Тройник с обратным клапаном'),
('סט גומיות|סט אטמים','Комплект уплотнений'),('גומיה לברז','Уплотнение для крана'),('צוואר','Горловина (патрубок) для крана'),('ידית','Ручка для крана'),('אום לברז','Гайка для крана'),('כדור לברז','Шар для крана'),('תותב פנימי','Втулка внутренняя для крана'),('כוש','Шток крана'),('גוף לברז','Корпус крана'),('קפיץ מצופה/','Пружина'),('חבק למפעיל','Хомут для привода + болты'),('סט מתאם מפעיל','Комплект адаптера привода для крана'),('מוט מגולוון','Шток телескопический для шарового крана'),
('שסתום לחיבור מהיר','Клапан быстрого подключения'),('זקף עם סגר','Стояк с затвором для быстрого подключения'),('שסתום אלכסוני','Клапан косой (вентиль)'),('אל ?- ?חוזר','Обратный клапан'),('ווסת','Регулятор давления'),('גז סטופ','Газ-стоп (предохранительный клапан)'),
('אטם שטוח|גומיה שטוחה','Прокладка фланцевая плоская'),('אטם מעבר לכבלים','Уплотнение кабельного ввода'),('אטם|אטמ','Уплотнение'),('טבעת נירוסטה לחיזוק','Кольцо усиления нерж. для внутр. резьбы'),('דיסקית נירוסטה','Шайба нерж. для жёстких труб'),('^טבעת','Кольцо для фитинга'),('תותב PE','Втулка-спигот ПЭ для ПВХ-крана'),('תותב','Втулка для фитинга'),('אום למתאם','Гайка для резьбового адаптера'),('אום למחבר יציאה','Гайка для выхода из бака'),('אום לבורג','Гайка для болта седла'),('בורג','Болт для седла'),('^אום','Гайка для фитинга'),('קיט מתאם','Комплект адаптера под трубу ПВХ'),
('מתאם אוגן כולל','Фланцевый адаптер с металлическим фланцем'),('מחבר אוגן','Фланцевое соединение с металлическим фланцем'),('אוגן מעבר ארוך SF','Фланцевый переход SF в сборе (с фланцем)'),('מתאם אוגן|מעבר אוגן','Бурт под фланец'),('אוגן עיוור','Фланец глухой'),('אוגן חופשי','Фланец свободный'),('אוגן קבוע','Фланец неподвижный'),('אוגן פרופיל','Фланец U-профиль, покрытый ПП'),('אוגן מצופה','Фланец покрытый'),('(?<!מ)אוגן','Фланец металлический'),
('רוכב תיקון','Седло ремонтное'),('רוכב דקר','Седло с врезкой под давлением'),('רוכב כפול','Седло двойное'),('רוכב ביוב','Седло канализационное'),('רוכב מסעף','Седло-отвод'),('רוכב אוניברסלי','Седло универсальное'),('רוכב הדבקה','Седло клеевое'),('רוכב מעבר','Седло с резьбовым отводом'),('רוכב|PLASSADDLE','Седло (врезка)'),
('דו כיווני עם זקף','Муфта-тройник с резьбовым отводом'),('הסתעפות לשסתום','Тройник под воздушный клапан'),('הסתעפות.*למסנן','Тройник под фильтр'),('הסתעפות צד','Тройник боковой'),('הסתעפות מעבר 2','Тройник переходной с 2 отводами'),('הסתעפות מעבר|הסתעפות 90. מעבר|הסתעפות T','Тройник переходной'),('צלב','Крестовина'),('מפחת Y','Y-разветвитель'),('הסתעפות|מסעף','Тройник'),
('זוית לקיר','Угол настенный'),('זוית “ סטריט','Угол резьбовой «street»'),('זו?וית ביוב','Угол канализационный шаровой'),('זו?וית כדורית','Угол шаровой (поворотный)'),('קשת','Отвод плавный'),('זו?וית','Угол'),
('אביזר קצה צינור עם|לקצה צינור|פקק|כובע|קצה קו','Заглушка'),('ערכת הפחתת','Комплект редукции диаметра'),('אביזר תיקון|מחבר תיקון','Муфта ремонтная'),
('מצמד מתאם לצינור נחושת|מתאם לצינור נחושת','Муфта-адаптер на медную трубу'),('מצמד מתאם לצינור PVC','Муфта-адаптер на трубу ПВХ'),('מתאם לצינור מתכת','Адаптер на оцинкованную трубу'),('מצמד מתאם','Муфта-адаптер на медную трубу'),('מחבר אוניברסלי','Муфта универсальная'),
('מתאם מודולא?רי','Адаптер модульный'),('מתאם תבריג','Адаптер резьбовой'),('מתאם זכר','Адаптер ПВХ'),('מתאם שוחת','Адаптер для бетонного колодца'),('מתאם כדורי','Адаптер шаровой ПЭ-ПВХ'),('מתאם PVC','Адаптер ПВХ-ПЭ'),('מחבר יציאה','Выход из бака (бочковый ввод)'),('מחבר ריתוך לעיגון','Фиксатор осевой приварной Flex Restraint'),('מעבר עיגון','Проход-анкер через стену'),('מחבר צינור גמיש','Штуцер для шланга'),('חבק לצינור','Хомут-крепление трубы'),('ניפל מעבר','Ниппель переходной'),('ניפל','Ниппель'),('זקף','Ниппель-стояк'),
('מופה מעבר','Муфта переходная'),('מופה','Муфта'),('בושינג','Втулка переходная (бушинг)'),('מעבר הברגה חוץ','Переход резьбовой'),('מצמד מעבר','Муфта переходная'),('מעבר פוליאתילן.*נחושת','Переход ПЭ-медь под пайку'),('מעבר קשת פוליאתילן','Переход-отвод ПЭ-сталь'),('מעבר פוליאתילן','Переход ПЭ-сталь'),('מעבר.*הברגה|מעבר PA','Переход на резьбу'),('מעבר','Переход (редукция)'),('מצמד הברגה','Муфта с резьбой'),('מצמד PA','Муфта-переход на резьбу'),('מצמד','Муфта соединительная'),('חוץ/פנים','Бушинг резьбовой'),
('דבק','Клей UNECOL для ПВХ'),('פריימר','Праймер UNECOL для ПВХ'),
('מגרדת U','Скребок U-образный'),('סכין|להב','Нож / лезвие'),('סט גירוד','Набор для зачистки'),('מגרד|הרחבה למגר','Скребок для труб'),('מותחן','Натяжитель'),('מענב','Строп тросовый'),('אוחז','Зажим-позиционер универсальный'),('הרחבה ל','Расширение к инструменту'),('מעגל','Хомут-выравниватель трубы'),('קיט חיבור','Комплект соединения для хомутов'),('טרמינל','Клемма (наконечник) сварочная'),('כבל','Кабель сварочный'),('SQUEEZE','Пережим трубы (squeeze-off)'),('ניקוי','Очиститель изопропанол IPA'),('עיפרון','Карандаш разметочный'),('בוקס','Головка / ключ'),('דיסק און קי','USB-флешка для сварочного аппарата'),('חביקה','Комплект стяжки (и сверления)'),('ערכת קידוח','Комплект сверления'),('מקדח כוס','Коронка'),('מקדח','Сверло'),('מתאם מעבר','Переходник для инструмента'),('מכונת','Машина стыковой сварки'),('חלקים פרופיל','Хомут-выравниватель трубы (пара)'),('בקר ריתוך','Аппарат электромуфтовой сварки'),('מכלול','Комплект для седла канализационного'),('מפתח','Ключ для фитингов'),('מחדד','Фаскосниматель'),('טפלון','Лента ФУМ (тефлон)'),('רצועת','Ремень натяжной для Flex Restraint'),
]
ORIENT=[('הברגה חוץ/חוץ','нар./нар. резьба'),('חוץ/פנים|פנים/חוץ|חיצונית ופנימית','нар./внутр. резьба'),('(הברגה|תבריג) (חיצונית|חוץ)|\\(פליז\\).*חיצונית| - חוץ$|הברגת חוץ','наружная резьба'),('(הברגה|תבריג) (פנימית|פנים)|הבר\'? פנים','внутренняя резьба')]
QUAL=[('זו?וית 90° מעבר$','переходной'),('עם טבעת חיזוק','с нерж. кольцом усиления'),('ללא טבעת','без кольца усиления'),('פליז','латунь'),('\\(נירוסטה\\)','нержавейка'),('הברגה פנימית נירוסטה','нержавейка'),('מגולוון','оцинк.'),('PA|ניילון','нейлон PA'),('ספיגוט','спигот'),('סי?גמנטים','сегментный'),('לקטרים גדולים','для больших диаметров'),('מאוגן','фланцевый отвод'),('ארוך|מוארך','удлинённый'),(' קל','облегчённая'),('לריתוך פנים|לריתוך פנים','под стыковую сварку BW'),('מעבר קצר','короткий'),('הדבקה','клеевое'),('- הברגה','резьбовое'),('מודולא?רי','модульный'),('סילבר','Silver'),('אקספרס פלוס','Express Plus'),('עם דוכן','с площадкой под привод'),('B-STOP','B-STOP'),('2 רקורד','2 американки'),('1 רקורד','1 американка'),('למים','для воды'),('לגז/מים','газ/вода'),('עם 2 ניקוזים','с 2 дренажами'),('EPDM','EPDM'),('NBR','NBR'),('FPM','FPM (Viton)'),('קוני','конусное'),('O-RING|אורינג','O-ring'),('CPVC','CPVC'),('מושלם','«совершенная» (полная)'),('רקורד רגיל','обычная'),('וואקום','с выходом вакуума'),('שקוף','прозрачный'),('ונטיל','с ниппелем накачки'),('שחור','чёрный'),('אפור','серый'),('HEAVY','Heavy'),('MEDIUM','Medium'),('ASA 150','ASA 150'),('BS\\b','BS'),('ISO/DIN','ISO/DIN'),('לניקוז|עם ניקוז','со сливом'),('ללא ניקוז','без слива'),('70 סמ','70 см'),('100 סמ','100 см'),('LF','бессвинцовая LF'),('גוף PP','корпус PP'),('דשא','для газона'),('מחוזק','усиленное'),('ספיגוט PE|תותבי','с ПЭ-спиготами'),('אום פלסאון','с гайкой Plasson'),('חיישנים','для датчиков'),('גלוון קר','оцинк.'),('אל-חלד','нерж.')]
TOOL0=[i for i,x in enumerate(RU) if x[0]=='מגרדת U'][0]
def ru_name(t,ang,sdr,pn,page,typ=None):
    b=None
    for p,r in (RU[TOOL0:]+RU if typ=='tool' and 'לאוגן' not in t else RU):
        if re.search(p,t): b=r;break
    if not b: return None
    q=[]
    for p,r in ORIENT:
        if re.search(p,t): q.append(r);break
    for p,r in QUAL:
        if re.search(p,t) and r not in q and r.split()[0].lower() not in b.lower(): q.append(r)
    if 'резьбовое' in q and any('резьба' in x for x in q): q.remove('резьбовое')
    if 'со сливом' in q and 'без слива' in q: q.remove('со сливом')
    if ang and not re.search('°',b): b+=f' {ang:g}°'
    if sdr: q.append(f'SDR{sdr:g}')
    if pn: q.append(f'PN{pn:g}')
    return b+(', '+', '.join(q) if q else '')

# ======================= 3. Сборка =======================
BASE=__import__('os').path.basename(CAT)
HMAP={'מס׳ חורים':'n_holes','No holes':'n_holes','מס׳ חוטים':'wires','תכולה':'contents','A° MAX':'A_deg_max'}
def hkey(h):
    if h in HMAP: return HMAP[h]
    for pat,k in (('קידוח','max_drill_d'),('מרחק בין','Dp'),('מרכז בין','K'),('חורים','n_holes'),('הקדח','hole_d'),('הבורג','bolt'),('אורך פגיעה','max_damage_length'),('אורך','length_mm'),('טלסקופי','telescopic_range_m'),('מתאים לברז','fits_valve_d'),('המוט','rod_head'),('מתאים לרוכבים','fits_saddle_d'),('הסימון','flange_marking'),('מבוסס','based_on'),('ברגים','n_bolts')):
        if pat in h: return k
    return h or 'E'
def is_size(h): return (h.startswith('קוטר') or h.startswith('Size') or 'ברז בקוטר' in h or 'לרקורד בקוטר' in h or 'טווח קטרים' in h) and not has(h,'קידוח','הקדח','הבורג')
def blank(**k):
    r=dict(sku=None,sku_alt=None,brand='Plasson',material=None,system=None,type=None,family=None,name_he=None,name_ru=None,size_raw='',d1=None,d2=None,d3=None,thread=None,thread_kind=None,angle=None,sdr=None,pn=None,length_m=None,dims={},pack_bag=None,pack_carton=None,weight_kg=None,price_ils=None,price_year=None,price_vat=None,section=None,file=BASE,page=None,flags=[])
    r['dims']={};r['flags']=[]
    r.update(k);return r
def fix_title(t):
    t=(t or '').strip()
    t=re.sub(r'\b(90|45)0\b',r'\1°',t).replace('º','°')
    t=re.sub(r'\s*\(המשך\)| - חדש(?= |$)','',t)
    t=re.sub('ל - ?(PVC|PE)',r'ל-\1',t).replace('דו - כיווני','דו-כיווני').replace('אל - חוזר','אל-חוזר').replace('אל - חלד','אל-חלד')
    t=re.sub('לאביזר"אקספרס פלוס "','לאביזר "אקספרס פלוס"',t)
    t=re.sub('סמ ?[’׳\']','ס"מ',t)
    t=t.replace('לצינור PVC ל PE-','לצינור PVC ל-PE')
    t=re.sub(r'(SDR) (?=\d)','SDR',t);t=re.sub(r'\bPN (?=\d)','PN',t)
    return re.sub(' +',' ',t).lstrip('* ').strip()
TFIX={(39,2):('מתאם זכר pvc (90-3" סידרה 7)','07020'),(79,1):('שסתום אלכסוני עם אטם וייטון (FPM) תבריג חוץ','03049'),(94,3):('סליל טפלון - פלסאון','079600'),(94,4):('סליל טפלון - פלסאון','079600'),(225,1):('מוט מגולוון לברז כדורי','300860'),(248,0):('אוגן פרופיל U מצופה ISO/DIN PN16','09910'),(204,1):('אביזר קצה צינור עם יציאה 2" נקבה','498204'),(223,0):('רוכב אוניברסלי הברגה פנימית נירוסטה (SS) לחיבור חיישנים שונים','4938S3'),(88,0):('ברגים ואומים גלוון קר לרוכבים (מסוג 160760, 160860, 161760, 161860, 164860)','16005'),(88,1):('ברגים ואומים אל-חלד (נירוסטה) לרוכבים (מסוג 160760, 160860, 161760, 161860, 164860)','16007'),(92,0):('רוכב PLASSADDLE הברגה','16300'),(61,2):('אטם וייטון (FPM) לאביזרים (קוני)','07002V'),(65,1):('אטם וייטון (FPM) לאביזרים (O-RING)','07002V'),(66,1):('אטם וייטון (FPM) לאביזר "אקספרס פלוס"','879200')}
def footnotes(W):
    F=[]
    for l in lines_of([w for w in W if w[0]>60]):
        ls=sorted(l,key=lambda w:-w[0])
        for w in ls[:3]:
            m=re.match(r'^(\*+)',w[4]) or re.search(r'(\*+)$',w[4])
            if m and any(isheb(x[4]) for x in l):
                F.append((w[1],m[1],re.sub(r'^\*+ ?|\*+$','',rtl(l)).strip()));break
    return F
REC=[];SKIP=[]
_L='note: ראה לחץ עבודה בעמ׳ 11';_S='note: עד גמר המלאי'
PNOTE={30:_L,31:_L,35:_L,36:_L,47:'note: בהרכבת הערכה יש להוציא את התותב האפור המקורי של האביזר בצד המופחת',104:'note: אביזרים אלו מורכבים מאביזר + ערכת הפחתת קוטר',222:_S,224:'note: מעבר מלא',351:_S,352:_S}
def finish(r,t,hsize,page,sizetxt,desc=None,thr_extra=None):
    d,th,rng,bad=parse_size(sizetxt,hsize,page) if sizetxt else ([],[],None,False)
    if thr_extra: th=th+[x for x in thr_extra if x]
    full=t+(' '+desc if desc else '')
    thr=bool(th)
    typ=base_type(t if not desc or page==88 else full,hsize,page,thr)
    if page==250 and desc: typ='tool' if 'מפתח' in desc else 'flange'
    if page in(68,69) and desc and not r['sku'].endswith('KIT'):
        typ=base_type(desc,hsize,page,thr);r['flags'].append('component_reference')
    if page==88 and desc and 'אטמ' not in t: typ='spare_part'
    if 'מוט מגולוון' in t: d=[];th=[];bad=False
    flangeish=typ in('flange','flange_adapter') or 'ברז פרפר' in t or 'מאוגן' in t
    if 'צינור מתכת מצופה לריתוך' in t and th: r['dims']['steel_pipe_inch']=th[0];th=[]
    if flangeish and page==59 and len(d)==2: r['dims']['dn']=d[1];d=d[:1];r['dims']['dn_inch']=re.search(r'\((\d)',sizetxt)[1]+'"'
    if flangeish and th and 'הברגה' not in t: r['dims']['dn_inch']=th[0];th=[]
    if rng: r['dims']['d1_min'],r['dims']['d1_max']=rng;r['flags'].append('d1_range')
    if typ=='reducer' and len(d)>=2: d=sorted(d[:2],reverse=True)
    if d: r['d1']=d[0]
    if len(d)==2: r['d2']=d[1]
    elif len(d)==3: r['d2'],r['d3']=d[1],d[2]
    elif len(d)>3: r['d2'],r['d3']=d[1],d[-1]
    if len(d)==2 and (typ=='tee_thread' or (page==208 and flangeish)):
        # "d x R x d": второй диаметр - проход
        if not re.match(r'd x d',hsize): r['d2'],r['d3']=None,d[1]
    if hsize.startswith('DN x RC'): r['dims']['DN']=d[0];r['d1']=None;d=[]
    if typ in('tee','cross') and len(d)==1 and not flangeish: r['d2']=r['d3']=d[0]
    if page==88: r['d1']=r['d2']=r['d3']=None;th=[];bad=False;r['flags']=[f for f in r['flags'] if f!='d1_range']
    if th: r['thread']=' x '.join(th)
    if th and typ not in('gasket','spare_part','tool'):
        both=re.search('חוץ/פנים|פנים/חוץ|חיצונית ופנימית',t)
        male=re.search('חיצונית|חוץ',full);fem=re.search('פנימית|הברגה פנים|תבריג פנים|נקבה',full)
        if both:
            if len(th)>1: r['thread_kind']='male/female'
            else: r['flags'].append('thread_kind_mixed')
        elif male and not fem: r['thread_kind']='male'
        elif fem and not male: r['thread_kind']='female'
        elif re.search(r'\bR[pcP]\b|RC',hsize) and not re.search(r'\bR\b',hsize): r['thread_kind']='female'
        elif re.search(r'\bR\b',hsize) and not re.search('R[pc]',hsize): r['thread_kind']='male'
    a=re.search(r'(22\.5|180|90|60|45|30)(?=°)',t)
    if a: r['angle']=float(a[1]) if '.' in a[1] else int(a[1])
    elif typ=='elbow90': r['angle']=90
    m=re.search(r'SDR ?(\d+(\.\d+)?)',t)
    if m and r['sdr'] is None: r['sdr']=num(m[1])
    m=re.search(r'PN ?(\d+(\.\d+)?)(?![\d/])',t+' '+(sizetxt or ''))
    if m and r['pn'] is None: r['pn']=num(m[1])
    if typ=='tee_reducing' and r['d1'] and r['d2']==r['d1']: typ='tee'
    if typ=='tee' and r['d1'] and r['d2'] and r['d2']!=r['d1'] and not flangeish: typ='tee_reducing'
    if page==253 and 'DN (mm)' in r['dims']: r['dims']['dn_inch']=str(r['dims'].pop('DN (mm)'))+'"'
    if r['pn']==150: r['pn']=None;r['flags'].append('pn_printed_150')
    r['type']=typ
    r['system'],r['material'],fl=sysmat(full,r['sku'],r['family'],page,typ,d,th)
    r['flags']+=fl
    if typ=='flange' and r['system'] not in('solvent','thread'): r['system']='flange'
    r['size_raw']=sizetxt or ''
    if bad and typ not in('tool','other'): r['flags'].append('size_unparsed')
    if not sizetxt and typ!='tool': r['flags'].append('no_size')
    r['name_he']=((t if t.endswith(desc) else t+' - '+desc) if t else desc) if desc else t
    if page in(68,69) and r['sku'].endswith('KIT'): r['d1']=40 if page==68 else 50;r['size_raw']=str(r['d1']);r['flags']=[f for f in r['flags'] if f!='no_size']
    nt=full
    if desc and (typ=='tool' or 'component_reference' in r['flags']): nt=desc if ru_name(desc,None,None,None,page,typ) else full
    if page in(88,250) and desc: nt=desc+' '+t if page==88 else desc
    r['name_ru']=ru_name(nt,r['angle'],r['sdr'],r['pn'],page,typ) or 'Без перевода'
    r['section']=sec(page);r['page']=page
    REC.append(r)
def emit_table(pn,ti,t,W,F,caps):
    title,code=TFIX.get((pn,ti)) or (fix_title(t['title']),t['code'])
    if caps: title=caps
    hdr=list(reversed(t['hdr']));up=list(reversed(t['up']));C=list(reversed(t['C']))
    si=[i for i,h in enumerate(hdr) if SKU_HDR.search(h)]
    body=[w for w in W if t['x0']-2<=(w[0]+w[2])/2<=t['x1']+2 and t['bot']<(w[1]+w[3])/2<t['lim']]
    dup=Counter(h for i,h in enumerate(hdr) if i not in si)
    adj=len(si)>1 and all(y-x==1 for x,y in zip(si,si[1:]))
    for b in t['rows']:
        ws=[w for w in body if b[0]<=(w[1]+w[3])/2<b[1] and 'חדש' not in w[4] and w[4]!='!']
        cells=[rtl([w for w in ws if a<=(w[0]+w[2])/2<c]) for a,c in C]
        if not any(cells): continue
        joined=' '.join(cells)
        if not any(re.search(r'\d{3}',cells[i]) or len(re.sub(r'\W','',cells[i]))>4 for i in si) or (pn==353 and (' Nm' in joined or 'bar' in joined or 'essu' in joined)):
            SKIP.append((pn,title,cells));continue
        for k,i in enumerate(si):
            raw=cells[i]
            if not re.search(r'\d',raw): continue
            stars=''.join(re.findall(r'\*+',raw))
            sku=raw.replace('*','').replace('!','').strip();fl=[]
            if ' ' in sku:
                if pn!=262: sku=sku.replace(' ','')
                fl.append('sku_looks_odd')
            if len(si)>1 and not adj:
                hi=si[k+1] if k+1<len(si) else len(hdr)
                use=[j for j in range(len(hdr)) if i<j<hi or j<si[0]]
            else: use=[j for j in range(len(hdr)) if j not in si]
            label=' '.join(x for x in(up[i],SKU_HDR.sub('',hdr[i]).strip()) if x) if len(si)>1 else ''
            r=blank(sku=sku,family=code);r['flags']=fl
            size=[];hs=[];desc=None;thr=[];seen=Counter()
            for j in use:
                h=hdr[j];v=cells[j].replace('!','').strip()
                if adj:
                    l1=re.search(r'SDR ?\d+',label);l2=re.search(r'SDR ?\d+',up[j]+' '+h)
                    if l1 and l2:
                        if l1[0].replace(' ','')!=l2[0].replace(' ',''): continue
                        h=re.sub(r'\s*SDR ?\d+','',h)
                    elif dup[h]==len(si):
                        q=seen[h];seen[h]+=1
                        if q!=k: continue
                if is_size(h):
                    if v and not DASH.match(v): size.append(v);hs.append(re.sub('קוטר ?','',h))
                    continue
                if v=='' or DASH.match(v): continue
                if 'משקל' in h or (h=='W' and pn in(120,121)):
                    n=num(v)
                    if n is None: r['dims']['weight_raw']=v;r['flags'].append('row_unclear')
                    elif pn==243: r['dims']['e']=n;r['flags'].append('weight_column_looks_like_wall_thickness')
                    elif n==0: r['flags'].append('weight_printed_0')
                    elif pn in(231,232,233,361) or (pn==252 and title.startswith('אוגן עיוור')): r['weight_kg']=n;r['flags'].append('weight_header_says_grams_value_is_kg')
                    else: r['weight_kg']=round(n/1000,4)
                elif 'כמות בשקית' in h or h=='UB': r['pack_bag']=num(v)
                elif 'כמות בקרטון' in h or h=='UC': r['pack_carton']=num(v)
                elif h.startswith('PN'): r['pn']=num(v)
                elif h=='SDR': r['sdr']=num(v)
                elif has(h,'תיאור','תאור','שם המוצר'): desc=v
                elif h=='מס׳' and pn in(68,69): r['dims']['item_no']=num(v)
                elif (h in('RP','Rp') and pn in(56,204)) or (h=='G' and pn==211): thr.append(re.sub('[”"]','',v)+'"');r['dims'][h]=v
                else:
                    key=hkey(h)
                    while key in r['dims']: key+='_2'
                    n=num(v);r['dims'][key]=n if n is not None else v
                    m=re.fullmatch(r'(\d+) ?x ?(\d+)',v)
                    if m and key in('s','n x s','S'): r['dims']['n_holes'],r['dims']['hole_d']=int(m[1]),int(m[2])
            tname=title+(' '+fix_title(label) if label and 'SDR' not in label else '')
            m=re.search(r'SDR ?(\d+)',label)
            if m: r['sdr']=int(m[1])
            elif pn==271: r['sdr']=11 if k==0 else 17
            if code and '/' in code: r['family']=next((c.strip() for c in code.split('/') if sku.startswith(c.strip())),code)
            if stars:
                c=[f for f in F if f[1]==stars and f[0]>b[0]-2] or [f for f in F if f[1]==stars]
                r['flags'].append('note: '+c[0][2][:140] if c else PNOTE.get(pn,'asterisk_unexplained'))
            elif t['title'] and t['title'].startswith('*'):
                c=[f for f in F if f[1]=='*' and f[0]>t['bot']]
                r['flags'].append('note: '+c[0][2][:140] if c else PNOTE.get(pn,'asterisk_unexplained'))
            sz=(' x ' if pn in(223,344,345) else ' | ').join(size)
            if 'מעבר גדול' in sz: r['dims']['note']='מעבר גדול';sz=sz.replace('מעבר גדול','').strip()
            if pn==250 and has(sz,'אוגן'):
                desc=sz;m=re.search(r'\d+(/\d+)?',sz);sz=m[0] if m else ''
                title=''
            if re.search('[א-ת]',sku): SKIP.append((pn,title,cells));continue
            skus=sku.split(',') if pn in(68,69) and ',' in sku else [sku]
            for s in skus:
                rr=dict(r,sku=s,dims=dict(r['dims']),flags=list(r['flags']))
                if len(skus)>1: rr['flags'].append('printed_as_pair: '+sku)
                if pn in(68,69) and not s.endswith('KIT'): rr['family']=None
                finish(rr,tname if not(pn==250 and desc) else 'אוגן מתכוונן QUICK TWIST',' '.join(hs),pn,sz,desc,thr)
def simple(page_,sku,fam,name_he,size='',flags=(),name_ru=None,type_=None,**k):
    r=blank(sku=sku,family=fam);r['flags']=list(flags);r.update(k)
    finish(r,name_he,"",page_,size)
    q=REC[-1]
    if name_ru: q['name_ru']=name_ru
    if type_: q['type']=type_
    for a in k: q[a]=k[a]
def caption(pn,t,W,T):
    cw=[w for w in W if t['x0']-5<(w[0]+w[2])/2<t['x1']+5 and t['top']-19<(w[1]+w[3])/2<t['top']-1 and not re.match(r'^29\d+',w[4])]
    txt=rtl(cw)
    if txt.startswith('*') or txt.endswith('*') or has(txt,'המחיר','מתאים','נדרש','כולל','עד גמר'): txt=''
    if txt: return txt
    tl=[q for q in T if q[2]<t['top'] and q[0]<t['x1'] and q[1]>t['x0']]
    if tl:
        ty=max(q[2] for q in tl)
        return rtl([w for w in W if ty-30<(w[1]+w[3])/2<ty and w[0]>90 and 'חדש' not in w[4] and w[4]!='!'])
    return 'מעגלים'
def main(doc):
    for pn in range(27,len(doc)+1):
        pg=doc[pn-1]
        if pn==11: continue
        if 148<=pn<=154: manifolds(pn,pg);continue
        if 157<=pn<=183: galcon(pn,pg);continue
        out,errs,W,H,V,T=tables(pg)
        F=footnotes([w for w in W if not any(t['x0']-5<=(w[0]+w[2])/2<=t['x1']+60 and t['bot']<(w[1]+w[3])/2<t['end'] for t in out)])
        good=[t for t in out if any(SKU_HDR.search(h) for h in t['hdr']) and not any('מתאים ל' in h and '*' in h for h in t['hdr'])]
        for ti,t in enumerate(good):
            emit_table(pn,ti,t,W,F,fix_title(caption(pn,t,W,T)) if pn in(260,261,262,263,272) else None)
    manual()
def manifolds(pn,pg):
    W=[w for w in pg.get_text('words') if w[0]>60]
    an=anchors(W);x=(an[0][0]+an[0][2])/2
    big=[s['bbox'] for b in pg.get_text('dict')['blocks'] for l in b.get('lines',[]) for s in l['spans'] if s['size']>13 and s['text'].strip()]
    for w in sorted(W,key=lambda w:w[1]):
        k=w[4].strip('*')
        if not(abs((w[0]+w[2])/2-x)<45 and re.fullmatch(r'4\d{2,3}[0-9A-Z]{4,}',k)): continue
        cy=(w[1]+w[3])/2
        desc=fix_title(rtl([v for v in W if v[2]<w[0]-2 and abs((v[1]+v[3])/2-cy)<9]))
        r=blank(sku=k)
        if w[4]!=k: r['flags'].append('note: 3" BS (2.1/2 DIN)')
        finish(r,desc,'',pn,'')
        q=REC[-1];q['flags']=[f for f in q['flags'] if f!='no_size']
        sz=re.findall(r'\d+[xX]\d+(?:\.\d/\d)?["”]?|\d+/\d+["”]?|\d+["”]?|["”]\d+',desc)
        q['size_raw']=' '.join(sz)
        if not sz: q['flags'].append('no_size')
        if not desc: q['flags'].append('row_unclear')
        o=re.search(r'(\d)[xX](\d)',desc) or re.search(r'(\d) יציאות (\d)',desc)
        m=re.search(r'(?:קוטר|קטע דישון) (\d+)',desc)
        if m: q['d1']=int(m[1])
        if o: q['dims']['outlets'],q['dims']['outlet_inch']=int(o[1]),o[2]+'"'
        tl=[b for b in big if b[1]<w[1]]
        if tl:
            ym=max(b[1] for b in tl)
            tt=fix_title(rtl([v for v in W if ym-3<v[1]<ym+14]));q['dims']['table_title']=tt
            m=re.search(r'PN ?(\d+)',tt)
            if m: q['pn']=int(m[1])
        if k=='411506302PP' and 'PE' in desc: q['flags'].append('row_unclear: в описании PE, в מק"ט PP')
def galcon(pn,pg):
    W=[w for w in pg.get_text('words') if w[0]>60]
    an=sorted(anchors(W),key=lambda a:a[1])
    if not an: return
    H,V,T=prim(pg)
    ser={162:'9000',163:'9000',166:'11000',167:'11000',170:'7000',171:'7000',174:'6000',175:'6000',178:'8000',179:'8000'}.get(pn)
    for ai,a in enumerate(an):
        y0=a[3];y1=an[ai+1][1]-12 if ai+1<len(an) else 810
        ax=(a[0]+a[2])/2;ay=(a[1]+a[3])/2
        vx=sorted(set(round(v[0]) for v in V if v[1]-2<ay<v[2]+2 and v[0]>70))
        if not vx: SKIP.append((pn,'galcon header without columns',[]));continue
        ed=[60]+vx+[600];cols=list(zip(ed,ed[1:]))
        hd=[rtl([w for w in W if abs((w[1]+w[3])/2-ay)<16 and p<=(w[0]+w[2])/2<q]) for p,q in cols]
        sc=[c for c in cols if c[0]<=ax<c[1]][0]
        cap=rtl([w for w in W if a[1]-40<(w[1]+w[3])/2<a[1]-6 and not isheb(w[4]) and w[0]>380 and re.search('[A-Za-z0-9]',w[4])])
        for w in sorted(W,key=lambda w:w[1]):
            cy=(w[1]+w[3])/2
            if not(y0<cy<y1 and sc[0]<=(w[0]+w[2])/2<sc[1] and re.fullmatch(r'G[0-9A-Z]{4,}',w[4])): continue
            rw=[v for v in W if abs((v[1]+v[3])/2-cy)<9]
            r=blank(sku=w[4],family=ser,brand='Galcon (Plasson)');size='';desc=''
            for c,h in zip(cols,hd):
                if c==sc: continue
                v=rtl([z for z in rw if c[0]<=(z[0]+z[2])/2<c[1]])
                if not v or DASH.match(v): continue
                if 'קוטר' in h or 'סול' in h: size=v
                elif 'תכולה' in h or 'תאור' in h or 'תיאור' in h: desc=v
                else: r['dims']['wires' if 'חוטים' in h else 'thread' if 'הברגה' in h else h]=num(v) if num(v) is not None else v
            nm=(f'גלקון סדרה {ser} '+(cap+' ' if cap else '')+'- '+desc) if ser else desc
            finish(r,re.sub(' +',' ',nm).strip(),'',pn,size)
            x=REC[-1];x['system']='none';x['material']='other';x['thread_kind']=None;x['angle']=None
            if pn in(180,181): x['type']='valve_other';x['name_ru']='Электроклапан ирригационный'+(', 2 провода' if 'דו' in desc else ', 3 провода' if 'תלת' in desc else '')
            elif ser: x['type']='irrigation_controller';x['name_ru']=f'Контроллер полива Galcon серии {ser}'+(f' {cap}' if cap else '')
            elif 'סולונואיד' in desc: x['type']='spare_part';x['name_ru']='Гидравлический комплект с соленоидами' if 'סט' in desc else 'Соленоид Galcon'
            elif 'קופסת' in desc: x['type']='other';x['name_ru']='Защитный ящик для контроллера'
            else: x['type']='spare_part';x['name_ru']='Запчасть/принадлежность Galcon'
            x['flags']=[f for f in x['flags'] if f!='no_size' and not f.startswith('thread_kind')]
            if not desc: x['flags'].append('row_unclear')
def manual():
    for i,(k,z) in enumerate((('GAVDSY111P0','3/4"'),('GAVDSY121P0','1"'),('GAV2SH531P1','1.1/2"'),('GAV2SH541Q9','2"'),('GAVDSY211P0','3/4"'),('GAVDSY221P0','1"'),('GAV2SG531P1','1.1/2"'),('GAV2SG541Q9','2"'))):
        n=2 if i<4 else 3
        simple(181,k,None,'ברז DC '+('דו חוטי' if n==2 else 'תלת חוטי'),z,['read_by_eye'],f'Электроклапан ирригационный DC, {n} провода','valve_other',system='none',material='other',brand='Galcon (Plasson)')
        REC[-1]['dims']['wires']=n
    q=[r for r in REC if r['sku']=='0702MQ030030'][0];q['d1']=90;q['thread']='3"';q['system']='solvent';q['flags'].append('system_uncertain')
    simple(96,'0516B05','0516B','מחבר יציאה ממיכל PUSH IN הברגות חוץ (M) וחוץ/פנים','',['family_code_no_size'])
    simple(102,'02206500','550 UPR','ווסת לחץ לשימוש כללי מחומרים פלסטיים 550 UPR','1"',pn=16,thread_kind='male')
    for p,s,n,ru in((257,'29143.0308S324','בקר ריתוך חשמלי POLYCODE (USB) Blue Tooth','Аппарат электромуфтовой сварки POLYCODE (USB, Bluetooth)'),(258,'29143.0302.001','בקר ריתוך חשמלי DIGIMATIC (USB) Blue Tooth','Аппарат электромуфтовой сварки DIGIMATIC (USB, Bluetooth)'),(259,'29143.F0318V112','בקר ריתוך חשמלי POLYCONTROL PLUS','Аппарат электромуфтовой сварки POLYCONTROL PLUS')): simple(p,s,None,n,'',name_ru=ru)
    simple(212,'29144.4704.001',None,'רצועת מתיחה עבור מחבר ריתוך לעיגון (TFI)','',['mentioned_in_note'],type_='tool')
    simple(56,'07002G','07002G','אטם לזקף רקורד מושלם','',['mentioned_in_note','family_code_no_size'])
    for p,s,n in((140,'0371000SF','ברז כדורי דו-כיווני עם יציאת ניקוז'),(140,'03710020SF','ברז כדורי הברגה חיצונית עם יציאת ניקוז'),(140,'03710030SF','ברז כדורי הברגה פנימית עם יציאת ניקוז'),(141,'0371016SF','ברז כדורי הברגה פנימית אום רקורד עם יציאת ניקוז')): simple(p,s,s,n,'',['mentioned_in_note','family_code_no_size'],system='mechanical')
    simple(348,'11041040','11041','אל-חוזר קפיץ - הברגה','4"',['mentioned_in_note','note: מחליף את 11061040 (עד גמר המלאי)'])
    for s,n in(('111800','צוואר הדבקה לברז כדורי למים'),('111801','צוואר הברגה לברז כדורי למים'),('111840','אום לברז כדורי למים')): simple(355,s,s,n,'',['family_code_no_size','note: עד גמר המלאי'],type_='spare_part')
    for s,n in(('111160','כדור לברז'),('111180','תותב פנימי לברז'),('111200','כוש לברז'),('111250','קפיץ מצופה/אל-חלד'),('111290','גוף לברז 2 רקורד'),('111300','גוף לברז (113500)'),('111310','גוף לברז (113510)')): simple(360,s,s,n,'',['family_code_no_size'],type_='spare_part')

# ======================= 5. Инженерные таблицы =======================
def write_tables(OUT):
    import os,glob
    g=[os.path.basename(f) for f in glob.glob(os.path.dirname(CAT)+'/*') if '2017_08' in f]
    GUIDE=g[0] if g else '2017_08'
    T=[]
    def add(id,title,file,page,columns,rows,notes='',method='by_eye'):
        T.append(dict(id=id,title=title,file=file,page=page,columns=columns,rows=rows,notes=notes,method=method))
    C=BASE
    add('pe_support_spacing','Шаг опор/креплений труб PE','(оба PDF)',None,[],[],'ОТСУТСТВУЕТ в обоих PDF. Искали текстом (תמיכה, מרחק, מרווח, התפשטות, חבק, קלמר, תליה, spacing) и глазами: все 44 страницы гида и технические страницы каталога. Нужен другой источник.','absent')
    add('pe_thermal_expansion','Тепловое удлинение PE / компенсация','(оба PDF)',None,[],[],'ОТСУТСТВУЕТ в обоих PDF (таблицы нет). Ближайшее: анкер через стену 418207 (каталог, стр. 310), Flex Restraint (стр. 212).','absent')
    add('ef_weld_cool_times','Время сварки/охлаждения EF','(оба PDF)',None,[],[],'Таблицы НЕТ: время напечатано на этикетке каждого фитинга. Правила - см. ef_after_weld_rules.','absent')
    add('ef_pressure_temp_guide','EF: рабочее давление от температуры (гид 2017)',GUIDE,39,['temp_C','pressure_bar'],[[20,16.0],[25,14.4],[30,13.0],[35,11.5],[40,9.9],[45,8.3],[50,6.9]],'ПРОТИВОРЕЧИТ каталогу 2026-27 (ef_pressure_temp_catalog): при 40 °C 9.9 против 11.8 бар. Для запаса брать меньшее.')
    add('ef_pressure_temp_catalog','EF: рабочее давление от температуры (каталог 2026-27)',C,187,['temp_C','pressure_bar'],[[20,16.0],[25,15],[30,13.9],[35,13],[40,11.8]],'50 лет, ISO 4427. Расходится с гидом 2017 (ef_pressure_temp_guide).')
    add('ef_min_wall_guide','EF: минимальная стенка трубы (гид)',GUIDE,39,['pipe_d_mm','sdr_thinnest'],[['25-75',11],['90-355',17]],'SDR должен быть не больше указанного.')
    add('ef_min_wall_catalog','EF: минимальная стенка трубы (каталог)',C,188,['fitting','pipe_d_mm','sdr_thinnest'],[['PN16','<=75',11],['PN16 углы и тройники','40-75',17],['PN16','>=90',17],['PN10','40-75',17],['PN10','90',26],['PN10','>=110',33],['седло канализационное','все',26],['угол канализационный регулируемый','все',17]],'Вода PN16, газ MOP10, кроме PN25.')
    add('ef_scrape_depth','EF: глубина зачистки трубы',GUIDE,39,['pipe_d_mm','min_mm','max_mm'],[['20-25',.15,.20],['32-75',.15,.25],['90-355',.20,.30]],'То же в каталоге, стр. 188. Сварка при температуре воздуха до 45 °C. Позиционеры (выравниватели) обязательны от 90 мм.')
    add('ef_generator','EF: требования к генератору',C,187,['param','value'],[['напряжение, В','185-300'],['частота, Гц','40-70'],['мощность, кВА','5-7'],['ток, А, не менее',18]])
    add('ef_after_weld_rules','EF: правила после сварки',C,190,['rule'],[['Не снимать натяжители/позиционеры до конца времени охлаждения, указанного на фитинге'],['После 2 x время охлаждения - можно подать рабочее давление'],['После 3 x время охлаждения - можно опрессовывать'],['Сверлить трубу через седло - после времени охлаждения с этикетки; в п. 5 раздела А указано 3 x время охлаждения (внутреннее расхождение, брать 3 x)'],['Разметка под седло: линии с шагом 3 см по 3 с каждой стороны'],['Хомуты-выравниватели (29330) вплотную к седлу с двух сторон - обязательны'],['Седло 4958X4 (стр. 217): ключ Allen, затем 3 x охлаждение и проверка давлением 5 мин']])
    add('saddle_max_drill','Седло EF: максимальный диаметр сверления',C,264,['outlet_d_mm','pipe_d_mm','max_drill_mm'],[[32,'',23],[40,'',29],[50,'',37],[63,'75-180',45],[63,'200-225',47],[90,'',68]],'По артикулам - dims.max_drill_d в строках каталога стр. 215.')
    add('saddle_hole_saw','Седло EF: коронка по отводу',C,263,['outlet','hole_saw_mm'],[['2" / 63',45],['90 SDR11',69],['110 SDR11',86],['125 SDR11 и 110 SDR21',98],['160 SDR11',127]],'Для отвода 90: коронка 69, а стр. 264 даёт максимум 68 мм - расхождение в источнике.')
    add('saddle_torque','Седло большого диаметра: момент затяжки',C,221,['where','Nm'],[['седло на трубу 900-1200, отвод 110-160',250]])
    add('pvc_actuator_torque','Кран ПВХ: момент на привод, Н·м, от давления воды',C,353,['d_mm','2 bar','4 bar','6 bar','8 bar','10 bar','12 bar','16 bar'],[[75,18,24,29,30,32,37,44],[90,20,28,43,50,58,64,72],[110,41,44,68,70,83,96,102]],'В PDF последняя строка подписана "101" - вероятно 110 (перевёрнутые цифры).')
    add('pe100_sdr_pn','PE100: SDR и PN',C,186,['sdr','pn'],[[11,16],[17,10]])
    add('mech_pressure','Механические фитинги и краны: рабочее давление, бар',C,11,['group','sku','descr','bar'],[
     ['фитинги','07*, 17*, 87*','чёрные, серии 07/17/87',16],['фитинги','14*','Silver',10],['фитинги','04*','коричневые M16',4],['фитинги, исключение','07*','диаметр 160',10],['фитинги, исключение','07*, 87*','внутренняя резьба 3"',10],['фитинги, исключение','07*, 87*','внутренняя резьба 4"',6],['фитинги, исключение','0705076 / 0701076','универсальные 35-50 мм',10],['фитинги, исключение','0704P','тройник R.T. ремонтный 40-63',12.5],['фитинги, исключение','07120','заглушка-адаптер',12.5],['фитинги, исключение','07220','фланцевое соединение 125 мм',12.5],['фитинги, исключение','078946 / 078901','адаптер нар. резьбы + гайка 75 мм, 1.1/2"-3"',12.5],['фитинги, исключение','07640 / 87640','тройник 45°, 63-110',10],['фитинги, исключение','879300','комплект редукции 110x63',10],
     ['краны','03406','линейный, на трубу',16],['краны','03405','линейный, внутр. резьба',10],['краны','03012','четвертьоборотный',10],['краны','03010, 03011, 03017','четвертьоборотный',4],['краны','03046-03049','косой клапан',8],['краны','03039','быстрое подключение',10],['краны','03067','обратный клапан',8],
     ['резьбовые','05*','серия 5',16],['резьбовые, исключение','07*','диаметр 160',10],['резьбовые, исключение','05*','внутр. резьба без кольца усиления 1.1/4"-2"',10],['резьбовые, исключение','050207','бушинг 1.1/4"-2"',10],['резьбовые, исключение','16279','колпак внутр. резьба 1.1/4"-2"',10],
     ['сёдла','132790','усиленное',16],['сёдла','160760, 161760','с кольцом, труба 20-63, отвод 1/2"-1.1/2"',12.5],['сёдла','160760, 161760','с кольцом, труба 75-180, отвод 1/2"-3/4"',12.5],['сёдла','160760, 161760','с кольцом, труба 75-180, отвод 1"-2"',10],['сёдла','160860, 161860','без кольца, труба 20-180, отвод 1.1/4"-2"',6],['сёдла','160860, 161860','без кольца, труба 20-180, отвод 1/2"-1"',10],['сёдла','16310/16300/1631R','PLASSADDLE',16]],'Внутренняя резьба от 1.1/4" - с нерж. кольцом. На постоянном давлении до 1" тоже брать с кольцом (07007). Фитинги 16 мм серии 7 не рекомендованы для труб класса 2.5 и ниже. В примечании PDF серия усиленного седла 132790, в таблице стр. 87 - 162790 (расхождение).')
    add('tank_connector','Бочковый ввод: стенка бака и отверстие',C,97,['size','wall_min_mm','wall_max_mm','hole_mm'],[['1/2"',2,8,29],['3/4"',2,9,35],['1"',2,10,43],['1.1/4"',4,12,52],['1.1/2"',4,12,59],['2"',4,12,70]])
    add('sf_flange_dn_by_pipe','Выбор DN фланца HP/SF по трубе и SDR',C,256,['pipe_d','SDR11','SDR17'],[[160,'HP DN150 или SF DN125','HP DN150'],[180,'HP DN150','HP DN150'],[200,'SF DN150','HP DN200 или SF DN150'],[225,'HP DN200*','HP DN200'],[250,'SF DN200','HP DN250* или SF DN200'],[280,'HP DN250*','HP DN250'],[315,'SF DN250','HP DN300* или SF DN250'],[355,'SF DN300','SF DN300'],[450,'SF DN400',''],[560,'SF DN500',''],[630,'SF DN500',''],['>630','SF','SF']])
    add('sf_flange_dn','Труба PE -> DN фланца (HP/ISO и SF)',C,256,['pipe_d','HP_ISO_DN','SF_DN'],[[200,200,150],[225,200,None],[250,250,200],[280,250,None],[315,300,250],[355,350,300],[400,400,350],[450,500,400],[500,500,400],[560,600,500],[630,600,500],[710,700,600],[800,800,700],[900,900,800],[1000,1000,900],[1200,1200,1000],[1400,1400,1300],[1600,1600,1500],[1800,1800,1600],[2000,2000,1800]])
    add('manifold_outlets','Коллекторы PE под заказ: типы отводов',C,'286-287',['pn','outlet','type','main_pipe_d'],[['PN16','1/2"-2"','нар. резьба латунь','50-710'],['PN10','3"-4"','нар. резьба латунь','50-710'],['PN16','1/2"-2"','внутр. резьба латунь','50-710'],['PN10','3"-4"','внутр. резьба латунь','50-710'],['PN10','1/2"-2"','внутр. резьба PE с кольцом','50-710'],['PN10','3"-4"','внутр. резьба оцинк.','50-710'],['PN10','3"-4"','нар. резьба оцинк.','50-710'],['PN16','1.1/2"-4"','паз Victaulic','50-710'],[None,None,'фланец BS / ANSI / DIN','50-710']],'Артикулов в PDF нет.')
    add('bw_machines','Машины стыковой сварки BW',C,273,['model','range_mm','voltage','max_kW'],[['PFS-160 M','40-160','230V',2.9],['PFS-250 M','75-250','230V',3.7],['PFS-315 M','90-315','230V',4.7],['PFS-500 M','280-500','380V 3ph',10.3],['PFS-630 M','315-630','380V 3ph',12.3]],'Машины 800 и 1000 упомянуты на стр. 272 без артикула ("***"). Режимов сварки BW в PDF нет.')
    add('pvc_glue','Клей ПВХ: высыхание и расход',C,362,['d_mm','h_to_10bar','h_to_16bar'],[['16-40',1,6],['50-90',2,12],['110-225',8,24],['250-400',48,None]],'При 15-38 °C.')
    add('pvc_glue_consumption','Клей ПВХ: соединений на 1 кг',C,362,['d_mm','joints_per_kg'],[[20,350],[25,240],[32,200],[50,65],[63,50],[75,40],[90,25],[110,20],[160,10],[225,5],[280,3],[315,3]])
    add('pvc_pressure_temp','ПВХ: рабочее давление от температуры, бар',C,315,['temp_C','1 год','50 лет'],[[10,22,17],[20,19,15],[30,15.5,12],[40,12.5,10],[50,8,6],[60,5,4]],'ПРИБЛИЗИТЕЛЬНО: снято глазами с графика, чисел в PDF нет.','chart_estimate')
    add('pex_coils','Трубы Pexgol: длина бухты, м',GUIDE,37,['d_mm','coil_m'],[['32-110','50/100'],[110,800],[160,500],[200,270],[225,220],[250,110],[280,110],[315,80],[355,80],[400,57],[450,57],['500/630','отрезки 25 м']],'Отрезки 6 м для 32-110. Это PEX, не PE100.')
    add('pex_grades','Pexgol: класс и SDR',GUIDE,36,['grade','sdr'],[[10,16.2],[12,13.6],[15,11]],'В PDF напечатано "51" - перевёрнутые цифры, читаем 15.')
    add('pex_class','Классы ISO 15875-1',GUIDE,34,['class','Td_C','years_at_Td','Tmax_C','Tmal_C','use'],[[2,'70 (49 лет) + 20 (14 лет)','49+14',80,95,'горячая вода 70 °C'],[5,'60 (25 лет) + 80 (10 лет)','25+10',90,100,'высокотемпературные радиаторы']],'Напечатано как есть; с самим стандартом ISO 15875 не сверяли.')
    add('pex2pex_skus','Фитинги EF PEX2PEX (гид 2017)',GUIDE,35,['code','what','sizes'],[['480100','муфта EF','50,63,75,90,110,125,160'],['480500','угол 90','75,90,110,125,160'],['480400','тройник','50*,63*,110,125'],['482100050015','переход латунь','50 x 1.1/2"'],['482100063020','переход латунь','63 x 2"'],['482100075020','переход латунь','75 x 2"'],['482100075025','переход латунь','75 x 2.1/2"']],'В каталоге 2026-27 этих артикулов нет - наличие уточнять.')
    add('flange_notes','Фланцы: примечания',GUIDE,'3, 14, 25-32',['rule'],[['Фланцы Plasson - по DIN; 2.1/2" DIN соответствует 3" BS'],['Для фланцев с покрытием - плоские шайбы и под головку болта, и под гайку'],['Момент затяжки болтов фланцев в PDF не указан']])
    # болты - из строк каталога
    rows=[];seen=set()
    for r in REC:
        D=r['dims'];dp=D.get('Dp') or D.get('DP') or D.get('K') or D.get('DK (mm)')
        n=D.get('n_holes')
        if r['type'] in('flange','flange_adapter') or 'מאוגן' in (r['name_he'] or ''):
            hole=D.get('hole_d') or D.get('DL (mm)') or D.get('S') or D.get('s')
            if n is None and 'n x s' in D:
                m=re.match(r'(\d+) ?[xX] ?(\d+)',str(D['n x s']))
                if m: n,hole=int(m[1]),int(m[2])
            if n or dp:
                rows.append([r['page'],r['sku'],r['size_raw'],r['pn'],D.get('dn_inch') or D.get('DN (mm)') or D.get('DN') or D.get('dn'),n,dp,hole,None if r['page'] in(208,216,218) else D.get('D') or D.get('Da (mm)') or D.get('E1'),D.get('bolt')])
    add('flange_bolts','Фланцы: отверстия и размеры по артикулам',C,'45-46, 59, 64, 208, 216-218, 248-254, 340-342',['page','sku','size','pn','dn','n_holes','bolt_circle_mm','hole_mm','outer_mm','bolt'],rows,'Собрано автоматически из строк plasson_catalog.jsonl. Пустое = в PDF этого столбца нет. Сверять по колонке page.','auto_from_rows')
    w={}
    for r in REC:
        k='e' if r['page'] in(243,271) else 's' if r['page']==245 and r['sku'][:6] in('496407','466407') else None
        e=r['dims'].get(k) if k else None
        if e and r['sdr'] and r['d1']: w.setdefault((r['d1'],r['sdr']),set()).add(e)
    add('pe_pipe_wall','Труба/спигот PE: наружный диаметр, SDR, толщина стенки, мм',C,'243, 245, 271',['d','sdr','wall_mm'],[[d,s,sorted(v) if len(v)>1 else list(v)[0]] for (d,s),v in sorted(w.items())],'Размеры спиготов фитингов (отдельной таблицы труб в PDF нет). Стр. 243: столбец подписан "вес в граммах", но значения совпадают с толщиной стенки.','auto_from_rows')
    with open(OUT+'/plasson_tables.json','w',encoding='utf-8',newline='\n') as f: json.dump({'tables':T},f,ensure_ascii=False,indent=1)
    print('tables',len(T))

# ======================= 4. Проверки =======================
def validate(doc):
    issues=[];seen={};keep=[]
    for r in REC:
        k=(r['sku'],r['page'])
        fix={('4925N4032010',232):'4935N4032010',('1405R0063025',115):'1405M0063025'}
        if k in seen and k in fix:
            # опечатка каталога: чужой артикул в таблице другой серии
            r['sku_alt']=r['sku'];r['flags'].append('sku_corrected: printed '+r['sku']+', family '+str(r['family'])+' - verify');r['sku']=fix[k]
            k=(r['sku'],r['page'])
        if k in seen:
            o=seen[k]
            same=(o['size_raw']==r['size_raw'] and o['name_he']==r['name_he'])
            o['flags'].append('printed_twice_on_page'+('' if same else ': also "'+(r['size_raw'] or r['name_he'])+'"'))
            issues.append(('dup',k,o['size_raw'],r['size_raw'],r['name_he']));continue
        seen[k]=r;keep.append(r)
    REC[:]=keep
    by=defaultdict(list)
    for r in REC: by[r['sku']].append(r)
    for s,l in by.items():
        if len(l)>1:
            for r in l: r['flags'].append('sku_also_on_page: '+','.join(str(q['page']) for q in l if q is not r))
            if len({(q['d1'],q['d2'],q['thread']) for q in l if 'component_reference' not in q['flags']})>1: issues.append(('conflict',s,[(q['page'],q['size_raw'],q['type']) for q in l]))
    grp=defaultdict(list)
    for r in REC: grp[(r['page'],r['name_he'],r['family'],r['sdr'])].append(r)
    for k,l in grp.items():
        if len(l)<4: continue
        best=None
        f3=lambda d: f"{int(d):03d}"
        for pos in range(4,12):
            ok=sum(1 for r in l if r['d1'] and r['sku'][pos:pos+len(f3(r['d1']))]==f3(r['d1']))
            if ok>=.7*len(l) and (best is None or ok>best[1]): best=(pos,ok)
        if best:
            for r in l:
                d=r['d1']
                if d is None or r['sku'][best[0]:best[0]+len(f3(d))]!=f3(d):
                    r['flags'].append('sku_size_mismatch');issues.append(('sku/size',r['page'],r['sku'],r['size_raw']))
        for a,b,c in zip(l,l[1:],l[2:]):
            x,y,z=a['weight_kg'],b['weight_kg'],c['weight_kg']
            if x and y and z and (y>3.5*max(x,z) or y<min(x,z)/3.5):
                b['flags'].append('weight_suspicious');issues.append(('weight',b['page'],b['sku'],x,y,z))
    for r in REC:
        D=r['dims']
        dp=D.get('Dp') or D.get('DP');od=D.get('E1') if r['page']==340 else D.get('E') if r['page'] in(341,342) else D.get('D')
        if isinstance(dp,(int,float)) and isinstance(od,(int,float)) and r['page'] not in(208,216,218) and not(28<=od-dp<=95):
            r['flags'].append('flange_dims_suspicious');issues.append(('flange',r['page'],r['sku'],'Dp',dp,'D',od))
        if r['sku']=='495803900160T': r['flags'].append('weight_suspicious: 23.9 кг против 2-5 кг у соседних')
        if r['sku']=='493804250020E': r['flags'].append('weight_suspicious: как у 90 мм')
        if r['sku']=='0516B051513': r['thread']='1.1/2" x 1.1/4"';r['flags'].append('size_typo: напечатано 1.14"')
        if r['sku']=='0516B5213': r['thread']='1.1/4"';r['flags'].append('size_typo: напечатано 1/1/4"')
        if r['sku']=='0516B5210': r['flags'].append('size_typo: напечатано 1/2", по артикулу 1"')
        if r['sku']=='495203900230': r['flags'].append('row_unclear: размер напечатан '+r['size_raw'])
        m=re.search(r'/PN(\d+)$',r['sku'])
        if m and r['pn'] is None: r['pn']=int(m[1])
        if r['sku']=='491407125090': r['flags'].append('dims_suspicious: e1=100,e2=86 (вероятно потеряна запятая/сдвиг)')
        if r['page']==219 and r['sku'].startswith('4758W4'): r['flags'].append('dims_suspicious: L и H1, похоже, переставлены в печати')
        if r['page']==218 and D.get('DP')==240 and D.get('s')==18: r['flags'].append('flange_dims_suspicious')
    got=defaultdict(set)
    for r in REC: got[r['page']].add(r['sku'])
    gaps=[]
    for pn in range(1,len(doc)+1):
        if pn in(6,7): continue
        skus=' '.join(got[pn]);miss=[]
        for w in doc[pn-1].get_text('words'):
            kk=re.sub('^[—–-]+','',w[4].strip('*!.,()'))
            if len(kk)>=6 and re.search(r'\d{4}',kk) and re.fullmatch(r'[0-9A-Z./\-]+',kk) and kk not in skus and not re.match(r'^0\d\d-\d|^\d{1,4}-\d{2,4}$',kk): miss.append(kk)
        if miss: gaps.append((pn,miss))
    return issues,gaps
if __name__=='__main__':
    OUT=sys.argv[1] if len(sys.argv)>1 and not sys.argv[1].startswith('-') else 'E:/.IDEAS/pipe-calc/db'
    doc=pymupdf.open(CAT)
    main(doc)
    issues,gaps=validate(doc)
    REC.sort(key=lambda r:r['page'])
    for r in REC: r['flags']=list(dict.fromkeys(r['flags']))
    with open(OUT+'/plasson_catalog.jsonl','w',encoding='utf-8',newline='\n') as f:
        for r in REC: f.write(json.dumps(r,ensure_ascii=False)+'\n')
    write_tables(OUT)
    print('rows',len(REC));print('by type',Counter(r['type'] for r in REC).most_common());print('by system',Counter(r['system'] for r in REC).most_common())
    if '-v' in sys.argv:
        for i in issues: print('ISSUE',i)
        for s in SKIP: print('SKIP',s)
        for g in gaps: print('GAP',g)
        print('FLAGS',Counter(re.sub(':.*','',f) for r in REC for f in r['flags']).most_common())
        print('NORU',[(r['page'],r['sku'],r['name_he']) for r in REC if r['name_ru']=='Без перевода'][:60])
        print('pages without rows',[p for p in range(1,len(doc)+1) if p not in {r['page'] for r in REC}])
