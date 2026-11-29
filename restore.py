"""Restore a ZYN backup zip. Stop the server first.
Usage: python3 restore.py backup.zip [data_dir]
Keeps the current database as store.sqlite3.before-restore and checks the restored database before finishing."""
import sys,zipfile,sqlite3,shutil,json,time
from pathlib import Path
def restore(zpath,target):
 target=Path(target);target.mkdir(parents=True,exist_ok=True)
 with zipfile.ZipFile(zpath) as z:
  names=z.namelist()
  if 'store.sqlite3' not in names or 'manifest.json' not in names:raise SystemExit('Not a ZYN backup')
  for n in names:
   if n.startswith('/') or '..' in n.split('/'):raise SystemExit('Unsafe path in backup')
  stage=target/'.restore-stage'
  shutil.rmtree(stage,ignore_errors=True);stage.mkdir()
  z.extractall(stage)
 db=stage/'store.sqlite3';c=sqlite3.connect(db)
 if c.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise SystemExit('Backup database is damaged. Nothing was changed.')
 orders=c.execute('SELECT count(*) FROM orders').fetchone()[0];c.close()
 cur=target/'store.sqlite3'
 if cur.exists():shutil.copy2(cur,target/'store.sqlite3.before-restore')
 for ext in ('-wal','-shm'):
  p=Path(str(cur)+ext)
  if p.exists():p.unlink()
 shutil.move(str(db),str(cur))
 up=stage/'assets'/'uploads';dest=target/'uploads' if (target/'uploads').is_dir() else target/'assets'/'uploads'
 dest.mkdir(parents=True,exist_ok=True);k=0
 if up.is_dir():
  for f in up.iterdir():shutil.copy2(f,dest/f.name);k+=1
 shutil.rmtree(stage,ignore_errors=True)
 return {'orders':orders,'uploads':k,'database':str(cur)}
if __name__=='__main__':
 if len(sys.argv)<2:raise SystemExit(__doc__)
 print(json.dumps(restore(sys.argv[1],sys.argv[2] if len(sys.argv)>2 else Path(__file__).parent)))
