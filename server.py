"""Another ARM staging server, with SQLite or PostgreSQL storage."""
import argparse, base64, binascii, getpass, hashlib, hmac, json, os, re, secrets, sqlite3, time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
import v4
import pgstore

from pilot import SNAPSHOT,BY_ID,CATEGORIES
ROOT = Path(__file__).resolve().parent
AREAS = ['North','South','East','West','Central'] + list(BY_ID)
CATS = ['Support access','Institutional concern','Other fictional concern'] + CATEGORIES
QUESTIONS = [
 ['Safe','Unsafe','Unsure','Prefer not to answer'],
 ['Medical','Legal','Emotional','None','Prefer not to answer'],
 ['Trusted person','Professional','Not now','Prefer not to answer']
]
TOPICS = ['Improve access to support services','Publish clearer complaint procedures','Expand staff safeguarding training','Improve accessibility of public services']
STATUS = ['pending','approved','rejected']
def token(): return secrets.token_urlsafe(32)
def digest(s): return hashlib.sha256(s.encode()).hexdigest()
def now(): return int(time.time())
def derive(password,salt):
    if hasattr(hashlib,'scrypt'): return hashlib.scrypt(password.encode(),salt=salt,n=16384,r=8,p=1)
    if hasattr(hashlib,'pbkdf2_hmac'): return hashlib.pbkdf2_hmac('sha256',password.encode(),salt,600000)
    raise RuntimeError('This Python lacks secure password hashing. Install Homebrew Python.')
class Problem(Exception):
    def __init__(self,status,message): self.status,self.message=status,message

