"""Offline tests of the live research panel, persistent context and parallel advisors."""
import json,os,sqlite3,tempfile,threading,time,unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from test_research_record import fixture,G
from workbench_api import Workbench
from provider_chat import build_request
from desktop_bridge import ReactServer
from playwright.sync_api import sync_playwright,expect
class LiveResearchTests(unittest.TestCase):
 def test_cursor_memory_and_project_isolation(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=fixture(root);p=app.ws.create_project("A");q=app.ws.create_project("B");app.archive.link(p,G)
   a=app.live.activity(p);self.assertEqual(a["cursor"],1);self.assertEqual(a["memory_counts"],{"completed":1})
   self.assertEqual(a["memory"][0]["result"]["score"],.2);self.assertEqual(app.live.activity(q)["events"],[])
   db=root/"engine/research_v5/runs/goals.sqlite"
   with closing(sqlite3.connect(db)) as c,c:
    c.execute("INSERT INTO nodes VALUES(?,?,?,?,?,?)",("y",G,"failed model",json.dumps({"recipe":"bad"}),"failed",json.dumps({"error":"fixture failure"})))
    c.execute("INSERT INTO events VALUES(?,?,?,?,?)",(2,"y",G,"failed",4))
   b=app.live.activity(p,a["cursor"]);self.assertEqual([x["seq"] for x in b["events"]],[2]);self.assertEqual(b["memory_counts"],{"completed":1,"failed":1})
   self.assertEqual(app.live.activity(p,2)["events"],[])
   app2=Workbench(root/"workspace",root/"engine");self.assertEqual(app2.live.activity(p)["memory_counts"],b["memory_counts"])
   self.assertEqual(app2.live.activity(q)["memory_counts"],{})
 def test_large_reference_and_remote_metadata(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=fixture(root);p=app.ws.create_project("A");q=app.ws.create_project("B")
   data=root/"large.bin"
   with data.open("wb") as f:f.truncate(30*1024*1024)
   row=app.live.add_dataset(p,{"kind":"local","name":"Large","location":str(data),"version":"v1"});self.assertEqual(row["bytes"],30*1024*1024)
   self.assertEqual(app.ws.attachments(p),[])
   app.live.add_dataset(p,{"kind":"remote","name":"Remote","location":"s3://bucket/data.parquet","version":"immutable-v1"})
   with self.assertRaises(ValueError):app.live.add_dataset(p,{"kind":"remote","name":"bad","location":"https://host/file?token=secret","version":"v1"})
   self.assertEqual(len(app.live.datasets(p)),2);self.assertEqual(app.live.datasets(q),[])
 def test_reasoning_profiles(self):
  with tempfile.TemporaryDirectory() as d:
   app=fixture(Path(d));p=app.ws.create_project("A");q=app.ws.create_project("B")
   app.live.save_profile(p,"Director","OpenAI","o3","high")
   app.live.save_profile(p,"Evaluator","Claude","claude-sonnet-4-6","medium")
   self.assertEqual(app.live.profiles(p)[0]["effort"],"high");self.assertEqual(app.live.profiles(q)[0]["effort"],"default")
   with self.assertRaises(ValueError):app.live.save_profile(p,"Director","OpenAI","gpt-4.1-mini","high")
   self.assertEqual(build_request("OpenAI","o3","test","high")["body"]["reasoning_effort"],"high")
   c=build_request("Claude","claude-sonnet-4-6","test","medium")["body"];self.assertEqual(c["thinking"]["type"],"adaptive");self.assertEqual(c["output_config"]["effort"],"medium")
 def test_four_parallel_advisors_persist(self):
  with tempfile.TemporaryDirectory() as d:
   app=fixture(Path(d));p=app.ws.create_project("A");q=app.ws.create_project("B");app.archive.link(p,G)
   roles=[a["role"] for a in app.live.profiles(p)];barrier=threading.Barrier(4);requests=[]
   def send(provider,model,prompt,confirmed,**kw):
    requests.append(prompt);barrier.wait(10);return "Fixture proposal"
   with self.assertRaises(PermissionError):app.live.review(p,roles,"test",False,{})
   with patch("research_live.send",side_effect=send):
    rows=app.live.review(p,roles,"test",True,{},True)
   self.assertEqual(len(rows),4);self.assertTrue(all(r["state"]=="completed" for r in rows));self.assertEqual(len(set(requests)),4)
   self.assertTrue(all("0.2" in x for x in requests));self.assertEqual(len(app.ws.messages(p)),5)
   self.assertEqual(len(app.live.activity(p)["agents"]),4);self.assertEqual(app.live.activity(q)["agents"],[])
 def test_browser_live_panel(self):
  with tempfile.TemporaryDirectory() as d:
   app=fixture(Path(d));p=app.ws.create_project("A");app.archive.link(p,G)
   with ReactServer(app) as srv:
    t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
    try:
     with sync_playwright() as pw:
      b=pw.chromium.launch(headless=True)
      try:
       page=b.new_page();page.goto(f"http://127.0.0.1:{srv.server_port}/#{app.token}")
       page.get_by_text("Research fixture",exact=True).wait_for()
       page.get_by_role("button",name="Memory",exact=True).click();page.get_by_text("model · completed",exact=True).wait_for()
       page.get_by_role("button",name="Agents",exact=True).click()
       page.get_by_role("textbox",name="Director model").fill("o3")
       page.get_by_role("combobox",name="Director reasoning effort").select_option("high")
       page.locator(".agent-config").first.get_by_role("button",name="Save profile").click()
       expect(page.locator("header small")).to_have_text("Saved / ready",timeout=20000)
       self.assertEqual(app.live.profiles(p)[0]["effort"],"high")
       page.get_by_role("button",name="Datasets",exact=True).click()
       page.get_by_role("combobox",name="Dataset reference kind").select_option("remote")
       page.get_by_role("textbox",name="Dataset name").fill("Remote data")
       page.get_by_role("textbox",name="Dataset location").fill("s3://bucket/file")
       page.get_by_role("textbox",name="Dataset version").fill("v1")
       page.get_by_role("button",name="Register dataset").click();page.get_by_text("Remote data · v1").wait_for()
      finally:b.close()
    finally:srv.shutdown();t.join(5)
if __name__=="__main__":unittest.main()
