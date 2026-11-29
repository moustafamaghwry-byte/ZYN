"""Local end-to-end check: real gunicorn, real SMTP protocol (local mail catcher), orders, status flow,
backup download, restore into a fresh folder, restart on the restored data. Uses the DEMO catalogue only.
Run: python3 e2e_sales.py"""
import os,sys,json,time,shutil,socket,socketserver,subprocess,tempfile,threading,urllib.request,urllib.error,sqlite3,zipfile,io
from pathlib import Path
SRC=Path(__file__).parent;MAILS=[]
class SMTP(socketserver.StreamRequestHandler):
 def handle(self):
  w=lambda s:self.wfile.write((s+'\r\n').encode());w('220 catcher');cur={'to':[],'data':''}
  while True:
   l=self.rfile.readline()
   if not l:return
   c=l.decode().strip();u=c.upper()
   if u.startswith('EHLO') or u.startswith('HELO'):w('250 ok')
   elif u.startswith('MAIL'):cur={'to':[],'data':''};w('250 ok')
   elif u.startswith('RCPT'):cur['to'].append(c.split(':',1)[1].strip(' <>'));w('250 ok')
   elif u=='DATA':
    w('354 go');buf=[]
    while True:
     x=self.rfile.readline().decode()
     if x in ('.\r\n','.\n'):break
     buf.append(x)
    cur['data']=''.join(buf);MAILS.append(cur);w('250 queued')
   elif u=='QUIT':w('221 bye');return
   else:w('250 ok')
def free_port():
 s=socket.socket();s.bind(('127.0.0.1',0));p=s.getsockname()[1];s.close();return p
