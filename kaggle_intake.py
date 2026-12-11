"""Project-bound intake using the existing native Kaggle workflow; queue-only."""
import json,re,os,sys,subprocess,threading,time,uuid,shutil
from pathlib import Path
from urllib.parse import urlparse
def normalize(value):
 if not isinstance(value,str):raise ValueError("Competition identifier required")
 value=value.strip()
 if "://" in value:
  u=urlparse(value)
  m=re.fullmatch(r"/(?:competitions|c)/([a-zA-Z0-9][a-zA-Z0-9_-]{1,100})(?:/(?:rules|data|overview|evaluation))?/?",u.path)
  if u.scheme!="https" or u.hostname not in ("kaggle.com","www.kaggle.com") or u.username or u.password or u.port not in (443,None) or u.query or u.fragment or not m:raise ValueError("Invalid Kaggle competition URL")
  value=m[1]
 if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{1,100}",value):raise ValueError("Invalid competition slug")
 return value.lower()
def filenames(value):
 if value is None or value==[]:return None
 if not isinstance(value,list) or not 1<=len(value)<=8 or len(set(value))!=len(value):raise ValueError("Choose up to eight distinct catalog filenames")
 for x in value:
  if not isinstance(x,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,180}",x) or x.endswith(".") or x.split(".")[0].lower() in {"con","prn","aux","nul",*[f"com{i}" for i in range(1,10)],*[f"lpt{i}" for i in range(1,10)]}:raise ValueError("Invalid catalog filename")
 return value
class KaggleIntake:
 def __init__(self,ws,repo):
  self.ws=ws;self.repo=Path(repo).resolve();self.root=self.repo/"research_v5";self.jobs=ws.root/"kaggle-intake";self.lock=threading.Lock();self.proc=None
 def enabled(self,p):
  with self.ws.db() as c:
   self.ws.require(c,p);c.execute("CREATE TABLE IF NOT EXISTS optional_integrations(project TEXT NOT NULL,name TEXT NOT NULL,enabled INTEGER NOT NULL,PRIMARY KEY(project,name),FOREIGN KEY(project) REFERENCES projects(id))")
   r=c.execute("SELECT enabled FROM optional_integrations WHERE project=? AND name='kaggle'",(p,)).fetchone()
  return bool(r and r[0])
 def configure(self,p,enabled):
  if type(enabled) is not bool:raise ValueError("Boolean integration preference required")
  self.enabled(p)
  with self.ws.db() as c:
   c.execute("INSERT INTO optional_integrations VALUES(?,'kaggle',?) ON CONFLICT(project,name) DO UPDATE SET enabled=excluded.enabled",(p,int(enabled)))
  return {"enabled":enabled}
 def list(self,p):
  with self.ws.db() as c:self.ws.require(c,p)
  rows=[]
  if self.jobs.exists():
   for f in self.jobs.glob("*.json"):
    try:r=json.loads(f.read_text(encoding="utf-8"))
    except (OSError,ValueError):continue
    if r.get("project")==p:rows.append(r)
  return sorted(rows,key=lambda x:x["created"],reverse=True)[:30]
 def start(self,p,competition,files,confirmed):
  if confirmed is not True:raise PermissionError("Confirm official Kaggle intake")
  if not self.enabled(p):raise PermissionError("Enable optional Kaggle integration first")
  slug=normalize(competition);files=filenames(files)
  with self.ws.db() as c:self.ws.require(c,p)
  if not (self.root/"competition_access_workflow.py").is_file():raise ValueError("Native Kaggle workflow unavailable")
  if shutil.disk_usage(self.repo).free<1024**3:raise ValueError("Insufficient free disk")
  py=os.environ.get("AUTORESEARCH_ENGINE_PYTHON") or sys.executable
  if "runtime" in Path(sys.executable).parts and not os.environ.get("AUTORESEARCH_ENGINE_PYTHON"):raise ValueError("Configure AUTORESEARCH_ENGINE_PYTHON for Kaggle intake")
  with self.lock:
   self.jobs.mkdir(parents=True,exist_ok=True)
   # Persistent exclusive admission; uncertain jobs require explicit reconciliation.
   marker=self.jobs/"active.lock"
   try:fd=os.open(marker,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
   except FileExistsError:raise ValueError("An intake is active or unreconciled")
   job=uuid.uuid4().hex;receipt=self.jobs/(job+".json")
   os.write(fd,job.encode());os.close(fd)
   row={"id":job,"project":p,"slug":slug,"files":files,"created":time.time(),"state":"starting"}
   try:
    receipt.write_text(json.dumps(row),encoding="utf-8")
    self.proc=subprocess.Popen([py,str(Path(__file__).with_name("kaggle_worker.py")),str(self.root),str(self.ws.root.resolve()),str(receipt),str(marker)],cwd=self.root,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
   except Exception:
    row.update(state="failed",reason="Launch failed");receipt.write_text(json.dumps(row),encoding="utf-8");marker.unlink(missing_ok=True);raise ValueError("Kaggle intake launch failed")
   return {"id":job,"state":"dispatched"}
