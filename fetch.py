"""Public aggregate feed for the Kasanenpyo board. No source rows are stored."""
from __future__ import annotations
import csv, datetime as dt, io, json, math, os, re, time, unicodedata, warnings, zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, unquote, urljoin, urlparse, parse_qs
from threading import Lock
import openpyxl, requests
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
from pypdf import PdfReader
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "docs" / "info.json"
UTC = dt.timezone.utc
JST = dt.timezone(dt.timedelta(hours=9))
now = dt.datetime.now(UTC)
today = now.date()
yesterday = today - dt.timedelta(days=1)
week = today - dt.timedelta(days=today.weekday())
jday = now.astimezone(JST).date()
isos = 'JP US CN GB RU FR IN EG SA KR ZA PH TR BR MX AU'.split()
COUNTRIES = '日本 米国 中国 英国 ロシア フランス インド エジプト サウジアラビア 韓国 南アフリカ フィリピン トルコ ブラジル メキシコ 豪州'.split()
CITIES = '東京 ニューヨーク 北京 ロンドン モスクワ パリ ニューデリー カイロ リヤド ソウル ヨハネスブルグ マニラ イスタンブール サンパウロ メキシコシティ シドニー'.split()
UA = 'Kasanenpyo-Info/1.0 (https://github.com/kokon-1031/kasanenpyo-info)'
usage = {}
lock = Lock()
sources = json.loads((ROOT / 'docs/sources.json').read_text(encoding='utf-8'))
def iso(t):
    return t.astimezone(UTC).isoformat(timespec='seconds').replace('+00:00','Z')
def check(test):
    if not test:
        raise ValueError("unexpected public source data")
def limited(value, lo=0, hi=1e10):
    v = float(value)
    check(math.isfinite(v) and lo<=v<=hi)
    return int(v) if v.is_integer() else v
def clean(s, n=70):
    return re.sub(r'[\x00-\x1f<>​\u202a-\u202e\u2066-\u2069]','',str(s)).strip()[:n]
def integer(s):
    return int(unicodedata.normalize('NFKC',s).replace(',','').strip())
def txt(node):
    return ' '.join(node.get_text(' ',strip=True).split())
def link(doc, base, match):
    for a in doc.select('a[href]'):
        if re.search(match,a['href'],re.I):
            return urljoin(base, a['href'])
    raise LookupError("public link absent")
def use(id, url=None, *, client=None, post=None, radar=False):
    target = url or sources[id]['url']
    u = urlparse(target)
    domains = {urlparse(d['url']).hostname for d in sources.values()}
    domains.update({'api.cloudflare.com','www.e-stat.go.jp','www.data.jma.go.jp','www.mhlw.go.jp','www.fdma.go.jp','www.enecho.meti.go.jp','www.npa.go.jp','www.houjin-bangou.nta.go.jp'})
    check(u.scheme=='https' and u.hostname in domains and not u.username)
    h = {'User-Agent': UA}
    if radar:
        check(u.hostname=='api.cloudflare.com' and u.path.startswith('/client/v4/radar/'))
        key=os.environ.get('CLOUDFLARE_RADAR_TOKEN','').strip()
        if not key:
            raise PermissionError('Radar not configured')
        h['Authorization']='Bearer '+key
    start = time.monotonic()
    size = 0
    try:
        with (client or requests).request('POST' if post else 'GET',target,data=post,headers=h,timeout=(8,65 if id in ("T01","T02") else 35),stream=True,allow_redirects=not radar) as response:
            check(response.status_code==200)
            buf = io.BytesIO()
            for chunk in response.iter_content(64*1024):
                size+=len(chunk)
                check(size<18_000_000)
                buf.write(chunk)
            check(size>0)
            return buf.getvalue(), response
    finally:
        with lock:
            info = usage.setdefault(id,[0,0,0])
            info[0]+=1
            info[1]+=size
            info[2]+=round(1000*(time.monotonic()-start))
def body(id, url=None, **kw):
    return use(id,url,**kw)[0]
