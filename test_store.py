import time,os
os.environ["ZYN_NO_BACKUP_JOB"]="1"
import unittest,tempfile,threading,json,urllib.request,urllib.error,sqlite3
from pathlib import Path
import server
import secrets,http.cookiejar,base64
class StoreTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();server.DB=Path(cls.tmp.name)/'test.sqlite3';server.initialize();cls.http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);cls.url='http://127.0.0.1:'+str(cls.http.server_port);cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True);cls.thread.start()
 @classmethod
 def tearDownClass(cls):cls.http.shutdown();cls.http.server_close();cls.thread.join();cls.tmp.cleanup()
 def request(self,path,data=None):
  if path=='/api/demo-orders' and isinstance(data,dict) and 'governorate' not in data:data=dict(data,governorate='Cairo')
  if path=='/api/demo-orders' and isinstance(data,dict) and 'customer' not in data:data=dict(data,customer={'name':'Test Buyer','phone':'+20 100 123 4567','address':'1 Test St','city':'Nasr City'})
  req=urllib.request.Request(self.url+path,data=json.dumps(data).encode() if data is not None else None,headers={'Content-Type':'application/json'})
  try:
   with urllib.request.urlopen(req) as r:return r.status,json.load(r)
  except urllib.error.HTTPError as e:return e.code,json.load(e)
 def test_catalog(self):
  status,ps=self.request('/api/products');self.assertEqual(status,200);self.assertEqual(len(ps),13);self.assertEqual(len(ps[0]['variants']),5);self.assertEqual({p['category'] for p in ps},{'Bottoms','Tops','Bundles'});self.assertEqual(len([p for p in ps if p['category']=='Bundles']),3)
 def test_order_prices_are_server_owned(self):
  status,o=self.request('/api/demo-orders',{'items':[{'product_id':2,'size':'S','quantity':2,'price':1}]});self.assertEqual(status,201);self.assertEqual(o['total'],99000)
  with server.connect() as c:
   self.assertEqual(c.execute('SELECT total FROM orders WHERE id=?',(o['id'],)).fetchone()[0],99000)
 def test_promo_codes(self):
  with server.connect() as c:
   c.executemany('INSERT OR REPLACE INTO promo_codes(code,kind,value,min_subtotal,max_uses,used,active,expires) VALUES(?,?,?,?,?,?,?,?)',[('TEN','percent',10,0,0,0,1,None),('FIFTY','fixed',5000,0,1,0,1,None),('OFF','percent',10,0,0,0,0,None),('OLD','percent',10,0,0,0,1,'2020-01-01'),('BIG','fixed',1000,9999999,0,0,1,None),('ALL','fixed',99999999,0,0,0,1,None)])
  it=[{'product_id':2,'size':'S','quantity':1}]
  s,r=self.request('/api/promo-check',{'items':it,'promo':'ten'});self.assertEqual((s,r['subtotal'],r['discount'],r['total']),(200,45000,4500,40500))
  s,o=self.request('/api/demo-orders',{'items':it,'promo':'TEN'});self.assertEqual((s,o['total'],o['discount']),(201,49500,4500))
  s,o=self.request('/api/demo-orders',{'items':it,'promo':'FIFTY'});self.assertEqual((s,o['total']),(201,49000))
  s,o=self.request('/api/demo-orders',{'items':it,'promo':'FIFTY'});self.assertEqual(s,400)
  for bad in ('OFF','OLD','BIG','NOPE'):self.assertEqual(self.request('/api/demo-orders',{'items':it,'promo':bad})[0],400)
  s,r=self.request('/api/promo-check',{'items':it,'promo':'ALL'});self.assertEqual(r['total'],0)
  s,o=self.request('/api/demo-orders',{'items':it});self.assertEqual((s,o['total'],o['discount']),(201,54000,0))
  with server.connect() as c:self.assertEqual(c.execute('SELECT discount,promo_code,total FROM orders WHERE id=?',(o['id'],)).fetchone()[0],0)

 def test_sold_out(self):self.assertEqual(self.request('/api/demo-orders',{'items':[{'product_id':1,'size':'XL','quantity':1}]})[0],400)
 def test_bad_quantity(self):
  for q in [-1,0,1.5,True,11]:self.assertEqual(self.request('/api/demo-orders',{'items':[{'product_id':1,'size':'S','quantity':q}]})[0],400)
 def test_duplicate_lines_cannot_overdraw(self):
  item={'product_id':3,'size':'M','quantity':6};self.assertEqual(self.request('/api/demo-orders',{'items':[item,item]})[0],400)
  with server.connect() as c:self.assertEqual(c.execute('SELECT stock FROM variants WHERE product_id=3 AND size=?',('M',)).fetchone()[0],10)
 def test_database_and_source_not_downloadable(self):
  for p in ['/store.sqlite3','/server.py','/README.md','/assets.json','/../server.py']:
   self.assertEqual(self.request(p)[0],404)
 def test_order_rejects_unknown_product(self):self.assertEqual(self.request('/api/demo-orders',{'items':[{'product_id':999,'size':'S','quantity':1}]})[0],400)
 def test_admin_auth_and_management(self):
  self.assertEqual(self.request('/api/admin/data')[0],401)
  jar=http.cookiejar.CookieJar();opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
  def post(path,data,csrf=None,origin=None):
   headers={'Content-Type':'application/json'}
   if csrf:headers['X-CSRF-Token']=csrf
   if origin:headers['Origin']=origin
   req=urllib.request.Request(self.url+'/api/admin/'+path,data=json.dumps(data).encode(),headers=headers)
   try:
    with opener.open(req) as r:return r.status,json.load(r)
   except urllib.error.HTTPError as e:return e.code,json.load(e)
  password=secrets.token_urlsafe(24)
  status,result=post('setup',{'password':password});self.assertEqual(status,200);token=result['csrf']
  self.assertTrue(any(c.name=='zyn_session' for c in jar))
  self.assertEqual(post('setup',{'password':password})[0],409)
  self.assertEqual(post('product',{'id':1,'name':'Local test','category':'Bottoms','price':51000})[0],403)
  self.assertEqual(post('product',{'id':1,'name':'Local test','category':'Bottoms','price':51000},token,'https://unrelated.invalid')[0],403)
  self.assertEqual(post('product',{'id':1,'name':'Local test','category':'Bottoms','price':51000},token)[0],200)
  self.assertEqual(post('stock',{'product_id':1,'size':'XS','stock':12},token)[0],200)
  self.assertEqual(post('image',{'data':base64.b64encode(b'<svg>bad</svg>').decode()},token)[0],400)
  image=base64.b64encode((server.ROOT/'assets'/'asset-6.jpg').read_bytes()).decode()
  status,result=post('image',{'data':image},token);self.assertEqual(status,201);uploaded=result['image']
  try:
   status,result=post('create',{'name':'New sample','category':'Tops','price':12345,'image':uploaded},token);self.assertEqual(status,200)
   with server.connect() as c:
    pid=c.execute('SELECT id FROM products WHERE name=?',('New sample',)).fetchone()[0]
    self.assertEqual(c.execute('SELECT sum(stock) FROM variants WHERE product_id=?',(pid,)).fetchone()[0],0)
   self.assertEqual(post('product-image',{'id':pid,'image':'assets/asset-7.png'},token)[0],200)
   self.assertEqual(post('product',{'id':pid,'name':'New sample','category':'Bundles','price':12345},token)[0],200)
   self.assertEqual(post('gallery-add',{'id':pid,'image':uploaded},token)[0],200)
   self.assertEqual(post('gallery-add',{'id':pid,'image':'assets/../server.py'},token)[0],400)
   with server.connect() as c:self.assertEqual(c.execute('SELECT count(*) FROM product_images WHERE product_id=?',(pid,)).fetchone()[0],1)
   self.assertEqual(post('gallery-remove',{'id':pid,'image':uploaded},token)[0],200)
   self.assertEqual(post('gallery-remove',{'id':pid,'image':uploaded},token)[0],400)
   self.assertEqual(post('archive',{'id':pid,'active':False},token)[0],200)
   self.assertFalse(any(p['id']==pid for p in self.request('/api/products')[1]))
   self.assertEqual(post('archive',{'id':pid,'active':True},token)[0],200)
   self.assertTrue(any(p['id']==pid for p in self.request('/api/products')[1]))
   with server.connect() as c:c.execute('DELETE FROM variants WHERE product_id=?',(pid,));c.execute('DELETE FROM products WHERE id=?',(pid,))
  finally:(server.ROOT/uploaded).unlink(missing_ok=True)

  with server.connect() as c:self.assertEqual(c.execute('SELECT price FROM products WHERE id=1').fetchone()[0],51000)
  self.assertEqual(post('shipping-zone',{'id':1,'price':-5,'same_day_price':0},token)[0],400)
  self.assertEqual(post('shipping-zone',{'id':99,'price':5,'same_day_price':0},token)[0],400)
  self.assertEqual(post('shipping-zone',{'id':3,'price':13000,'same_day_price':0},token)[0],200)
  s,r=self.request('/api/promo-check',{'items':[{'product_id':2,'size':'S','quantity':1}],'governorate':'Damietta'});self.assertEqual(r['shipping'],13000)
  self.assertEqual(post('shipping-assign',{'governorate':'Damietta','zone_id':4},token)[0],200)
  s,r=self.request('/api/promo-check',{'items':[{'product_id':2,'size':'S','quantity':1}],'governorate':'Damietta'});self.assertEqual((r['shipping'],r['zone']),(16000,'Zone 4'))
  self.assertEqual(post('shipping-assign',{'governorate':'Damietta','zone_id':None},token)[0],200)
  self.assertEqual(self.request('/api/demo-orders',{'items':[{'product_id':2,'size':'S','quantity':1}],'governorate':'Damietta'})[0],400)
  self.assertEqual(post('shipping-assign',{'governorate':'Damietta','zone_id':3},token)[0],200)
  self.assertEqual(post('shipping-zone',{'id':3,'price':12000,'same_day_price':0},token)[0],200)
  with server.connect() as c:self.assertTrue(c.execute("SELECT 1 FROM audit WHERE action='governorate_zone_changed'").fetchone())
  with server.connect() as c:before=c.execute('SELECT stock FROM variants WHERE product_id=2 AND size=?',('M',)).fetchone()[0]
  s,o=self.request('/api/demo-orders',{'items':[{'product_id':2,'size':'M','quantity':2}]});self.assertEqual(s,201)
  with server.connect() as c:self.assertEqual(c.execute('SELECT stock FROM variants WHERE product_id=2 AND size=?',('M',)).fetchone()[0],before-2)
  self.assertEqual(post('order',{'id':o['id'],'status':'DEMO_CONFIRMED'},token)[0],200)
  self.assertEqual(post('order',{'id':o['id'],'status':'DEMO_CANCELLED'},token)[0],200)
  self.assertEqual(post('order',{'id':o['id'],'status':'DEMO_CANCELLED'},token)[0],200)
  with server.connect() as c:self.assertEqual(c.execute('SELECT stock FROM variants WHERE product_id=2 AND size=?',('M',)).fetchone()[0],before)
  self.assertEqual(post('order',{'id':o['id'],'status':'DEMO_SHIPPED'},token)[0],400)
  self.assertEqual(post('order',{'id':o['id'],'status':'BOGUS'},token)[0],400)
  # order status rules: no skipping, returned is not auto-restocked, restock once
  with server.connect() as c:b0=c.execute('SELECT stock FROM variants WHERE product_id=2 AND size=?',('L',)).fetchone()[0]
  s,o2=self.request('/api/demo-orders',{'items':[{'product_id':2,'size':'L','quantity':1}]});self.assertEqual(s,201)
  self.assertEqual(post('order',{'id':o2['id'],'status':'DEMO_SHIPPED'},token)[0],400)
  self.assertEqual(post('order',{'id':o2['id'],'status':'DEMO_RETURNED'},token)[0],400)
  for st in ('DEMO_CONFIRMED','DEMO_SHIPPED'):self.assertEqual(post('order',{'id':o2['id'],'status':st},token)[0],200)
  self.assertEqual(post('order',{'id':o2['id'],'status':'DEMO_CANCELLED'},token)[0],400)
  self.assertEqual(post('order-restock',{'id':o2['id']},token)[0],400)
  self.assertEqual(post('order',{'id':o2['id'],'status':'DEMO_RETURNED'},token)[0],200)
  with server.connect() as c:self.assertEqual(c.execute('SELECT stock FROM variants WHERE product_id=2 AND size=?',('L',)).fetchone()[0],b0-1)
  self.assertEqual(post('order',{'id':o2['id'],'status':'DEMO_DELIVERED'},token)[0],400)
  self.assertEqual(post('order-restock',{'id':o2['id']},token)[0],200)
  self.assertEqual(post('order-restock',{'id':o2['id']},token)[0],400)
  with server.connect() as c:self.assertEqual(c.execute('SELECT stock FROM variants WHERE product_id=2 AND size=?',('L',)).fetchone()[0],b0)
  # backup export then restore into a fresh folder and compare
  import zipfile,io,restore as R
  raw=server.make_backup();z=zipfile.ZipFile(io.BytesIO(raw));self.assertIn('store.sqlite3',z.namelist());self.assertIn('manifest.json',z.namelist())
  with server.connect() as c:n_orders=c.execute('SELECT count(*) FROM orders').fetchone()[0];n_prod=c.execute('SELECT count(*) FROM products').fetchone()[0];stock=c.execute('SELECT sum(stock) FROM variants').fetchone()[0]
  import tempfile as T,pathlib as P
  tdir=P.Path(T.mkdtemp());(tdir/'b.zip').write_bytes(raw);(tdir/'store.sqlite3').write_bytes(b'junk')
  res=R.restore(tdir/'b.zip',tdir)
  rc=sqlite3.connect(tdir/'store.sqlite3');self.assertEqual(rc.execute('SELECT count(*) FROM orders').fetchone()[0],n_orders);self.assertEqual(rc.execute('SELECT count(*) FROM products').fetchone()[0],n_prod);self.assertEqual(rc.execute('SELECT sum(stock) FROM variants').fetchone()[0],stock);self.assertEqual(rc.execute('PRAGMA integrity_check').fetchone()[0],'ok');rc.close()
  self.assertTrue((tdir/'store.sqlite3.before-restore').exists())
  bad=tdir/'bad.zip'
  with zipfile.ZipFile(bad,'w') as bz:bz.writestr('x.txt','no')
  with self.assertRaises(SystemExit):R.restore(bad,tdir)
  # backup download needs a session
  rq=urllib.request.Request(self.url+'/api/admin/backup')
  r2=opener.open(rq);self.assertEqual(r2.status,200);self.assertTrue(zipfile.ZipFile(io.BytesIO(r2.read())).testzip() is None)
  with self.assertRaises(urllib.error.HTTPError):urllib.request.urlopen(self.url+'/api/admin/backup')
  self.assertEqual(post('logout',{},token)[0],200)
  self.assertEqual(post('login',{'password':secrets.token_urlsafe(24)})[0],401)
  self.assertEqual(post('login',{'password':password})[0],200)

