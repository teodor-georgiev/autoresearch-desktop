"""Execute the registered competition intake and link the native goal to its project."""
import sys,json,time,os
from pathlib import Path
def main():
 root,workspace,receipt,marker=sys.argv[1:];receipt=Path(receipt);marker=Path(marker)
 row=json.loads(receipt.read_text(encoding="utf-8"))
 def save(state,**kw):
  row.update(state=state,**kw);tmp=receipt.with_suffix(".tmp");tmp.write_text(json.dumps(row,ensure_ascii=False),encoding="utf-8");os.replace(tmp,receipt)
 try:
  sys.path.insert(0,root)
  from competition_access_workflow import execute
  save("running",pid=os.getpid())
  result=execute(row["slug"],row["files"],run_now=False)
  from workspace import Workspace
  from research_archive import ResearchArchive
  if result.get("goal"):
   archive=ResearchArchive(Workspace(workspace),Path(root).parent)
   archive.link(row["project"],result["goal"])
   snapshot=archive.capture(row["project"],result["goal"])
  else:raise ValueError("Missing native goal receipt")
  save("completed",goal=result["goal"],snapshot=snapshot["id"],access=result.get("acquisition",{}).get("status","unknown"),preflight=result.get("research","unknown"),ended=time.time())
 except Exception as e:
  save("failed",reason=type(e).__name__,ended=time.time())
 finally:
  if marker.exists() and marker.read_text()==row["id"]:marker.unlink()
if __name__=="__main__":main()
