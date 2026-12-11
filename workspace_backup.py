"""Local consistent workspace snapshots. Never overwrites or deletes active research."""
import hashlib,json,os,re,shutil,sqlite3,tempfile,threading,time,uuid,zipfile
from pathlib import Path
from contextlib import closing
MAX_BYTES=1024**3
MAX_FILES=10000
MAX_ARCHIVES=7
INTERVAL=86400
ID=re.compile(r"[a-f0-9]{32}")
def is_regular(p):
 return p.is_file() and not p.is_symlink() and not getattr(p,"is_junction",lambda:False)()
def safe_dir(p):
 if p.is_symlink() or getattr(p,"is_junction",lambda:False)():raise ValueError("Backup directory must not be a link")
 p.mkdir(parents=True,exist_ok=True)
 return p
def digest_file(p):
 h=hashlib.sha256();n=0
 with p.open("rb") as f:
  while chunk:=f.read(262144):
   n+=len(chunk)
   if n>MAX_BYTES:raise ValueError("Backup file too large")
   h.update(chunk)
 return n,h.hexdigest()
def file_rows(db):
 with closing(sqlite3.connect(db)) as c:
  c.execute("PRAGMA trusted_schema=OFF")
  if c.execute("PRAGMA quick_check").fetchall()!=[("ok",)]:raise ValueError("Workspace database integrity check failed")
  rows=c.execute("SELECT project,id,bytes,sha256 FROM attachments LIMIT ?",(MAX_FILES+1,)).fetchall()
  if len(rows)>MAX_FILES:raise ValueError("Too many attachments for one backup")
  files={}
  for p,a,n,h in rows:
   if not isinstance(p,str) or not ID.fullmatch(p) or not isinstance(a,str) or not ID.fullmatch(a) or type(n) is not int or not 0<=n<=25*1024**2 or not isinstance(h,str) or not re.fullmatch("[a-f0-9]{64}",h):raise ValueError("Invalid attachment reference")
   files["files/"+p+"/"+a]={"bytes":n,"sha256":h}
  return files
def archive_id(q):
 if not isinstance(q,str) or not ID.fullmatch(q):raise ValueError("Invalid backup identifier")
 return q
