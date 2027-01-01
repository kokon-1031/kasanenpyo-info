"""Small independent observations for the board. Only aggregates enter the feed."""
from fetch import *
from urllib.parse import urlencode
from zoneinfo import ZoneInfo
from defusedxml import ElementTree as ET

PLACES=[(35.68,139.76),(40.71,-74.01),(39.90,116.40),(51.51,-.13),(55.75,37.62),(48.86,2.35),(28.61,77.21),(30.04,31.24),(24.71,46.68),(37.57,126.98),(-26.2,28.05),(14.60,120.98),(41.01,28.98),(-23.55,-46.63),(19.43,-99.13),(-33.87,151.21)]
ZONES='Asia/Tokyo America/New_York Asia/Shanghai Europe/London Europe/Moscow Europe/Paris Asia/Kolkata Africa/Cairo Asia/Riyadh Asia/Seoul Africa/Johannesburg Asia/Manila Europe/Istanbul America/Sao_Paulo America/Mexico_City Australia/Sydney'.split()
FIELDS='weather_code temperature_2m_max temperature_2m_min relative_humidity_2m_mean precipitation_probability_max precipitation_sum wind_speed_10m_max uv_index_max sunrise sunset'.split()
def weather():
    # Explicit time zones prevent nearby grid points being assigned the wrong date.
    lat,lon=zip(*PLACES)
    q=urlencode(dict(latitude=','.join(map(str,lat)),longitude=','.join(map(str,lon)),daily=','.join(FIELDS),timezone=','.join(ZONES),forecast_days=4,wind_speed_unit='ms'))
    data=obj('XW',sources['XW']['url']+'?'+q)
    check(isinstance(data,list) and len(data)==len(PLACES))
    result=[]
    for i,city in enumerate(data):
        tz=ZoneInfo(ZONES[i])
        check(abs(city['latitude']-lat[i])<.65 and abs(city['longitude']-lon[i])<.65)
        values=city['daily']
        days=[]
        def start(day):return int(dt.datetime.combine(day,dt.time(),tz).timestamp()/60)
        for j,key in enumerate(values['time']):
            date=dt.date.fromisoformat(key)
            a,b=start(date),start(date+dt.timedelta(days=1))
            code,high,low,rh,p,rain,wind,uv,rise,setting=[values[k][j] for k in FIELDS]
            if any(x is None for x in (code,high,low,rh)):continue
            check(0<=code<=99 and -90<=low<=high<=65 and 0<=rh<=100 and (p is None or 0<=p<=100))
            days.append([a,b,key,code,round(high,1),round(low,1),round(rh),p,rain,wind,uv,(rise or '')[11:16],(setting or '')[11:16]])
        check(days and any(a<=now.timestamp()/60<b for a,b,*_ in days))
        result.append(days)
    return {'XW':{'asof':iso(now),'state':'ok','rows':result}}

def ioda():
    # Single measurement family. Count deduplicated published events, never alerts.
    month=today.replace(day=1)
    first=min(week,month)
    t0=int(dt.datetime.combine(first,dt.time(),UTC).timestamp())
    end=int(now.timestamp())
    events=set()
    while t0<end:
        t1=min(t0+7*86400,end)
        args=urlencode({'from':t0,'until':t1,'entityType':'country','datasource':'ping-slash24','limit':1000,'extendWindow':0})
        d=obj('XI',sources['XI']['url']+'?'+args)
        check(not d.get('error') and d['type']=='outages.events' and d['requestParameters']['datasource']=='ping-slash24')
        records=d['data']
        check(isinstance(records,list) and len(records)<1000)
        for r in records:
            check(r['datasource']=='ping-slash24' and r['location'].startswith('country/'))
            if t0<=r['start']<t1:
                events.add((r['location'][8:],r['start']))
        t0=t1
    countries=[(code,dt.datetime.fromtimestamp(t,UTC).date()) for code,t in events]
    values=[sum(d>=month and code==c for code,d in countries) for c in isos]
    msg='IODA　国単位の到達性低下を自動検知。事業者が確認した障害件数とは異なります。'
    return {'W02':row(sum(d>=week for c,d in countries),'件',week,today,note='IODA・今週の検知分',detail=msg,quality='自動検知')|{'provider':'XI'},
            'C03':comparisons(values,'件',month,today,'monthToDate','IODA・今月の検知分',detail=msg,quality='自動検知')|{'provider':'XI'}}

def amedas():
    stamp=dt.datetime.fromisoformat(body('X05').decode().strip())
    check(0<=(now-stamp).total_seconds()<7200)
    root='https://www.jma.go.jp/bosai/amedas/'
    meta=obj('X05',root+'const/amedastable.json')
    data=obj('X05',root+'data/map/'+stamp.strftime('%Y%m%d%H%M')+'00.json')
    def observations(field,minimum):
        good={k:v[field][0] for k,v in data.items() if k in meta and field in v and v[field][1]==0 and isinstance(v[field][0],(int,float))}
        check(len(good)>minimum)
        return good
    def result(v,unit,s):return row(v,unit,stamp.date(),kind='point',note=s,detail='気象庁アメダス　'+stamp.strftime('%H:%M')+'時点。正常値のある観測所を集計。',published=iso(stamp),zone='JST',quality='速報')
    answers={}
    for key,field,unit in [('X05','precipitation1h',' mm'),('X06','wind',' m/s'),('X07','precipitation24h',' mm')]:
        good=observations(field,500)
        loc=max(good,key=good.get)
        answers[key]=result(good[loc],unit,meta[loc]['kjName']+'  '+stamp.strftime('%H:%M'))
    rain=observations('precipitation1h',500)
    answers['X08']=result(sum(v>=.5 for v in rain.values()),'地点',str(len(rain))+'観測点中　'+stamp.strftime('%H:%M'))
    temps=observations('temp',500)
    answers['X09']=result(sum(v<0 for v in temps.values()),'地点',str(len(temps))+'観測点中　'+stamp.strftime('%H:%M'))
    humidity=observations('humidity',400)
    answers['X10']=result(str(temps['44132'])+' ℃  /  '+str(humidity['44132']),'%',stamp.strftime('%H:%M')+' 東京')
    return answers

