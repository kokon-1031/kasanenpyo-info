"""Seasonal observations, releases, international comparisons and Radar."""
from fetch import *
from urllib.parse import urlencode

def first_page(data, page=0):
    return ' '.join(PdfReader(io.BytesIO(data)).pages[page].extract_text().split())

def j07(month=None):
    month=month or jday.month
    if 3<=month<=5:
        results=[]
        for kind in ('kaika','mankai'):
            g=doc('J07',f'https://www.data.jma.go.jp/sakura/data/sakura_{kind}.html')
            year=int(re.search(r'(\d{4})年',txt(g.title))[1])
            check(year==jday.year and len(g.select('table tr'))>15)
            sites=[]
            for tr in g.select('table tr'):
                fields=[txt(c) for c in tr.select('td,th')]
                if len(fields)<6:continue
                match=re.fullmatch(r'(\d+)月\s*(\d+)日',fields[1])
                if match:sites.append((dt.date(year,int(match[1]),int(match[2])),fields[0]))
            check(all(date<=jday for date,_ in sites))
            results.append(sites)
        newest=max(results[0],default=(None,None))
        return row(len(results[0]),'地点',f'{year}-01-01',jday,note=f'満開 {len(results[1])}地点',detail=('直近 '+newest[1]+' '+str(newest[0])) if newest[0] else '開花発表待ち',kind='season',zone='JST',quality='桜の開花')
    if 6<=month<=8:
        base='https://www.fdma.go.jp/disaster/heatstroke/post3.html'
        hrefs=list(dict.fromkeys(urljoin(base,a['href']) for a in doc('J07',base).select('a[href*="heatstroke_sokuhouti_"][href$=".pdf"]')))
        def read(url):
            s=first_page(body('J07',url)).replace(' ','')
            n=integer(re.search(r'総搬送人員([\d,]+)人',s)[1])
            y,m,d,m2,d2=map(int,re.search(r'令和(\d+)年(\d+)月(\d+)日[～〜~](\d+)月(\d+)日',s).groups())
            return (dt.date(2018+y,m,d),dt.date(2018+y,m2,d2),n)
        data=sorted((read(x) for x in hrefs[:2]),reverse=True)
        a,b,n=data[0]
        note='消防庁・集計期間内の搬送人員'
        if len(data)==2 and b-a==data[1][1]-data[1][0]==dt.timedelta(days=6) and (a-data[1][1]).days==1:
            note=f'前週差 {n-data[1][2]:+,}人'
        return row(n,'人',a,b,note=note,kind='week',zone='JST',quality='熱中症・速報')
    if 9<=month<=11:
        pair=[]
        for number in ('012','014'):
            h=doc('J07',f'https://www.data.jma.go.jp/sakura/data/phn_{number}.html')
            tb=next(a for a in h.select('table') if '観測日' in txt(a))
            years=re.findall(r'(\d{4})年',txt(tb.select_one('tr')))
            col=1+3*years.index(str(jday.year))
            sites=[txt(tr.select('th,td')[col]) for tr in tb.select('tr')[2:] if len(tr.select('th,td'))>col]
            check(len(sites)>12)
            pair.append(sum(bool(re.fullmatch(r'\d+月\s*\d+日',s)) for s in sites))
        return row(pair[0],'地点',str(jday.year)+'-07-01',jday,note=f'カエデ紅葉 {pair[1]}地点',quality='イチョウ黄葉',kind='season',zone='JST')
    season=link(doc('J07'),sources['J07']['url'],r'houdou_\d+\.html')
    pdf=link(doc('J07',season),season,r'/content/\d+\.pdf')
    data=body('J07',pdf)
    s=first_page(data,1)
    y,w,m,d,m2,d2=map(int,re.search(r'(\d{4})年第(\d+)週\s*[（(](\d+)月(\d+)日[～〜~](\d+)月(\d+)日',s).groups())
    start=dt.date(y-int(m>m2 and w==1),m,d)
    end=dt.date(start.year+int(m>m2),m2,d2)
    result=re.search(r'総\s*数\s*([\d,]+)\s+(\d+\.\d+)',s)
    check(end<=jday and (end-start).days==6)
    return row(limited(result[2],0,500),'人/定点',start,end,zone='JST',quality='インフルエンザ',note=f'第{w}週・全国の定点報告',detail=f'報告数 {integer(result[1]):,}人')

