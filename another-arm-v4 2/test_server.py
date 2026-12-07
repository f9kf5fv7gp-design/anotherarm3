import http.cookiejar, json, pathlib, tempfile, threading, unittest
from urllib.request import build_opener, HTTPCookieProcessor, Request
from urllib.error import HTTPError
from server import make_server, TOPICS

class Integration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.db=str(pathlib.Path(self.tmp.name)/'test.sqlite3')
        self.pw='test-password-very-long'
        self.start()
        self.public=self.client()
        self.admin=self.client()
    def start(self):
        self.server=make_server('127.0.0.1',0,self.db,self.pw)
        self.url='http://127.0.0.1:'+str(self.server.server_port)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
    def stop(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join()
    def tearDown(self):
        self.stop(); self.tmp.cleanup()
    def client(self): return build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def call(self,c,path,data=None,headers=None):
        req=Request(self.url+'/api/'+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json',**(headers or {})})
        try:
            with c.open(req,timeout=5) as r: return r.status,json.load(r)
        except HTTPError as r: return r.code,json.load(r)
    def login(self):
        self.assertEqual(self.call(self.admin,'login',{'password':self.pw})[0],200)
    def report(self,area='North'):
        status,d=self.call(self.public,'report',{'fictional':True,'area':area,'category':'Support access'})
        self.assertEqual(status,200); return d['code']
    def test_auth_and_logout(self):
        self.assertEqual(self.call(self.public,'admin')[0],403)
        self.assertEqual(self.call(self.public,'review',{'status':'approved','code':'x'})[0],403)
        self.assertEqual(self.call(self.public,'delete-compass',{'id':'x'})[0],403)
        self.assertEqual(self.call(self.admin,'login',{'password':'wrong'})[0],403)
        self.login()
        self.assertEqual(self.call(self.admin,'admin')[0],200)
        self.assertEqual(self.call(self.admin,'logout',{})[0],200)
        self.assertEqual(self.call(self.admin,'admin')[0],403)
    def test_compass_each_step(self):
        self.assertEqual(self.call(self.public,'compass/start',{'fictional':False})[0],400)
        _,session=self.call(self.public,'compass/start',{'fictional':True})
        self.login()
        self.assertEqual(self.call(self.public,'compass/step',{**session,'step':1,'answer':'Medical'})[0],409)
        self.assertEqual(self.call(self.public,'compass/step',{**session,'key':'incorrect','step':0,'answer':'Unsafe'})[0],404)
        for i,answer in enumerate(['Unsafe','Medical','Not now']):
            self.assertEqual(self.call(self.public,'compass/step',{**session,'step':i,'answer':answer})[0],200)
            _,records=self.call(self.admin,'admin')
            self.assertEqual(len(json.loads(records['compass'][0]['answers'])),i+1)
            self.assertEqual(records['compass'][0]['complete'],int(i==2))
        self.assertNotIn(session['key'],json.dumps(records))
        self.assertEqual(self.call(self.admin,'delete-compass',{'id':session['id']})[0],200)
        self.assertEqual(self.call(self.admin,'admin')[1]['compass'],[])
    def test_report_tracking_stats_and_deletion(self):
        self.assertEqual(self.call(self.public,'report',{'fictional':False,'area':'North','category':'Support access'})[0],400)
        codes=[self.report() for _ in range(5)]
        self.assertEqual(len(set(codes)),5)
        self.assertEqual(self.call(self.public,'track',{'code':codes[0]})[1]['status'],'pending')
        self.assertEqual(self.call(self.public,'track',{'code':'invalid'})[1]['status'],'Not found')
        self.login()
        rows=self.call(self.admin,'admin')[1]['reports']
        self.assertFalse(any(code in json.dumps(rows) for code in codes))
        for i,row in enumerate(rows):
            self.assertEqual(self.call(self.admin,'review',{'code':row['code'],'status':'approved'})[0],200)
            stats=self.call(self.public,'stats')[1]
            self.assertEqual(stats['published_total'],5 if i==4 else 0)
        self.assertEqual(self.call(self.public,'track',{'code':codes[0]})[1]['status'],'approved')
        self.assertEqual(self.call(self.admin,'review',{'code':rows[0]['code'],'status':'rejected'})[0],200)
        self.assertEqual(self.call(self.public,'stats')[1]['published_total'],0)
        self.assertEqual(self.call(self.admin,'delete-report',{'code':rows[0]['code']})[0],200)
        self.assertEqual(len(self.call(self.admin,'admin')[1]['reports']),4)
    def test_petition_and_restart(self):
        self.assertEqual(self.call(self.public,'petitions',{'topic':'anything else'})[0],400)
        status,proposal=self.call(self.public,'petitions',{'topic':TOPICS[0]}); self.assertEqual(status,200)
        pid=proposal['id']; self.login()
        self.assertEqual(self.call(self.admin,'petition/review',{'id':pid,'state':'open'})[0],200)
        self.assertTrue(self.call(self.public,'vote',{'id':pid})[1]['added'])
        self.assertFalse(self.call(self.public,'vote',{'id':pid})[1]['added'])
        self.assertTrue(self.call(self.client(),'vote',{'id':pid})[1]['added'])
        code=self.report()
        _,session=self.call(self.public,'compass/start',{'fictional':True})
        self.call(self.public,'compass/step',{**session,'step':0,'answer':'Safe'})
        self.stop();self.start()
        self.assertEqual(self.call(self.public,'petitions')[1]['items'][0]['votes'],2)
        self.assertEqual(self.call(self.public,'track',{'code':code})[1]['status'],'pending')
        self.login()
        self.assertEqual(json.loads(self.call(self.admin,'admin')[1]['compass'][0]['answers']),['Safe'])
    def test_imported_pilot_and_local_aggregation(self):
        d=self.call(self.public,'pilot')[1]
        self.assertEqual(d['total'],658)
        self.assertEqual(len(d['circles']),30)
        self.assertEqual(len(d['notices']),15)
        for row in d['circles']:
            self.assertEqual(sum(row['categories'].values()),row['count'])
            self.assertEqual(sum(row['verification'].values()),row['count'])
        p=self.call(self.public,'petitions')[1]['items'][0]
        self.assertEqual(p['topic'],'Peace of thw world')
        self.assertEqual(p['votes'],2)
        self.assertEqual(self.call(self.public,'vote',{'id':p['id']})[0],200)
        self.assertEqual(self.call(self.public,'petitions')[1]['items'][0]['votes'],3)
        for i in range(5): self.report('BLR-012')
        self.login()
        for row in self.call(self.admin,'admin')[1]['reports']:
            self.assertEqual(self.call(self.admin,'review',{'code':row['code'],'status':'approved'})[0],200)
        d=self.call(self.public,'pilot')[1]
        self.assertEqual(d['local_counts']['BLR-012'],5)
        self.assertEqual(d['total'],658)
        self.assertEqual(d['local_total'],5)
    def test_immediate_report_aggregates(self):
        status,receipt=self.call(self.public,'report',{'fictional':True,'area':'BLR-012','category':'Sexual assault'})
        self.assertEqual(status,200)
        code=receipt['code']
        for endpoint in ('pilot','stats'):
            d=self.call(self.public,endpoint)[1]
            self.assertEqual(d['combined_total'],659)
            self.assertEqual(d['local_total'],1)
            self.assertEqual(d['local_counts']['BLR-012'],1)
            self.assertEqual(d['local_area_categories']['BLR-012']['Sexual assault'],1)
            self.assertEqual(d['local_review']['pending'],1)
            self.assertEqual(sum(d['local_monthly'].values()),1)
            self.assertEqual(d['local_groups'],[{'area':'BLR-012','category':'Sexual assault','status':'pending','n':1}])
            self.assertNotIn(code,json.dumps(d))
        self.login()
        row=self.call(self.admin,'admin')[1]['reports'][0]
        self.assertEqual(self.call(self.admin,'review',{'code':row['code'],'status':'rejected'})[0],200)
        d=self.call(self.public,'pilot')[1]
        self.assertEqual(d['combined_total'],659)
        self.assertEqual(d['local_review']['rejected'],1)
        self.assertEqual(d['local_review']['pending'],0)
        self.assertEqual(self.call(self.public,'track',{'code':code})[1]['status'],'rejected')
        self.stop(); self.start()
        self.assertEqual(self.call(self.public,'pilot')[1]['combined_total'],659)
        self.login()
        self.assertEqual(self.call(self.admin,'delete-report',{'code':row['code']})[0],200)
        self.assertEqual(self.call(self.public,'pilot')[1]['combined_total'],658)
    def test_cross_origin_and_public_assets(self):
        self.assertEqual(self.call(self.public,'login',{'password':self.pw},{'Origin':'https://example.org'})[0],403)
        for path in ('/','/admin','/public/style.css','/public/app.js','/public/mobile.js','/public/mobile.css'):
            with self.public.open(self.url+path) as r:
                self.assertEqual(r.status,200)
                self.assertIn('no-store',r.headers['Cache-Control'])
        for path in ('/server.py','/data/arm-v2.sqlite3','/../server.py'):
            with self.assertRaises(HTTPError) as cm: self.public.open(self.url+path)
            self.assertEqual(cm.exception.code,404)
if __name__=='__main__': unittest.main()