def indicators(key):
    data=obj(key,sources[key]['url']+'?format=json&per_page=9')
    tag=sources[key]['url'].rsplit('/',1)[-1]
    t=next(r for r in data[1] if r['value'] is not None)
    check(t['indicator']['id']==tag and t['countryiso3code']=='WLD')
    val=limited(t['value'],0,1e10 if key=='X01' else 120)
    return {key:row(round(val,2),{'X01':'人','X02':'%','X17':'%','X18':'歳'}[key],int(t['date']),kind='year',note='World Bank　WDI',quality='公表値',published=data[0].get('lastupdated'))}

def rates():
    tree=ET.fromstring(body('X03'))
    node=next(t for t in tree.iter() if 'time' in t.attrib)
    date=dt.date.fromisoformat(node.attrib['time'])
    check(0<=(today-date).days<=10)
    quotes={c.get('currency'):float(c.get('rate')) for c in node}
    jpy=limited(quotes['JPY'],10,9999)
    return {k:row(round(jpy/limited(quotes[c],.1,100),2),'円',date,kind='day',note='ECB・ユーロ基準の換算',quality='参考値') for k,c in [('X03','USD'),('X04','GBP')]}

def wind():
    for i in obj('X11'):
        if i['active'] and i['proton_speed'] is not None:
            t=dt.datetime.fromisoformat(i['time_tag']).replace(tzinfo=UTC)
            check(abs((now-t).total_seconds())<86400)
            return {'X11':row(round(limited(i['proton_speed'],30,5000)),' km/s',t.date(),note=t.strftime('%H:%M')+' UTC   '+i['source'],kind='point',published=iso(t),quality='速報')}
    raise LookupError

def spots():
    ss=max((r for r in obj('X12') if r['ssn']>=0),key=lambda r:r['time-tag'])
    return {'X12':row(limited(ss['ssn'],0,1000),'',ss['time-tag'],note='月平均　国際黒点数',kind='month')}

def flux():
    f=max((r for r in obj('X13') if r['frequency']==2800 and r.get('flux') is not None),key=lambda v:v['time_tag'])
    t=dt.datetime.fromisoformat(f['time_tag'])
    return {'X13':row(round(limited(f['flux'],10,20000),1),' sfu',t.date(),kind='point',note=t.strftime('%H:%M')+' UTC  波長10.7cm',quality='測定値')}

def flares():
    d=obj('X14')
    check(d and min(r['begin_time'] for r in d)[:10]<=str(yesterday))
    records={r['begin_time']:r['max_class'] for r in d if r['begin_time'][:10]==str(yesterday) and r['max_class']}
    peak=max((('ABCMX'.index(v[0]),float(v[1:]),v) for v in records.values()),default=(0,0,'記録なし'))
    return {'X14':row(len(records),'件',yesterday,kind='day',note='最大  '+peak[2],detail='GOES 主観測衛星。開始時刻で重複を除外。')}

def bolide():
    d=obj('X15',sources['X15']['url']+'?limit=1&sort=-date')
    check('Fireball' in d['signature']['source'])
    r=dict(zip(d['fields'],d['data'][0]))
    return {'X15':row(limited(r['impact-e'],0,1e8),' kt',r['date'][:10],kind='report',quality='推定',note='最新の掲載事象　'+r['date'][11:16]+' UTC',detail='TNT換算の大気突入エネルギー。掲載日と発生日に差があります。')}

def wiki_total():
    a=yesterday.strftime('%Y%m%d00')
    r=obj('X16',sources['X16']['url']+a+'/'+a)['items'][0]
    check(r['agent']=='user' and r['timestamp']==a and r['project']=='ja.wikipedia')
    return {'X16':row(limited(r['views'],1,1e10),'回',yesterday,kind='day',note='日本語版・全世界',detail='利用者と分類されたページビュー数。同じ人の複数回閲覧も含みます。')}

def holidays():
    rows=[]
    for r in list(csv.reader(io.StringIO(body('XH').decode('cp932'))))[1:]:
        if len(r)<2:continue
        d=dt.datetime.strptime(r[0],'%Y/%m/%d').date()
        if jday<=d<=jday+dt.timedelta(days=395):rows.append([str(d),clean(r[1],36)])
    check(rows and rows==sorted(rows))
    return {'XH':{'state':'ok','asof':iso(now),'rows':rows}}
BATCHES=[('XW',weather),('XH',holidays),('X03 X04',rates),('X05 X06 X07 X08 X09 X10',amedas),
         ('X11',wind),('X12',spots),('X13',flux),('X14',flares),('X15',bolide),('X16',wiki_total)]

BATCHES.extend((k,lambda k=k:indicators(k)) for k in ('X01','X02','X17','X18'))

def extended(last):
    out={}
    for names,fetch in BATCHES:
        try:
            rows=fetch()
            check(set(rows)==set(names.split()))
            out.update(rows)
        except Exception as exc:
            print('extra',names,type(exc).__name__,flush=True)
            for key in names.split():
                out[key]=last[key]|{'state':'stale'} if key in last and last[key].get('asof') else {'state':'missing'}
    return out
