import re
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import sqlite3,json,os,secrets,hashlib,hmac,time,base64,binascii
from http.cookies import SimpleCookie
from urllib.parse import urlsplit,unquote
SESSIONS={}
LOGIN_FAILURES={}
ROOT=Path(__file__).parent
PUBLIC=os.environ.get('ZYN_PUBLIC')=='1'
DATA_DIR=Path(os.environ['ZYN_DATA_DIR']) if os.environ.get('ZYN_DATA_DIR') else None
DB=(DATA_DIR/'store.sqlite3') if DATA_DIR else ROOT/'store.sqlite3'
def connect():
 c=sqlite3.connect(DB,timeout=15);c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');c.execute('PRAGMA journal_mode=WAL');return c
def import_live_catalog(c):
 """One-time copy of the public catalog (names, categories, prices, original prices, photos, offered sizes) from live_catalog.json.
 Demo stock is NOT live stock: a size gets 10 demo units where the public store showed it as available, else 0.
 Runs once per database. Never overwrites or deletes existing products; skips a product whose name already exists."""
 if c.execute("SELECT 1 FROM meta WHERE k='live_catalog_v5'").fetchone():return
 f=ROOT/'live_catalog.json'
 if not f.is_file():return
 live=json.loads(f.read_text(encoding='utf-8'))
 have={r[0].strip().lower():r[1] for r in c.execute('SELECT name,id FROM products')}
 for p in live:
  files=[x for x in p['files'] if (ROOT/x).is_file()]
  if not files:continue
  pid=have.get(p['name'].strip().lower())
  if pid is None:
   pid=c.execute('INSERT INTO products(name,category,price,image,compare_price) VALUES(?,?,?,?,?)',(p['name'],p['category'],p['price'],files[0],p['compare'])).lastrowid
   c.executemany('INSERT INTO variants VALUES(?,?,?)',[(pid,sz,10 if av else 0) for sz,av in p['sizes'].items()])
   extra=files[1:]
  else:
   extra=files[1:]
  c.executemany('INSERT OR IGNORE INTO product_images VALUES(?,?,?)',[(pid,i+1,x) for i,x in enumerate(extra)])
 c.execute("INSERT INTO meta VALUES('live_catalog_v5',?)",(time.strftime('%Y-%m-%d'),))
BUNDLES={"Flare Pants + Leggings":["Black Flare Pants size","Black Leggings size"],"Dual Sleeve Top + Black Leggings":["Black Leggings size","Dual Sleeve Top size"]}
def bundle_variants(c):
 """Two-size bundles: one variant row per valid size pair, keyed like the public store ("XS / S"). Demo stock 10 where the public store showed the pair available."""
 if c.execute("SELECT 1 FROM meta WHERE k='bundle_variants_v5b'").fetchone():return
 f=ROOT/'bundle_variants.json'
 if f.is_file():
  live=json.loads(f.read_text(encoding='utf-8'))
  for slug,name in (('flare-pants-leggings','Flare Pants + Leggings'),('dual-sleeve-top-black-leggings','Dual Sleeve Top + Black Leggings')):
   r=c.execute('SELECT id FROM products WHERE name=? AND category=?',(name,'Bundles')).fetchone()
   if not r or slug not in live:continue
   pid=r[0]
   if c.execute('SELECT 1 FROM order_items WHERE product_id=?',(pid,)).fetchone():continue
   c.execute('DELETE FROM variants WHERE product_id=?',(pid,))
   c.executemany('INSERT INTO variants VALUES(?,?,?)',[(pid,t,10 if av else 0) for t,av in live[slug]['variants']])
   c.execute('INSERT OR REPLACE INTO product_options VALUES(?,?)',(pid,json.dumps(BUNDLES[name])))
 c.execute("INSERT INTO meta VALUES('bundle_variants_v5b',?)",(time.strftime('%Y-%m-%d'),))
# Seed values read on 24 Nov 2026 from the live store's own cart/shipping_rates.json for each Egypt governorate (read-only).
SEED_ZONES=[(1,'Zone 1',9000,15000),(2,'Zone 2',10000,0),(3,'Zone 3',12000,0),(4,'Zone 4',16000,0),(5,'Zone 5',20000,0)]
_Z={1:['6th of October','Cairo','Giza','Helwan'],2:['Alexandria'],3:['Al Sharqia','Beheira','Dakahlia','Damietta','Gharbia','Ismailia','Kafr el-Sheikh','Monufia','Port Said','Qalyubia','Suez'],4:['Aswan','Asyut','Beni Suef','Faiyum','Luxor','Matrouh','Minya','New Valley','North Sinai','Qena','Red Sea','Sohag'],5:['South Sinai']}
SEED_GOVS=sorted((g,z) for z,gs in _Z.items() for g in gs)
def ship_quote(c,gov,same_day=False):
 if not isinstance(gov,str) or not gov:raise ValueError('Choose a governorate')
 r=c.execute('SELECT g.name,z.id zid,z.name zname,z.price,z.same_day_price FROM governorates g LEFT JOIN shipping_zones z ON z.id=g.zone_id WHERE g.name=?',(gov,)).fetchone()
 if not r:raise ValueError('Unknown governorate')
 if r['zid'] is None:raise ValueError('No shipping zone is assigned to this governorate yet')
 if same_day is not True and same_day is not False:raise ValueError('Invalid delivery option')
 if same_day:
  if r['same_day_price']<=0:raise ValueError('Same-day delivery is not available for this governorate')
  return {'governorate':r['name'],'zone':r['zname'],'shipping':r['same_day_price'],'same_day':True}
 return {'governorate':r['name'],'zone':r['zname'],'shipping':r['price'],'same_day':False}
