import base64, http.client, json, tempfile, threading, unittest
from server import make_server
class GateChecks(unittest.TestCase):
    def test_all_routes_guarded(self):
        with tempfile.TemporaryDirectory() as folder:
            pw='a-separate-staging-test-password-123'
            server=make_server('127.0.0.1',0,folder+'/test.sqlite3','administrator-test-password',gate_password=pw)
            t=threading.Thread(target=server.serve_forever,daemon=True); t.start()
            try:
                def req(path,auth=None,body=None):
                    c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                    headers={}
                    if auth: headers['Authorization']='Basic '+base64.b64encode(auth.encode()).decode()
                    if body is not None: headers['Content-Type']='application/json'
                    c.request('GET' if body is None else 'POST',path,body=None if body is None else json.dumps(body),headers=headers)
                    r=c.getresponse(); result=(r.status,r.read(),dict(r.getheaders()));c.close();return result
                for path in ('/','/admin','/public/app.js','/public/mobile.js','/public/mobile.css','/api/pilot','/api/admin','/api/petitions'):
                    self.assertEqual(req(path)[0],401,path)
                self.assertEqual(req('/api/report',body={'fictional':True,'area':'BLR-012','category':'Sexual assault'})[0],401)
                self.assertEqual(req('/api/health')[0],200)
                self.assertEqual(req('/','pilot:wrong')[0],401)
                self.assertEqual(req('/','pilot:'+pw)[0],200)
                self.assertEqual(req('/api/pilot','pilot:'+pw)[0],200)
                self.assertEqual(req('/api/admin','pilot:'+pw)[0],403)
                self.assertEqual(req('/api/login','pilot:'+pw,{'password':'administrator-test-password'})[0],200)
            finally:
                server.shutdown();server.server_close();t.join()
if __name__=='__main__': unittest.main()
