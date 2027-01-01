"""Additional compact public indicators. No daily interpolation of annual values."""
from fetch import *
import calendar
from urllib.parse import urlencode
from defusedxml import ElementTree as ET

def w06():
    records=obj('W06')
    kp={}
    for r in records:
        t=dt.datetime.fromisoformat(r['time_tag'])
        if t.date()==yesterday and r['station_count']>0:
            kp[t.hour]=limited(r.get('Kp',r.get('kp')),0,9)
    check(set(kp)==set(range(0,24,3)))
    at=max(kp,key=kp.get)
    return row(kp[at],' Kp',yesterday,kind='day',note=f'最高値 {at:02}〜{at+3:02}時 UTC',quality='暫定',detail='NOAA・地磁気の変動を示す3時間指数')

def w07():
    begin=today-dt.timedelta(days=7)
    d=obj('W07',sources['W07']['url']+'?'+urlencode({'date-min':begin,'date-max':today,'dist-max':'0.05','body':'Earth'}))
    check('Close Approach' in d['signature']['source'] and str(d['signature']['version']).split('.')[0]=='1')
    check(len(d.get('data',[]))==int(d['count']))
    first=(begin-dt.date(2000,1,1)).days+2451544.5
    passes=[]
    for r in d.get('data',[]):
        data=dict(zip(d['fields'],r))
        if first<=float(data['jd'])<first+7:
            passes.append((limited(data['dist'],0,.05000001)*149597870.7,clean(data['des'])))
    near,bodyname=min(passes,default=(0,''))
    return row(len(passes),'件',begin,yesterday,kind='7days',note=f'最接近 {bodyname}  約{near/1e4:.1f}万km' if passes else '0.05 au以内の接近なし',
               zone='TDB',quality='軌道計算',detail='NASA/JPL・約748万km以内、地球中心からの距離。記録は追加・改訂されます。')

def w08():
    tree=ET.fromstring(body('W08'))
    node=next(t for t in tree.iter() if 'time' in t.attrib)
    day=dt.date.fromisoformat(node.attrib['time'])
    check(0<=(today-day).days<=9)
    r={c.get('currency'):c.get('rate') for c in node}
    limited(r['JPY'],10,9999)
    limited(r['USD'],.1,4)
    return row(r['JPY'],'円',day,kind='day',zone='ECB',note='1ユーロ = '+r['USD']+' 米ドル',quality='参考値',detail='出典 ECB　ユーロ外国為替参考レート')

def w09():
    data=body('W09').decode('ascii')
    for line in reversed(data.splitlines()):
        if not line.strip() or line.lstrip().startswith('#'):continue
        parts=line.split()
        check(len(parts)==5)
        if float(parts[4])<=0:continue
        day=dt.date(*map(int,parts[:3]))
        check(0<=(today-day).days<=30)
        return row(limited(parts[4],300,800),' ppm',day,kind='day',zone='NOAA',note='マウナロア観測所・日平均',quality='暫定',detail='NOAA GML　直近数か月は品質確認で変わります。')
    raise ValueError('no measured day')

def w10():
    begin,end=week-dt.timedelta(days=7),week-dt.timedelta(days=1)
    q=dict(event_date=f'{begin},{end}',license='CC0_1_0',basis_of_record='HUMAN_OBSERVATION',limit=0)
    d=obj('W10',sources['W10']['url']+'?'+urlencode(q))
    check(d['offset']==0 and d['limit']==0 and not d['results'])
    return row(limited(d['count'],0,2e8),'件',begin,end,kind='week',zone='観察日',note='GBIF・CC0の人による観察',detail='先週の観察日で抽出。後から登録される観察で増減します。')

def w11():
    data=obj('W11')
    check(isinstance(data,list) and len(data)<400)
    levels={i['vnum']:i['alert_level'] for i in data}
    check(len(levels)==len(data) and set(levels.values())<=set('ADVISORY WATCH WARNING NORMAL UNASSIGNED'.split()))
    return row(len(levels),'火山',today,kind='point',note=f'警戒度 WATCH以上 {sum(v in ("WATCH","WARNING") for v in levels.values())}か所',detail='USGS・平常より活動水準の高い火山一覧の掲載数。更新時点。')

def w12():
    month=today.replace(day=1)
    for _ in range(3):
        month=(month-dt.timedelta(days=1)).replace(day=1)
        d=obj('W12',sources['W12']['url']+f'/{month.month}/{month.year-2}-{month.year}.json')
        info=d['description']
        check(info['units']=='Degrees Celsius' and 'Global Land and Ocean' in info['title'])
        if str(month.year) not in d['data']:continue
        val=limited(d['data'][str(month.year)]['departure'],-10,10)
        return row(f'{val:+.2f}','℃',month.strftime('%Y-%m'),kind='month',note='陸と海・基準 '+str(info['base_period'])+'年',detail='NOAA NCEI・世界の月平均気温と基準期間同月平均との差。')
    raise LookupError('global observations unavailable')