def doc(id,url=None,**kw):
    return BeautifulSoup(body(id,url,**kw),'html.parser')
def obj(id,url=None,**kw):
    return json.loads(body(id,url,**kw))
def row(value, unit, start, end=None, *, note='', detail='', bins=None, group='', kind='week', zone='UTC', quality='集計', published=None, missing=False, labels=None):
    start,end=str(start),str(end or start)
    check(start<=end and len(start)>=4 and len(end)<=32)
    check(value is not None and str(value).strip() and len(str(value))<=120)
    if isinstance(value,(int,float)):limited(value,-150)
    d = {'v':value,'unit':unit,'period':kind,'from':start,'to':end,'tz':zone,'release':published,
         'asof':iso(dt.datetime.now(UTC)),'state':'partial' if missing else 'ok','quality':quality,
         'note':clean(note,126),'detail':clean(detail,220)}
    if bins is not None:
        check(isinstance(bins,list) and 1<=len(bins)<=16 and any(x is not None for x in bins))
        if group in ('countries','cities'):check(len(bins)==16)
        for v in bins:
            if isinstance(v,(int,float)):limited(v,-100,1e10)
            else:check(v is None or (isinstance(v,str) and 0<len(v)<=85))
        d.update(bins=bins,group=group)
        if labels:d['labels']=labels
    return d
def comparisons(values,unit,begin,end,kind,note,*,cities=False,quality='集計',zone='UTC',detail=''):
    n=sum(x is not None for x in values)
    check(n>0)
    return row(n,'都市' if cities else 'か国',begin,end,bins=values,group='cities' if cities else 'countries',
               note=note,kind=kind,zone=zone,quality=quality,missing=n<len(isos),detail=detail) | {'columnUnit':unit}
def w01():
    d = obj('W01')
    generated=dt.datetime.fromtimestamp(d['metadata']['generated']/1000, UTC)
    check(abs((now-generated).total_seconds()) < 8*3600 and d['features'] and len(d['features'])==d['metadata']['count'])
    bins=[0]*5
    peaks={}
    for f in d['features']:
        p=f['properties']
        day=dt.datetime.fromtimestamp(p['time']/1000,UTC)
        if week<=day.date()<=today and day<=generated and p['type']=='earthquake':
            mag=limited(p['mag'],4.5,10.5)
            if f['id'] not in peaks:
                bins[min(4,int(mag)-4)]+=1
                peaks[f['id']]=(mag,p.get('place') or '震源名未公表')
    mag,place=max(peaks.values(),default=(None,''))
    return row(len(peaks),'件',week,today,note=f'最大 M{mag}  {place}' if mag else 'M4.5以上の記録なし',
               detail=place,bins=bins,group='magnitude',labels=['4.5–4.9','5–5.9','6–6.9','7–7.9','8+'],quality='速報',published=iso(generated))
def w03():
    data=obj('W03',sources['W03']['url']+f'?filter=from-created-date:{week},until-created-date:{today}&rows=0')
    check(data['status']=='ok')
    return row(limited(data['message']['total-results'],0,15e6),'件',week,today,note='学術誌論文のDOI初回登録')
def w04():
    url=sources['W04']['url']+f'?published=%3E%3D{week}&per_page=100&type=reviewed'
    ids=set()
    for _ in range(20):
        payload,r=use('W04',url)
        entries=json.loads(payload)
        check(isinstance(entries,list))
        for a in entries:
            if week.isoformat()<=a['published_at'][:10]<=str(today):ids.add(a['ghsa_id'])
        url = r.links.get('next',{}).get('url')
        if not url:return row(len(ids),'件',week,today,note='GitHub審査済み・公開日基準')
        check(url.startswith('https://api.github.com/advisories?'))
    raise ValueError('incomplete count')
