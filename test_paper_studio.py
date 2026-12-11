from browser_navigation_fixture import open_workspace_tool
import tempfile,unittest,zipfile
from pathlib import Path
from workspace import Workspace
from paper_store import PaperStore,FORMULAS
from paper_export import latex_source,export_bundle,export_pdf,plot_png
class TestPaper(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  self.ws=Workspace(self.root/"ws");self.a=self.ws.create_project("A");self.b=self.ws.create_project("B");self.p=PaperStore(self.ws)
 def test_isolation(self):
  self.p.save(self.a,{"title":"A & B","authors":"Author","abstract":"A test","body":"# Methods\nA result.","references":"One source."})
  self.p.instructions(self.a,"No leakage.")
  self.assertEqual(self.p.load(self.a)["title"],"A & B");self.assertNotEqual(self.p.load(self.b)["title"],"A & B")
  self.assertEqual(self.p.instructions(self.a),"No leakage.");self.assertEqual(self.p.instructions(self.b),"")
 def test_library(self):
  self.p.add_formula(self.a,"MAE",FORMULAS["MAE"])
  self.p.add_graph(self.a,"Score","line","x,y\n1,2\n2,3")
  self.assertEqual(len(self.p.formulas(self.a)),1);self.assertEqual(len(self.p.graphs(self.a)),1);self.assertEqual(self.p.graphs(self.b),[])
  with self.assertRaises(ValueError):self.p.add_graph(self.a,"Bad","line","x,y\n1,nan")
 def test_export(self):
  self.p.save(self.a,{"title":"A & B","authors":"A_1","abstract":"Evidence 100%","body":"# Methods\nTest.","references":"A citation."})
  self.p.add_formula(self.a,"MAE",FORMULAS["MAE"]);self.p.add_graph(self.a,"Score","line","x,y\n1,2\n2,3")
  m=self.p.load(self.a);f=self.p.formulas(self.a);g=self.p.graphs(self.a)
  s=latex_source(m,f,g);self.assertIn(r"A \& B",s);self.assertIn(r"\includegraphics",s)
  out=self.root/"paper.zip";export_bundle(out,m,f,g)
  with zipfile.ZipFile(out) as z:
   self.assertIn("paper.tex",z.namelist());self.assertEqual(len([n for n in z.namelist() if n.startswith("figures/")]),1)
  pdf=self.root/"paper.pdf";export_pdf(pdf,m,f,g);self.assertTrue(pdf.read_bytes().startswith(b"%PDF-"))
 def test_templates_and_charts(self):
  from paper_store import validate_formula
  for expression in FORMULAS.values():self.assertEqual(validate_formula(expression),expression)
  for kind in ("line","scatter","bar","histogram"):
   self.p.add_graph(self.a,kind,kind,"x\n1\n2\n3" if kind=="histogram" else "x,y\n1,2\n2,3")
  for graph in self.p.graphs(self.a):self.assertTrue(plot_png(graph).startswith(b"\x89PNG\r\n\x1a\n"))
 def test_invalid_formula(self):
  with self.assertRaises(ValueError):self.p.add_formula(self.a,"unsafe",r"\input{secrets}")
  with self.assertRaises(ValueError):self.p.add_formula(self.a,"unsafe",r"^^5cinput")
 def test_citation_audit(self):
  from research_ide import ResearchIDE
  ide=ResearchIDE(self.ws)
  body=r"Evidence (Smith, 2020; Jones, 2021). [1, 3]. \cite{real,missing}."
  refs="[1] Example\nSmith, J. (2020). Paper.\n@article{real, title={Example}}"
  r=ide.audit_citations(self.a,body,refs)
  self.assertEqual((r["total"],r["missing"]),(6,3))
  self.assertEqual({v["citation"] for v in r["checks"] if v["status"]=="missing_reference"},{"Jones 2021","3","missing"})
  with self.assertRaises(ValueError):ide.audit_citations("unknown",body,refs)
  self.assertEqual(ide.audit_citations(self.a,"A [1](https://example.org) link","")["total"],0)
 def test_doi_verification(self):
  import json,urllib.error
  from unittest.mock import patch
  from research_ide import ResearchIDE
  ide=ResearchIDE(self.ws)
  q=ide.add_citation(self.a,{"title":"Test study","authors":"Smith, Jane","year":"2020","doi":"10.1234/example"})["id"]
  data={"message":{"DOI":"10.1234/example","title":["Test study"],"published":{"date-parts":[[2020]]},"author":[{"family":"Smith"}]}}
  with patch("research_ide.get_public",return_value=json.dumps(data).encode()) as fetch:
   with self.assertRaises(PermissionError):ide.verify_citation(self.a,q,False)
   with self.assertRaises(ValueError):ide.verify_citation(self.b,q,True)
   fetch.assert_not_called()
   self.assertEqual(ide.verify_citation(self.a,q,True)["status"],"metadata_matched")
   self.assertIn("api.crossref.org/works/",fetch.call_args.args[0])
   data["message"]["title"]=["Another study"];fetch.return_value=json.dumps(data).encode()
   self.assertEqual(ide.verify_citation(self.a,q,True)["status"],"metadata_mismatch")
   data["message"]["DOI"]="10.1234/other";fetch.return_value=json.dumps(data).encode()
   self.assertEqual(ide.verify_citation(self.a,q,True)["status"],"identity_mismatch")
   fetch.side_effect=urllib.error.HTTPError("https://api.crossref.org",404,"Not found",{},None)
   self.assertEqual(ide.verify_citation(self.a,q,True)["status"],"not_found")
   fetch.side_effect=OSError("offline")
   self.assertEqual(ide.verify_citation(self.a,q,True)["status"],"lookup_failed")
 def test_citation_audit_browser(self):
  import threading
  from workbench_api import Workbench
  from desktop_bridge import ReactServer
  from playwright.sync_api import sync_playwright,expect
  app=Workbench(self.root/"ws",self.root/"engine")
  with ReactServer(app) as srv:
   t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
   try:
    with sync_playwright() as pw:
     b=pw.chromium.launch(headless=True)
     try:
      page=b.new_page();page.goto(f"http://127.0.0.1:{srv.server_port}/#{app.token}")
      page.get_by_role("button",name="A",exact=True).click()
      open_workspace_tool(page,"Paper studio")
      page.get_by_label("body",exact=True).fill("Evidence (Smith, 2020).")
      page.get_by_role("button",name="Check missing references").click()
      expect(page.get_by_text("1 missing / 1 recognized citation occurrences")).to_be_visible()
      page.get_by_label("references",exact=True).fill("Smith, J. (2020). Test.")
      page.get_by_role("button",name="Check missing references").click()
      expect(page.get_by_text("0 missing / 1 recognized citation occurrences")).to_be_visible()
     finally:b.close()
   finally:srv.shutdown();t.join(5)
if __name__=="__main__":unittest.main()