class Store:
    def __init__(self,path,password,secure=False,gate_password=None):
        if len(password)<16: raise ValueError('Admin password must be at least 16 characters.')
        if gate_password is not None:
            if len(gate_password)<24 or gate_password==password:
                raise ValueError('Staging password must be different from admin password and at least 24 characters.')
        self.gate_digest=digest('pilot:'+gate_password) if gate_password is not None else None
        self.path,self.secure=path,secure
        salt=secrets.token_bytes(16)
        self.salt=salt
        self.password=derive(password,salt)
        if not pgstore.is_postgres(path): Path(path).parent.mkdir(parents=True,exist_ok=True)
        with self.db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS reports(code_hash TEXT PRIMARY KEY, ref TEXT UNIQUE NOT NULL, area TEXT NOT NULL, category TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending', created INTEGER NOT NULL, updated INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS compass(id TEXT PRIMARY KEY, key_hash TEXT NOT NULL, answers TEXT NOT NULL, created INTEGER NOT NULL, updated INTEGER NOT NULL, complete INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS petitions(id INTEGER PRIMARY KEY, topic TEXT UNIQUE NOT NULL, created INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS votes(pid INTEGER NOT NULL REFERENCES petitions(id) ON DELETE CASCADE, voter TEXT NOT NULL, created INTEGER NOT NULL, PRIMARY KEY(pid,voter));
            CREATE TABLE IF NOT EXISTS sessions(key_hash TEXT PRIMARY KEY, expires INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, action TEXT NOT NULL, record TEXT NOT NULL, created INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS imported_petitions(topic TEXT PRIMARY KEY, baseline INTEGER NOT NULL, area TEXT NOT NULL, description TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS limits(bucket TEXT PRIMARY KEY, count INTEGER NOT NULL, expires INTEGER NOT NULL);
            """)
            c.execute("INSERT OR IGNORE INTO petitions(topic,created) VALUES(?,?)",('Peace of thw world',1791072000))
            c.execute("INSERT OR IGNORE INTO imported_petitions VALUES(?,?,?,?)",('Peace of thw world',2,'Electronic City North','Peace xyz in states, countries, world. Hello world, any more fillers?'))
            v4.init(c)
        if not pgstore.is_postgres(path):
            try: os.chmod(path,0o600)
            except OSError: pass
    @contextmanager
    def db(self):
        if pgstore.is_postgres(self.path):
            with pgstore.connect(self.path) as c: yield c
            return
        c=sqlite3.connect(self.path,timeout=10)
        c.row_factory=sqlite3.Row
        c.execute('PRAGMA foreign_keys=ON')
        c.execute('PRAGMA busy_timeout=10000')
        try:
            with c: yield c
        finally: c.close()
    def limit(self,key,max_count,seconds):
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute('DELETE FROM limits WHERE expires<=?',(now(),))
            c.execute('INSERT OR IGNORE INTO limits VALUES(?,0,?)',(key,now()+seconds))
            c.execute('UPDATE limits SET count=count+1 WHERE bucket=?',(key,))
            blocked=c.execute('SELECT count FROM limits WHERE bucket=?',(key,)).fetchone()[0]>max_count
        if blocked: raise Problem(429,'Too many requests. Try again later.')
    def auth(self,key):
        with self.db() as c: return v4.principal(c,key)
    def verify_password(self,row,password):
        if not v4.good_pw(password): return False
        if row['username']=='owner': return hmac.compare_digest(derive(password,self.salt),self.password)
        return hmac.compare_digest(v4.staff_hash(password,row['salt']),row['password_hash'])
    def audit(self,c,action,record,actor='owner'):
        c.execute('INSERT INTO audit(action,record,created) VALUES(?,?,?)',(actor+' / '+action,record,now()))
class Handler(BaseHTTPRequestHandler):
    server_version='AnotherARM-Staging'
    def log_message(self,*args): pass # Never log receipts, session keys or answers.
    @property
    def store(self): return self.server.store
    def cookie(self,name):
        try:
            jar=SimpleCookie(self.headers.get('Cookie',''))
            return jar[name].value if name in jar else ''
        except Exception: return ''
    def set_cookie(self,name,value,max_age):
        self.cookies.append(f'{name}={value}; Path=/; HttpOnly; SameSite=Strict; Max-Age={max_age}'+('; Secure' if self.store.secure else ''))
    def respond(self,status,body,kind='application/json',download=None):
        if kind=='application/json': body=json.dumps(body,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(body)))
        if download: self.send_header('Content-Disposition','attachment; filename='+download)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        for cookie in self.cookies: self.send_header('Set-Cookie',cookie)
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self): self.handle_request(False)
    def do_POST(self): self.handle_request(True)
    def handle_request(self,post):
        self.cookies=[]
        try:
            path=urlsplit(self.path).path
            if path=='/api/health' and not post:
                return self.respond(200,{'ok':True})
            if self.store.gate_digest:
                header=self.headers.get('Authorization','')
                valid=False
                if header.startswith('Basic ') and len(header)<2048:
                    try:
                        raw=base64.b64decode(header[6:],validate=True).decode('utf-8')
                        valid=hmac.compare_digest(digest(raw),self.store.gate_digest)
                    except (ValueError,UnicodeError,binascii.Error): pass
                if not valid:
                    self.store.limit('gate:'+digest(self.client_address[0]),25,300)
                    body=b'{"error":"Private staging preview. Authentication required."}'
                    self.send_response(401)
                    self.send_header('WWW-Authenticate','Basic realm="Another ARM private staging", charset="UTF-8"')
                    self.send_header('Cache-Control','no-store')
                    self.send_header('Content-Type','application/json')
                    self.send_header('Content-Length',str(len(body)))
                    self.end_headers()
                    return self.wfile.write(body)
            if not path.startswith('/api/'):
                if post: raise Problem(405,'Method not allowed.')
                files={'/':('index.html','text/html'),'/admin':('index.html','text/html'),'/public/app.js':('app.js','text/javascript'),'/public/style.css':('style.css','text/css'),'/public/mobile.css':('mobile.css','text/css'),'/public/mobile.js':('mobile.js','text/javascript')}
                if path not in files:
                    if path in ('/help','/compass','/medical','/rights','/resources','/map','/explore','/action','/petitions','/accountability','/track','/report','/reports','/dossiers','/analysis','/transparency','/academy','/learn','/simulator','/methodology','/about') or (path.startswith(('/circles/','/dossier/')) and path.split('/')[-1] in BY_ID): path='/'
                    else: raise Problem(404,'Page not found.')
                f,kind=files[path]
                return self.respond(200,(ROOT/'public'/f).read_bytes(),kind)
            data={}
            if not post and path in ('/api/transparency.csv','/api/transparency.html'):
                month=parse_qs(urlsplit(self.path).query).get('month',[''])[0]
                if not re.fullmatch(r'20\d{2}-(0[1-9]|1[0-2])',month): raise Problem(400,'Select a valid month.')
                with self.store.db() as c: report=v4.transparency(c,month)
                kind='csv' if path.endswith('.csv') else 'html'
                body=v4.csv_report(report) if kind=='csv' else v4.html_report(report)
                return self.respond(200,body,'text/csv; charset=utf-8' if kind=='csv' else 'text/html; charset=utf-8',download='another-arm-'+month+'.'+kind)
            if post:
                origin=self.headers.get('Origin')
                expected=os.environ.get('RENDER_EXTERNAL_URL') or (('https' if self.store.secure else 'http')+'://'+self.headers.get('Host',''))
                if (origin and origin!=expected) or self.headers.get('Sec-Fetch-Site') not in (None,'same-origin','none'): raise Problem(403,'Cross-origin request denied.')
                if self.headers.get_content_type()!='application/json': raise Problem(415,'JSON required.')
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=8192: raise Problem(400,'Invalid request size.')
                data=json.loads(self.rfile.read(n))
                if not isinstance(data,dict): raise Problem(400,'Invalid request.')
            return self.respond(200,self.route(path[5:],post,data))
        except Problem as e: self.respond(e.status,{'error':e.message})
        except (ValueError,TypeError,UnicodeError): self.respond(400,{'error':'Invalid request.'})
        except (sqlite3.Error,OSError,pgstore.DatabaseUnavailable): self.respond(503,{'error':'Service temporarily unavailable.'})
    def route(self,route,post,d):
        s=self.store
        ip=digest(self.client_address[0])
        admin=self.cookie('arm_admin')
        if post: s.limit('write:'+ip,180,60)
        principal=s.auth(admin) if admin else None
        owner_only=('delete-compass','delete-report','staff/create','staff/update')
        moderation=('review','petition/review')
        account_routes=('account/mfa/start','account/mfa/enable','account/mfa/disable')
        if route in ('admin','logout',*owner_only,*moderation,*account_routes) and not principal: raise Problem(403,'Admin sign-in required.')
        if route in owner_only and principal['role']!='owner': raise Problem(403,'Owner permission required.')
        if route in moderation and principal['role'] not in ('owner','moderator'): raise Problem(403,'Moderator permission required.')
        actor=principal['username'] if principal else 'guest'
        if route=='health' and not post: return {'ok':True,'mode':'fictional-staging'}
        if route=='login' and post:
            s.limit('login:'+ip,12,300)
            username=d.get('username','owner'); pw=d.get('password')
            if not v4.clean_user(username) or not v4.good_pw(pw): raise Problem(403,'Incorrect credentials.')
            with s.db() as c:
                c.execute('BEGIN IMMEDIATE')
                row=c.execute('SELECT * FROM staff WHERE username=? AND active=1',(username,)).fetchone()
                if not row or not s.verify_password(row,pw): raise Problem(403,'Incorrect credentials.')
                if row['otp_secret']:
                    code=d.get('otp','')
                    matched=v4.matched_counter(row['otp_secret'],code,row['otp_last'])
                    if matched is not None: c.execute('UPDATE staff SET otp_last=? WHERE username=?',(matched,username))
                    elif isinstance(code,str) and row['recovery_hash'] and hmac.compare_digest(v4.hash_key(code),row['recovery_hash']):
                        c.execute('UPDATE staff SET recovery_hash=NULL WHERE username=?',(username,))
                    else: raise Problem(403,'A valid fresh authenticator or recovery code is required.')
                key=token()
                c.execute('DELETE FROM staff_sessions WHERE expires<=? OR key_hash=?',(now(),digest(admin)))
                c.execute('INSERT INTO staff_sessions VALUES(?,?,?)',(digest(key),username,now()+3600))
                s.audit(c,'login','account',username)
            self.set_cookie('arm_admin',key,3600); return {'ok':True}
        if route=='logout' and post:
            with s.db() as c: c.execute('DELETE FROM staff_sessions WHERE key_hash=?',(digest(admin),))
            self.set_cookie('arm_admin','',0); return {'ok':True}
        if route=='admin' and not post:
            with s.db() as c:
                return {'principal':principal,
                'reports':[dict(r) for r in c.execute('SELECT ref AS code,area,category,status,created,updated FROM reports ORDER BY created DESC')] if principal['role']!='analyst' else [],
                'compass':[dict(r) for r in c.execute('SELECT id,answers,complete,created,updated FROM compass ORDER BY updated DESC')] if principal['role']=='owner' else [],
                'audit':[dict(r) for r in c.execute('SELECT action,record,created FROM audit ORDER BY id DESC LIMIT 50')] if principal['role']=='owner' else [],
                'petitions':v4.petitions(c,True) if principal['role'] in ('owner','moderator') else [],
                'staff':[dict(r) for r in c.execute('SELECT username,role,active,otp_secret IS NOT NULL AS mfa FROM staff ORDER BY username')] if principal['role']=='owner' else []}
        if route=='staff/create' and post:
            username,role,pw=d.get('username'),d.get('role'),d.get('password')
            if not v4.clean_user(username) or username=='owner' or role not in ('moderator','analyst') or not v4.good_pw(pw): raise Problem(400,'Use a unique alias, allowed role, and password of at least 16 characters.')
            salt=secrets.token_bytes(16); hashed=v4.staff_hash(pw,salt)
            with s.db() as c:
                if c.execute('SELECT 1 FROM staff WHERE username=?',(username,)).fetchone(): raise Problem(409,'Alias already exists.')
                c.execute('INSERT INTO staff(username,role,salt,password_hash) VALUES(?,?,?,?)',(username,role,salt,hashed))
                s.audit(c,'staff created',username,actor)
            return {'ok':True}
        if route=='staff/update' and post:
            username,action=d.get('username'),d.get('action')
            if not v4.clean_user(username) or username=='owner' or action not in ('disable','enable','reset'): raise Problem(400,'Invalid account action.')
            with s.db() as c:
                row=c.execute('SELECT * FROM staff WHERE username=?',(username,)).fetchone()
                if not row: raise Problem(404,'Account not found.')
                if action=='reset':
                    pw=d.get('password')
                    if not v4.good_pw(pw): raise Problem(400,'Password must be at least 16 characters.')
                    salt=secrets.token_bytes(16)
                    c.execute('UPDATE staff SET salt=?,password_hash=?,otp_secret=NULL,otp_pending=NULL,otp_last=-1,recovery_hash=NULL WHERE username=?',(salt,v4.staff_hash(pw,salt),username))
                else: c.execute('UPDATE staff SET active=? WHERE username=?',(int(action=='enable'),username))
                c.execute('DELETE FROM staff_sessions WHERE username=?',(username,))
                s.audit(c,'staff '+action,username,actor)
            return {'ok':True}
        if route in account_routes and post:
            s.limit('mfa:'+ip,12,300)
            with s.db() as c:
                c.execute('BEGIN IMMEDIATE')
                row=c.execute('SELECT * FROM staff WHERE username=?',(actor,)).fetchone()
                if not s.verify_password(row,d.get('password')): raise Problem(403,'Re-enter your account password.')
                if route.endswith('/start'):
                    if row['otp_secret']: raise Problem(409,'MFA already enabled.')
                    secret=base64.b32encode(secrets.token_bytes(20)).decode().rstrip('=')
                    c.execute('UPDATE staff SET otp_pending=? WHERE username=?',(secret,actor))
                    return {'secret':secret}
                if route.endswith('/enable'):
                    if not row['otp_pending'] or row['otp_secret']: raise Problem(409,'Start setup first.')
                    matched=v4.matched_counter(row['otp_pending'],d.get('otp'))
                    if matched is None: raise Problem(400,'Authenticator code is incorrect.')
                    recovery=secrets.token_urlsafe(24)
                    c.execute('UPDATE staff SET otp_secret=otp_pending,otp_pending=NULL,otp_last=?,recovery_hash=? WHERE username=?',(matched,v4.hash_key(recovery),actor))
                    c.execute('DELETE FROM staff_sessions WHERE username=? AND key_hash!=?',(actor,digest(admin)))
                    s.audit(c,'MFA enabled',actor,actor)
                    return {'recovery':recovery}
                if not row['otp_secret']: raise Problem(409,'MFA is not enabled.')
                code=d.get('otp','')
                if v4.matched_counter(row['otp_secret'],code,row['otp_last']) is None and not (isinstance(code,str) and row['recovery_hash'] and hmac.compare_digest(v4.hash_key(code),row['recovery_hash'])): raise Problem(403,'Valid fresh code required.')
                c.execute('UPDATE staff SET otp_secret=NULL,otp_pending=NULL,otp_last=-1,recovery_hash=NULL WHERE username=?',(actor,))
                c.execute('DELETE FROM staff_sessions WHERE username=? AND key_hash!=?',(actor,digest(admin)))
                s.audit(c,'MFA disabled',actor,actor)
                return {'ok':True}
        if route=='report' and post:
            if d.get('fictional') is not True or d.get('area') not in AREAS or d.get('category') not in CATS: raise Problem(400,'Only consented fictional choices are accepted.')
            code='ARM-'+token()
            with s.db() as c: c.execute('INSERT INTO reports VALUES(?,?,?,?,?,?,?)',(digest(code),secrets.token_hex(8),d['area'],d['category'],'pending',now(),now()))
            return {'code':code}
        if route=='track' and post:
            s.limit('track:'+ip,60,60)
            code=d.get('code')
            if not isinstance(code,str) or len(code)>100: raise Problem(400,'Invalid receipt.')
            with s.db() as c: row=c.execute('SELECT status FROM reports WHERE code_hash=?',(digest(code),)).fetchone()
            return {'status':row['status'] if row else 'Not found'}
        if route=='review' and post:
            if d.get('status') not in STATUS or not isinstance(d.get('code'),str): raise Problem(400,'Invalid review.')
            with s.db() as c:
                if not c.execute('UPDATE reports SET status=?,updated=? WHERE ref=?',(d['status'],now(),d['code'])).rowcount: raise Problem(404,'Report not found.')
                s.audit(c,'report '+d['status'],d['code'],actor)
            return {'ok':True}
        if route=='delete-report' and post:
            with s.db() as c:
                c.execute('DELETE FROM reports WHERE ref=?',(d.get('code'),))
                s.audit(c,'report deleted',str(d.get('code'))[:64],actor)
            return {'ok':True}
        if route=='compass/start' and post:
            if d.get('fictional') is not True: raise Problem(400,'Explicit test consent required.')
            key=token(); ident=secrets.token_hex(12)
            with s.db() as c: c.execute('INSERT INTO compass VALUES(?,?,?,?,?,0)',(ident,digest(key),'[]',now(),now()))
            return {'id':ident,'key':key}
        if route=='compass/step' and post:
            i=d.get('step'); answer=d.get('answer'); key=d.get('key'); ident=d.get('id')
            if type(i) is not int or not 0<=i<len(QUESTIONS) or answer not in QUESTIONS[i] or not isinstance(key,str) or not isinstance(ident,str): raise Problem(400,'Invalid fictional choice.')
            with s.db() as c:
                c.execute('BEGIN IMMEDIATE')
                r=c.execute('SELECT answers FROM compass WHERE id=? AND key_hash=?',(ident,digest(key))).fetchone()
                if not r: raise Problem(404,'Session not found.')
                answers=json.loads(r['answers'])
                if i>len(answers): raise Problem(409,'Complete previous steps first.')
                if i==len(answers): answers.append(answer)
                else: answers[i]=answer
                c.execute('UPDATE compass SET answers=?,updated=?,complete=? WHERE id=?',(json.dumps(answers),now(),int(len(answers)==len(QUESTIONS)),ident))
            return {'saved':True,'complete':len(answers)==len(QUESTIONS)}
        if route=='delete-compass' and post:
            with s.db() as c:
                c.execute('DELETE FROM compass WHERE id=?',(d.get('id'),))
                s.audit(c,'compass deleted',str(d.get('id'))[:64],actor)
            return {'ok':True}
        if route in ('pilot','stats') and not post:
            # Fictional, access-controlled staging only: aggregate every saved test
            # submission immediately. No codes, timestamps of individual rows or identities.
            with s.db() as c:
                groups=[dict(r) for r in c.execute("SELECT area,category,status,COUNT(*) AS n FROM reports GROUP BY area,category,status ORDER BY area,category,status")]
                months=[dict(r) for r in c.execute("SELECT strftime('%Y-%m',created,'unixepoch') AS month,COUNT(*) AS n FROM reports GROUP BY month ORDER BY month")]
            local={}; categories={}; review={k:0 for k in STATUS}; area_categories={}; area_status={}
            for r in groups:
                a,k,st,n=r['area'],r['category'],r['status'],r['n']
                local[a]=local.get(a,0)+n
                categories[k]=categories.get(k,0)+n
                review[st]=review.get(st,0)+n
                ac=area_categories.setdefault(a,{}); ac[k]=ac.get(k,0)+n
                ast=area_status.setdefault(a,{}); ast[st]=ast.get(st,0)+n
            # Keep legacy approved-only privacy threshold endpoint fields separate.
            approved=[{'area':a,'n':st.get('approved',0)} for a,st in area_status.items() if st.get('approved',0)>=5]
            details={'local_counts':local,'local_total':sum(local.values()),'local_categories':categories,
                     'local_review':review,'local_area_categories':area_categories,'local_area_status':area_status,
                     'local_monthly':{r['month']:r['n'] for r in months},'local_groups':groups,
                     'combined_total':SNAPSHOT['total']+sum(local.values())}
            if route=='pilot': return {**SNAPSHOT,**details}
            return {'areas':approved,'published_total':sum(r['n'] for r in approved),'threshold':5,**details}
        if route=='analysis' and post:
            for k,options in [('area',AREAS),('category',CATS),('status',STATUS)]:
                if d.get(k) not in (None,'') and d[k] not in options: raise Problem(400,'Invalid filter.')
            if d.get('month') and (not isinstance(d['month'],str) or not re.fullmatch(r'20\d{2}-(0[1-9]|1[0-2])',d['month'])): raise Problem(400,'Invalid month.')
            with s.db() as c: return v4.analysis(c,d)
        if route=='transparency' and post:
            month=d.get('month')
            if not isinstance(month,str) or not re.fullmatch(r'20\d{2}-(0[1-9]|1[0-2])',month): raise Problem(400,'Select a valid month.')
            with s.db() as c: return v4.transparency(c,month)
        if route=='petitions' and not post:
            with s.db() as c: return {'items':v4.petitions(c),'topics':TOPICS}
        if route=='petitions' and post:
            area=d.get('area','City-wide')
            if d.get('topic') not in TOPICS or area not in ['City-wide',*BY_ID]: raise Problem(400,'Choose a preset fictional petition and area.')
            with s.db() as c:
                c.execute('BEGIN IMMEDIATE')
                title=d['topic'] if area=='City-wide' else d['topic']+' — '+BY_ID[area]['name']
                if c.execute('SELECT 1 FROM petitions WHERE topic=?',(title,)).fetchone(): raise Problem(409,'This proposal already exists.')
                pid=c.execute('INSERT INTO petitions(topic,created) VALUES(?,?)',(title,now())).lastrowid
                c.execute("INSERT INTO petition_lifecycle VALUES(?,?,'pending',?)",(pid,area,now()))
                c.execute("INSERT INTO petition_events(pid,state,created) VALUES(?,'pending',?)",(pid,now()))
            return {'ok':True,'id':pid,'state':'pending'}
        if route=='petition/review' and post:
            pid,state=d.get('id'),d.get('state')
            if type(pid) is not int or state not in v4.LABELS: raise Problem(400,'Invalid petition action.')
            with s.db() as c:
                c.execute('BEGIN IMMEDIATE')
                r=c.execute('SELECT state FROM petition_lifecycle WHERE pid=?',(pid,)).fetchone()
                if not r: raise Problem(404,'Proposal not found.')
                if state not in v4.STAGES[r['state']]: raise Problem(409,'Invalid lifecycle transition.')
                c.execute('UPDATE petition_lifecycle SET state=?,updated=? WHERE pid=?',(state,now(),pid))
                c.execute('INSERT INTO petition_events(pid,state,created) VALUES(?,?,?)',(pid,state,now()))
                s.audit(c,'petition '+state,str(pid),actor)
            return {'ok':True}
        if route=='vote' and post:
            pid=d.get('id')
            if type(pid) is not int: raise Problem(400,'Invalid petition.')
            voter=self.cookie('arm_voter')
            if not re.fullmatch(r'[A-Za-z0-9_-]{43}',voter):
                voter=token(); self.set_cookie('arm_voter',voter,31536000)
            with s.db() as c:
                c.execute('BEGIN IMMEDIATE')
                if not c.execute("SELECT 1 FROM petition_lifecycle WHERE pid=? AND state='open'",(pid,)).fetchone(): raise Problem(409,'This petition is not open for votes.')
                added=c.execute('INSERT OR IGNORE INTO votes VALUES(?,?,?)',(pid,digest(voter),now())).rowcount
            return {'ok':True,'added':bool(added)}
        raise Problem(404,'Unknown endpoint.')

def make_server(host,port,db,password,secure=False,gate_password=None):
    server=ThreadingHTTPServer((host,port),Handler)
    server.store=Store(db,password,secure,gate_password)
    return server
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=int(os.environ.get('PORT','8000')))
    parser.add_argument('--db',default=os.environ.get('DATABASE_URL') or os.environ.get('DB_PATH',str(ROOT/'data'/'arm-v2.sqlite3')))
    args=parser.parse_args()
    cloud=os.environ.get('RENDER')=='true' or os.environ.get('ARM_CLOUD')=='1'
    gate_password=os.environ.get('STAGING_PASSWORD')
    if cloud and (not gate_password or len(gate_password)<24 or not os.environ.get('ADMIN_PASSWORD') or os.environ.get('HTTPS')!='1'):
        parser.error('Cloud staging requires ADMIN_PASSWORD, STAGING_PASSWORD (24+ chars), and HTTPS=1.')
    if cloud and not (pgstore.is_postgres(args.db) or args.db.startswith('/var/data/')):
        parser.error('Cloud staging requires DATABASE_URL or persistent DB_PATH under /var/data/.')
    password=os.environ.get('ADMIN_PASSWORD') or getpass.getpass('Create admin password (16+ characters): ')
    if not v4.good_pw(password): parser.error('Password must be 16–256 characters.')
    host=os.environ.get('ARM_BIND','127.0.0.1')
    if host not in ('127.0.0.1','localhost','::1') and not (gate_password and os.environ.get('HTTPS')=='1'):
        parser.error('Non-local binding requires STAGING_PASSWORD and HTTPS=1.')
    try:
        server=make_server(host,args.port,args.db,password,os.environ.get('HTTPS')=='1',gate_password)
    except pgstore.DatabaseUnavailable as e:
        parser.error(str(e))
    print(f'Another ARM TEST ONLY: http://{host}:{server.server_port} (Ctrl+C to stop)',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