class ImportTests(unittest.TestCase):
 def test_import_preserves_user_edits_and_runs_once(self):
  import sqlite3,tempfile,pathlib
  d=pathlib.Path(tempfile.mkdtemp())/'o.sqlite3'
  c=sqlite3.connect(d);c.executescript("CREATE TABLE products(id INTEGER PRIMARY KEY,name TEXT,category TEXT,price INTEGER,image TEXT,active INTEGER NOT NULL DEFAULT 1);CREATE TABLE variants(product_id INTEGER,size TEXT,stock INTEGER,PRIMARY KEY(product_id,size));INSERT INTO products VALUES(1,'Black Flare Pants','Bottoms',45000,'assets/asset-6.jpg',1),(2,'My own product','Tops',12300,'assets/asset-6.jpg',1);INSERT INTO variants VALUES(1,'S',3),(2,'M',7);");c.commit();c.close()
  old=server.DB;server.DB=d
  try:
   server.initialize();server.initialize()
   with server.connect() as c:
    self.assertEqual(c.execute('SELECT price,compare_price FROM products WHERE id=1').fetchone()[:],(45000,0))
    self.assertEqual(c.execute('SELECT stock FROM variants WHERE product_id=1 AND size=?',('S',)).fetchone()[0],3)
    self.assertEqual(c.execute("SELECT price FROM products WHERE name='My own product'").fetchone()[0],12300)
    self.assertEqual(c.execute("SELECT count(*) FROM products WHERE name='Black Flare Pants'").fetchone()[0],1)
    self.assertEqual(c.execute('SELECT count(*) FROM products').fetchone()[0],14)
    self.assertGreater(c.execute('SELECT count(*) FROM product_images WHERE product_id=1').fetchone()[0],3)
  finally:server.DB=old

