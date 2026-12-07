"""Integration coverage for the six V4 workflows."""
from test_server import Integration
from urllib.request import Request
from urllib.error import HTTPError
import json, time, v4, unittest
from datetime import datetime, timezone
from server import TOPICS

class V4Checks(Integration):
    # Do not repeat inherited V3 tests in this class.
    def test_features(self):
        self.login()
        # Role permissions, stored identities, revocation.
        p='staff-password-long-123'
        for name,role in [('moderator01','moderator'),('analyst01','analyst')]:
            self.assertEqual(self.call(self.admin,'staff/create',{'username':name,'role':role,'password':p})[0],200)
        mod=self.client(); analyst=self.client()
        self.assertEqual(self.call(mod,'login',{'username':'moderator01','password':p})[0],200)
        self.assertEqual(self.call(analyst,'login',{'username':'analyst01','password':p})[0],200)
        self.assertEqual(self.call(analyst,'staff/create',{'username':'nope','role':'analyst','password':p})[0],403)
        self.assertEqual(self.call(mod,'delete-report',{'code':'none'})[0],403)
        self.assertEqual(self.call(analyst,'review',{'code':'none','status':'approved'})[0],403)
        code=self.report('BLR-012')
        self.assertEqual(self.call(analyst,'admin')[1]['reports'],[])
        self.assertEqual(self.call(mod,'admin')[1]['compass'],[])
        self.assertEqual(self.call(mod,'admin')[1]['staff'],[])
        row=self.call(mod,'admin')[1]['reports'][0]
        self.assertEqual(self.call(mod,'review',{'code':row['code'],'status':'approved'})[0],200)
        # Local multifilter aggregate; no identifiers. Historical total remains unchanged.
        month=datetime.now(timezone.utc).strftime('%Y-%m')
        data=self.call(self.public,'analysis',{'month':month,'area':'BLR-012','category':'Support access','status':'approved'})[1]
        self.assertEqual(data['total'],1); self.assertNotIn(code,json.dumps(data))
        self.assertEqual(self.call(self.public,'analysis',{'area':'BLR-015'})[1]['total'],0)
        self.assertEqual(self.call(self.public,'analysis',{'month':'2026-99'})[0],400)
        # Petition lifecycle pending -> approved -> under review -> resolved; only open votes.
        _,pnew=self.call(self.public,'petitions',{'topic':TOPICS[0],'area':'BLR-012'})
        pid=pnew['id']; self.assertEqual(pnew['state'],'pending')
        self.assertFalse(any(x['id']==pid for x in self.call(self.public,'petitions')[1]['items']))
        self.assertEqual(self.call(self.public,'vote',{'id':pid})[0],409)
        self.assertEqual(self.call(analyst,'petition/review',{'id':pid,'state':'open'})[0],403)
        self.assertEqual(self.call(mod,'petition/review',{'id':pid,'state':'resolved'})[0],409)
        self.assertEqual(self.call(mod,'petition/review',{'id':pid,'state':'open'})[0],200)
        self.assertTrue(self.call(self.public,'vote',{'id':pid})[1]['added'])
        self.assertFalse(self.call(self.public,'vote',{'id':pid})[1]['added'])
        self.assertEqual(self.call(mod,'petition/review',{'id':pid,'state':'under_review'})[0],200)
        self.assertEqual(self.call(self.public,'vote',{'id':pid})[0],409)
        self.assertEqual(self.call(mod,'petition/review',{'id':pid,'state':'resolved'})[0],200)
        current=next(x for x in self.call(self.public,'petitions')[1]['items'] if x['id']==pid)
        self.assertEqual(current['state'],'resolved');self.assertEqual(current['area'],'BLR-012')
        self.assertEqual([x['state'] for x in current['events']],['open','under_review','resolved'])
        # Downloaded transparency CSV and HTML have no receipts.
        r=self.call(self.public,'transparency',{'month':month})[1]
        self.assertEqual(r['local']['total'],1);self.assertEqual(r['votes_cast'],1);self.assertEqual(r['petitions_submitted'],1)
        for fmt in ('csv','html'):
            with self.public.open(self.url+'/api/transparency.'+fmt+'?month='+month) as f:
                self.assertIn('attachment',f.headers['Content-Disposition'])
                blob=f.read().decode('utf-8-sig')
                self.assertIn('FICTIONAL',blob);self.assertNotIn(code,blob)
        self.assertEqual(self.call(self.public,'transparency',{'month':'2026-01'})[1]['imported'],72)
        # MFA setup, reject replay and bad code, one-time recovery.
        _,setup=self.call(mod,'account/mfa/start',{'password':p})
        otp=v4.totp(setup['secret'],int(time.time())//30)
        _,enabled=self.call(mod,'account/mfa/enable',{'password':p,'otp':otp})
        recovery=enabled['recovery'];self.assertTrue(self.call(mod,'admin')[1]['principal']['mfa'])
        other=self.client()
        self.assertEqual(self.call(other,'login',{'username':'moderator01','password':p,'otp':otp})[0],403)
        self.assertEqual(self.call(other,'login',{'username':'moderator01','password':p,'otp':recovery})[0],200)
        self.assertEqual(self.call(self.client(),'login',{'username':'moderator01','password':p,'otp':recovery})[0],403)
        self.assertEqual(self.call(self.admin,'staff/update',{'username':'moderator01','action':'disable'})[0],200)
        self.assertEqual(self.call(other,'admin')[0],403)
        self.stop();self.start()
        self.login()
        self.assertEqual(self.call(self.public,'analysis',{'area':'BLR-012'})[1]['total'],1)
        self.assertEqual(next(x for x in self.call(self.admin,'admin')[1]['staff'] if x['username']=='moderator01')['active'],0)
        self.assertEqual(next(x for x in self.call(self.public,'petitions')[1]['items'] if x['id']==pid)['state'],'resolved')
        self.assertTrue(any('moderator01 / report approved'==x['action'] for x in self.call(self.admin,'admin')[1]['audit']))
    # Test actual clean routes.
    def test_v4_routes(self):
        for path in ('/dossiers','/dossier/BLR-012','/analysis','/transparency','/academy'):
            with self.public.open(self.url+path) as r: self.assertEqual(r.status,200)
# Avoid duplicate inherited cases while inheriting fixtures.
for name in list(Integration.__dict__):
    if name.startswith('test_'): setattr(V4Checks,name,None)
if __name__=='__main__': unittest.main()
