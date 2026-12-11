"""Run registered native queue nodes; retain bounded logs and project evidence."""
import json,os,sys,time,io
from pathlib import Path
from contextlib import redirect_stdout,redirect_stderr
class Tail(io.TextIOBase):
 def __init__(self):self.text=""
 def write(self,s):
  self.text=(self.text+s)[-24000:];return len(s)
 def flush(self):pass
def main():
 root,goal,budget,receipt=sys.argv[1:];receipt=Path(receipt)
 payload=json.loads(receipt.read_text())
 def write(state,**kw):
  payload.update(state=state,**kw);tmp=receipt.with_suffix(".tmp");tmp.write_text(json.dumps(payload));os.replace(tmp,receipt)
 for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[key]="1"
 out=Tail();err=Tail();status="completed";details={}
 try:
  sys.path.insert(0,root)
  import goals
  write("running",pid=os.getpid())
  with redirect_stdout(out),redirect_stderr(err):
   details["processed"]=goals.worker(str(Path(root)/"runs/goals.sqlite"),goal,int(budget))
 except Exception as e:
  status="failed";details["reason"]=type(e).__name__
 details.update(ended=time.time(),logs={"stdout":out.text,"stderr":err.text})
 if payload.get("project"):
  try:
   from workspace import Workspace
   from research_archive import ResearchArchive
   archive=ResearchArchive(Workspace(receipt.parent.parent),Path(root).parent)
   snapshot=archive.capture(payload["project"],goal,batch={"id":payload["id"],"state":status,**details})
   details["snapshot"]=snapshot["id"]
  except Exception as e:details["archive_error"]=type(e).__name__
 write(status,**details)
 if status=="failed":sys.exit(1)
if __name__=="__main__":main()
