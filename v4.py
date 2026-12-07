"""Private fictional staging extensions. No individual records in public aggregates."""
import base64, csv, hashlib, hmac, io, re, secrets, struct, time, html
from datetime import datetime, timezone
from pilot import SNAPSHOT, BY_ID
REVIEW=['pending','approved','rejected']
ROLES=['owner','moderator','analyst']
STAGES={'pending':['open','rejected'],'open':['under_review','closed'],'under_review':['open','resolved','closed'],'rejected':['pending'],'resolved':[],'closed':[]}
LABELS={'pending':'Awaiting moderation','open':'Open for voting','under_review':'Under review','resolved':'Resolved','closed':'Closed','rejected':'Rejected'}
def now(): return int(time.time())
def hash_key(value): return hashlib.sha256(value.encode()).hexdigest()
def staff_hash(password,salt): return hashlib.pbkdf2_hmac('sha256',password.encode(),salt,600000)
def clean_user(u): return isinstance(u,str) and bool(re.fullmatch(r'[a-z][a-z0-9_-]{2,31}',u))
def good_pw(p): return isinstance(p,str) and 16<=len(p)<=256
def init(c):
    c.executescript("""
    CREATE TABLE IF NOT EXISTS staff(username TEXT PRIMARY KEY, role TEXT NOT NULL, salt BLOB, password_hash BLOB, active INTEGER NOT NULL DEFAULT 1, otp_secret TEXT, otp_pending TEXT, otp_last INTEGER DEFAULT -1, recovery_hash TEXT);
    CREATE TABLE IF NOT EXISTS staff_sessions(key_hash TEXT PRIMARY KEY, username TEXT NOT NULL REFERENCES staff(username), expires INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS petition_lifecycle(pid INTEGER PRIMARY KEY REFERENCES petitions(id) ON DELETE CASCADE, area TEXT NOT NULL, state TEXT NOT NULL, updated INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS petition_events(id INTEGER PRIMARY KEY, pid INTEGER NOT NULL REFERENCES petitions(id) ON DELETE CASCADE, state TEXT NOT NULL, created INTEGER NOT NULL);
    """)
    c.execute("INSERT OR IGNORE INTO staff(username,role,active) VALUES('owner','owner',1)")
    c.execute("""INSERT OR IGNORE INTO petition_lifecycle SELECT p.id,'City-wide','open',p.created FROM petitions p""")
    c.execute("""UPDATE petition_lifecycle SET area='BLR-096' WHERE pid IN (SELECT p.id FROM petitions p JOIN imported_petitions i ON p.topic=i.topic) AND area='City-wide'""")
    c.execute("""INSERT INTO petition_events(pid,state,created) SELECT l.pid,l.state,l.updated FROM petition_lifecycle l WHERE NOT EXISTS(SELECT 1 FROM petition_events e WHERE e.pid=l.pid)""")
def principal(c,key):
    if not key: return None
    r=c.execute('SELECT a.username,a.role,a.otp_secret IS NOT NULL AS mfa FROM staff_sessions s JOIN staff a ON s.username=a.username WHERE s.key_hash=? AND s.expires>? AND a.active=1',(hash_key(key),now())).fetchone()
    return dict(r) if r else None
def totp(secret,counter):
    k=base64.b32decode(secret+'='*((-len(secret))%8))
    h=hmac.new(k,struct.pack('>Q',counter),hashlib.sha1).digest(); off=h[-1]&15
    return f"{(struct.unpack('>I',h[off:off+4])[0]&0x7fffffff)%1000000:06d}"
def matched_counter(secret,code,last=-1):
    if not isinstance(code,str) or not re.fullmatch(r'\d{6}',code): return None
    n=now()//30
    for counter in (n,n-1,n+1):
        if counter>last and hmac.compare_digest(totp(secret,counter),code): return counter
    return None
def petitions(c,private=False):
    rows=c.execute("""SELECT p.id,p.topic,l.area,l.state,l.updated,p.created,COUNT(v.pid)+COALESCE(i.baseline,0) votes,COALESCE(i.baseline,0) imported_votes,i.description
    FROM petitions p JOIN petition_lifecycle l ON l.pid=p.id LEFT JOIN votes v ON p.id=v.pid LEFT JOIN imported_petitions i ON p.topic=i.topic
    """+("" if private else "WHERE l.state NOT IN ('pending','rejected') ")+ "GROUP BY p.id,p.topic,l.area,l.state,l.updated,p.created,i.baseline,i.description ORDER BY p.id DESC").fetchall()
    result=[dict(r) for r in rows]
    for r in result:
        r['events']=[dict(e) for e in c.execute("SELECT state,created FROM petition_events WHERE pid=? ORDER BY id",(r['id'],)) if private or e['state'] not in ('pending','rejected')]
    return result