def promo_discount(c,code,subtotal):
 """Returns (normalized_code, discount_in_piasters). Raises ValueError with a customer-readable reason."""
 if code is None or code=='':return None,0
 if not isinstance(code,str) or not 1<=len(code)<=40:raise ValueError('Promo code not valid')
 code=code.strip().upper();p=c.execute('SELECT * FROM promo_codes WHERE code=?',(code,)).fetchone()
 if not p or not p['active']:raise ValueError('Promo code not valid')
 if p['expires'] and p['expires']<time.strftime('%Y-%m-%d'):raise ValueError('Promo code has expired')
 if p['max_uses'] and p['used']>=p['max_uses']:raise ValueError('Promo code has reached its use limit')
 if subtotal<p['min_subtotal']:raise ValueError('Promo code needs an item total of at least LE %.2f'%(p['min_subtotal']/100))
 d=subtotal*p['value']//100 if p['kind']=='percent' else min(p['value'],subtotal)
 return code,min(d,subtotal)
TRANSITIONS={'DEMO_ONLY':('DEMO_CONFIRMED','DEMO_CANCELLED'),'DEMO_CONFIRMED':('DEMO_SHIPPED','DEMO_CANCELLED'),'DEMO_SHIPPED':('DEMO_DELIVERED','DEMO_RETURNED'),'DEMO_DELIVERED':('DEMO_RETURNED',),'DEMO_PROCESSING':('DEMO_CONFIRMED','DEMO_SHIPPED','DEMO_CANCELLED'),'DEMO_COMPLETE':('DEMO_RETURNED',)}
ORDER_STATUSES=['DEMO_ONLY','DEMO_CONFIRMED','DEMO_SHIPPED','DEMO_DELIVERED','DEMO_CANCELLED','DEMO_RETURNED','DEMO_PROCESSING','DEMO_COMPLETE']
def customer_details(data):
 c=data.get('customer')
 if not isinstance(c,dict):raise ValueError('Enter your name, phone and address')
 def f(k,lo,hi,label,opt=False):
  v=c.get(k)
  if v is None or v=='':
   if opt:return ''
   raise ValueError('Enter '+label)
  if not isinstance(v,str):raise ValueError('Invalid '+label)
  v=' '.join(v.split())
  if not lo<=len(v)<=hi:raise ValueError('Check '+label)
  return v
 name=f('name',2,80,'your name');phone=f('phone',8,20,'your phone number')
 digits=re.sub(r'[\s\-()+]','',phone)
 if not digits.isdigit() or not 8<=len(digits)<=15:raise ValueError('Check your phone number')
 email=f('email',0,120,'your email',True)
 if email and not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email):raise ValueError('Check your email address')
 return {'customer_name':name,'phone':phone,'address':f('address',5,200,'your address'),'address2':f('address2',0,100,'apartment',True),'city':f('city',2,60,'your city'),'notes':f('notes',0,300,'notes',True),'email':email}
def uploads_dir():return ROOT/'assets'/'uploads'
def uploads_size():
 up=uploads_dir()
 return sum(f.stat().st_size for f in up.iterdir() if f.is_file()) if up.is_dir() else 0
def estimate_backup_size():
 return (DB.stat().st_size if DB.exists() else 0)+uploads_size()+65536
def disk_reserve(path):
 import shutil
 return max(64*1024*1024,int(shutil.disk_usage(path).total*0.05))
def free_bytes(path):
 import shutil
 return shutil.disk_usage(path).free
def make_backup_file(dest):
 """Write a backup ZIP to dest (a Path) without holding it in memory."""
 import zipfile,tempfile
 tmpd=Path(tempfile.mkdtemp(dir=str(dest.parent)));tmp=tmpd/'store.sqlite3'
 try:
  src=sqlite3.connect(DB);dst=sqlite3.connect(tmp)
  with dst:src.backup(dst)
  src.close();dst.close()
  with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
   z.write(tmp,'store.sqlite3');up=uploads_dir();n=0
   if up.is_dir():
    for f in sorted(up.iterdir()):
     if f.is_file():z.write(f,'assets/uploads/'+f.name);n+=1
   z.writestr('manifest.json',json.dumps({'created':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'uploads':n,'format':1}))
 finally:
  import shutil;shutil.rmtree(tmpd,ignore_errors=True)
def make_backup():
 import tempfile
 d=Path(tempfile.mkdtemp());p=d/'b.zip'
 try:
  make_backup_file(p);return p.read_bytes()
 finally:
  import shutil;shutil.rmtree(d,ignore_errors=True)
def setup_data_dir():
 if DATA_DIR:
  DATA_DIR.mkdir(parents=True,exist_ok=True);(DATA_DIR/'uploads').mkdir(exist_ok=True);link=ROOT/'assets'/'uploads'
  if not link.exists() and not link.is_symlink():link.symlink_to(DATA_DIR/'uploads',target_is_directory=True)
def smtp_ready():return bool(os.environ.get('ZYN_SMTP_HOST'))
def send_mail(to,subject,body,attach=None):
 import smtplib
 from email.message import EmailMessage
 m=EmailMessage();m['From']=os.environ.get('ZYN_SMTP_FROM') or os.environ.get('ZYN_SMTP_USER') or 'store@localhost';m['To']=to;m['Subject']=subject;m.set_content(body)
 if attach:m.add_attachment(attach[1],maintype='application',subtype='zip',filename=attach[0])
 port=int(os.environ.get('ZYN_SMTP_PORT','587'))
 cls=smtplib.SMTP_SSL if port==465 else smtplib.SMTP
 with cls(os.environ['ZYN_SMTP_HOST'],port,timeout=20) as sm:
  if port!=465 and os.environ.get('ZYN_SMTP_STARTTLS','1')=='1':sm.starttls()
  if os.environ.get('ZYN_SMTP_USER'):sm.login(os.environ['ZYN_SMTP_USER'],os.environ.get('ZYN_SMTP_PASSWORD',''))
  sm.send_message(m)
