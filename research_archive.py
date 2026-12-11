"""Project-scoped evidence archive; canonical engine remains the source of truth."""
import json,re,sqlite3,time,hashlib
from contextlib import closing
from pathlib import Path
from console_data import read_snapshot

def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
def parse(s):
 try:return json.loads(s or "{}")
 except (TypeError,ValueError):return {}
def bounded(x,max_chars=24000):
 s=canon(x)
 return x if len(s)<=max_chars else {"omitted":True,"chars":len(s),"sha256":hashlib.sha256(s.encode()).hexdigest()}
class ResearchArchive:
 def __init__(self,ws,repo):
  self.ws=ws;self.repo=Path(repo);self.db=self.repo/"research_v5/runs/goals.sqlite"
  with ws.db() as c:c.executescript("""CREATE TABLE IF NOT EXISTS project_goals(project TEXT NOT NULL,goal TEXT NOT NULL,created REAL NOT NULL,PRIMARY KEY(project,goal),FOREIGN KEY(project) REFERENCES projects(id));CREATE TABLE IF NOT EXISTS research_snapshots(id TEXT PRIMARY KEY,project TEXT NOT NULL,goal TEXT NOT NULL,body TEXT NOT NULL,created REAL NOT NULL,FOREIGN KEY(project) REFERENCES projects(id));CREATE INDEX IF NOT EXISTS snapshots_project_created ON research_snapshots(project,created DESC);""")
 def engine(self):
  if not self.db.is_file():raise ValueError("Native research journal unavailable")
  c=sqlite3.connect(self.db.resolve().as_uri()+"?mode=ro",uri=True,timeout=2);c.row_factory=sqlite3.Row;return closing(c)
 def link(self,p,g):
  if not isinstance(g,str) or not re.fullmatch("[a-f0-9]{64}",g):raise ValueError("Invalid native goal ID")
  with self.engine() as c:
   if not c.execute("SELECT 1 FROM goals WHERE id=?",(g,)).fetchone():raise ValueError("Unknown native goal")
  with self.ws.db() as c:
   self.ws.require(c,p);c.execute("INSERT OR IGNORE INTO project_goals VALUES(?,?,?)",(p,g,time.time()))
  return {"linked":True}
 def links(self,p):
  with self.ws.db() as c:
   self.ws.require(c,p)
   return [r["goal"] for r in c.execute("SELECT goal FROM project_goals WHERE project=? ORDER BY created",(p,))]
 def list(self,p):
  linked=self.links(p)
  with self.ws.db() as c:
   rows=[dict(r) for r in c.execute("SELECT id,goal,created,length(body) AS chars FROM research_snapshots WHERE project=? ORDER BY created DESC LIMIT 100",(p,))]
  return {"linked":linked,"snapshots":rows}
 def capture(self,p,g,batch=None):
  if g not in self.links(p):raise ValueError("Link native goal to project first")
  with self.engine() as c:
   c.execute("BEGIN")
   r=c.execute("SELECT manifest FROM goals WHERE id=?",(g,)).fetchone()
   if not r:raise ValueError("Native goal missing")
   manifest=bounded(parse(r["manifest"]))
   nodes=[]
   for n in c.execute("SELECT id,name,spec,state,result FROM nodes WHERE goal=? ORDER BY name LIMIT 500",(g,)):
    nodes.append({"id":n["id"],"name":n["name"],"state":n["state"],"spec":bounded(parse(n["spec"]),8000),"result":bounded(parse(n["result"]),12000)})
   counts=dict(c.execute("SELECT state,count(*) FROM nodes WHERE goal=? GROUP BY state",(g,)).fetchall())
   evidence=[]
   for e in c.execute("SELECT id,kind,body,created FROM evidence WHERE goal=? ORDER BY created DESC LIMIT 100",(g,)):
    v=parse(e["body"]);evidence.append({"id":e["id"],"kind":e["kind"],"created":e["created"],"body":bounded(v,12000)})
   events=[dict(x) for x in c.execute("SELECT node,state,at FROM events WHERE goal=? ORDER BY seq DESC LIMIT 100",(g,))]
   c.rollback()
  body={"schema":1,"goal":g,"manifest":manifest,"counts":counts,"nodes":nodes,"evidence":evidence,"events":events,"limits":{"nodes":500,"evidence":100,"events":100}}
  snap=read_snapshot(self.repo)
  if snap.get("trial",{}).get("goal")==g:
   body["resident"]={k:snap[k] for k in ("state","results","logs","warnings")}
   body["resident"]["results"]=bounded(body["resident"]["results"],100000)
  if batch is not None:body['batch']=bounded(batch,100000)
  raw=canon(body)
  if len(raw.encode())>8*1024*1024:raise ValueError("Evidence archive exceeds 8 MiB")
  digest=hashlib.sha256((p+"\0"+raw).encode()).hexdigest()
  with self.ws.db() as c:
   c.execute("INSERT OR IGNORE INTO research_snapshots VALUES(?,?,?,?,?)",(digest,p,g,raw,time.time()))
  return {"id":digest,"counts":counts,"nodes":len(nodes),"evidence":len(evidence),"events":len(events)}
 def get(self,p,sid):
  with self.ws.db() as c:
   self.ws.require(c,p);r=c.execute("SELECT body,created FROM research_snapshots WHERE project=? AND id=?",(p,sid)).fetchone()
  if not r:raise ValueError("Snapshot is not in this project")
  return {"captured":r["created"],"data":json.loads(r["body"])}
 def competitions(self,p):
  linked=self.links(p)
  if not linked:return []
  with self.engine() as c:
   result=[]
   for g in linked:
    row=c.execute("SELECT manifest FROM goals WHERE id=?",(g,)).fetchone()
    if not row:continue
    m=parse(row["manifest"]);slug=m.get("competition")
    if not isinstance(slug,str) or not re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_-]{1,100}",slug):continue
    e=c.execute("SELECT body FROM evidence WHERE goal=? AND kind='competition_access_terminal' ORDER BY created DESC LIMIT 1",(g,)).fetchone()
    rec=parse(e["body"]) if e else {};acq=rec.get("acquisition",{});rules=rec.get("rules",{})
    result.append({"goal":g,"slug":slug,"rules_url":"https://www.kaggle.com/competitions/"+slug+"/rules","rules_status":rules.get("status","unknown"),"access_status":acq.get("status","unknown"),"research":rec.get("research","unknown"),"files":[{"name":f.get("name"),"size":f.get("size"),"sha256":f.get("sha256")} for f in acq.get("files",[])][:50]})
   return result
