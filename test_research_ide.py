"""Offline functional and browser tests for research IDE."""
from browser_navigation_fixture import open_workspace_tool
import base64,hashlib,json,sys,tempfile,threading,unittest,os
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
from workbench_api import Workbench
from desktop_bridge import ReactServer
from playwright.sync_api import sync_playwright,expect
class IDETests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.root=Path(self.t.name);self.app=Workbench(self.root/"ws",self.root/"engine");self.p=self.app.ws.create_project("Research IDE fixture");self.q=self.app.ws.create_project("Other")
 def tearDown(self):self.t.cleanup()
 def test_revision_and_assistant_provenance(self):
  a=self.app.ide.save(self.p,"thesis.md","manuscript","# Chapter 1")
  b=self.app.ide.save(self.p,"thesis.md","manuscript","# Chapter 2",a["id"],a["revision"])
  self.assertEqual(self.app.ide.read(self.p,a["id"],a["revision"])["revision"]["body"],"# Chapter 1")
  with self.assertRaises(ValueError):self.app.ide.save(self.p,"thesis.md","manuscript","stale",a["id"],a["revision"])
  with self.assertRaises(ValueError):self.app.ide.read(self.q,a["id"])
  m=self.app.ws.add_message(self.p,"assistant","Here is the model:\n```python\nprint(42)\n```","Mock")
  r=self.app.ide.from_message(self.p,m,"analysis.py","code")
  v=self.app.ide.read(self.p,r["id"])["revision"];self.assertEqual(v["body"],"print(42)\n");self.assertEqual(v["source"],"assistant")
  app=Workbench(self.root/"ws",self.root/"engine");self.assertEqual(len(app.ide.list(self.p)),2);self.assertEqual(app.ide.list(self.q),[])
 def test_page_reader_notes_and_source_integrity(self):
  from matplotlib.backends.backend_pdf import PdfPages
  from matplotlib.figure import Figure
  path=self.root/"thesis.pdf"
  with PdfPages(path) as f:
   for label in ("First chapter","Second chapter","Third chapter"):
    fig=Figure(figsize=(5,3));fig.text(.1,.8,label);f.savefig(fig)
  a=self.app.ws.upload(self.p,path);sha=hashlib.sha256(path.read_bytes()).hexdigest()
  page=self.app.ide.page(self.p,a,2);self.assertEqual(page["pages"],3);self.assertIn("Second chapter",page["text"]);self.assertNotIn("First chapter",page["text"])
  self.app.ide.note_page(self.p,a,2,"Review method and cite page 2")
  self.assertEqual(self.app.ide.page(self.p,a,2)["note"],"Review method and cite page 2")
  self.assertEqual(self.app.ide.page(self.p,a,1)["note"],"")
  self.assertEqual(hashlib.sha256(self.app.ws.download(self.p,a)[1]).hexdigest(),sha)
  with self.assertRaises(ValueError):self.app.ide.page(self.q,a,2)
  with self.assertRaises(ValueError):self.app.ide.page(self.p,a,4)
 def test_citations_and_doi_fixture(self):
  row={"title":"Fixture paper","authors":"Smith, A.","year":"2024","venue":"Fixture journal","doi":"10.1234/fixture"}
  a=self.app.ide.add_citation(self.p,row);self.assertEqual(a,self.app.ide.add_citation(self.p,row))
  for s in ("APA","Harvard","IEEE","BibTeX"):self.assertIn("Fixture paper",self.app.ide.bibliography(self.p,s)["text"])
  payload={"message":{"DOI":"10.1234/other","title":["Other paper"],"author":[{"given":"B.","family":"Jones"}],"published":{"date-parts":[[2025]]},"container-title":["Journal"]}}
  with patch("research_ide.get_public",return_value=json.dumps(payload).encode()) as fetch:
   with self.assertRaises(PermissionError):self.app.ide.doi(self.p,"10.1234/other",False)
   fetch.assert_not_called();self.app.ide.doi(self.p,"10.1234/other",True);fetch.assert_called_once()
  self.assertEqual(len(self.app.ide.citations(self.p)),2);self.assertEqual(self.app.ide.citations(self.q),[])
 def test_github_pinned_source(self):
  raw={"full_name":"owner/repo","private":False,"default_branch":"main","license":{"spdx_id":"MIT"}}
  data=b"print(2)\n";blob=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\x00"+data).hexdigest()
  file={"type":"file","encoding":"base64","path":"src/main.py","content":base64.b64encode(data).decode(),"sha":blob}
  with patch("research_ide.get_public",side_effect=[json.dumps(raw).encode(),json.dumps(file).encode()]) as get:
   self.app.ide.github(self.p,"owner/repo",True)
   with self.assertRaises(ValueError):self.app.ide.github_file(self.q,"owner/repo","a"*40,"src/main.py",True)
   with self.assertRaises(ValueError):self.app.ide.github_file(self.p,"owner/repo","main","src/main.py",True)
   r=self.app.ide.github_file(self.p,"owner/repo","a"*40,"src/main.py",True)
   self.assertEqual(self.app.ide.read(self.p,r["id"])["revision"]["body"],data.decode());self.assertEqual(len(self.app.ide.list(self.p)),2)
   self.assertIn("ref="+"a"*40,get.call_args.args[0])
 def test_arxiv_import_and_csv(self):
  with patch("research_ide.get_public",return_value=b"%PDF-fixture") as get:
   with self.assertRaises(ValueError):self.app.ide.arxiv(self.p,"https://invalid.test/",True)
   r=self.app.ide.arxiv(self.p,"2401.12345v1",True);self.assertEqual(self.app.ws.download(self.p,r["attachment"])[1],b"%PDF-fixture")
  a=self.app.ide.save(self.p,"data.csv","data","x,y\n1,2\n3,\n5,6\n")
  result=self.app.ide.profile_csv(self.p,a["id"]);self.assertEqual(result["rows"],3);self.assertEqual(result["columns"][0]["mean"],3);self.assertEqual(result["columns"][1]["missing"],1)
 def test_sandbox_fails_closed_without_runtime(self):
  a=self.app.ide.save(self.p,"hello.py","code","print(42)")
  with self.assertRaises(PermissionError):self.app.sandbox.run(self.p,a["id"],a["revision"],False)
  with patch.dict(os.environ,{"AUTORESEARCH_SANDBOX_IMAGE":""}):
   with self.assertRaises(ValueError):self.app.sandbox.run(self.p,a["id"],a["revision"],True)
  self.assertEqual(self.app.sandbox.list(self.p),[])
 def test_sandbox_command_and_receipt(self):
  import io
  from types import SimpleNamespace
  a=self.app.ide.save(self.p,"hello.py","code","print(42)")
  class Process:
   def __init__(self):self.stdout=io.BytesIO(b"42\n");self.stdin=io.BytesIO()
   def wait(self,timeout=None):return 0
   def poll(self):return 0
  with patch.dict(os.environ,{"AUTORESEARCH_SANDBOX_IMAGE":"python@sha256:"+"a"*64}),patch("sandbox_runner.shutil.which",return_value="docker"),patch("sandbox_runner.subprocess.Popen",return_value=Process()) as spawn,patch("sandbox_runner.subprocess.run",return_value=SimpleNamespace(returncode=1,stderr=b"No such container")):
   r=self.app.sandbox.run(self.p,a["id"],a["revision"],True)
  self.assertEqual(r["state"],"completed");self.assertEqual(r["output_tail"],"42\n")
  args=spawn.call_args.args[0]
  for flag in ("--read-only","--cap-drop","--pids-limit","--memory","--cpus","--pull","--network","--user"):self.assertIn(flag,args)
  self.assertEqual(args[args.index("--network")+1],"none");self.assertEqual(args[args.index("--pull")+1],"never");self.assertNotIn("--mount",args)
  self.assertEqual(len(self.app.sandbox.list(self.p)),1);self.assertEqual(self.app.sandbox.list(self.q),[])
 def test_agent_tool_plan(self):
  plan={"actions":[{"op":"save_artifact","name":"model.py","kind":"code","body":"print(42)"},{"op":"run_python","name":"model.py"}]}
  with patch("ide_agent.send",return_value=json.dumps(plan)) as send:
   with self.assertRaises(PermissionError):self.app.ide_agent.propose(self.p,"Experiment designer","Create script",False,{})
   send.assert_not_called();r=self.app.ide_agent.propose(self.p,"Experiment designer","Create script",True,{})
  self.assertEqual(self.app.ide.list(self.p),[])
  with self.assertRaises(ValueError):self.app.ide_agent.apply(self.q,r["id"],True)
  with self.assertRaises(PermissionError):self.app.ide_agent.apply(self.p,r["id"],False)
  with patch.object(self.app.sandbox,"run",return_value={"state":"completed","output_tail":"42"}) as runner:
   out=self.app.ide_agent.apply(self.p,r["id"],True);self.assertEqual(out["state"],"completed");runner.assert_called_once()
  self.assertEqual(self.app.ide.list(self.p)[0]["name"],"model.py")
  with self.assertRaises(ValueError):self.app.ide_agent.apply(self.p,r["id"],True)
  self.assertEqual(len(self.app.ide_agent.list(self.p)[0]["receipts"]),2)
  with patch("ide_agent.send",return_value=json.dumps({"actions":[{"op":"shell","command":"whoami"}]})):
   with self.assertRaises(ValueError):self.app.ide_agent.propose(self.p,"Director","test",True,{})
 def test_browser_ide(self):
  with ReactServer(self.app) as srv:
   t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
   try:
    with sync_playwright() as pw:
     b=pw.chromium.launch(headless=True)
     try:
      page=b.new_page(viewport={"width":1440,"height":920});page.goto(f"http://127.0.0.1:{srv.server_port}/#{self.app.token}")
      open_workspace_tool(page,"Research IDE")
      page.get_by_role("textbox",name="Artifact name").fill("forecast.py")
      page.get_by_role("textbox",name="Artifact body").fill("print(42)")
      page.get_by_role("button",name="Save revision").click()
      expect(page.get_by_role("combobox",name="Artifact revision")).to_be_visible(timeout=20000)
      page.get_by_role("textbox",name="Artifact body").fill("print(43)")
      page.get_by_role("button",name="Save revision").click()
      expect(page.get_by_role("combobox",name="Artifact revision").locator("option")).to_have_count(2)
      page.get_by_role("button",name="Citations",exact=True).click()
      page.get_by_role("textbox",name="Citation Title").fill("Fixture research")
      page.get_by_role("textbox",name="Citation Authors").fill("Doe, J.")
      page.get_by_role("textbox",name="Citation Year").fill("2026")
      page.get_by_role("button",name="Save citation").click()
      expect(page.locator("pre")).to_contain_text("Fixture research",timeout=20000)
      page.get_by_role("combobox",name="Citation style").select_option("IEEE")
      expect(page.locator("pre")).to_contain_text("[1]",timeout=20000)
     finally:b.close()
   finally:srv.shutdown();t.join(5)
if __name__=="__main__":unittest.main()