def stat_jp(key):
    data=txt(doc(key)).split("ここから本文です。")[-1]
    s=unicodedata.normalize('NFKC',data).replace(' ','')
    y,m,d=re.search(r'(\d{4})年(\d+)月(\d+)日公表',s).groups()
    publication=dt.date(int(y),int(m),int(d))
    check(publication<=jday)
    if key=='J10':
        y,m,n=re.search(r'(\d{4})年(\d+)月1日現在\(概算値\).*?総人口.(\d+億\d+万人)',s).groups()
        p=re.search(r'前年同月に比べ(減少|増加)[▲△]?([\d.]+万人)',s)
        return row(n,'',dt.date(int(y),int(m),1),kind='point',zone='JST',note=('前年同月比 '+p[2]+p[1]) if p else '総人口・概算',published=str(publication),quality='概算')
    y,m=re.search(r'(\d{4})年\(令和\d+年\)(\d+)月分',s).groups()
    month=f'{int(y):04}-{int(m):02}'
    check(month<=str(publication)[:7] and 1<=int(m)<=12)
    if key=='J08':
        b,n=re.search(r'総合指数は(\d{4})年を100として([\d.]+)',s).groups()
        p=re.search(r'前年同月比は([\d.]+%の(?:上昇|下落)|変動なし)',s)
        return row(limited(n,25,500),'',month,note=(p[1].replace("の","")+"  " if p else "")+b+'年=100',kind='month',zone='JST',published=str(publication),quality='公表値',detail='前年同月比と全国総合指数')
    if key=='J09':
        n=re.search(r'完全失業率\(季節調整値\)は([\d.]+)%',s)[1]
        emp=re.search(r'就業者数は([\d,]+万人)',s)[1]
        return row(limited(n,0,100),'%',month,note='季調済み　就業 '+emp,kind='month',zone='JST',published=str(publication),quality='公表値',detail='就業者数は原数値')
    check(key=='J11')
    total=re.search(r'消費支出\(二人以上の世帯\)は、?1世帯当たり([\d,]+)円',s)[1]
    return row(limited(integer(total),10000,999999),'円',month,note='二人以上の世帯・月額',kind='month',zone='JST',published=str(publication),quality='公表値')

def j12():
    entry=link(doc('J12'),sources['J12']['url'],r'/trade-st/\d{4}/\d{7}\.xml$')
    r=ET.fromstring(body('J12',entry)).find('sogakutsuki')
    check('月分貿易統計' in r.findtext('title'))
    y,m=map(int,re.search(r'令和\s*(\d+)年\s*(\d+)月',r.findtext('taishoymtonen')).groups())
    date=dt.date(2018+y,m,1)
    check(date<=jday)
    ex,im=[limited(integer(r.findtext(k+'/sogakutonen')),100000,1e9) for k in ('export','import')]
    check(abs(integer(r.findtext('sashihiki/sogakutonen').replace('△','-'))-(ex-im))<=1)
    return row(f'{ex/1e6:.2f} / {im/1e6:.2f}','兆円',str(date)[:7],kind='month',zone='JST',
               note='輸出 / 輸入　通関ベース',detail=r.findtext('title'),quality='速報含む')

def j13():
    summary=doc('J13')
    entry=next(a['href'] for a in summary.select('a[href]') if '月別' in txt(a) and '訪日外客数' in txt(a) and a['href'].endswith('.xlsx'))
    wb=openpyxl.load_workbook(io.BytesIO(body('J13',urljoin(sources['J13']['url'],entry))),data_only=True,read_only=True)
    for year in range(jday.year,jday.year-3,-1):
        if str(year) not in wb.sheetnames:continue
        rows=list(wb[str(year)].iter_rows(min_row=1,max_row=8,values_only=True))
        header=next(r for r in rows if '1月' in r and '12月' in r)
        totals=next(r for r in rows if '総数' in r)
        for m in range(12,0,-1):
            col=header.index(str(m)+'月')
            if not isinstance(totals[col],(int,float)):continue
            check(dt.date(year,m,1)<=jday and header[col+1]=='伸率')
            growth=totals[col+1]
            return row(limited(totals[col],0,1e8),'人',f'{year}-{m:02}',kind='month',zone='JST',quality='推計含む',
                       note=f'前年同月比 {growth:+.1f}%' if isinstance(growth,(float,int)) else '訪日外客総数',
                       detail='出典　日本政府観光局（JNTO）')
    raise LookupError('no monthly publication')

def j14():
    data=obj('J14')
    day=jday-dt.timedelta(days=1)
    check(data and min(i['at'][:10] for i in data if i.get('at'))<str(day))
    by_id={}
    for a in sorted(data,key=lambda a:a['rdt']):
        if a['ttl']!='震源・震度情報':continue
        if a['ift']=='取消':
            by_id.pop(a['eid'],None)
        else:
            check(a['ift'] in ('発表','訂正','更新'))
            by_id[a['eid']]=a
    ranks='1 2 3 4 5- 5+ 6- 6+ 7'.split()
    events=[i for i in by_id.values() if (i.get('at') or '')[:10]==str(day) and i.get('maxi') in ranks]
    high=max(events,key=lambda e:ranks.index(e['maxi']),default=None)
    note=('最大震度'+high['maxi'].replace('-','弱').replace('+','強')+'  '+high['anm']+('  M'+str(high['mag']) if high.get('mag') not in (None,'','不明') else '')) if high else '対象情報なし'
    return row(len(events),'回',day,kind='day',zone='JST',note=note,quality='速報',detail='気象庁 震源・震度情報から作成')

def t06():
    last=yesterday
    begin=(today-dt.timedelta(days=103)).replace(day=1)
    raw=obj('T06',sources['T06']['url']+f'{begin:%Y%m%d}00/{last:%Y%m%d}00')['items'][0]
    check(raw['project']=='ja.wikipedia' and raw['page-type']=='content' and raw['granularity']=='daily')
    counts={dt.date.fromisoformat(r['timestamp'][:10]):limited(r['new_pages'],0,1e6) for r in raw['results']}
    m=today.replace(day=1)
    for _ in range(3):
        m=(m-dt.timedelta(days=1)).replace(day=1)
        days=[m.replace(day=i) for i in range(1,calendar.monthrange(m.year,m.month)[1]+1)]
        if all(d in counts for d in days):
            return row(sum(counts[d] for d in days),'件',str(m)[:7],kind='month',note='日本語版Wikipedia・新規',detail='新設されたコンテンツページ。日次値の月合計')
    raise LookupError("Waiting for a complete month")