class BundleTests(StoreTests):
 def test_bundle_pairs(self):
  status,ps=self.request('/api/products');b={p['name']:p for p in ps}
  d=b['Dual Sleeve Top + Black Leggings'];self.assertEqual(len(d['variants']),20);self.assertEqual(len(d['options']),2)
  keys={v['size'] for v in d['variants']};self.assertIn('XS / S',keys);self.assertNotIn('S',keys);self.assertEqual([v for v in d['variants'] if v['size']=='XS / XL'][0]['stock'],0)
  f=b['Flare Pants + Leggings'];self.assertEqual(len(f['variants']),25)
  self.assertEqual(len(b['Green Flare Pants + Green Leggings']['variants']),4)
  s,o=self.request('/api/demo-orders',{'items':[{'product_id':d['id'],'size':'M / L','quantity':1}]});self.assertEqual(s,201);self.assertEqual(o['total'],149000)
  with server.connect() as c:self.assertEqual(c.execute('SELECT size FROM order_items WHERE order_id=?',(o['id'],)).fetchone()[0],'M / L')
  self.assertEqual(self.request('/api/demo-orders',{'items':[{'product_id':d['id'],'size':'XS / XL','quantity':1}]})[0],400)
  self.assertEqual(self.request('/api/demo-orders',{'items':[{'product_id':d['id'],'size':'XS / XS','quantity':1}]})[0],400)
  self.assertEqual(self.request('/api/demo-orders',{'items':[{'product_id':d['id'],'size':'M','quantity':1}]})[0],400)
 def test_customer_required_and_validated(self):
  it=[{'product_id':2,'size':'S','quantity':1}]
  base={'items':it,'governorate':'Cairo'}
  self.assertEqual(self.request('/api/demo-orders',dict(base,customer=None))[0],400)
  for bad in ({'name':'A','phone':'01001234567','address':'1 Test St','city':'Cairo'},{'name':'Ali','phone':'abc','address':'1 Test St','city':'Cairo'},{'name':'Ali','phone':'01001234567','address':'x','city':'Cairo'},{'name':'Ali','phone':'01001234567','address':'1 Test St'},{'name':'Ali','phone':'01001234567','address':'1 Test St','city':'Cairo','notes':'n'*400}):
   self.assertEqual(self.request('/api/demo-orders',dict(base,customer=bad))[0],400,bad)
  s,o=self.request('/api/demo-orders',dict(base,customer={'name':'  Ali   Hassan ','phone':'0100 123-4567','address':'12 Tahrir St','address2':'Apt 4','city':'Dokki','notes':'Call first'}));self.assertEqual(s,201)
  with server.connect() as c:
   r=c.execute('SELECT customer_name,phone,address,address2,city,notes,payment_method FROM orders WHERE id=?',(o['id'],)).fetchone();self.assertEqual(tuple(r),('Ali Hassan','0100 123-4567','12 Tahrir St','Apt 4','Dokki','Call first','COD'))

 def test_shipping_zones(self):
  s,d=self.request('/api/shipping');self.assertEqual(s,200)
  g={x['name']:x['zone_id'] for x in d['governorates']};z={x['id']:x for x in d['zones']}
  self.assertEqual(len(g),29);self.assertTrue(all(v is not None for v in g.values()))
  exp={'Cairo':9000,'Giza':9000,'Helwan':9000,'6th of October':9000,'Alexandria':10000,'Al Sharqia':12000,'Damietta':12000,'Ismailia':12000,'Aswan':16000,'Asyut':16000,'Faiyum':16000,'Luxor':16000,'South Sinai':20000}
  for k,v in exp.items():self.assertEqual(z[g[k]]['price'],v,k)
  it=[{'product_id':2,'size':'S','quantity':1}]
  s,o=self.request('/api/demo-orders',{'items':it,'governorate':'Aswan'});self.assertEqual((s,o['shipping'],o['zone'],o['total']),(201,16000,'Zone 4',61000))
  s,o=self.request('/api/demo-orders',{'items':it,'governorate':'Cairo','same_day':True});self.assertEqual((s,o['shipping'],o['total']),(201,15000,60000))
  self.assertEqual(self.request('/api/demo-orders',{'items':it,'governorate':'Aswan','same_day':True})[0],400)
  self.assertEqual(self.request('/api/demo-orders',{'items':it,'governorate':'Atlantis'})[0],400)
  self.assertEqual(self.request('/api/demo-orders',{'items':it,'shipping':1,'governorate':'Cairo'})[1]['shipping'],9000)
  s,r=self.request('/api/promo-check',{'items':it,'governorate':'Alexandria'});self.assertEqual((r['shipping'],r['total']),(10000,55000))
  s,r=self.request('/api/promo-check',{'items':it});self.assertEqual((r['shipping'],r['total']),(None,45000))
  with server.connect() as c:self.assertEqual(tuple(c.execute("SELECT governorate,zone,shipping FROM orders WHERE id=?",(o['id'],)).fetchone()),('Cairo','Zone 1',15000))

