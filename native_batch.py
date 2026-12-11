"""Run only existing registered native queue nodes; persist terminal receipt."""
import json,os,sys,time
from pathlib import Path
def main():
 root,goal,budget,receipt=sys.argv[1:];receipt=Path(receipt)
 payload=json.loads(receipt.read_text())
 def write(state,**kw):
  payload.update(state=state,**kw);tmp=receipt.with_suffix(".tmp");tmp.write_text(json.dumps(payload));os.replace(tmp,receipt)
 for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[key]="1"
 try:
  sys.path.insert(0,root)
  import goals
  write("running",pid=os.getpid())
  processed=goals.worker(str(Path(root)/"runs/goals.sqlite"),goal,int(budget))
  write("completed",processed=processed,ended=time.time())
 except Exception as e:
  write("failed",reason=type(e).__name__,ended=time.time());raise
if __name__=="__main__":main()
