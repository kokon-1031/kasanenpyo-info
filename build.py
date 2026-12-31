"""Build a bounded feed. Preserve dates and values from the latest successful read on failures."""
from sources_extra import *
from collections import OrderedDict
FEED='https://kokon-1031.github.io/kasanenpyo-info/info.json'
JOBS = OrderedDict(W01=w01,W03=w03,W04=w04,W05=w05,J01=j01,J02=j02,J03=j03,J04=j04,
                   J05=j05,J06=j06,J07=j07,T03=t03,C01=c01,C05=c05,C06=c06,W02=outages,C04=c04,T01=t01,T02=t02)
EXPECTED=sorted(set(sources)-{'C02'})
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
        if d['from']==old['from'] and d['to']==old['to'] and key in ('C01','C04','C05','C06') and d['v']<old['v']:
            return empty(old,'incomplete')
    return d
def fetch_one(key):
    keys=('W02','C03') if key=='W02' else (key,)
    try:
        val=JOBS[key]()
        return (val if key=='W02' else {key:val}),{}
    except Exception as e:
        issue='credentials' if isinstance(e,PermissionError) else 'source'
        print(key,type(e).__name__,flush=True)
        return {},{k:issue for k in keys}
def validate(d):
    check(list(d['items'])==EXPECTED)
    for key,r in d['items'].items():
        check(r['state'] in ('ok','partial','missing','stale'))
        if r['state']=='missing':
            check(r['v'] is None and r['asof'] is None)
            continue
        check(r['asof'] and r['v'] is not None)
        if key=='W01':check(len(r['bins'])==5 and sum(r['bins'])==r['v'])
        if key.startswith('C'):check(len(r['bins'])==16 and r['v']==sum(v is not None for v in r['bins']))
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
            ['T01','T02'],['T03','C05'],['W02','C04'],['W01','W03','W04','W05','J01','J02','C01'],['J03','J04','J05','J06','J07','C06']]]
        for thread in threads:thread.result()
    if not items:raise RuntimeError('No new observations. Leave the previous release in place.')
    merged={k:(empty(earlier.get(k),errors[k]) if k in errors else merge(k,items[k],earlier.get(k))) for k in EXPECTED}
    output={'schema':1,'generated':iso(dt.datetime.now(UTC)),'codes':isos,'countries':COUNTRIES,'cities':CITIES,'items':merged}
    validate(output)
    blob=(json.dumps(output,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n').encode()
    check(len(blob)<90000)
    temp=dest.with_suffix('.tmp')
    temp.write_bytes(blob)
    temp.replace(dest)
    sizes={'requests':sum(v[0] for v in usage.values()),'received':sum(v[1] for v in usage.values()),'json':len(blob),'elapsed':round(time.monotonic()-start,2)}
    for k,r in sorted(usage.items()):print(k,*r,merged[k]['state'])
    print(json.dumps(sizes),Counter(i['state'] for i in merged.values()))
    return output,sizes
if __name__=='__main__':
    build()