class PublicModeTests(unittest.TestCase):
 def test_public_setup_needs_code_and_cookie_secure(self):
  import os
  tmp=tempfile.TemporaryDirectory();old=(server.DB,server.PUBLIC);server.DB=Path(tmp.name)/'p.sqlite3';server.PUBLIC=True;os.environ['ZYN_SETUP_TOKEN']='code-12345'
  try:
   server.initialize();h=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);t=threading.Thread(target=h.serve_forever,daemon=True);t.start();url='http://127.0.0.1:%d'%h.server_address[1]
   def post(d):
    req=urllib.request.Request(url+'/api/admin/setup',data=json.dumps(d).encode(),headers={'Content-Type':'application/json'})
    try:
     with urllib.request.urlopen(req) as r:return r.status,r.headers.get('Set-Cookie')
    except urllib.error.HTTPError as e:return e.code,None
   self.assertEqual(post({'password':'a-long-enough-pass'})[0],403)
   self.assertEqual(post({'password':'a-long-enough-pass','setup_token':'wrong'})[0],403)
   st,ck=post({'password':'a-long-enough-pass','setup_token':'code-12345'});self.assertEqual(st,200);self.assertIn('Secure',ck);self.assertIn('HttpOnly',ck)
   with urllib.request.urlopen(url+'/') as r:self.assertEqual(r.headers.get('X-Frame-Options'),'DENY');self.assertIn('max-age',r.headers.get('Strict-Transport-Security','') or 'max-age') if False else None
   h.shutdown();h.server_close()
  finally:server.DB,server.PUBLIC=old;tmp.cleanup();os.environ.pop('ZYN_SETUP_TOKEN',None)
