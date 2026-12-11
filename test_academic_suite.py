import base64,io,json,os,tempfile,threading,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET
from workbench_api import Workbench
from academic_suite import ris_rows
from desktop_bridge import ReactServer
from playwright.sync_api import sync_playwright,expect
OPEN={"results":[{"id":"https://openalex.org/W1","display_name":"First study","doi":"https://doi.org/10.1234/first","publication_year":2024,"authorships":[{"author":{"display_name":"A Smith"}}],"primary_location":{"source":{"display_name":"Journal"}},"cited_by_count":12,"referenced_works":["https://openalex.org/W2"]},{"id":"https://openalex.org/W2","display_name":"Second study","publication_year":2023,"authorships":[],"referenced_works":[]}]}
SEM={"data":[{"paperId":"a"*40,"title":"First study","year":2024,"authors":[{"name":"A Smith"}],"externalIds":{"DOI":"10.1234/first"},"references":[],"citationCount":10}]}
RIS="TY  - JOUR\nTI  - Zotero article\nAU  - Doe, Jane\nPY  - 2025\nJO  - Journal\nDO  - 10.1234/zotero\nER  -\n"
class SuiteTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
  self.root=Path(self.t.name);self.app=Workbench(self.root/"ws",self.root/"engine");self.p=self.app.ws.create_project("Academic");self.q=self.app.ws.create_project("Other")
 def call(self,op,**kw):return self.app.call(op,{"project":self.p,**kw})
 def test_ris_roundtrip(self):
  r=self.call("references.ris.import",text=RIS);self.assertEqual(r["added"],1)
  self.assertEqual(self.call("references.ris.import",text=RIS)["duplicates"],1)
  self.assertEqual(self.call("review.import",search=r["search"])["counts"]["unique"],1)
  rows=ris_rows(self.call("references.ris.export")["text"]);self.assertEqual(rows[0]["doi"],"10.1234/zotero")
  self.assertEqual(self.app.ide.citations(self.q),[])
  with self.assertRaises(ValueError):self.call("references.ris.import",text="TY  - JOUR\nTI  - Incomplete")
 def test_discovery_review_graph(self):
  with patch("discovery.scholar_json",side_effect=[OPEN,SEM]):
   a=self.call("discovery.search",source="openalex",query="topic",confirmed=True)
   b=self.call("discovery.search",source="semantic_scholar",query="topic",confirmed=True)
  self.assertEqual(len(a["results"]),2);self.assertEqual(a["results"][0]["doi"],"10.1234/first")
  self.call("discovery.save",id=a["id"],index=0);self.assertEqual(self.app.ide.citations(self.p)[0]["source"],"OpenAlex search metadata")
  self.call("review.protocol",protocol={"question":"What works?","inclusion":"Published studies","exclusion":"Editorials"})
  self.call("review.import",search=a["id"]);r=self.call("review.import",search=b["id"])
  self.assertEqual(r["counts"],{"identified":3,"duplicates":1,"unique":2,"pending":2,"included":0,"excluded":0})
  self.assertEqual(self.call("review.import",search=b["id"])["counts"],r["counts"])
  study=r["studies"][0]["id"]
  with self.assertRaises(ValueError):self.call("review.screen",id=study,stage="full_text",decision="excluded",reason="")
  self.call("review.screen",id=study,stage="title_abstract",decision="included",reason="Eligible")
  r=self.call("review.screen",id=study,stage="full_text",decision="excluded",reason="Wrong population")
  self.assertEqual(r["counts"]["excluded"],1);self.assertEqual(len(self.call("review.history")),2)
  self.assertIn("Wrong population",self.call("review.export")["text"])
  self.assertEqual(len(json.loads(self.call("review.bundle")["text"])["decision_history"]),2)
  g=self.call("review.graph",search=a["id"]);self.assertEqual(g["edges"],[{"source":"https://openalex.org/W1","target":"https://openalex.org/W2"}])
  with self.assertRaises(ValueError):self.app.call("review.import",{"project":self.q,"search":a["id"]})
 def test_word_revisions_and_notes(self):
  paper=self.app.paper.load(self.p);paper.update(title="Thesis & evidence",authors="Jane Doe",body="# Introduction\nThe argument.\n## Details\nA finding.",references="Doe (2025).")
  r=self.call("paper.save",paper=paper)
  self.app.paper.add_formula(self.p,"Mean",r"\frac{a}{b}")
  self.app.paper.add_graph(self.p,"Figure","line","x,y\n1,2\n2,3")
  result=self.call("paper.export",format="docx",save_to_project=True)
  with zipfile.ZipFile(io.BytesIO(base64.b64decode(result["data"]))) as z:
   self.assertIsNone(z.testzip())
   for name in z.namelist():
    if name.endswith((".xml",".rels")):ET.fromstring(z.read(name))
   self.assertIn("Thesis &amp; evidence",z.read("word/document.xml").decode())
   self.assertEqual(len([n for n in z.namelist() if n.startswith("word/media/")]),2)
  n=self.call("manuscript.comment",revision=r["revision"],anchor="The argument.",author="Supervisor",comment="Clarify")
  self.assertTrue(self.call("manuscript.resolve",id=n[0]["id"],resolved=True)[0]["resolved"])
  paper["body"]="A new argument.";self.call("paper.save",paper=paper)
  self.assertEqual(len(self.call("manuscript.revisions")),2)
  self.assertIn("The argument.",self.call("manuscript.revision",id=r["revision"])["body"])
  with self.assertRaises(ValueError):self.app.call("manuscript.revision",{"project":self.q,"id":r["revision"]})
 def test_qualitative_and_overlap(self):
  a=self.app.ide.save(self.p,"interview.txt","note","Students report access barriers.")
  r=self.call("qualitative.add",artifact=a["id"],revision=a["revision"],quote="access barriers",code="Access",theme="Equity",memo="Interpretation")
  self.assertEqual(r[0]["theme"],"Equity")
  with self.assertRaises(ValueError):self.call("qualitative.add",artifact=a["id"],revision=a["revision"],quote="Invented",code="Access")
  self.assertEqual(self.app.academic.codes(self.q),[])
  from matplotlib.backends.backend_pdf import PdfPages
  from matplotlib.figure import Figure
  txt="one two three four five six seven eight nine ten eleven twelve"
  path=self.root/"source.pdf"
  with PdfPages(path) as pdf:
   fig=Figure(figsize=(8,3));fig.text(.1,.5,txt);pdf.savefig(fig)
  f=self.app.ws.upload(self.p,path);self.app.thesis.scan(self.p,f)
  self.assertGreater(self.call("manuscript.overlap",body=txt)["matches"][0]["matches"],0)
  self.assertEqual(self.app.academic.overlap(self.q,txt)["matches"],[])
 def test_browser_academic_tools(self):
  with ReactServer(self.app) as srv,patch("discovery.scholar_json",return_value=OPEN):
   t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
   try:
    with sync_playwright() as pw:
     b=pw.chromium.launch(headless=True)
     try:
      page=b.new_page(viewport={"width":1440,"height":920});page.set_default_timeout(12000)
      page.goto(f"http://127.0.0.1:{srv.server_port}/#{self.app.token}")
      nav=page.get_by_role("navigation",name="Academic workflows")
      nav.get_by_role("button",name="Discover").click()
      page.get_by_role("combobox",name="Discovery source").select_option("openalex")
      page.get_by_role("textbox",name="Research search query").fill("topic")
      page.locator(".discovery").get_by_role("button",name="Search",exact=True).click()
      expect(page.get_by_text("First study",exact=True)).to_be_visible()
      page.get_by_role("button",name="Refresh saved searches").click()
      sel=page.get_by_role("combobox",name="Review saved search");sel.select_option(index=1)
      page.get_by_role("button",name="Import into review").click()
      expect(page.get_by_role("combobox",name="Screen study").locator("option")).to_have_count(3)
      page.get_by_role("button",name="Show citation network").click()
      expect(page.locator("svg.citation-network")).to_be_visible(timeout=15000)
      expect(page.locator("svg.citation-network")).to_have_attribute("aria-label","Citation network")
      nav.get_by_role("button",name="Analyze").click()
      page.get_by_role("textbox",name="Methodology question").fill("How should I sample interviews?")
      page.get_by_role("button",name="Prepare methodology consultation").click()
      expect(page.get_by_role("textbox",name="Research message")).to_have_value(__import__("re").compile("sample interviews"))
      nav.get_by_role("button",name="Write").click()
      expect(page.get_by_role("button",name="Export DOCX",exact=True)).to_be_visible()
      page.get_by_role("button",name="Save manuscript revision").click()
      expect(page.get_by_role("combobox",name="Manuscript revision").locator("option")).to_have_count(2)
     finally:b.close()
   finally:srv.shutdown();t.join(5)
