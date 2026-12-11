"""Offline integration of native goal links, archives, PDFs, and Kaggle intake."""
from browser_navigation_fixture import open_workspace_tool
import base64,json,sqlite3,tempfile,threading,unittest,time,os
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from workbench_api import Workbench
from desktop_bridge import ReactServer
from playwright.sync_api import sync_playwright
from kaggle_intake import normalize,filenames
G="a"*64
def fixture(root):
 engine=root/"engine/research_v5";runs=engine/"runs";runs.mkdir(parents=True)
 with closing(sqlite3.connect(runs/"goals.sqlite")) as c,c:
  c.executescript("CREATE TABLE goals(id TEXT,manifest TEXT,created REAL); CREATE TABLE nodes(id TEXT,goal TEXT,name TEXT,spec TEXT,state TEXT,result TEXT); CREATE TABLE evidence(id TEXT,goal TEXT,kind TEXT,body TEXT,created REAL); CREATE TABLE events(seq INTEGER,node TEXT,goal TEXT,state TEXT,at REAL);")
  c.execute("INSERT INTO goals VALUES(?,?,?)",(G,json.dumps({"title":"Research fixture","competition":"fixture-comp","objective":"MAE","budget":5}),1))
  c.execute("INSERT INTO nodes VALUES(?,?,?,?,?,?)",("x",G,"model",json.dumps({"recipe":"ridge"}),"completed",json.dumps({"score":0.2,"metric":"MAE"})))
  c.execute("INSERT INTO evidence VALUES(?,?,?,?,?)",("e",G,"competition_access_terminal",json.dumps({"acquisition":{"status":"downloaded","files":[{"name":"train.csv","size":10,"sha256":"abc","path":"not-exposed"}]},"rules":{"status":"retrieved"},"research":"queued"}),2))
  c.execute("INSERT INTO events VALUES(?,?,?,?,?)",(1,"x",G,"completed",3))
 (engine/"competition_access_workflow.py").write_text("def execute(slug,files,run_now=True):\n assert slug=='fixture-comp' and files==['train.csv'] and run_now is False\n return {'goal':'"+"a"*64+"','acquisition':{'status':'downloaded'},'research':'queued'}\n")
 return Workbench(root/"workspace",root/"engine")
