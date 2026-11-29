"""WSGI entry point. Run with: gunicorn -w 1 --threads 8 -b 0.0.0.0:$PORT wsgi:application
Use ONE worker (admin sessions and login throttling are held in memory); threads give concurrency.
SQLite is opened per request with a busy timeout, so concurrent requests are safe."""
import io,email.message,http.client,os,threading
import server
server.setup_data_dir();server.initialize()
if os.environ.get('ZYN_BACKUP_HOURS','24')!='0' and not os.environ.get('ZYN_NO_BACKUP_JOB'):server.start_backup_job()
MAX_BODY=12*1024*1024
class Shim(server.Handler):
 def __init__(self,environ):
  self.directory=str(server.ROOT);self.client_address=(environ.get('REMOTE_ADDR','0.0.0.0'),0)
  self.command=environ['REQUEST_METHOD'];self.path=environ.get('RAW_URI') or (environ.get('PATH_INFO','/')+('?'+environ['QUERY_STRING'] if environ.get('QUERY_STRING') else ''))
  self.request_version='HTTP/1.1';self.requestline=self.command+' '+self.path+' HTTP/1.1';self.close_connection=True
  h=email.message.Message()
  for k,v in environ.items():
   if k.startswith('HTTP_'):h[k[5:].replace('_','-').title()]=v
  if environ.get('CONTENT_TYPE'):h['Content-Type']=environ['CONTENT_TYPE']
  n=int(environ.get('CONTENT_LENGTH') or 0)
  self.too_big=n>MAX_BODY
  body=b'' if self.too_big else environ['wsgi.input'].read(n)
  if n:h['Content-Length']=str(n)
  self.headers=h;self.rfile=io.BytesIO(body);self.wfile=io.BytesIO()
 def log_message(self,*a):pass
def application(environ,start_response):
 s=Shim(environ)
 if s.too_big:
  start_response('413 Payload Too Large',[('Content-Type','text/plain')]);return [b'Too large']
 try:
  fn=getattr(s,'do_'+s.command,None)
  if fn is None:
   start_response('405 Method Not Allowed',[('Content-Type','text/plain')]);return [b'Method not allowed']
  fn()
 except Exception:
  start_response('500 Internal Server Error',[('Content-Type','text/plain')]);return [b'Server error']
 raw=s.wfile.getvalue();head,_,body=raw.partition(b'\r\n\r\n')
 lines=head.decode('latin-1').split('\r\n');status=lines[0].split(' ',1)[1]
 hdrs=[tuple(l.split(': ',1)) for l in lines[1:] if ': ' in l and not l.lower().startswith(('connection:','server:'))]
 if s.command=='HEAD':body=b''
 start_response(status,hdrs);return [body]
