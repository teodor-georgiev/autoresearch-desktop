"""Verify the canonical native lease worker in an isolated two-lane batch.
No production DB changes, provider calls, or actual model training.
Set AUTORESEARCH_TEST_ENGINE_ROOT to the native engine checkout.
"""
import json,os,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from workbench_api import Workbench
class NativeParallelTest(unittest.TestCase):
 def test_two_native_lanes(self):
  source=os.environ.get("AUTORESEARCH_TEST_ENGINE_ROOT")
  if not source:self.skipTest("Native engine checkout not configured")
  original=Path(source)/"research_v5/goals.py"
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);engine=root/"engine/research_v5";engine.mkdir(parents=True)
   shutil.copy2(original,engine/"goals.py")
   (engine/"dispatch.py").write_text("""import threading
gate=threading.Barrier(2)
def validate(adapter,params):assert adapter=='fixture'
def identity(adapter):return 'fixture-revision'
def run(adapter,params,parents):
 gate.wait(10)
 print('parallel fixture '+str(params['i']),flush=True)
 return {'score':float(params['i']),'metric':'fixture','lane':threading.get_ident()}
""")
   (engine/"event_research.py").write_text("from contextvars import ContextVar\nACTIVE=ContextVar('ACTIVE',default=None)\n")
   seed="""import goals,json
c=goals.connect()
g=goals.create(c,{'title':'Parallel fixture','question':'distinct claims','domain':'fixture','objective':'test','validation':'barrier','budget':2,'limitations':'synthetic'})
for i in range(2):goals.add(c,g,'task'+str(i),'fixture',{'i':i})
print(g)
c.close()
"""
   goal=subprocess.check_output([sys.executable,"-c",seed],cwd=engine,text=True).strip()
   app=Workbench(root/"ws",root/"engine");project=app.ws.create_project("Parallel")
   with patch("task_control.read_snapshot",return_value={"alive":False}),patch("psutil.cpu_percent",return_value=0),patch("psutil.cpu_count",return_value=8),patch("psutil.virtual_memory") as vm,patch.dict(os.environ,{"AUTORESEARCH_ENGINE_PYTHON":sys.executable}):
    vm.return_value.available=16*2**30
    r=app.call("tasks.start",{"project":project,"goal":goal,"budget":2,"lanes":2,"confirmed":True})
    self.assertEqual(r["lanes"],2);self.assertEqual(app.tasks.proc.wait(timeout=45),0)
   receipt=app.tasks.list()["job"];self.assertEqual(receipt["processed"],2);self.assertEqual(receipt["lanes"],2)
   a=app.archive.get(project,receipt["snapshot"])["data"];self.assertEqual(a["counts"],{"completed":2})
   self.assertEqual(len({n["result"]["lane"] for n in a["nodes"]}),2)
   self.assertEqual(len(a["nodes"]),2)
   self.assertEqual(app.live.activity(project)["memory_counts"],{"completed":2})
if __name__=="__main__":unittest.main()