class ResearchTests(unittest.TestCase):
 def test_archive_recovery_isolation(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=fixture(root);p=app.ws.create_project("A");q=app.ws.create_project("B")
   with self.assertRaises(ValueError):app.archive.capture(p,G)
   app.archive.link(p,G);a=app.archive.capture(p,G);b=app.archive.capture(p,G);self.assertEqual(a["id"],b["id"])
   data=app.archive.get(p,a["id"])["data"];self.assertEqual(data["nodes"][0]["result"]["score"],.2);self.assertEqual(len(data["events"]),1)
   with self.assertRaises(ValueError):app.archive.get(q,a["id"])
   app2=Workbench(root/"workspace",root/"engine");self.assertEqual(app2.archive.list(p)["linked"],[G]);self.assertEqual(len(app2.archive.list(p)["snapshots"]),1)
   c=app2.archive.competitions(p)[0];self.assertEqual(c["access_status"],"downloaded");self.assertNotIn("path",c["files"][0])
 def test_paper_save_preview_and_download(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=Workbench(root/"ws",root/"engine");p=app.ws.create_project("A");q=app.ws.create_project("B")
   app.call("paper.save",{"project":p,"paper":{"title":"Research fixture","authors":"Test","abstract":"Evidence record","body":"Methods and results","references":""}})
   result=app.call("paper.export",{"project":p,"format":"pdf","save_to_project":True});a=result["attachment"]
   self.assertTrue(base64.b64decode(result["data"]).startswith(b"%PDF-"))
   self.assertEqual(app.call("attachment.download",{"project":p,"id":a})["data"],result["data"])
   self.assertIn("Research fixture",app.call("attachment.preview",{"project":p,"id":a})["text"])
   with self.assertRaises(ValueError):app.call("attachment.download",{"project":q,"id":a})
 def test_kaggle_fixture(self):
  with tempfile.TemporaryDirectory() as d:
   app=fixture(Path(d));p=app.ws.create_project("A");q=app.ws.create_project("B")
   self.assertEqual(normalize("https://www.kaggle.com/competitions/fixture-comp/rules"),"fixture-comp")
   with self.assertRaises(ValueError):normalize("https://example.org/competitions/fixture-comp")
   with self.assertRaises(ValueError):filenames(["../bad"])
   with self.assertRaises(PermissionError):app.kaggle.start(p,"fixture-comp",["train.csv"],False)
   with self.assertRaises(PermissionError):app.kaggle.start(p,"fixture-comp",["train.csv"],True)
   app.kaggle.configure(p,True);self.assertTrue(app.kaggle.enabled(p));self.assertFalse(app.kaggle.enabled(q))
   with patch.dict(os.environ,{"AUTORESEARCH_ENGINE_PYTHON":__import__("sys").executable}):
    r=app.kaggle.start(p,"fixture-comp",["train.csv"],True);self.assertEqual(r["state"],"dispatched")
    self.assertEqual(app.kaggle.proc.wait(timeout=30),0)
   self.assertEqual(app.kaggle.list(p)[0]["state"],"completed");self.assertEqual(app.kaggle.list(q),[])
   self.assertEqual(app.archive.list(p)["linked"],[G]);self.assertEqual(len(app.archive.list(p)["snapshots"]),1)
 def test_batch_auto_archive(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=fixture(root);p=app.ws.create_project("A")
   engine=root/"engine/research_v5"
   with closing(sqlite3.connect(engine/"runs/goals.sqlite")) as c,c:c.execute("UPDATE nodes SET state='queued'")
   (engine/"goals.py").write_text("import sqlite3\ndef worker(db,goal,budget):\n print('fixture research log')\n with sqlite3.connect(db) as c:c.execute(\"UPDATE nodes SET state='completed' WHERE goal=?\",(goal,))\n return 1\n")
   with patch("task_control.read_snapshot",return_value={"alive":False}),patch("psutil.cpu_percent",return_value=0),patch("psutil.virtual_memory") as vm,patch.dict(os.environ,{"AUTORESEARCH_ENGINE_PYTHON":__import__("sys").executable}):
    vm.return_value.available=8*2**30
    app.call("tasks.start",{"project":p,"goal":G,"budget":1,"confirmed":True})
    self.assertEqual(app.tasks.proc.wait(timeout=30),0)
   job=app.tasks.list()["job"];self.assertEqual(job["state"],"completed");self.assertIn("fixture research log",job["logs"]["stdout"])
   a=app.archive.get(p,job["snapshot"])["data"];self.assertEqual(a["counts"],{"completed":1});self.assertEqual(a["batch"]["processed"],1)
 def test_browser_archive(self):
  with tempfile.TemporaryDirectory() as d:
   app=fixture(Path(d));p=app.ws.create_project("A")
   with ReactServer(app) as srv:
    t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
    try:
     with sync_playwright() as pw:
      b=pw.chromium.launch(headless=True)
      try:
       page=b.new_page(accept_downloads=True);page.goto(f"http://127.0.0.1:{srv.server_port}/#{app.token}")
       open_workspace_tool(page,"Research record")
       page.get_by_role("combobox",name="Link native goal").select_option(G)
       page.get_by_role("button",name="Link goal",exact=True).click()
       page.get_by_role("button",name="Save experiment snapshot").click()
       page.get_by_role("button",name="Inspect",exact=True).click()
       page.locator("pre").filter(has_text='"score": 0.2').wait_for()
       page.get_by_text("fixture-comp",exact=True).wait_for()
       with page.expect_download() as dl:page.get_by_role("button",name="Export JSON").click()
       assert dl.value.suggested_filename.startswith("research-")
      finally:b.close()
    finally:srv.shutdown();t.join(5)
if __name__=="__main__":unittest.main()
