"""Thesis context: scan, recover, retrieve, select, and use model evidence."""
from browser_navigation_fixture import open_workspace_tool
import json,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
from workbench_api import Workbench
from desktop_bridge import ReactServer
from matplotlib.figure import Figure
from matplotlib.backends.backend_pdf import PdfPages
from playwright.sync_api import sync_playwright,expect
from thesis_context import FIELDS
def make_pdf(path,n=15):
 with PdfPages(path) as f:
  for i in range(1,n+1):
   fig=Figure(figsize=(5,3));fig.text(.1,.8,f"Chapter {i}");fig.text(.1,.5,"Chronological holdout validation" if i==n else "Background literature");f.savefig(fig)
class ThesisTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.root=Path(self.t.name);self.app=Workbench(self.root/"ws",self.root/"engine");self.p=self.app.ws.create_project("Thesis A");self.q=self.app.ws.create_project("Other")
  self.brief={k:"" for k in FIELDS};self.brief.update(topic="Forecasting thesis",purpose="Test temporal robustness",question="Does a chronological split prevent leakage?",methodology="MAE on frozen holdout")
 def tearDown(self):self.t.cleanup()
 def packet(self):
  self.app.thesis.save_brief(self.p,self.brief)
  f=self.root/"thesis.pdf";make_pdf(f,1);a=self.app.ws.upload(self.p,f);self.app.thesis.scan(self.p,a)
  return self.app.thesis.packet(self.p,[{"attachment":a,"page":1}],"holdout")
 def test_scan_resume_search_and_isolation(self):
  f=self.root/"thesis.pdf";make_pdf(f);a=self.app.ws.upload(self.p,f)
  v=self.app.thesis.scan(self.p,a);self.assertEqual(v["documents"][0]["indexed"],12)
  app=Workbench(self.root/"ws",self.root/"engine");v=app.thesis.scan(self.p,a);self.assertEqual(v["documents"][0]["indexed"],15)
  self.assertEqual(app.thesis.scan(self.p,a),v)
  hits=app.thesis.search(self.p,"chronological holdout validation");self.assertEqual([x["page"] for x in hits],[15]);self.assertEqual(app.thesis.search(self.q,"holdout"),[])
  self.assertEqual(app.thesis.status(self.q)["documents"],[])
  with self.assertRaises(ValueError):app.thesis.scan(self.q,a)
  with self.assertRaises(ValueError):app.thesis.packet(self.q,[{"attachment":a,"page":15}])
 def test_immutable_packet_and_chat(self):
  packet=self.packet();self.assertIn("Test temporal robustness",packet["body"]);self.assertEqual(packet["sources"][0]["page"],1)
  self.app.thesis.save_brief(self.p,dict(self.brief,purpose="New objective"))
  self.assertEqual(self.app.thesis.read_packet(self.p,packet["id"]),packet)
  reopened=Workbench(self.root/'ws',self.root/'engine');self.assertEqual(reopened.thesis.status(self.p)['packets'][0]['id'],packet['id']);self.assertEqual(reopened.thesis.read_packet(self.p,packet['id']),packet)
  with self.assertRaises(ValueError):self.app.thesis.compose(self.q,"test",packet["id"])
  args={"project":self.p,"provider":"OpenAI","model":"gpt-4.1-mini","text":"Recommend methods","confirmed":True,"context_id":packet["id"]}
  with patch("workbench_api.send",return_value="Mock reply") as send:
   self.assertTrue(self.app.call("chat.send",args)["ok"]);self.assertIn(packet["body"],send.call_args.args[2])
  with patch("workbench_api.stream",return_value=iter(["Mock ","stream"])) as stream:
   self.assertEqual(list(self.app.stream_chat(args))[-1]["type"],"done");self.assertIn(packet["body"],stream.call_args.args[2])
  with patch("workbench_api.send",return_value="No context") as send:
   self.app.call("chat.send",{k:v for k,v in args.items() if k!="context_id"});self.assertEqual(send.call_args.args[2],"Recommend methods")
 def test_same_context_to_team_and_tool_plan(self):
  packet=self.packet()
  with patch("research_live.send",return_value="Mock advice") as send:
   r=self.app.call("agents.review",{"project":self.p,"roles":["Director","Evaluator"],"text":"Review methodology","context_id":packet["id"],"confirmed":True})
   self.assertEqual(len(r),2);self.assertTrue(all(packet["body"] in c.args[2] for c in send.call_args_list))
  plan={"actions":[{"op":"save_artifact","name":"methods.md","kind":"note","body":"Mock methods"}]}
  with patch("ide_agent.send",return_value=json.dumps(plan)) as send:
   r=self.app.call("ide.plan",{"project":self.p,"role":"Director","text":"Create methodology notes","context_id":packet["id"],"confirmed":True})
   self.assertIn(packet["body"],send.call_args.args[2]);self.assertEqual(r["state"],"proposed")
 def test_evidence_matrix(self):
  packet=self.packet();a=packet["sources"][0]["attachment"]
  body={"quote":"Chronological holdout validation","method":"Temporal split","finding":"Evidence note","limitation":"Synthetic fixture","gap":"Other datasets"}
  args={"project":self.p,"attachment":a,"page":1,"body":body}
  first=self.app.call("thesis.evidence.add",args)
  self.assertEqual(self.app.call("thesis.evidence.add",args),first)
  reopened=Workbench(self.root/"ws",self.root/"engine")
  rows=reopened.call("thesis.evidence.list",{"project":self.p})
  self.assertEqual(len(rows),1);self.assertTrue(rows[0]["quote_verified"]);self.assertEqual(rows[0]["gap"],body["gap"])
  self.assertEqual(reopened.call("thesis.evidence.list",{"project":self.q}),[])
  for change in ({"project":self.q},{"page":2},{"body":dict(body,quote="Invented quotation")}):
   with self.assertRaises(ValueError):reopened.call("thesis.evidence.add",dict(args,**change))
  with self.assertRaises(ValueError):reopened.call("thesis.evidence.remove",{"project":self.q,"id":first["id"]})
  with reopened.ws.db() as c:c.execute("UPDATE thesis_pages SET body='changed' WHERE project=?",(self.p,))
  self.assertFalse(reopened.call("thesis.evidence.list",{"project":self.p})[0]["quote_verified"])
  reopened.call("thesis.evidence.remove",{"project":self.p,"id":first["id"]})
  self.assertEqual(reopened.call("thesis.evidence.list",{"project":self.p}),[])
 def test_browser_thesis(self):
  f=self.root/"thesis.pdf";make_pdf(f,1);a=self.app.ws.upload(self.p,f)
  with ReactServer(self.app) as srv:
   t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
   try:
    with sync_playwright() as pw:
     b=pw.chromium.launch(headless=True)
     try:
      page=b.new_page();page.goto(f"http://127.0.0.1:{srv.server_port}/#{self.app.token}")
      page.get_by_role("button",name="Thesis A",exact=True).click()
      open_workspace_tool(page,"Thesis context")
      page.get_by_role("textbox",name="Thesis title / topic").fill("Forecasting thesis")
      page.get_by_role("textbox",name="Purpose and intended contribution").fill("Test temporal robustness")
      page.get_by_role("button",name="Save research brief").click();expect(page.locator("header small")).to_have_text("Saved / ready")
      page.get_by_role("combobox",name="Thesis PDF to index").select_option(a)
      page.get_by_role("button",name="Index all pages / resume").click()
      expect(page.get_by_text("1/1 pages indexed",exact=False)).to_be_visible(timeout=20000)
      page.get_by_role("textbox",name="Search thesis evidence").fill("holdout")
      page.get_by_role("button",name="Search indexed pages").click()
      page.get_by_role("button",name="Add to evidence matrix").click()
      page.get_by_role("textbox",name="Evidence finding").fill("Temporal validation note")
      page.get_by_role("button",name="Save evidence",exact=True).click()
      expect(page.get_by_text("Quotation matched indexed source")).to_be_visible()
      page.get_by_role("checkbox",name="thesis.pdf — page 1").check()
      page.get_by_role("button",name="Prepare model context (1 pages)").click()
      page.get_by_role("button",name="Attach context to chat and agents").click()
      expect(page.get_by_text("Thesis context · 1 pages",exact=False)).to_be_visible()
      page.get_by_role("button",name="Detach",exact=True).click()
      expect(page.get_by_role("button",name="Attach thesis context")).to_be_visible()
     finally:b.close()
   finally:srv.shutdown();t.join(5)
if __name__=="__main__":unittest.main()
