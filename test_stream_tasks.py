from browser_navigation_fixture import open_workspace_tool
import tempfile,unittest,threading,time,json,sqlite3
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from provider_stream import parse_sse
from workbench_api import Workbench
from desktop_bridge import ReactServer
from playwright.sync_api import sync_playwright
from task_control import TaskControl

def sse(*events):
 return [line for e in events for line in (b"data: "+(e.encode() if isinstance(e,str) else json.dumps(e).encode())+b"\n",b"\n")]
class StreamingTests(unittest.TestCase):
 def test_protocols(self):
  ev={"choices":[{"delta":{"content":"hello"}}]}
  self.assertEqual(list(parse_sse(sse(ev,"[DONE]"),"OpenAI")),["hello"])
  self.assertEqual(list(parse_sse(sse(ev,"[DONE]"),"Muse Ember")),["hello"])
  self.assertEqual(list(parse_sse(sse({"type":"content_block_delta","delta":{"type":"text_delta","text":"world"}},{"type":"message_stop"}),"Claude")),["world"])
  with self.assertRaises(RuntimeError):list(parse_sse(sse(ev),"OpenAI"))
  with self.assertRaises(RuntimeError):list(parse_sse(sse({"error":{"message":"bad"}}),"OpenAI"))
 def test_browser_partial_and_commit(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=Workbench(root/"ws",root/"engine");project=app.ws.create_project("Stream fixture")
   def fake(*a,**kw):
    yield "First chunk"
    time.sleep(1.5)
    yield " and final."
   with ReactServer(app) as srv,patch("workbench_api.stream",side_effect=fake):
    thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
    try:
     with sync_playwright() as pw:
      browser=pw.chromium.launch(headless=True)
      try:
       page=browser.new_page();page.goto(f"http://127.0.0.1:{srv.server_port}/#{app.token}")
       page.get_by_role("textbox",name="Research message").fill("Synthetic request")
       page.get_by_role("button",name="Send ↑").click()
       page.get_by_role("button",name="Send message").click()
       page.get_by_text("First chunk",exact=True).wait_for()
       self.assertEqual([m["role"] for m in app.ws.messages(project)],["user"])
       page.get_by_text("First chunk and final.",exact=True).wait_for()
       self.assertEqual([m["role"] for m in app.ws.messages(project)],["user","assistant"])
       open_workspace_tool(page,"Tasks")
       page.get_by_text("Connect an existing research engine",exact=False).wait_for()
      finally:browser.close()
    finally:srv.shutdown();thread.join(5)
 def test_failed_stream_not_committed(self):
  with tempfile.TemporaryDirectory() as d:
   app=Workbench(Path(d)/"ws",Path(d)/"engine");p=app.ws.create_project("x")
   def fake(*a,**kw):
    yield "partial"
    raise RuntimeError("Provider stream error")
   with patch("workbench_api.stream",side_effect=fake):
    events=list(app.stream_chat({"project":p,"provider":"OpenAI","model":"test","text":"test","confirmed":True}))
   self.assertEqual([e["type"] for e in events],["delta","error"])
   self.assertEqual([m["role"] for m in app.ws.messages(p)],["user","error"])

class TaskTests(unittest.TestCase):
 def test_native_batch_fixture(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);engine=root/"engine/research_v5";runs=engine/"runs";runs.mkdir(parents=True)
   goal="a"*64;db=runs/"goals.sqlite"
   with closing(sqlite3.connect(db)) as c, c:
    c.executescript("CREATE TABLE goals(id TEXT,manifest TEXT,created REAL); CREATE TABLE nodes(goal TEXT,state TEXT);")
    c.execute("INSERT INTO goals VALUES(?,?,?)",(goal,json.dumps({"title":"Fixture goal","objective":"Verify","budget":5}),1))
    c.execute("INSERT INTO nodes VALUES(?,?)",(goal,"queued"))
   (engine/"goals.py").write_text("import sqlite3\ndef worker(db,goal,budget):\n with sqlite3.connect(db) as c:c.execute(\"UPDATE nodes SET state='completed' WHERE goal=?\",(goal,))\n return 1\n")
   tasks=TaskControl(root/"engine",root/"workspace")
   self.assertEqual(tasks.list()["goals"][0]["counts"],{"queued":1})
   with self.assertRaises(PermissionError):tasks.start(goal,1,False)
   with patch("task_control.read_snapshot",return_value={"alive":True}):
    with self.assertRaises(ValueError):tasks.start(goal,1,True)
   with patch("task_control.read_snapshot",return_value={"alive":False}),patch("psutil.cpu_percent",return_value=0),patch("psutil.virtual_memory") as vm:
    vm.return_value.available=8*2**30
    r=tasks.start(goal,1,True);self.assertEqual(r["state"],"dispatched")
    self.assertEqual(tasks.proc.wait(timeout=15),0)
   result=tasks.list();self.assertEqual(result["job"]["state"],"completed");self.assertEqual(result["job"]["processed"],1)
   self.assertEqual(result["goals"][0]["counts"],{"completed":1})
if __name__=="__main__":unittest.main()