def title_count(key,typ):
    start=week.isoformat()+'T00:00:00Z'
    sunday=week+dt.timedelta(days=6)
    until=sunday.isoformat()+'T23:59:59Z'
    query=f'''SELECT (COUNT(DISTINCT ?item) AS ?count) (COUNT(DISTINCT ?released) AS ?past) WHERE {{
      ?item wdt:P577 ?d . hint:Prior hint:rangeSafe true .
      FILTER(?d >= "{start}"^^xsd:dateTime && ?d <= "{until}"^^xsd:dateTime)
      BIND(IF(?d <= NOW(),?item,1/0) AS ?released)
      ?item wdt:P31 wd:{typ} .
      ?item p:P577/psv:P577 ?val .
      ?val wikibase:timeValue ?d ; wikibase:timePrecision ?prec .
      FILTER(?prec >= 11)
      FILTER NOT EXISTS {{ ?item wdt:P577 ?earlier . FILTER (?earlier < "{start}"^^xsd:dateTime) }}
    }}'''
    resp=obj(key,sources[key]['url']+'?format=json&query='+quote(query))
    counts=resp['results']['bindings'][0]
    n=limited(int(counts['count']['value']),0,100000)
    past=limited(int(counts['past']['value']),0,n)
    return row(n,'作品',week,sunday,quality='予定を含む',
               note=f'取得日まで {past}作品　以降の予定 {n-past}作品',
               detail='最初の公開日が今週の登録作品。国・機種の重複を除外。予定は変更されることがあります。')
def t01():return title_count('T01','Q7889')
def t02():return title_count('T02','Q11424')

blocked={'メインページ','Main_Page','Portada','Accueil_principal','Hauptseite','Wikipedia','Заглавная_страница','الصفحة_الرئيسية','Ana_Sayfa','Pagina_principale','Página_principal','首页','首頁','대문','मुखपृष्ठ','หน้าหลัก','-',''}
def article(articles):
    for a in articles:
        if not a.get('project','ja.wikipedia').endswith('.wikipedia'):continue
        v=unquote(a['article'])
        if v not in blocked and ':' not in v and not v.startswith(('#','/')) and len(v)>1:
            return clean(v.replace('_',' '),64),a
    raise LookupError('no regular article')
def wikirecord(key,prefix,country=None):
    d=obj(key,sources[key]['url']+prefix+f'{yesterday:%Y/%m/%d}')['items'][0]
    check(dt.date(int(d['year']),int(d['month']),int(d['day']))==yesterday and d['access']=='all-access')
    if country:check(d['country']==country)
    else:check(d['project']=='ja.wikipedia')
    return article(d['articles'])
def t03():
    title,r=wikirecord('T03','')
    return row(limited(r['views'],1,1e9),'閲覧',yesterday,note=title,kind='day',detail='日本語版・世界からのアクセス')
def c05():
    # A geographic top list is not a ranking of the country's language edition.
    a=[]; languages='ja en zh en ru fr hi ar ar ko en en tr pt es en'.split()
    all_editions=[]; ranks=[]
    for i,code in enumerate(isos):
        result=None; top=None; rank=None
        try:
            d=obj('C05',sources['C05']['url']+code+f'/all-access/{yesterday:%Y/%m/%d}')['items'][0]
            check(d['country']==code and d['access']=='all-access' and dt.date(int(d['year']),int(d['month']),int(d['day']))==yesterday)
            title,r=article(d['articles'])
            top=r['project'].split('.')[0]+'版  '+title
            result,match=article(x for x in d['articles'] if x.get('project')==languages[i]+'.wikipedia')
            rank=int(match['rank'])
        except (requests.RequestException,KeyError,IndexError,ValueError,LookupError):pass
        a.append(result);all_editions.append(top);ranks.append(rank)
        time.sleep(.25)
    return comparisons(a,'',yesterday,yesterday,'day','国内からの閲覧・指定言語版')|{'editions':languages,'allEditions':all_editions,'ranks':ranks}

def c01():return city_temperature('C01', '1', '日最高気温')
def c07():return city_temperature('C07', '2', '日最低気温')
def city_temperature(key,e,what):
    main=doc(key)
    frame=main.select_one('iframe#mapframe')['src']
    url=urljoin(sources[key]['url'],frame)
    params=parse_qs(urlparse(url).query)
    check(what in txt(main.select_one(f'select[name=e] option[value="{e}"]')))
    params['e']=[e]
    label=dt.date(*[int(params[c][0]) for c in ('y','m','d')])
    check(0<=(today-label).days<=14)
    page=doc(key,url.split('?')[0]+'?'+urlencode(params,doseq=True))
    readings={}
    for f in page.select('area[href][title]'):
        code=parse_qs(urlparse(f['href']).query).get('n',[''])[0]
        m=re.search(r'([+\-]?\d+(?:\.\d+)?)\s*℃',f['title'])
        if m: readings[code]=limited(m[1],-90,64)
    codes='47662 72503 54511 03772 27612 07149 42182 62366 40437 47108 68368 98425 17064 83780 76679 94767'.split()
    values=[readings.get(k) for k in codes]
    check(len(readings)>250)
    return comparisons(values,'℃',label,label,'day','気象庁・'+what,cities=True,zone='JMA',quality='観測',detail='日本はJST、海外はUTC集計。空港の観測を含み、欠測は「—」。')