def analysis(c,filters):
    where=[];args=[]
    for key,column in [('area','area'),('category','category'),('status','status')]:
        if filters.get(key): where.append(column+'=?');args.append(filters[key])
    if filters.get('month'): where.append("strftime('%Y-%m',created,'unixepoch')=?");args.append(filters['month'])
    sql=' WHERE '+' AND '.join(where) if where else ''
    rows=[dict(r) for r in c.execute("SELECT area,category,status,strftime('%Y-%m',created,'unixepoch') month,COUNT(*) n FROM reports"+sql+" GROUP BY area,category,status,month ORDER BY month,area,category,status",args)]
    result={'total':sum(r['n'] for r in rows), 'rows':rows,'by_area':{},'by_category':{},'by_status':{x:0 for x in REVIEW},'by_month':{}}
    for r in rows:
        for k,key in [('area','by_area'),('category','by_category'),('status','by_status'),('month','by_month')]:
            result[key][r[k]]=result[key].get(r[k],0)+r['n']
    return result
def transparency(c,month):
    local=analysis(c,{'month':month})
    original=None
    if month.startswith('2026-'):
        i=int(month[-2:])-1
        if 0<=i<10: original=list(SNAPSHOT['monthly'].values())[i]
    def count(query): return c.execute(query,(month,)).fetchone()[0]
    return {'month':month,'generated':datetime.now(timezone.utc).isoformat(timespec='seconds'),'imported':original,'local':local,
            'petitions_submitted':count("SELECT COUNT(*) FROM petitions p WHERE NOT EXISTS(SELECT 1 FROM imported_petitions i WHERE i.topic=p.topic) AND strftime('%Y-%m',p.created,'unixepoch')=?"),
            'votes_cast':count("SELECT COUNT(*) FROM votes WHERE strftime('%Y-%m',created,'unixepoch')=?"),
            'notice_context':len(SNAPSHOT['notices'])}
def csv_report(r):
    f=io.StringIO();w=csv.writer(f);w.writerow(['Another ARM / FICTIONAL STAGING monthly transparency',r['month']]);w.writerow(['Generated UTC',r['generated']]);w.writerow(['Imported historical monthly total',r['imported'] if r['imported'] is not None else 'Unavailable']);w.writerow(['Local submissions',r['local']['total']]);w.writerow(['Local petitions submitted',r['petitions_submitted']]);w.writerow(['Local votes cast',r['votes_cast']]);w.writerow(['Original fictional notices (all periods)',r['notice_context']]);w.writerow(['Review states are current, not historical as-of. No real incidence.']);w.writerow(['Circle','Category','Current review status','Month UTC','Count'])
    for x in r['local']['rows']: w.writerow([x['area'],x['category'],x['status'],x['month'],x['n']])
    return f.getvalue().encode('utf-8-sig')
def html_report(r):
    e=html.escape
    rows=''.join('<tr>'+''.join('<td>'+e(str(x[k]))+'</td>' for k in ('area','category','status','n'))+'</tr>' for x in r['local']['rows'])
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><title>Another ARM / '+e(r['month'])+'</title><style>body{font:16px Helvetica,Arial,sans-serif;margin:7%;color:#151515}h1{font-size:58px;line-height:.95;letter-spacing:-3px}h2{border-top:1px solid;padding-top:20px}table{width:100%;border-collapse:collapse}td,th{text-align:left;border-bottom:1px solid #ccc;padding:10px}small{color:#a52a20}</style><small>ANOTHER ARM / PRIVATE FICTIONAL STAGING</small><h1>Transparency report.<br>'+e(r['month'])+'</h1><p>Generated '+e(r['generated'])+' UTC. This is a live snapshot, not a historical as-of audit. Figures are fictional submissions, not real incidents.</p><h2>Monthly summary</h2><p>Imported historical reports: '+e(str(r['imported'] if r['imported'] is not None else 'Unavailable'))+'<br>Local submissions: '+str(r['local']['total'])+'<br>Local petitions submitted: '+str(r['petitions_submitted'])+'<br>Local votes cast: '+str(r['votes_cast'])+'<br>Original fictional notices (all periods): '+str(r['notice_context'])+'</p><h2>Current review status by circle and category</h2><table><thead><tr><th>Circle</th><th>Category</th><th>Review</th><th>Count</th></tr></thead><tbody>'+rows+'</tbody></table><p>No individual data or receipts. For private demonstration only.</p></html>').encode()
