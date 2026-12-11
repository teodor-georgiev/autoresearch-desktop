import io,os,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from workbench_api import Workbench
from ide_agent import validate
class OptionalRTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
  self.app=Workbench(Path(self.t.name)/"ws",Path(self.t.name)/"engine");self.p=self.app.ws.create_project("R research")
  self.a=self.app.ide.save(self.p,"analysis.R","code","print(mean(c(1,2,3)))")
 def test_r_requires_separate_digest(self):
  with patch.dict(os.environ,{"AUTORESEARCH_SANDBOX_IMAGE":"python@sha256:"+"a"*64,"AUTORESEARCH_R_SANDBOX_IMAGE":"r-base:latest"}),patch("sandbox_runner.shutil.which",return_value="docker"):
   self.assertTrue(self.app.sandbox.status()["configured"])
   self.assertFalse(self.app.sandbox.status()["r"]["configured"])
   with self.assertRaises(ValueError):self.app.sandbox.run(self.p,self.a["id"],self.a["revision"],True)
   with self.assertRaises(PermissionError):self.app.sandbox.run(self.p,self.a["id"],self.a["revision"],False)
 def test_r_command(self):
  class Process:
   def __init__(self):self.stdout=io.BytesIO(b"[1] 2");self.stdin=io.BytesIO()
   def wait(self,timeout=None):return 0
   def poll(self):return 0
  image="r-base@sha256:"+"b"*64
  with patch.dict(os.environ,{"AUTORESEARCH_R_SANDBOX_IMAGE":image}),patch("sandbox_runner.shutil.which",return_value="docker"),patch("sandbox_runner.subprocess.Popen",return_value=Process()) as spawn,patch("sandbox_runner.subprocess.run",return_value=SimpleNamespace(returncode=1,stderr=b"No such container")):
   r=self.app.sandbox.run(self.p,self.a["id"],self.a["revision"],True)
   args=spawn.call_args.args[0]
   self.assertEqual(args[-4:],["Rscript",image,"--vanilla","-"])
   self.assertEqual(args[args.index("--network")+1],"none")
   self.assertEqual(args[args.index("--pull")+1],"never")
   self.assertNotIn("--mount",args)
   self.assertEqual(r["language"],"r")
   self.assertEqual(r["state"],"completed")
 def test_agent_plan(self):
  save={"op":"save_artifact","name":"analysis.R","kind":"code","body":"print(2)"}
  run={"op":"run_r","name":"analysis.R"}
  self.assertEqual(validate({"actions":[save,run]}),[save,run])
  with self.assertRaises(ValueError):validate({"actions":[run]})
  with self.assertRaises(ValueError):validate({"actions":[save,{"op":"run_python","name":"analysis.R"}]})