def money_text(v):return 'LE %.2f'%(v/100)
def notify_order(oid):
 if not smtp_ready():return
 with connect() as c:
  o=c.execute('SELECT * FROM orders WHERE id=?',(oid,)).fetchone();items=c.execute('SELECT i.*,p.name FROM order_items i JOIN products p ON p.id=i.product_id WHERE order_id=?',(oid,)).fetchall()
 lines='\n'.join('%d x %s (%s) at %s'%(i['quantity'],i['name'],i['size'],money_text(i['unit_price'])) for i in items)
 body='Order %s\n\n%s\n\nSubtotal discount: %s\nShipping: %s (%s, %s)\nTotal: %s (cash on delivery)\n\nName: %s\nPhone: %s\nAddress: %s %s, %s\nNotes: %s\n'%(oid,lines,money_text(o['discount']),money_text(o['shipping']),o['governorate'],o['zone'],money_text(o['total']),o['customer_name'],o['phone'],o['address'],o['address2'] or '',o['city'],o['notes'] or '-')
 ok=True
 for to,subj,txt in ((os.environ.get('ZYN_NOTIFY_TO'),'New order '+oid,body),(o['email'],'Your order '+oid,'Thank you for your order.\n\n'+body)):
  if not to:continue
  try:send_mail(to,subj,txt)
  except Exception as e:
   ok=False
   with connect() as c:c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('order_email_failed',oid+' '+type(e).__name__))
 if ok:
  with connect() as c:c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('order_email_sent',oid))
def notify_safe(oid):
 try:notify_order(oid)
 except Exception as e:
  with connect() as c:c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('order_email_failed',oid+' '+type(e).__name__))
def notify_async(oid):
 import threading
 if smtp_ready():threading.Thread(target=notify_safe,args=(oid,),daemon=True).start()
