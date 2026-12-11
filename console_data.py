"""Read-only UI adapter. Never imports trainers or changes research state."""
import json,sqlite3,time,math
from pathlib import Path
from contextlib import closing
TERMINAL={"stopped","deadline_reached","deadline_guard","budget_exhausted","eligible_evidence_exhausted","provider_unavailable","failed"}
def process_state(heartbeat,alive,clock):
 if not heartbeat:return "no_heartbeat"
 s=heartbeat.get("state","unknown")
 if s in TERMINAL:return s
 if not alive:return "process_not_verified"
 t=heartbeat.get("time")
 if type(t) not in (int,float) or not math.isfinite(t) or clock-t>360 or t>clock+10:return "heartbeat_stale"
 return s
def tail(path,limit=12000):
 try:
  with Path(path).open("rb") as f:
   f.seek(0,2);f.seek(max(0,f.tell()-limit));return f.read(limit).decode("utf-8",errors="replace")
 except FileNotFoundError:return ""
def identity(pid,root):
 import psutil
 try:
  p=psutil.Process(int(pid))
  args=p.cmdline()
  for a in args:
   if Path(a).name.lower()=="resident_research.py":
    target=Path(a)
    if not target.is_absolute():target=Path(p.cwd())/target
    if target.resolve()==(root/"research_v5/resident_research.py").resolve():return p.is_running()
 except (psutil.Error,OSError,ValueError,TypeError):pass
 return False
def read_snapshot(root,clock=None,probe=None):
 root=Path(root);now=time.time() if clock is None else clock;run=root/"research_v5/runs/resident-endurance-v1";warnings=[]
 def load(p):
  try:
   x=json.loads(p.read_text(encoding="utf-8-sig"))
   if not isinstance(x,dict):raise ValueError("not object")
   return x
  except (OSError,ValueError) as e:
   warnings.append(p.name+": "+type(e).__name__);return {}
 trial=load(run/"trial.json");h=load(run/"heartbeat.json")
 if h and h.get("goal")!=trial.get("goal"):
  warnings.append("Heartbeat goal mismatch");h={}
 pid=h.get("pid");alive=bool(pid and (probe(pid) if probe else identity(pid,root)))
 state=process_state(h,alive,now)
 results=[];advisors=[];events=[]
 if trial.get("goal"):
  try:
   with closing(sqlite3.connect((run.parent/"goals.sqlite").resolve().as_uri()+"?mode=ro",uri=True,timeout=1)) as c:
    rows=c.execute("SELECT kind,body,created FROM evidence WHERE goal=? AND kind LIKE 'resident_%' ORDER BY created DESC LIMIT 1000",(trial["goal"],)).fetchall()
   for k,b,t in rows:
    try:v=json.loads(b)
    except ValueError:continue
    if not isinstance(v,dict):continue
    v=dict(v,created=t)
    if k=="resident_result" and v.get("independent_parity") is True:results.append(v)
    elif k=="resident_advisor_receipt":advisors.append(v)
    events.append({"kind":k,"created":t,"state":str(v.get("state",v.get("task","")))})
  except (sqlite3.Error,OSError) as e:warnings.append("Journal: "+type(e).__name__)
 def numeric(x,default):
  return x if type(x) in (float,int) and math.isfinite(x) else default
 start=numeric(trial.get("start"),now);deadline=numeric(trial.get("deadline"),now)
 logs={}
 for f in ("stdout.log","stderr.log"):
  try:logs[f]=tail(run/f)
  except OSError:logs[f]="Unavailable";warnings.append(f+": read failed")
 return {"state":state,"alive":alive,"pid":pid,"trial":trial,"heartbeat":h,"elapsed":max(0,min(now,deadline)-start),"remaining":max(0,deadline-now),"duration":max(0,deadline-start),"heartbeat_age":max(0,now-numeric(h.get("time"),now)),"results":results,"advisors":advisors,"events":events,"logs":logs,"warnings":warnings,"run_path":str(run)}