smtp=socketserver.ThreadingTCPServer(('127.0.0.1',0),SMTP);smtp.daemon_threads=True;threading.Thread(target=smtp.serve_forever,daemon=True).start()
work=Path(tempfile.mkdtemp());app=work/'app';shutil.copytree(SRC,app,ignore=shutil.ignore_patterns('.git','__pycache__','*.sqlite3*','backups','uploads'))
data=work/'data';port=free_port();U='http://127.0.0.1:%d'%port
env=dict(os.environ,ZYN_DATA_DIR=str(data),ZYN_PUBLIC='1',ZYN_SETUP_TOKEN='setup-code',ZYN_BACKUP_HOURS='0',ZYN_SMTP_HOST='127.0.0.1',ZYN_SMTP_PORT=str(smtp.server_address[1]),ZYN_SMTP_STARTTLS='0',ZYN_SMTP_FROM='shop@example.test',ZYN_NOTIFY_TO='owner@example.test')
results=[]
def ok(name,cond):results.append((name,bool(cond)));print(('PASS ' if cond else 'FAIL ')+name,flush=True)
def start(appdir,datadir,p):
 e=dict(env,ZYN_DATA_DIR=str(datadir));pr=subprocess.Popen([sys.executable,'-m','gunicorn','-w','1','--threads','8','-b','127.0.0.1:%d'%p,'wsgi:application'],cwd=appdir,env=e,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 for _ in range(60):
  try:urllib.request.urlopen('http://127.0.0.1:%d/api/products'%p,timeout=1);return pr
  except Exception:time.sleep(.25)
 raise SystemExit('server did not start')
def call(base,path,data=None,cookie=None,csrf=None):
 h={'Content-Type':'application/json'}
 if cookie:h['Cookie']=cookie
 if csrf:h['X-CSRF-Token']=csrf
 r=urllib.request.Request(base+path,data=json.dumps(data).encode() if data is not None else None,headers=h)
 try:
  with urllib.request.urlopen(r) as x:return x.status,json.loads(x.read() or b'null'),x.headers
 except urllib.error.HTTPError as e:return e.code,json.loads(e.read() or b'null'),e.headers
srv=start(app,data,port)
try:
 s,d,h=call(U,'/api/admin/setup',{'password':'correct horse battery','setup_token':'setup-code'});ok('admin setup with code',s==200);cookie=h['Set-Cookie'].split(';')[0]
 csrf=call(U,'/api/admin/session',cookie=cookie)[1]['csrf']
 ship=call(U,'/api/shipping')[1];zone={g['name']:g['zone_id'] for g in ship['governorates']};price={z['id']:z for z in ship['zones']}
 prods=call(U,'/api/products')[1];p1=[p for p in prods if p['id']==1][0];unit=p1['price']
 def order(gov,qty,email,sd=False,name='Test Buyer'):
  return call(U,'/api/demo-orders',{'items':[{'product_id':1,'size':'S','quantity':qty}],'governorate':gov,'same_day':sd,'customer':{'name':name,'phone':'01001234567','address':'12 Tahrir St','city':'Dokki','email':email}})
 s1,o1,_=order('Cairo',2,'a@buyer.test');s2,o2,_=order('Aswan',1,'b@buyer.test');s3,o3,_=order('Cairo',1,'',True)
 ok('3 orders accepted',(s1,s2,s3)==(201,201,201))
 ok('totals = items + zone shipping',o1['total']==unit*2+price[zone['Cairo']]['price'] and o2['total']==unit+price[zone['Aswan']]['price'] and o3['total']==unit+price[zone['Cairo']]['same_day_price'])
 for _ in range(40):
  if len(MAILS)>=5:break
  time.sleep(.25)
 rc=sorted(t for m in MAILS for t in m['to'])
 ok('owner got 3 and 2 customers got confirmations over real SMTP',rc==['a@buyer.test','b@buyer.test','owner@example.test','owner@example.test','owner@example.test'])
 ok('mail has order id and address',any(o1['id'] in m['data'] and '12 Tahrir St' in m['data'] for m in MAILS))
 def setst(oid,st):return call(U,'/api/admin/order',{'id':oid,'status':st},cookie,csrf)[0]
 ok('skip rejected',setst(o1['id'],'DEMO_SHIPPED')==400)
 ok('o1 confirm,ship,deliver,return',[setst(o1['id'],x) for x in('DEMO_CONFIRMED','DEMO_SHIPPED','DEMO_DELIVERED','DEMO_RETURNED')]==[200]*4)
 ok('o2 cancel before shipping',setst(o2['id'],'DEMO_CANCELLED')==200)
 def stock():return [v for p in call(U,'/api/products')[1] if p['id']==1 for v in p['variants'] if v['size']=='S'][0]['stock']
 s0=stock()  # 10 -4 +1 (cancel) = 7; returned o1 (2) not yet restocked
 ok('stock after cancel restored, return not auto-restocked',s0==10-4+1)
 ok('restock returned once',call(U,'/api/admin/order-restock',{'id':o1['id']},cookie,csrf)[0]==200 and stock()==s0+2 and call(U,'/api/admin/order-restock',{'id':o1['id']},cookie,csrf)[0]==400)
 final_stock=stock()
 (data/'uploads').mkdir(exist_ok=True);(data/'uploads'/'e2e.png').write_bytes(b'\x89PNG\r\n\x1a\n'+os.urandom(2000))
 req=urllib.request.Request(U+'/api/admin/backup',headers={'Cookie':cookie})
 with urllib.request.urlopen(req) as r:blob=r.read()
 zf=zipfile.ZipFile(io.BytesIO(blob));ok('downloaded backup is a valid zip with db, manifest and photo',zf.testzip() is None and {'store.sqlite3','manifest.json','assets/uploads/e2e.png'}<=set(zf.namelist()))
 # damage live data, then restore into a fresh folder and run the app on it
 srv.terminate();srv.wait(10)
 (work/'b.zip').write_bytes(blob);restored=work/'restored';restored.mkdir()
 r=subprocess.run([sys.executable,str(SRC/'restore.py'),str(work/'b.zip'),str(restored)],capture_output=True,text=True);ok('restore.py ran',r.returncode==0 and '"orders": 3' in r.stdout)
 port2=free_port();U2='http://127.0.0.1:%d'%port2;srv=start(app,restored,port2)
 ps=[v for p in call(U2,'/api/products')[1] if p['id']==1 for v in p['variants'] if v['size']=='S'][0]['stock']
 ok('restored stock equals pre-backup stock',ps==final_stock)
 s,d,h=call(U2,'/api/admin/session');ok('admin password survived restore',call(U2,'/api/admin/login',{'password':'correct horse battery'})[0]==200)
 c2=call(U2,'/api/admin/login',{'password':'correct horse battery'})[2]['Set-Cookie'].split(';')[0]
 data2=call(U2,'/api/admin/data',cookie=c2)[1];st={o['id']:o['status'] for o in data2['orders']}
 ok('restored orders and statuses',st=={o1['id']:'DEMO_RETURNED',o2['id']:'DEMO_CANCELLED',o3['id']:'DEMO_ONLY'})
 ok('restored photo file present',(restored/'uploads'/'e2e.png').exists() or (restored/'assets'/'uploads'/'e2e.png').exists())
 ok('customer details kept',any(o['customer_name']=='Test Buyer' and o['address']=='12 Tahrir St' for o in data2['orders']))
finally:
 try:srv.terminate()
 except Exception:pass
 shutil.rmtree(work,ignore_errors=True)
bad=[n for n,c in results if not c];print('\n%d checks, %d failed'%(len(results),len(bad)));sys.exit(1 if bad else 0)