def w05():
    url=sources['W05']['url']
    last=obj('W05',url+'?limit=1&sort=report_date:desc')['results'][0]['report_date']
    date=dt.datetime.strptime(last,'%Y%m%d').date()
    check(date<=today)
    data=obj('W05',url+f'?search=report_date:{last}&limit=1000')
    rec=data['results']
    check(len(rec)==data['meta']['results']['total'] and len(rec)>0)
    events={r['event_id'] for r in rec}
    check(all(events))
    return row(len(events),'件',date,kind='report',note=f'米国・公表分 {len(rec)}製品記録',detail='同一イベントIDを1件に集約',published=str(date))
def j01():
    url=link(doc('J01'),sources['J01']['url'],r'data[0-9]{4}\.html')
    h=doc('J01',url)
    match=re.search(r'ランキング[（(]\s*(\d+)月(\d+)日\s*[）)]\s*(?:(\d+)時(\d+)分)?',txt(h))
    m,d,hh,mm=match.groups()
    day=dt.date(jday.year if int(m)<=jday.month else jday.year-1,int(m),int(d))
    check(0<=(jday-day).days<=2)
    extremes=[]
    for label in ['日最高気温の高い方から','日最低気温の低い方から']:
        table=next(t for t in h.select('table') if label in txt(t))
        r=next(rr for rr in table.select('tr') if rr.select('td') and txt(rr.select('td,th')[0])=='1')
        a=[txt(c) for c in r.select('th,td')]
        name=a[1]+ ' '+a[3].split('（')[0]
        temp=limited(re.search(r'-?\d+(?:\.\d+)?',a[4])[0],-65,55)
        extremes.append((name,temp))
    (hot,v),(cold,w)=extremes
    check(v>=w)
    return row(f'{v:.1f}° / {w:.1f}°','',day,note=f'最高 {hot} ／ 最低 {cold}',detail=(f'{hh}:{mm}現在' if hh else '集計時点')+'　気象庁掲載地点・同率は先頭',zone='JST',quality='速報',kind='day')
def j02():
    b=openpyxl.load_workbook(io.BytesIO(body('J02',link(doc('J02'),sources['J02']['url'],r'\.xlsx$'))),read_only=True,data_only=True)
    values=list(b['価格'].values)
    names=values[1]
    def date(x):
        y,m,d=map(int,re.search(r'令和(\d+)年(\d+)月(\d+)日',x).groups())
        return dt.date(y+2018,m,d)
    r=[x for x in values[2:] if x[0] and re.search(r'令和\d+年\d+月\d+日',str(x[0])) and isinstance(x[1],(int,float))]
    dat=date(r[-1][0])
    check((dat-date(r[-2][0])).days==7 and dat<=jday)
    moves=[]
    for name,a,z in zip(names[1:],r[-2][1:],r[-1][1:]):
        if not name or not isinstance(a,(float,int)) or not isinstance(z,(float,int)) or a<=0 or z<=0:continue
        moves.append((round((z-a)/a*100,1),str(name).strip(),z))
    check(len(moves)>=3)
    def fmt(x):return f'{x[1]} {x[0]:+.1f}%'
    m,l=max(moves),min(moves)
    ups=fmt(m) if m[0]>0 else '上昇なし'
    downs=fmt(l) if l[0]<0 else '下落なし'
    return row(ups,'',dat,dat+dt.timedelta(days=6),note=downs,detail='・'.join(f'{x[1]} {x[2]:,.0f}円/kg' for x in (m,l) if (x==m and x[0]>0) or (x==l and x[0]<0)),zone='JST',kind='survey')
def j03():
    pdf=body('J03')
    page=PdfReader(io.BytesIO(pdf)).pages[0]
    s=unicodedata.normalize('NFKC',page.extract_text()).replace('−','-').replace('▲','-')
    s=re.sub(r'\s','',s)
    check('レギュラーガソリン' in s)
    m=re.search(r'(\d{4})年(\d+)月(\d+)日(?:\([月火水木金土日]\))?のガソリン全国平均価格は[、,]?(\d+(?:\.\d+)?)円\(前週比(?:[、,])?([+-]\d+(?:\.\d+)?|0(?:\.0)?|横ばい|変わらず)(?:円)?\)',s)
    if not m:raise LookupError('Fuel release changed')
    day=dt.date(int(m[1]),int(m[2]),int(m[3]))
    price=limited(m[4],55,350)
    diff=limited(0 if m[5] in ('横ばい','変わらず') else m[5],-100,100)
    check(0<=(jday-day).days<=35)
    return row(price,'円/L',day,kind='survey',zone='JST',note=f'全国平均・前週差 {diff:+.1f}円',quality='調査値')
