"""Offline contract tests. No fixture data is written to the feed."""
import unittest, indicators
from unittest.mock import patch
import build, fetch, sources_extra as extra

class Contract(unittest.TestCase):
    def test_completeness(self):
        self.assertEqual(len(build.EXPECTED),37)
        self.assertEqual(set(build.EXPECTED),set(build.JOBS)|{'C03'})
        self.assertEqual(len(set(build.isos)),16)
        build.validate(build.json.loads(build.OUT.read_bytes()))

    def test_empty_and_zero(self):
        zero=fetch.row(0,'件',fetch.week,fetch.today)
        self.assertEqual(build.merge('W03',zero,None)['v'],0)
        self.assertIsNone(build.empty(None,'source')['v'])
        self.assertRaises(ValueError,fetch.comparisons,[None]*16,'件',fetch.week,fetch.today,'week','')
        c=fetch.comparisons([None]*15+[0],'件',fetch.week,fetch.today,'week','')
        self.assertEqual(c['state'],'partial')
        self.assertIsNone(c['bins'][0])
        self.assertEqual(c['v'],1)

    def test_last_observation(self):
        row=fetch.row(3,'件',fetch.week,fetch.today)
        for candidate in (None,fetch.row(2,'件','2000-01-01')):
            retained=build.merge('W03',candidate,row)
            self.assertEqual(retained['state'],'stale')
            for key in ['asof','v','from','to','release']:self.assertEqual(row[key],retained[key])

    def test_safety(self):
        for x in (-1,float('inf'),float('nan'),1e12):self.assertRaises(ValueError,fetch.limited,x)
        self.assertRaises(ValueError,fetch.use,'W02',fetch.sources['W01']['url'],radar=True)
        self.assertRaises(ValueError,fetch.use,'W02','http://localhost/')
        with patch.dict(fetch.os.environ,{'CLOUDFLARE_RADAR_TOKEN':''}):
            self.assertRaises(PermissionError,extra.outages)

    def test_utc_week(self):
        older=fetch.week-fetch.dt.timedelta(days=1)
        records=[{'id':1,'startDate':str(fetch.week),'locations':['JP','US']},
                 {'id':2,'startDate':str(older),'locations':['JP']}]
        with patch.object(extra,'radar',return_value={'annotations':records+records}):
            w=extra.outages()
            self.assertEqual(w['W02']['v'],1)
            current=fetch.today.replace(day=1)
            self.assertEqual(str(current),w['C03']['from'])
            self.assertEqual(w['C03']['bins'][:3],[int(older>=current)+int(fetch.week>=current),int(fetch.week>=current),0])

    def test_titles(self):
        titles=[{'article':s} for s in ['Main_Page','特別:検索','日本語']]
        self.assertEqual(extra.article(titles)[0],'日本語')

    def test_earthquakes(self):
        sec=lambda x: int(x.timestamp()*1000)
        origin=fetch.dt.datetime.combine(fetch.week,fetch.dt.time(),fetch.UTC)
        records=[{'id':str(i),'properties':{'mag':m,'type':'earthquake','time':sec(origin)}}
                 for i,m in enumerate([4.5,4.9,5.0,6.9,7.9,8.0])]
        records+=[records[0],{'id':'old','properties':{'type':'earthquake','time':sec(origin)-1}}]
        data={'metadata':{'generated':sec(fetch.now),'count':len(records)},'features':records}
        with patch.object(fetch,'obj',return_value=data):
            self.assertEqual(fetch.w01()['bins'],[2,1,1,1,1])

    def test_outage_month_is_not_week(self):
        date=fetch.dt.date
        # January 2027 starts in the last week of December 2026.
        records=[{'id':1,'startDate':'2026-12-31','locations':['JP','US']},
                 {'id':2,'startDate':'2027-01-02','locations':['JP']}]
        with patch.object(extra,'radar',return_value={'annotations':records+records}),patch.object(extra,'today',date(2027,1,3)),patch.object(extra,'week',date(2026,12,28)):
            r=extra.outages()
            self.assertEqual(r['W02']['v'],2)
            self.assertEqual(r['C03']['bins'][:2],[1,0])
            self.assertEqual(r['C03']['from'],'2027-01-01')

    def test_device_column_uses_previous_seven_days(self):
        with patch.object(extra,'radar',return_value={'summary_0':{'mobile':'30.06','desktop':'69.94'}}),patch.object(extra.time,'sleep'):
            r=extra.c04()
            self.assertEqual(r['bins'],[30.1]*16)
            self.assertEqual(r['to'],str(fetch.yesterday))
            self.assertEqual(r['from'],str(fetch.today-fetch.dt.timedelta(days=7)))

    def test_partial_data_gaps(self):
        key='C08'
        old=fetch.comparisons([10]*8+[None]*8,'人',2024,2024,'year','')
        new=fetch.comparisons([9]*5+[None]*11,'人',2024,2024,'year','')
        self.assertEqual(build.merge(key,new,old)['bins'],old['bins'])
        with patch.object(indicators,'obj',return_value=[]):
            self.assertRaises(ValueError,indicators.w06)

    def test_leap_month(self):
        dt=fetch.dt
        records=[{'timestamp':str(dt.date(2024,2,d)),'new_pages':3} for d in range(1,30)]
        with patch.object(indicators,'today',dt.date(2024,3,10)),patch.object(indicators,'obj',return_value={'items':[{'project':'ja.wikipedia','page-type':'content','granularity':'daily','results':records}]}):
            self.assertEqual(indicators.t06()['v'],87)
            records.pop()
            self.assertRaises(LookupError,indicators.t06)

    def test_source_registry(self):
        for key,entry in build.sources.items():
            self.assertTrue(entry['url'].startswith('https://'))
            for name in ['name','method','license','source']:self.assertTrue(entry[name])
        for x in build.json.loads(build.OUT.read_bytes())['items'].values():
            if x['state']=='missing':continue
            self.assertTrue(x['from'] and x['to'] and x['period'])
