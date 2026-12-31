"""Offline contract tests. No fixture data is written to the feed."""
import unittest
from unittest.mock import patch
import build, fetch, sources_extra as extra

class Contract(unittest.TestCase):
    def test_completeness(self):
        self.assertEqual(len(build.EXPECTED),20)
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
            self.assertEqual(w['C03']['bins'][:3],[1,1,0])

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