class WorkspaceBackup:
 def __init__(self,ws):
  self.ws=ws;self.root=ws.root/"backups";self.lock=threading.Lock()
  with ws.db() as c:c.execute("CREATE TABLE IF NOT EXISTS backup_preferences(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
 def get(self,key,default):
  with self.ws.db() as c:r=c.execute("SELECT value FROM backup_preferences WHERE key=?",(key,)).fetchone()
  return json.loads(r[0]) if r else default
 def put(self,key,v):
  with self.ws.db() as c:c.execute("INSERT INTO backup_preferences VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(key,json.dumps(v)))
 def list(self):
  if not self.root.exists():return []
  safe_dir(self.root);rows=[]
  for p in self.root.glob("*.zip"):
   if ID.fullmatch(p.stem) and is_regular(p):rows.append({"id":p.stem,"bytes":p.stat().st_size,"created":p.stat().st_mtime})
  return sorted(rows,key=lambda x:(-x["created"],x["id"]))
 def status(self):
  return {"automatic":self.get("automatic",False),"backups":self.list(),"limit":MAX_ARCHIVES,"last_attempt":self.get("last_attempt",None),"last_error":self.get("last_error",None),"directory":str(self.root)}
 def configure(self,enabled):
  if type(enabled) is not bool:raise ValueError("Invalid backup preference")
  self.put("automatic",enabled);return self.status()
 def create(self,confirmed,automatic=False):
  if type(automatic) is not bool:raise ValueError("Invalid backup mode")
  if not automatic and confirmed is not True:raise PermissionError("Confirm local workspace backup")
  if not self.lock.acquire(False):return self.status() if automatic else self._busy()
  try:
   state=self.status();now=time.time()
   if automatic and (os.getenv("AUTORESEARCH_NATIVE")!="tauri" or not state["automatic"] or (state["last_attempt"] and now-state["last_attempt"]<INTERVAL)):return state
   self.put("last_attempt",now)
   try:
    self._snapshot()
    self.put("last_error",None)
   except (ValueError,OSError,sqlite3.Error,zipfile.BadZipFile) as e:
    self.put("last_error",type(e).__name__+": "+(str(e)[:180] if isinstance(e,ValueError) else "Backup unavailable"))
    if not automatic:raise
   return self.status()
  finally:self.lock.release()
 def _busy(self):raise ValueError("Another backup operation is active")
 def _snapshot(self):
  safe_dir(self.root)
  if len(self.list())>=MAX_ARCHIVES:raise ValueError("Backup limit reached; archive older copies manually")
  q=uuid.uuid4().hex;start=time.monotonic()
  with tempfile.TemporaryDirectory(prefix=".snapshot-",dir=self.root) as d:
   temp=Path(d);db=temp/"workspace.sqlite"
   source=self.ws.root/"workspace.sqlite"
   if not is_regular(source) or source.stat().st_size>MAX_BYTES or shutil.disk_usage(self.root).free<source.stat().st_size+64*1024**2:raise ValueError("Database snapshot exceeds available space or size limit")
   with closing(sqlite3.connect(self.ws.root/"workspace.sqlite",timeout=5)) as src,closing(sqlite3.connect(db)) as dst:
    def progress(status,remaining,total):
     if time.monotonic()-start>60:raise ValueError("Database snapshot timed out")
    src.backup(dst,pages=128,progress=progress,sleep=.05)
   n,h=digest_file(db);entries={"workspace.sqlite":{"bytes":n,"sha256":h},**file_rows(db)}
   total=sum(x["bytes"] for x in entries.values())
   if total>MAX_BYTES or shutil.disk_usage(self.root).free<total+64*1024**2:raise ValueError("Backup size or available disk space limit exceeded")
   archive=temp/"archive.zip"
   with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
    for name,expected in entries.items():
     p=db if name=="workspace.sqlite" else self.ws.root.joinpath(*name.split("/"))
     if not is_regular(p) or p.stat().st_size!=expected["bytes"]:raise ValueError("Referenced attachment missing or changed")
     if name!="workspace.sqlite" and any(x.is_symlink() or getattr(x,"is_junction",lambda:False)() for x in (p.parent,p.parent.parent)):raise ValueError("Attachment path is a link")
     hasher=hashlib.sha256();size=0
     with p.open("rb") as f,z.open(name,"w") as out:
      while chunk:=f.read(262144):
       size+=len(chunk)
       if size>expected["bytes"] or time.monotonic()-start>180:raise ValueError("Snapshot changed or timed out")
       hasher.update(chunk);out.write(chunk)
     if size!=expected["bytes"] or hasher.hexdigest()!=expected["sha256"]:raise ValueError("Referenced attachment integrity check failed")
    z.writestr("manifest.json",json.dumps({"format":1,"id":q,"created":time.time(),"files":entries},sort_keys=True))
   with archive.open("r+b") as f:os.fsync(f.fileno())
   os.replace(archive,self.root/(q+".zip"))
 def recover(self,q,confirmed):
  if confirmed is not True:raise PermissionError("Confirm recovery into a separate workspace")
  q=archive_id(q)
  if not self.lock.acquire(False):return self._busy()
  try:
   safe_dir(self.root);source=self.root/(q+".zip")
   if not is_regular(source):raise ValueError("Backup not found")
   root=safe_dir(self.ws.root/"recovered")
   with tempfile.TemporaryDirectory(prefix=".recover-",dir=root) as d:
    out=Path(d)/"workspace";out.mkdir()
    with zipfile.ZipFile(source) as z:
     names=z.namelist()
     if len(names)!=len(set(names)) or len(names)>MAX_FILES+2 or "manifest.json" not in names:raise ValueError("Invalid archive entries")
     if z.getinfo("manifest.json").file_size>3*1024**2:raise ValueError("Manifest too large")
     manifest=json.loads(z.read("manifest.json"))
     if not isinstance(manifest,dict) or manifest.get("format")!=1 or manifest.get("id")!=q:raise ValueError("Backup manifest identity mismatch")
     files=manifest.get("files")
     if not isinstance(files,dict) or set(names)!=set(files)|{"manifest.json"} or "workspace.sqlite" not in files:raise ValueError("Invalid manifest files")
     total=0
     for name,v in files.items():
      if name!="workspace.sqlite" and not re.fullmatch(r"files/[a-f0-9]{32}/[a-f0-9]{32}",name):raise ValueError("Unsafe archive path")
      if not isinstance(v,dict) or set(v)!={"bytes","sha256"} or type(v["bytes"]) is not int or not 0<=v["bytes"]<=MAX_BYTES or not isinstance(v["sha256"],str) or not re.fullmatch("[a-f0-9]{64}",v["sha256"]):raise ValueError("Invalid manifest entry")
      if z.getinfo(name).file_size!=v["bytes"]:raise ValueError("Archive size mismatch")
      total+=v["bytes"]
     if total>MAX_BYTES or shutil.disk_usage(root).free<total+64*1024**2:raise ValueError("Recovery size or free disk limit exceeded")
     for name,v in files.items():
      p=out.joinpath(*name.split("/"));p.parent.mkdir(parents=True,exist_ok=True);h=hashlib.sha256();n=0
      with z.open(name) as f,p.open("xb") as dst:
       while chunk:=f.read(262144):
        n+=len(chunk)
        if n>v["bytes"]:raise ValueError("Archive expanded beyond declared size")
        h.update(chunk);dst.write(chunk)
      if n!=v["bytes"] or h.hexdigest()!=v["sha256"]:raise ValueError("Archive checksum mismatch")
    expected=file_rows(out/"workspace.sqlite")
    if expected!={k:v for k,v in files.items() if k!="workspace.sqlite"}:raise ValueError("Archive attachment inventory mismatch")
    # Recovered copy never starts its own backup schedule automatically.
    with closing(sqlite3.connect(out/"workspace.sqlite")) as c:
     c.execute("PRAGMA trusted_schema=OFF")
     with c:
      c.execute("CREATE TABLE IF NOT EXISTS backup_preferences(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
      c.execute("INSERT INTO backup_preferences VALUES('automatic','false') ON CONFLICT(key) DO UPDATE SET value=excluded.value")
    dest=root/(q+"-"+uuid.uuid4().hex[:8])
    os.replace(out,dest)
    return {"recovered":True,"workspace":str(dest),"files":len(files),"active_workspace_unchanged":True}
  finally:self.lock.release()