def run_backup_once(keep=None):
 keep=int(keep or os.environ.get('ZYN_BACKUP_KEEP','7'))
 d=(DATA_DIR or ROOT)/'backups';d.mkdir(exist_ok=True)
 def existing():return sorted(d.glob('zyn-backup-*.zip'))
 def audit(a,t):
  with connect() as c:c.execute('INSERT INTO audit(action,target) VALUES(?,?)',(a,t))
 need=estimate_backup_size()+disk_reserve(d)
 # free space by dropping the OLDEST copies, never the newest one, and only while short on space
 while free_bytes(d)<need and len(existing())>1:existing()[0].unlink()
 if free_bytes(d)<need:
  audit('auto_backup_skipped_low_disk','free %d MB'%(free_bytes(d)//1048576));return None
 name='zyn-backup-'+time.strftime('%Y%m%d-%H%M%S')+'.zip';tmpname=d/(name+'.part')
 try:make_backup_file(tmpname);tmpname.rename(d/name)
 except OSError as e:
  tmpname.unlink(missing_ok=True);audit('auto_backup_failed',type(e).__name__);return None
 for old in existing()[:-keep]:old.unlink()
 audit('auto_backup_saved',name)
 to=os.environ.get('ZYN_BACKUP_EMAIL')
 if to and smtp_ready():
  try:send_mail(to,'ZYN backup '+name,'Automatic backup attached. It contains customer data. Keep it private.',(name,(d/name).read_bytes()))
  except Exception as e:audit('backup_email_failed',type(e).__name__)
 return name
def start_backup_job():
 import threading
 hours=float(os.environ.get('ZYN_BACKUP_HOURS','24'))
 if hours<=0:return None
 def loop():
  time.sleep(60)
  while True:
   try:run_backup_once()
   except Exception:pass
   time.sleep(hours*3600)
 t=threading.Thread(target=loop,daemon=True);t.start();return t
def parse_items(data):
 items=data.get('items',[])
 if not isinstance(items,list) or not 1<=len(items)<=25:raise ValueError('Choose 1 to 25 items')
 combined={}
 for i in items:
  if not isinstance(i,dict):raise ValueError('Invalid item')
  pid=i.get('product_id');sz=i.get('size');qty=i.get('quantity')
  if type(pid) is not int or type(qty) is not int or not 1<=qty<=10 or not isinstance(sz,str) or not 1<=len(sz)<=20:raise ValueError('Invalid product, size or quantity')
  key=(pid,sz);combined[key]=combined.get(key,0)+qty
 return combined
def initialize():
 with connect() as c:
  c.executescript('CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY,name TEXT,category TEXT,price INTEGER,image TEXT); CREATE TABLE IF NOT EXISTS variants(product_id INTEGER,size TEXT,stock INTEGER,PRIMARY KEY(product_id,size),FOREIGN KEY(product_id) REFERENCES products(id)); CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY,total INTEGER,status TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP); CREATE TABLE IF NOT EXISTS order_items(order_id TEXT,product_id INTEGER,size TEXT,quantity INTEGER,unit_price INTEGER,FOREIGN KEY(order_id) REFERENCES orders(id));')
  if 'active' not in [r[1] for r in c.execute('PRAGMA table_info(products)')]:c.execute('ALTER TABLE products ADD COLUMN active INTEGER NOT NULL DEFAULT 1')
  if 'compare_price' not in [r[1] for r in c.execute('PRAGMA table_info(products)')]:c.execute('ALTER TABLE products ADD COLUMN compare_price INTEGER NOT NULL DEFAULT 0');c.executemany('UPDATE products SET compare_price=? WHERE name=? AND price=? AND compare_price=0',[(100000,'Black Flare Pants',50000),(90000,'Black Leggings',45000),(100000,'Burgundy Flare Pants',50000),(100000,'Brown Flare Pants',50000),(100000,'Dual Sleeve Top',50000)])
  c.execute('CREATE TABLE IF NOT EXISTS admin(id INTEGER PRIMARY KEY CHECK(id=1),salt TEXT NOT NULL,digest TEXT NOT NULL)')
  c.execute('CREATE TABLE IF NOT EXISTS site_images(slot TEXT PRIMARY KEY,image TEXT NOT NULL)')
  c.execute('CREATE TABLE IF NOT EXISTS product_images(product_id INTEGER NOT NULL,position INTEGER NOT NULL,image TEXT NOT NULL,PRIMARY KEY(product_id,image),FOREIGN KEY(product_id) REFERENCES products(id))')
  c.execute('CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT)')
  c.execute('CREATE TABLE IF NOT EXISTS product_options(product_id INTEGER PRIMARY KEY,labels TEXT NOT NULL)')
  c.execute('CREATE TABLE IF NOT EXISTS promo_codes(code TEXT PRIMARY KEY,kind TEXT NOT NULL CHECK(kind IN ("percent","fixed")),value INTEGER NOT NULL,min_subtotal INTEGER NOT NULL DEFAULT 0,max_uses INTEGER NOT NULL DEFAULT 0,used INTEGER NOT NULL DEFAULT 0,active INTEGER NOT NULL DEFAULT 1,expires TEXT)')
  for col in ('discount','promo_code'):
   if col not in [r[1] for r in c.execute('PRAGMA table_info(orders)')]:c.execute('ALTER TABLE orders ADD COLUMN '+col+(' INTEGER NOT NULL DEFAULT 0' if col=='discount' else ' TEXT'))
  c.execute('CREATE TABLE IF NOT EXISTS shipping_zones(id INTEGER PRIMARY KEY,name TEXT NOT NULL,price INTEGER NOT NULL CHECK(price>=0),same_day_price INTEGER NOT NULL DEFAULT 0 CHECK(same_day_price>=0))')
  c.execute('CREATE TABLE IF NOT EXISTS governorates(name TEXT PRIMARY KEY,zone_id INTEGER,FOREIGN KEY(zone_id) REFERENCES shipping_zones(id))')
  for col,ddl in (('customer_name','TEXT'),('phone','TEXT'),('address','TEXT'),('address2','TEXT'),('city','TEXT'),('notes','TEXT'),('email','TEXT'),('payment_method','TEXT'),('stock_restored','INTEGER NOT NULL DEFAULT 0'),('shipping','INTEGER NOT NULL DEFAULT 0'),('governorate','TEXT'),('zone','TEXT'),('same_day','INTEGER NOT NULL DEFAULT 0')):
   if col not in [r[1] for r in c.execute('PRAGMA table_info(orders)')]:c.execute('ALTER TABLE orders ADD COLUMN '+col+' '+ddl)
  if not c.execute('SELECT count(*) FROM shipping_zones').fetchone()[0]:
   c.executemany('INSERT INTO shipping_zones(id,name,price,same_day_price) VALUES(?,?,?,?)',SEED_ZONES)
  c.executemany('INSERT OR IGNORE INTO governorates(name,zone_id) VALUES(?,?)',SEED_GOVS)
  import_live_catalog(c)
  bundle_variants(c)
  c.execute('CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,action TEXT NOT NULL,target TEXT NOT NULL,created TEXT DEFAULT CURRENT_TIMESTAMP)')
  if not c.execute('SELECT count(*) FROM products').fetchone()[0]:
   products=[(1,'Black Flare Pants','Bottoms',50000,'assets/asset-6.jpg'),(2,'Black Leggings','Bottoms',45000,'assets/asset-7.png'),(3,'Burgundy Flare Pants','Bottoms',50000,'assets/asset-8.jpg'),(4,'Brown Flare Pants','Bottoms',50000,'assets/asset-9.jpg'),(5,'Dual Sleeve Top','Tops',50000,'assets/asset-10.png')]
   c.executemany('INSERT INTO products(id,name,category,price,image,compare_price) VALUES(?,?,?,?,?,?)',[p+({1:100000,2:90000,3:100000,4:100000,5:100000}[p[0]],) for p in products])
   c.executemany('INSERT INTO variants VALUES(?,?,?)',[(p[0],s,10 if s in ['XS','S','M'] else 0) for p in products for s in ['XS','S','M','L','XL']])
class Handler(SimpleHTTPRequestHandler):
 def __init__(self,*a,**kw):super().__init__(*a,directory=str(ROOT),**kw)
 def session(self):
  try:
   cookie=SimpleCookie(self.headers.get('Cookie',''));token=cookie.get('zyn_session');session=SESSIONS.get(token.value) if token else None
   return session if session and session['expires']>time.time() else None
  except Exception:return None
 def same_origin(self):
  origin=self.headers.get('Origin');host=self.headers.get('Host','');return origin is None or origin=='http://'+host or (PUBLIC and origin=='https://'+host)
 timeout=15
 def security_headers(self):
  self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY');self.send_header('Referrer-Policy','same-origin')
  if PUBLIC:self.send_header('Strict-Transport-Security','max-age=31536000')
 def end_headers(self):
  if self.command in ('GET','HEAD') and not self.path.startswith('/api/') and 'X-Frame-Options' not in str(getattr(self,'_headers_buffer',b'')):
   self.send_header('X-Frame-Options','DENY');self.send_header('X-Content-Type-Options','nosniff')
  super().end_headers()
 def cookie_flags(self):return '; HttpOnly; SameSite=Strict; Path=/'+('; Secure' if PUBLIC else '')
 def reply(self,data,status=200,cookie=None):
  b=json.dumps(data).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.security_headers();self.send_header('Cache-Control','no-store');
  if cookie:self.send_header('Set-Cookie',cookie)
  self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def do_GET(self):
  if self.path=='/api/admin/session':
   session=self.session()
   with connect() as c:configured=bool(c.execute('SELECT id FROM admin').fetchone())
   return self.reply({'configured':configured,'authenticated':bool(session),'csrf':session['csrf'] if session else None})
  if self.path=='/api/admin/data':
   if not self.session():return self.reply({'error':'Sign in required'},401)
   with connect() as c:
    orders=[dict(o) for o in c.execute('SELECT * FROM orders ORDER BY created DESC,id DESC')]
    for o in orders:o['items']=[dict(i) for i in c.execute('SELECT i.*,p.name FROM order_items i JOIN products p ON p.id=i.product_id WHERE order_id=?',(o['id'],))]
    audit=[dict(a) for a in c.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 25')]
    products=[dict(p) for p in c.execute('SELECT * FROM products ORDER BY id')]
    for p in products:p['options']=json.loads((c.execute('SELECT labels FROM product_options WHERE product_id=?',(p['id'],)).fetchone() or ['[]'])[0]);p['gallery']=[r[0] for r in c.execute('SELECT image FROM product_images WHERE product_id=? ORDER BY position',(p['id'],))];p['variants']=[dict(v) for v in c.execute("SELECT size,stock FROM variants WHERE product_id=? ORDER BY CASE size WHEN 'XS' THEN 1 WHEN 'S' THEN 2 WHEN 'M' THEN 3 WHEN 'L' THEN 4 ELSE 5 END",(p['id'],))]
   with connect() as c:promos=[dict(r) for r in c.execute('SELECT * FROM promo_codes ORDER BY code')]
   with connect() as c:zones=[dict(r) for r in c.execute('SELECT * FROM shipping_zones ORDER BY id')];govs=[dict(r) for r in c.execute('SELECT * FROM governorates ORDER BY name')]
   return self.reply({'orders':orders,'audit':audit,'products':products,'promos':promos,'zones':zones,'governorates':govs})
  if self.path=='/api/admin/backup':
   if not self.session():return self.reply({'error':'Sign in required'},401)
   import tempfile,shutil
   name='zyn-backup-'+time.strftime('%Y%m%d-%H%M%S')+'.zip';d=Path(tempfile.mkdtemp(dir=str((DATA_DIR or ROOT))));p=d/name
   try:
    if free_bytes(d)<estimate_backup_size()+1024*1024:return self.reply({'error':'Not enough free disk space to build a backup. Free some space first.'},507)
    make_backup_file(p);size=p.stat().st_size
    self.send_response(200);self.send_header('Content-Type','application/zip');self.send_header('Content-Disposition','attachment; filename="'+name+'"');self.security_headers();self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(size));self.end_headers()
    with open(p,'rb') as fh:shutil.copyfileobj(fh,self.wfile)
   finally:shutil.rmtree(d,ignore_errors=True)
   with connect() as c:c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('backup_downloaded',name))
   return
  if self.path=='/api/shipping':
   with connect() as c:return self.reply({'zones':[dict(r) for r in c.execute('SELECT * FROM shipping_zones ORDER BY id')],'governorates':[dict(r) for r in c.execute('SELECT * FROM governorates ORDER BY name')]})
  if self.path=='/api/site-images':
   with connect() as c:return self.reply({r['slot']:r['image'] for r in c.execute('SELECT slot,image FROM site_images')})
  if self.path=='/api/products':
   with connect() as c:
    ps=[dict(p) for p in c.execute('SELECT * FROM products WHERE active=1')]
    for p in ps:p['options']=json.loads((c.execute('SELECT labels FROM product_options WHERE product_id=?',(p['id'],)).fetchone() or ['[]'])[0]);p['gallery']=[r[0] for r in c.execute('SELECT image FROM product_images WHERE product_id=? ORDER BY position',(p['id'],))];p['variants']=[dict(v) for v in c.execute("SELECT size,stock FROM variants WHERE product_id=? ORDER BY CASE size WHEN 'XS' THEN 1 WHEN 'S' THEN 2 WHEN 'M' THEN 3 WHEN 'L' THEN 4 ELSE 5 END",(p['id'],))]
   return self.reply(ps)
  path=unquote(urlsplit(self.path).path)
  if '..' in path.split('/') or '\\' in path:return self.reply({'error':'Not found'},404)
  if path not in ['/','/index.html','/style.css','/app.js','/admin.html','/admin.js','/admin.css','/pages.js'] and not path.startswith('/assets/'):
   return self.reply({'error':'Not found'},404)
  return super().do_GET()
 def do_POST(self):
  if not self.same_origin():return self.reply({'error':'Cross-origin request rejected'},403)
  if self.path.startswith('/api/admin/'):
   return self.admin_post()
  if self.path not in ('/api/demo-orders','/api/promo-check'):return self.reply({'error':'Not found'},404)
  try:
   size=int(self.headers.get('Content-Length','0'))
   if not 0<size<=16384:raise ValueError('Invalid request size')
   data=json.loads(self.rfile.read(size))
   if not isinstance(data,dict):raise ValueError('Invalid order')
   combined=parse_items(data);preview=self.path=='/api/promo-check'
   with connect() as c:
    c.execute('BEGIN IMMEDIATE');total=0;rows=[]
    for (pid,sz),qty in combined.items():
     p=c.execute('SELECT p.price,v.stock FROM products p JOIN variants v ON p.id=v.product_id WHERE p.id=? AND v.size=? AND p.active=1',(pid,sz)).fetchone()
     if not p or qty>p['stock']:raise ValueError('Selected size is unavailable in demo inventory')
     total+=p['price']*qty;rows.append((pid,sz,qty,p['price']))
    code,disc=promo_discount(c,data.get('promo'),total)
    gov=data.get('governorate');sd=data.get('same_day',False)
    if preview and not gov:return self.reply({'code':code,'subtotal':total,'discount':disc,'shipping':None,'total':total-disc})
    q=ship_quote(c,gov,sd);grand=total-disc+q['shipping']
    cust=None if preview else customer_details(data)
    if preview:return self.reply({'code':code,'subtotal':total,'discount':disc,'shipping':q['shipping'],'zone':q['zone'],'same_day':q['same_day'],'total':grand})
    oid='DEMO-'+secrets.token_hex(4).upper();c.execute('INSERT INTO orders(id,total,status,discount,promo_code,shipping,governorate,zone,same_day,customer_name,phone,address,address2,city,notes,payment_method) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(oid,grand,'DEMO_ONLY',disc,code,q['shipping'],q['governorate'],q['zone'],int(q['same_day']),cust['customer_name'],cust['phone'],cust['address'],cust['address2'],cust['city'],cust['notes'],'COD'));c.execute('UPDATE orders SET email=? WHERE id=?',(cust['email'],oid))
    if code:c.execute('UPDATE promo_codes SET used=used+1 WHERE code=?',(code,))
    for pid,sz,qty,price in rows:
     c.execute('INSERT INTO order_items VALUES(?,?,?,?,?)',(oid,pid,sz,qty,price));c.execute('UPDATE variants SET stock=stock-? WHERE product_id=? AND size=?',(qty,pid,sz))
   notify_async(oid)
   self.reply({'id':oid,'subtotal':total,'discount':disc,'promo':code,'shipping':q['shipping'],'zone':q['zone'],'governorate':q['governorate'],'same_day':q['same_day'],'total':grand,'status':'DEMO_ONLY'},201)
  except (ValueError,TypeError,KeyError,json.JSONDecodeError) as e:self.reply({'error':str(e)},400)
 def admin_post(self):
  try:
   size=int(self.headers.get('Content-Length','0'))
   limit=3000000 if self.path=='/api/admin/image' else 16384
   if not 0<size<=limit:raise ValueError('Invalid request size')
   data=json.loads(self.rfile.read(size))
   if not isinstance(data,dict):raise ValueError('Invalid request')
   path=self.path
   if path in ['/api/admin/setup','/api/admin/login']:
    ip=(self.headers.get('X-Forwarded-For','').split(',')[-1].strip() if PUBLIC else '') or self.client_address[0]
    fl=LOGIN_FAILURES[ip]=[t for t in LOGIN_FAILURES.get(ip,[]) if t>time.time()-300]
    if len(fl)>=10:return self.reply({'error':'Too many attempts. Try again after five minutes.'},429)
    password=data.get('password')
    if not isinstance(password,str) or not 12<=len(password)<=256:raise ValueError('Use a password of 12 to 256 characters')
    with connect() as c:
     c.execute('BEGIN IMMEDIATE');a=c.execute('SELECT * FROM admin WHERE id=1').fetchone()
     if path.endswith('setup'):
      if a:return self.reply({'error':'Admin is already configured'},409)
      if PUBLIC and not (os.environ.get('ZYN_SETUP_TOKEN') and isinstance(data.get('setup_token'),str) and hmac.compare_digest(data['setup_token'],os.environ['ZYN_SETUP_TOKEN'])):return self.reply({'error':'A setup code is required'},403)
      salt=secrets.token_hex(24);digest=hashlib.scrypt(password.encode(),salt=salt.encode(),n=16384,r=8,p=1).hex()
      c.execute('INSERT INTO admin VALUES(1,?,?)',(salt,digest));c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('admin_setup','local'))
     else:
      if not a or not hmac.compare_digest(hashlib.scrypt(password.encode(),salt=a['salt'].encode(),n=16384,r=8,p=1).hex(),a['digest']):
       fl.append(time.time());return self.reply({'error':'Incorrect password'},401)
    LOGIN_FAILURES.pop(ip,None);token=secrets.token_urlsafe(32);csrf=secrets.token_urlsafe(24);SESSIONS[token]={'csrf':csrf,'expires':time.time()+3600}
    return self.reply({'authenticated':True,'csrf':csrf},cookie='zyn_session='+token+self.cookie_flags()+'; Max-Age=3600')
   session=self.session()
   if not session:return self.reply({'error':'Sign in required'},401)
   if not hmac.compare_digest(self.headers.get('X-CSRF-Token',''),session['csrf']):return self.reply({'error':'Invalid session token'},403)
   if path=='/api/admin/logout':
    cookie=SimpleCookie(self.headers.get('Cookie',''));SESSIONS.pop(cookie['zyn_session'].value,None)
    return self.reply({'ok':True},cookie='zyn_session='+self.cookie_flags()+'; Max-Age=0')
   if path=='/api/admin/image':
    raw=data.get('data')
    if not isinstance(raw,str):raise ValueError('Choose a PNG, JPEG or WebP image')
    try:blob=base64.b64decode(raw,validate=True)
    except (ValueError,binascii.Error):raise ValueError('Invalid image encoding')
    if not 12<len(blob)<=2000000:raise ValueError('Image must be smaller than 2 MB')
    if blob.startswith(b'\x89PNG\r\n\x1a\n'):ext='.png'
    elif blob.startswith(b'\xff\xd8\xff'):ext='.jpg'
    elif blob[:4]==b'RIFF' and blob[8:12]==b'WEBP':ext='.webp'
    else:raise ValueError('Only PNG, JPEG or WebP images are supported')
    folder=ROOT/'assets'/'uploads';folder.mkdir(exist_ok=True)
    if free_bytes(folder)<len(blob)+disk_reserve(folder):raise ValueError('Storage is almost full. Free disk space before uploading more photos.')
    name=secrets.token_hex(16)+ext;(folder/name).write_bytes(blob)
    with connect() as c:c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('image_uploaded',name))
    return self.reply({'image':'assets/uploads/'+name},201)
   with connect() as c:
    c.execute('BEGIN IMMEDIATE')
    if path=='/api/admin/create':
     name=data.get('name');category=data.get('category');price=data.get('price');image=data.get('image')
     if not isinstance(name,str) or not 1<=len(name.strip())<=120 or category not in ['Tops','Bottoms','Bundles'] or type(price) is not int or not 0<price<=10000000:raise ValueError('Invalid product details')
     if not isinstance(image,str) or not image.startswith('assets/') or '..' in image or not (ROOT/image).is_file():raise ValueError('Choose an existing local image')
     pid=c.execute('INSERT INTO products(name,category,price,image,compare_price) VALUES(?,?,?,?,0)',(name.strip(),category,price,image)).lastrowid
     c.executemany('INSERT INTO variants VALUES(?,?,0)',[(pid,s) for s in ['XS','S','M','L','XL']]);c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('product_created',str(pid)))
    elif path=='/api/admin/archive':
     pid=data.get('id');active=data.get('active')
     if type(pid) is not int or type(active) is not bool:raise ValueError('Invalid archive action')
     if not c.execute('UPDATE products SET active=? WHERE id=?',(int(active),pid)).rowcount:raise ValueError('Product not found')
     c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('product_restored' if active else 'product_archived',str(pid)))
    elif path=='/api/admin/site-image':
     slot=data.get('slot');image=data.get('image')
     if slot not in ['hero_desktop','hero_mobile','collection_bundles','collection_bottoms','collection_tops','trending_1','trending_2']:raise ValueError('Unknown homepage image position')
     if image is None:c.execute('DELETE FROM site_images WHERE slot=?',(slot,));c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('site_image_reset',slot))
     else:
      if not isinstance(image,str) or not image.startswith('assets/uploads/') or '..' in image or not (ROOT/image).is_file():raise ValueError('Choose an uploaded local image')
      c.execute('INSERT INTO site_images(slot,image) VALUES(?,?) ON CONFLICT(slot) DO UPDATE SET image=excluded.image',(slot,image));c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('site_image_updated',slot))
    elif path=='/api/admin/product-image':
     pid=data.get('id');image=data.get('image')
     if type(pid) is not int or not isinstance(image,str) or not image.startswith('assets/') or '..' in image or not (ROOT/image).is_file():raise ValueError('Choose an existing local image')
     if not c.execute('UPDATE products SET image=? WHERE id=?',(image,pid)).rowcount:raise ValueError('Product not found')
     c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('product_image_updated',str(pid)))
    elif path=='/api/admin/order-restock':
     oid=data.get('id');o=c.execute('SELECT status,stock_restored FROM orders WHERE id=?',(oid,)).fetchone() if isinstance(oid,str) else None
     if not o:raise ValueError('Order not found')
     if o['status']!='DEMO_RETURNED':raise ValueError('Only a returned order can be restocked')
     if o['stock_restored']:raise ValueError('This order was already restocked')
     for it in c.execute('SELECT product_id,size,quantity FROM order_items WHERE order_id=?',(oid,)).fetchall():c.execute('UPDATE variants SET stock=stock+? WHERE product_id=? AND size=?',(it['quantity'],it['product_id'],it['size']))
     c.execute('UPDATE orders SET stock_restored=1 WHERE id=?',(oid,));c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('returned_items_restocked',oid))
    elif path=='/api/admin/shipping-zone':
     zid=data.get('id');price=data.get('price');sdp=data.get('same_day_price',0)
     if type(zid) is not int or type(price) is not int or type(sdp) is not int or not 0<=price<=10000000 or not 0<=sdp<=10000000:raise ValueError('Enter valid shipping prices')
     if not c.execute('UPDATE shipping_zones SET price=?,same_day_price=? WHERE id=?',(price,sdp,zid)).rowcount:raise ValueError('Zone not found')
     c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('shipping_zone_updated','zone %d: %d / same-day %d piasters'%(zid,price,sdp)))
    elif path=='/api/admin/shipping-assign':
     gov=data.get('governorate');zid=data.get('zone_id')
     if not isinstance(gov,str) or (zid is not None and type(zid) is not int):raise ValueError('Invalid assignment')
     if zid is not None and not c.execute('SELECT 1 FROM shipping_zones WHERE id=?',(zid,)).fetchone():raise ValueError('Zone not found')
     if not c.execute('UPDATE governorates SET zone_id=? WHERE name=?',(zid,gov)).rowcount:raise ValueError('Governorate not found')
     c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('governorate_zone_changed','%s -> %s'%(gov,zid)))
    elif path=='/api/admin/shipping-zone-add':
     name=data.get('name');price=data.get('price')
     if not isinstance(name,str) or not 1<=len(name.strip())<=30 or type(price) is not int or not 0<=price<=10000000:raise ValueError('Enter a zone name and price')
     c.execute('INSERT INTO shipping_zones(name,price) VALUES(?,?)',(name.strip(),price));c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('shipping_zone_added',name.strip()))
    elif path=='/api/admin/promo-create':
     code=data.get('code');kind=data.get('kind');value=data.get('value');mn=data.get('min_subtotal',0);mu=data.get('max_uses',0);exp=data.get('expires')
     if not isinstance(code,str) or not re.fullmatch(r'[A-Za-z0-9_-]{3,30}',code.strip()):raise ValueError('Code must be 3 to 30 letters, numbers, - or _')
     if kind not in ('percent','fixed') or type(value) is not int or value<=0 or (kind=='percent' and value>100) or value>100000000:raise ValueError('Enter a discount of 1 to 100 percent, or a positive amount')
     if type(mn) is not int or mn<0 or type(mu) is not int or mu<0:raise ValueError('Minimum and use limit must be zero or more')
     if exp in ('',None):exp=None
     elif not isinstance(exp,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',exp):raise ValueError('Expiry must be a date')
     if c.execute('SELECT 1 FROM promo_codes WHERE code=?',(code.strip().upper(),)).fetchone():raise ValueError('That code already exists')
     c.execute('INSERT INTO promo_codes(code,kind,value,min_subtotal,max_uses,expires) VALUES(?,?,?,?,?,?)',(code.strip().upper(),kind,value,mn,mu,exp));c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('promo_created',code.strip().upper()))
    elif path=='/api/admin/promo-toggle':
     code=data.get('code');act=data.get('active')
     if not isinstance(code,str) or type(act) is not bool:raise ValueError('Invalid promo change')
     if not c.execute('UPDATE promo_codes SET active=? WHERE code=?',(int(act),code)).rowcount:raise ValueError('Code not found')
     c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('promo_enabled' if act else 'promo_disabled',code))
    elif path=='/api/admin/promo-delete':
     code=data.get('code')
     if not isinstance(code,str) or not c.execute('DELETE FROM promo_codes WHERE code=?',(code,)).rowcount:raise ValueError('Code not found')
     c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('promo_deleted',code))
    elif path=='/api/admin/gallery-add':
     pid=data.get('id');image=data.get('image')
     if type(pid) is not int or not isinstance(image,str) or not image.startswith('assets/') or '..' in image or not (ROOT/image).is_file():raise ValueError('Choose an existing local image')
     if not c.execute('SELECT 1 FROM products WHERE id=?',(pid,)).fetchone():raise ValueError('Product not found')
     pos=c.execute('SELECT COALESCE(MAX(position),0)+1 FROM product_images WHERE product_id=?',(pid,)).fetchone()[0]
     c.execute('INSERT OR IGNORE INTO product_images VALUES(?,?,?)',(pid,pos,image));c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('gallery_photo_added',str(pid)))
    elif path=='/api/admin/gallery-remove':
     pid=data.get('id');image=data.get('image')
     if type(pid) is not int or not isinstance(image,str):raise ValueError('Invalid photo')
     if not c.execute('DELETE FROM product_images WHERE product_id=? AND image=?',(pid,image)).rowcount:raise ValueError('Photo not found')
     c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('gallery_photo_removed',str(pid)))
    elif path=='/api/admin/product':
     pid=data.get('id');name=data.get('name');category=data.get('category');price=data.get('price')
     if type(pid) is not int or not isinstance(name,str) or not 1<=len(name.strip())<=120 or category not in ['Tops','Bottoms','Bundles'] or type(price) is not int or not 0<price<=10000000:raise ValueError('Invalid product details')
     cp=data.get('compare_price',None)
     if cp is not None and (type(cp) is not int or not (cp==0 or price<cp<=100000000)):raise ValueError('Original price must be empty or higher than the sale price')
     if not c.execute('UPDATE products SET name=?,category=?,price=?,compare_price=COALESCE(?,compare_price) WHERE id=?',(name.strip(),category,price,cp,pid)).rowcount:raise ValueError('Product not found')
     c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('product_updated',str(pid)))
    elif path=='/api/admin/stock':
     pid=data.get('product_id');size=data.get('size');stock=data.get('stock')
     if type(pid) is not int or not isinstance(size,str) or type(stock) is not int or not 0<=stock<=100000:raise ValueError('Invalid stock')
     if not c.execute('UPDATE variants SET stock=? WHERE product_id=? AND size=?',(stock,pid,size)).rowcount:raise ValueError('Variant not found')
     c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('stock_updated',str(pid)+':'+size))
    elif path=='/api/admin/order':
     oid=data.get('id');status=data.get('status')
     if not isinstance(oid,str) or status not in ORDER_STATUSES:raise ValueError('Invalid demo order status')
     o=c.execute('SELECT status,stock_restored,promo_code FROM orders WHERE id=?',(oid,)).fetchone()
     if not o:raise ValueError('Order not found')
     if status!=o['status']:
      if status not in TRANSITIONS.get(o['status'],()):raise ValueError('That status change is not allowed from %s'%o['status'])
      if status=='DEMO_CANCELLED' and not o['stock_restored']:
       for it in c.execute('SELECT product_id,size,quantity FROM order_items WHERE order_id=?',(oid,)).fetchall():c.execute('UPDATE variants SET stock=stock+? WHERE product_id=? AND size=?',(it['quantity'],it['product_id'],it['size']))
       if o['promo_code']:c.execute('UPDATE promo_codes SET used=max(used-1,0) WHERE code=?',(o['promo_code'],))
       c.execute('UPDATE orders SET stock_restored=1 WHERE id=?',(oid,))
     c.execute('UPDATE orders SET status=? WHERE id=?',(status,oid))
     c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('order_status_updated',oid))
    else:return self.reply({'error':'Not found'},404)
   return self.reply({'ok':True})
  except (ValueError,TypeError,KeyError,json.JSONDecodeError) as e:return self.reply({'error':str(e)},400)
if __name__=='__main__':
 setup_data_dir()
 host=os.environ.get('ZYN_HOST','127.0.0.1');port=int(os.environ.get('PORT') or os.environ.get('ZYN_PORT') or 8765)
 initialize()
 if os.environ.get('ZYN_BACKUP_HOURS'):start_backup_job()
 print('ZYN dev server on %s:%d. For a real deployment use gunicorn (see README).'%(host,port),flush=True);ThreadingHTTPServer((host,port),Handler).serve_forever()
