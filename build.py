"""Build a bounded feed. Preserve dates and values from the latest successful read on failures."""
from sources_extra import *
import observations
from indicators import *
from functools import partial
from collections import OrderedDict
FEED='https://kokon-1031.github.io/kasanenpyo-info/info.json'
JOBS = OrderedDict(W01=w01,W03=w03,W04=w04,W05=w05,J01=j01,J02=j02,J03=j03,J04=j04,
                   J05=j05,J06=j06,J07=j07,T03=t03,C01=c01,C05=c05,C06=c06,W02=outages,C04=c04,T01=t01,T02=t02,
                   W06=w06,W07=w07,W08=w08,W09=w09,W10=w10,W11=w11,W12=w12,
                   J08=partial(stat_jp,'J08'),J09=partial(stat_jp,'J09'),J10=partial(stat_jp,'J10'),J11=partial(stat_jp,'J11'),
                   J12=j12,J13=j13,J14=j14,T06=t06,C07=c07,C08=c08)
EXPECTED=sorted(k for k in sources if not k.startswith('X') and k!='C02')
last_more={}
def previous():
    data=json.loads(OUT.read_bytes()) if OUT.exists() else None
    if os.getenv('GITHUB_ACTIONS')=='true':
        try:
            r=requests.get(FEED,headers={'User-Agent':UA},timeout=(8,15))
            if r.ok and len(r.content)<90000:
                d=r.json()
                if d.get('schema')==1 and d['codes']==isos and d['generated']<=iso(now) and sorted(d['items'])==EXPECTED:
                    validate(d)
                    if not data or data['generated']<=d['generated']:data=d
        except (ValueError,KeyError,TypeError,AttributeError,requests.RequestException):
            pass
    if data and isinstance(data.get('more'),dict):last_more.update(data['more'])
    return data['items'] if data else {}
def empty(old,reason):
    if old and old.get('asof') and old.get('v') is not None:
        return old|{'state':'stale','error':reason}
    return {'state':'missing','error':reason,'asof':None,'v':None,'note':'データ待ち','unit':''}
def merge(key,d,old):
    if not d:return empty(old,'fetch')
    check(d['state'] in ('ok','partial') and d['from']<=d['to'] and d['v'] is not None)
    if old and old.get('asof') and old.get('v') is not None:
        if old['to']>d['to'] and key!='J07':return empty(old,'older')
        if d['from']==old['from'] and d['to']==old['to'] and key.startswith('C') and d['v']<old['v']:
            return empty(old,'incomplete')
    return d
def fetch_one(key):
    keys=('W02','C03') if key=='W02' else (key,)
    try:
        val=JOBS[key]()
        return (val if key=='W02' else {key:val}),{}
    except Exception as e:
        if key=='W02':
            try:
                print('W02','alternative IODA',type(e).__name__,flush=True)
                return observations.ioda(),{}
            except Exception as failure:print('XI', type(failure).__name__, flush=True)
        issue='credentials' if isinstance(e,PermissionError) else 'source'
        print(key,type(e).__name__,flush=True)
        return {},{k:issue for k in keys}
def validate(d):
    check(list(d['items'])==EXPECTED and d['schema']==1 and d['codes']==isos)
    for key,r in d['items'].items():
        check(r['state'] in ('ok','partial','missing','stale'))
        if r['state']=='missing':
            check(r['v'] is None and r['asof'] is None)
            continue
        check(r['asof'] and r['v'] is not None)
        if key=='W01':check(len(r['bins'])==5 and sum(r['bins'])==r['v'])
        check(str(r['from'])<=str(r['to']) and len(r['asof'])==20)
        if key.startswith('C'):
            check(len(r['bins'])==16 and r['v']==sum(v is not None for v in r['bins']) and 0<r['v']<=16)
            for v in r['bins']:
                if v is None:continue
                if key=='C05':check(isinstance(v,str) and 0<len(v)<=64)
                elif key in ('C01','C07'):limited(v,-90,64)
                elif key=='C04':limited(v,0,100)
                else:limited(v,0,200_000_000)
        check(len(json.dumps(r,ensure_ascii=False).encode())<4000)
def build(dest=OUT):
    start=time.monotonic()
    earlier=previous()
    items,errors={},{}
    # Wikidata publishes a per-client execution budget. Keep its queries sequential.
    def collect(keys):
        for key in keys:
            ok,fail=fetch_one(key)
            with lock:
                items.update(ok)
                errors.update(fail)
    with ThreadPoolExecutor(max_workers=5) as pool:
        threads=[pool.submit(collect,batch) for batch in [
            ['T01','T02'],['T03','C05','T06'],['W02','C04'],['W01','W03','W04','W05','W06','W07','W08','W09'],
            ['J01','J02','J14','C01','C07'],['J03','J04','J05','J06','J07','C06','C08'],
            ['J08','J09','J10','J11','J12','J13'],['W10','W11','W12']]]
        for thread in threads:thread.result()
    if not items:raise RuntimeError('No new observations. Leave the previous release in place.')
    merged={k:(empty(earlier.get(k),errors[k]) if k in errors else merge(k,items[k],earlier.get(k))) for k in EXPECTED}
    output={'schema':1,'generated':iso(dt.datetime.now(UTC)),'codes':isos,'countries':COUNTRIES,'cities':CITIES,'items':merged}
    output['more']=observations.extended(last_more)
    validate(output)
    blob=(json.dumps(output,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n').encode()
    check(len(blob)<90000)
    temp=dest.with_suffix('.tmp')
    temp.write_bytes(blob)
    temp.replace(dest)
    sizes={'requests':sum(v[0] for v in usage.values()),'received':sum(v[1] for v in usage.values()),'json':len(blob),'elapsed':round(time.monotonic()-start,2)}
    for k,r in sorted(usage.items()):print(k,*r,merged.get(k,output['more'].get(k,{})).get('state','aux'))
    print(json.dumps(sizes),Counter(i['state'] for i in merged.values()))
    return output,sizes
if __name__=='__main__':
    build()