def j04():
    url=sources['J04']['url']
    with requests.Session() as s:
        h=doc('J04',client=s)
        form=h.select_one('#appForm')
        params={f['name']:f.get('value','') for f in form.select('input[type=hidden][name]')}
        a=form.select_one('a[onclick*="doDownload"]')
        params['selDlFileNo']=re.search(r'doDownload\((\d+)\)',a['onclick'])[1]
        to=urljoin(url,form['action'])
        check(to.startswith('https://www.houjin-bangou.nta.go.jp/'))
        data=body('J04',to,client=s,post=params)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        csvfile=next(f for f in z.infolist() if f.filename.lower().endswith('.csv'))
        check(csvfile.file_size < 28_000_000)
        day=dt.datetime.strptime(re.search(r'(\d{8})\.csv',csvfile.filename)[1],'%Y%m%d').date()
        check(0<=(jday-day).days<=16)
        ids=set()
        with z.open(csvfile) as f:
            count=0
            for rec in csv.reader(io.TextIOWrapper(f,encoding='cp932')):
                check(len(rec)>13 and len(rec[1])==13)
                if rec[2]=='01' and rec[3]=='0':ids.add(rec[1])
                count+=1
            check(count>0)
    return row(len(ids),'件',day,zone='JST',kind='release',note='直近公表日の差分・新規指定のみ',quality='公表分',published=str(day))
def j05():
    url=sources['J05']['url']
    page=link(doc('J05'),url,r'new_hanzai\d+.htm')
    stat=link(doc('J05',page),page,r'https://www\.e-stat\.go\.jp/stat-search/')
    table=link(doc('J05',stat),stat,r'file-download.*fileKind=1(?:&|$)')
    data=body('J05',table)
    try:rows=data.decode('utf-8-sig')
    except UnicodeError:rows=data.decode('cp932')
    records=list(csv.reader(io.StringIO(rows)))
    header=next(a for a in records if len(a)>4 and a[1].strip()=='罪種')
    year,month=map(int,re.search(r'(\d+)年\s*1[～〜~-](\d+)月',unicodedata.normalize('NFKC',header[2])).groups())
    a=next(r for r in records if len(r)>5 and r[0].strip()=='刑法犯総数')
    num,before=integer(a[2]),integer(a[3])
    check(num>0 and before>0 and integer(a[4])==num-before and year<=jday.year)
    return row(num,'件',str(year)+'-01',f'{year}-{month:02}',note=f'前年同期比 {(num/before-1)*100:+.1f}%',zone='JST',kind='yearToDate',quality='公表値')
def j06():
    z=zipfile.ZipFile(io.BytesIO(body('J06')))
    f=next(f for f in z.infolist() if f.filename.endswith('.csv'))
    check(0<f.file_size<60e6)
    first=jday-dt.timedelta(days=jday.weekday())
    with z.open(f) as reader:
        rows=csv.DictReader(io.TextIOWrapper(reader,encoding='utf-8-sig'))
        check({'作品ID','公開日','作品名'}<=set(rows.fieldnames))
        days={}
        for r in rows:
            day=dt.date.fromisoformat(r['公開日'].replace('/','-'))
            if day<=jday:days.setdefault(day,set()).add(r['作品ID'])
        check(len(days)>1000)
    latest=max(days)
    old=(jday-latest).days>6
    if old:first=latest-dt.timedelta(days=latest.weekday())
    ids=set().union(*(x for day,x in days.items() if first<=day))
    return row(len(ids),'作品',first,latest if old else jday,note='目録の最終掲載週・今週分未確認' if old else '公開日基準・作品IDで集計',quality='最終掲載週' if old else '集計',zone='JST',missing=old)