def c06():return vital('C06',4,'出生')
def c08():return vital('C08',6,'死亡')
def vital(key,table,event):
    ids='392,840,156,826,643,250,356,818,682,410,710,608,792,76,484,36'
    keys=['Japan','United States of America','China','United Kingdom of Great Britain and Northern Ireland','Russian Federation','France','India','Egypt','Saudi Arabia','Republic of Korea','South Africa','Philippines','Türkiye','Brazil','Mexico','Australia']
    years=list(range(today.year-1,today.year-6,-1))
    series={y:[None]*16 for y in years}
    provisional={y:[] for y in years}
    for group in (years[:3],years[3:]):
        query=f'tableCode:{table};countryCode:'+ids+';refYear:'+','.join(map(str,group))+';areaCode:0;sexCode:0'
        page=doc(key,sources[key]['url']+'&f='+quote(query))
        for tr in page.select('tr'):
            cols=[txt(c) for c in tr.select(':scope > td')]
            if len(cols)<8 or cols[0] not in keys or cols[2:4]!=['Total','Both Sexes']:continue
            if 'by year of occurrence' not in cols[4] or cols[5] not in ('Provisional figure','Final figure, complete'):continue
            year=int(cols[1])
            check(year in group)
            index=keys.index(cols[0])
            if series[year][index] is not None:continue
            series[year][index]=limited(integer(cols[7]),100,200000000)
            if cols[5]=='Provisional figure':provisional[year].append(isos[index])
        if max(sum(v is not None for v in series[y]) for y in group)>=8:break
    year=next(y for y in years if sum(v is not None for v in series[y])>=8)
    return comparisons(series[year],'人',year,year,'year',event+'年別・男女計',zone='各国',quality='公表値',
                         detail='推計・登録年別を除外。'+('暫定 '+', '.join(provisional[year]) if provisional[year] else '確定'))

def radar(key,path,query):
    url='https://api.cloudflare.com/client/v4/radar/'+path+'?'+urlencode(query)
    d=obj(key,url,radar=True)
    check(d['success'] and isinstance(d['result'],dict))
    return d['result']
def outages():
    items={}
    month=today.replace(day=1)
    recent=today-dt.timedelta(days=27)
    first=min(week,month,recent)
    for offset in range(0,2000,100):
        d=radar('W02','annotations/outages',dict(limit=100,offset=offset,dateStart=str(first)+'T00:00:00Z',dateEnd=iso(now),format='json'))
        entries=d['annotations']
        check(isinstance(entries,list))
        for a in entries:
            if str(a.get('eventType','OUTAGE')).upper()!='OUTAGE': continue
            day=dt.date.fromisoformat(a['startDate'][:10])
            if not first<=day<=today:continue
            ids=a['locations']
            check(isinstance(ids,list))
            items[str(a.get('id') or (a['startDate'],ids,a.get('description','')))]=(day,set(ids))
        if len(entries)<100:break
    else:raise LookupError('Outage reporting truncated')
    values=[sum(day>=month and code in locations for day,locations in items.values()) for code in isos]
    this_week=sum(day>=week for day,_ in items.values())
    month_count=sum(day>=month for day,_ in items.values())
    span=sum(day>=recent for day,_ in items.values())
    latest=max((str(day) for day,_ in items.values() if day>=recent),default='記録なし')
    detail=f'過去28暦日 {span}件　直近の開始日 {latest}。今月は世界で{month_count}件。期間はUTC、開始日を基準に重複を除外。'
    return {'W02':row(this_week,'件',week,today,note='直近28日  '+str(span)+'件',quality='CC BY-NC 4.0',detail=detail)|{'observed28d':span},
            'C03':comparisons(values,'件',month,today,'monthToDate','Cloudflare Radar・今月開始分',quality='CC BY-NC 4.0')}
def c04():
    values=[]
    begin=today-dt.timedelta(days=7)
    for code in isos:
        try:
            r=radar('C04','http/summary/device_type',dict(location=code,dateStart=str(begin)+'T00:00:00Z',dateEnd=str(today)+'T00:00:00Z',format='json'))
            parts=r['summary_0']
            check(sum(float(parts.get(k,0)) for k in ('mobile','desktop','other','tablet'))>0)
            values.append(round(limited(parts['mobile'],0,100),1))
        except PermissionError:raise
        except (requests.RequestException,ValueError,TypeError,LookupError):
            if not values and not os.getenv("CLOUDFLARE_RADAR_TOKEN"):raise
            values.append(None)
        time.sleep(.24)
    return comparisons(values,'%',begin,yesterday,'7days','Cloudflare・モバイルHTTP通信',quality='CC BY-NC 4.0')