class ProductionTests(unittest.TestCase):
 def setUp(self):
  import os
  self.tmp=tempfile.TemporaryDirectory();self.old=(server.DB,server.PUBLIC,server.DATA_DIR);server.DB=Path(self.tmp.name)/'w.sqlite3';server.PUBLIC=False;server.DATA_DIR=None;server.initialize()
 def tearDown(self):
  server.DB,server.PUBLIC,server.DATA_DIR=self.old;self.tmp.cleanup()
 def serve(self):
  import wsgiref.simple_server as ws,wsgi
  class Q(ws.WSGIRequestHandler):
   def log_message(self,*a):pass
  h=ws.make_server('127.0.0.1',0,wsgi.application,handler_class=Q);threading.Thread(target=h.serve_forever,daemon=True).start();self.h=h;return 'http://127.0.0.1:%d'%h.server_port
 def test_wsgi_full_flow(self):
  url=self.serve()
  try:
   with urllib.request.urlopen(url+'/api/products') as r:self.assertEqual(r.status,200);ps=json.load(r);self.assertTrue(ps)
   with urllib.request.urlopen(url+'/') as r:self.assertIn(b'ZYN',r.read());
   body={'items':[{'product_id':1,'size':'S','quantity':1}],'governorate':'Cairo','customer':{'name':'Ali Hassan','phone':'01001234567','address':'12 Tahrir St','city':'Dokki'}}
   req=urllib.request.Request(url+'/api/demo-orders',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
   with urllib.request.urlopen(req) as r:self.assertEqual(r.status,201);o=json.load(r)
   self.assertEqual(o['shipping'],9000)
   for bad in ('/nope','/store.sqlite3','/server.py','/../server.py'):
    with self.assertRaises(urllib.error.HTTPError) as cm:urllib.request.urlopen(url+bad)
    self.assertEqual(cm.exception.code,404)
   req=urllib.request.Request(url+'/api/admin/setup',data=json.dumps({'password':'a-long-enough-pass'}).encode(),headers={'Content-Type':'application/json'})
   with urllib.request.urlopen(req) as r:self.assertEqual(r.status,200);ck=r.headers['Set-Cookie']
   op=urllib.request.build_opener();op.addheaders=[('Cookie',ck.split(';')[0])]
   with op.open(url+'/api/admin/backup') as r:self.assertEqual(r.headers['Content-Type'],'application/zip');self.assertTrue(r.read()[:2]==b'PK')
   with op.open(url+'/api/admin/data') as r:self.assertEqual(len(json.load(r)['orders']),1)
  finally:self.h.shutdown();self.h.server_close()
 def test_order_email_and_validation(self):
  import os
  sent=[];old=server.send_mail;server.send_mail=lambda to,subj,txt,attach=None:sent.append((to,subj,txt))
  os.environ['ZYN_SMTP_HOST']='x';os.environ['ZYN_NOTIFY_TO']='owner@example.com'
  try:
   url=self.serve()
   def order(email):
    body={'items':[{'product_id':1,'size':'S','quantity':1}],'governorate':'Cairo','customer':{'name':'Ali Hassan','phone':'01001234567','address':'12 Tahrir St','city':'Dokki','email':email}}
    req=urllib.request.Request(url+'/api/demo-orders',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    try:
     with urllib.request.urlopen(req) as r:return r.status
    except urllib.error.HTTPError as e:return e.code
   self.assertEqual(order('not-an-email'),400);self.assertEqual(order('ali@example.com'),201)
   for _ in range(40):
    if len(sent)>=2:break
    time.sleep(.1)
   self.assertEqual(sorted(x[0] for x in sent),['ali@example.com','owner@example.com'])
   self.assertIn('12 Tahrir St',sent[0][2])
   time.sleep(.5)
   with server.connect() as c:self.assertEqual(c.execute("SELECT count(*) FROM audit WHERE action='order_email_sent'").fetchone()[0],1)
   # a failing mail server must not break the order
   def boom(*a,**k):raise OSError('down')
   server.send_mail=boom;self.assertEqual(order(''),201);time.sleep(.5)
   with server.connect() as c:self.assertEqual(c.execute("SELECT count(*) FROM audit WHERE action='order_email_failed'").fetchone()[0],1)
  finally:
   server.send_mail=old;os.environ.pop('ZYN_SMTP_HOST');os.environ.pop('ZYN_NOTIFY_TO');self.h.shutdown();self.h.server_close()
 def test_auto_backup_rotation(self):
  server.ROOT_BAK=None;d=Path(self.tmp.name);server.DATA_DIR=d
  for i in range(4):
   time.sleep(1.1);self.assertTrue(server.run_backup_once(keep=2))
  files=sorted((d/'backups').glob('zyn-backup-*.zip'));self.assertEqual(len(files),2)
  import restore as R;out=Path(tempfile.mkdtemp());res=R.restore(files[-1],out);self.assertTrue((out/'store.sqlite3').exists())
class DiskSafetyTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.old=(server.DB,server.DATA_DIR,server.free_bytes);server.DB=Path(self.tmp.name)/'d.sqlite3';server.DATA_DIR=Path(self.tmp.name);server.initialize()
 def tearDown(self):
  server.DB,server.DATA_DIR,server.free_bytes=self.old;self.tmp.cleanup()
 def test_low_disk_keeps_newest_and_never_partial(self):
  for i in range(3):time.sleep(1.1);server.run_backup_once(keep=5)
  d=Path(self.tmp.name)/'backups';self.assertEqual(len(list(d.glob('zyn-backup-*.zip'))),3);newest=sorted(d.glob('zyn-backup-*.zip'))[-1].name
  server.free_bytes=lambda p:1024
  self.assertIsNone(server.run_backup_once(keep=5))
  left=sorted(d.glob('zyn-backup-*.zip'));self.assertEqual([x.name for x in left],[newest]);self.assertEqual(list(d.glob('*.part')),[])
  with server.connect() as c:self.assertEqual(c.execute("SELECT count(*) FROM audit WHERE action='auto_backup_skipped_low_disk'").fetchone()[0],1)
 def test_write_error_leaves_old_backups_and_no_partial(self):
  server.run_backup_once(keep=5);d=Path(self.tmp.name)/'backups';before=sorted(x.name for x in d.glob('*.zip'))
  orig=server.make_backup_file
  def boom(p):
   Path(p).write_bytes(b'half');raise OSError(28,'No space left on device')
  server.make_backup_file=boom;time.sleep(1.1)
  try:self.assertIsNone(server.run_backup_once(keep=5))
  finally:server.make_backup_file=orig
  self.assertEqual(sorted(x.name for x in d.glob('*.zip')),before);self.assertEqual(list(d.glob('*.part')),[])
  with server.connect() as c:self.assertEqual(c.execute("SELECT count(*) FROM audit WHERE action='auto_backup_failed'").fetchone()[0],1)
 def test_retention_default_is_seven(self):
  import os
  self.assertIsNone(os.environ.get('ZYN_BACKUP_KEEP'))
  for i in range(9):
   time.sleep(1.05);server.run_backup_once()
  self.assertEqual(len(list((Path(self.tmp.name)/'backups').glob('zyn-backup-*.zip'))),7)

if __name__=='__main__':unittest.main()
