"""Native goal journal adapter; no arbitrary commands or new research scheduler."""
import json,re,sqlite3,sys,subprocess,os,threading,time
from pathlib import Path
from contextlib import closing
from console_data import read_snapshot

class TaskControl:
    def __init__(self,repo,workspace):
        self.repo=Path(repo).resolve();self.root=self.repo/"research_v5";self.db=self.root/"runs/goals.sqlite"
        self.receipts=Path(workspace)/"task-receipts";self.lock=threading.Lock();self.proc=None
    def list(self):
        if not self.db.is_file():return {"available":False,"goals":[],"job":None}
        with closing(sqlite3.connect(self.db.as_uri()+"?mode=ro",uri=True,timeout=2)) as c:
            c.row_factory=sqlite3.Row
            rows=c.execute("SELECT id,manifest FROM goals ORDER BY created DESC LIMIT 100").fetchall()
            out=[]
            for row in rows:
                m=json.loads(row["manifest"])
                counts=dict(c.execute("SELECT state,count(*) FROM nodes WHERE goal=? GROUP BY state",(row["id"],)).fetchall())
                out.append({"id":row["id"],"title":str(m.get("title",""))[:200],"objective":str(m.get("objective",""))[:500],"budget":m.get("budget"),"counts":counts})
        job=None
        if self.receipts.is_dir():
            paths=sorted(self.receipts.glob("*.json"),key=lambda p:p.stat().st_mtime,reverse=True)
            if paths:
                try:job=json.loads(paths[0].read_text())
                except (OSError,ValueError):pass
        return {"available":True,"goals":out,"job":job}
    def start(self,goal,budget,confirmed,project=None,lanes=1):
        if confirmed is not True:raise PermissionError("Confirm native task execution")
        if not isinstance(goal,str) or not re.fullmatch("[a-f0-9]{64}",goal):raise ValueError("Invalid goal")
        if type(budget) is not int or not 1<=budget<=5:raise ValueError("Budget must be 1–5 tasks")
        if type(lanes) is not int or lanes not in (1,2):raise ValueError("Native engine supports 1–2 worker lanes")
        lanes=min(lanes,budget)
        with self.lock:
            if self.proc and self.proc.poll() is None:raise ValueError("A Workbench task batch is already active")
            previous=self.list().get("job")
            if previous and previous.get("state") in ("starting","running"):
                raise ValueError("Unreconciled previous batch; inspect its receipt before starting another")
            if read_snapshot(self.repo)["alive"]:raise ValueError("Resident research is active; use its own scheduler")
            import psutil
            ram=psutil.virtual_memory().available;cpu=psutil.cpu_percent(.25)
            if ram<5*2**30 or cpu>80:raise ValueError("Insufficient desktop resources")
            if lanes>1 and (ram<8*2**30 or cpu>65 or (psutil.cpu_count() or 1)<4):lanes=1
            if not (self.root/"goals.py").is_file() or not self.db.is_file():raise ValueError("Native goal engine unavailable")
            with closing(sqlite3.connect(self.db.as_uri()+"?mode=ro",uri=True,timeout=2)) as c:
                if not c.execute("SELECT 1 FROM goals WHERE id=?",(goal,)).fetchone():raise ValueError("Unknown goal")
                if c.execute("SELECT 1 FROM nodes WHERE state='running' LIMIT 1").fetchone():raise ValueError("Native goal worker already active")
                if not c.execute("SELECT 1 FROM nodes WHERE goal=? AND state='queued'",(goal,)).fetchone():raise ValueError("No queued native tasks")
            # Only registered, pre-admitted nodes; no paid planner or shell input.
            self.receipts.mkdir(parents=True,exist_ok=True)
            job=__import__("uuid").uuid4().hex;receipt=self.receipts/(job+".json")
            payload={"id":job,"goal":goal,"budget":budget,"lanes":lanes,"state":"starting","created":time.time()}
            if project is not None:payload["project"]=project
            receipt.write_text(json.dumps(payload))
            py=os.environ.get("AUTORESEARCH_ENGINE_PYTHON") or sys.executable
            if "runtime" in Path(sys.executable).parts and not os.environ.get("AUTORESEARCH_ENGINE_PYTHON"):
                payload.update(state="failed",reason="Engine Python not configured");receipt.write_text(json.dumps(payload));raise ValueError("Set AUTORESEARCH_ENGINE_PYTHON to the existing research environment")
            script=Path(__file__).with_name("native_batch.py")
            try:
                self.proc=subprocess.Popen([py,str(script),str(self.root),goal,str(budget),str(receipt)],cwd=self.root,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            except OSError:
                payload.update(state="failed",reason="Launch failed");receipt.write_text(json.dumps(payload));raise ValueError("Native worker launch failed")
            return {"id":job,"pid":self.proc.pid,"state":"dispatched","lanes":lanes}
    def stop_resident(self,confirmed):
        if confirmed is not True:raise PermissionError("Confirm cooperative stop")
        snap=read_snapshot(self.repo)
        if not snap["alive"]:raise ValueError("No verified resident process")
        p=self.root/"runs/resident-endurance-v1/stop.request"
        p.touch(exist_ok=True)
        return {"state":"stop_requested"}
