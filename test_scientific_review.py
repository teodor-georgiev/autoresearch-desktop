import json,tempfile,unittest,urllib.error,threading,os
from pathlib import Path
from unittest.mock import patch
from workbench_api import Workbench
from scientific_review import open_article,extraction,validate_review,review_items,Unavailable
METHOD="This randomized study assigned thirty participants to two groups and assessed learning outcomes after four weeks."
POS="Participants in the intervention group reported better learning outcomes than participants in the comparison group."
NEG="Participants in the intervention group reported worse learning outcomes than participants in the comparison group."
LIMIT="The authors cautioned that the small sample limited generalization to other settings and institutions."
def candidate(i):
 return {"doi":f"10.1234/fixture{i}","title":f"Learning study {i}","authors":"Jane Smith","year":"2024","check":{"status":"independently_matched"},"sources":["openalex"]}
def xml(i,license="https://creativecommons.org/licenses/by/4.0/",doi=None):
 doi=doi or candidate(i)["doi"]
 finding=POS if i==1 else NEG
 return f'<article xmlns:xlink="http://www.w3.org/1999/xlink" article-type="research-article"><front><article-meta><article-id pub-id-type="doi">{doi}</article-id><article-id pub-id-type="pmc">PMC{i}</article-id><title-group><article-title>Learning study {i}</article-title></title-group><permissions><license xlink:href="{license}"><license-p>Open license</license-p></license></permissions></article-meta></front><body><sec><title>Methods</title><p>{METHOD}</p></sec><sec><title>Results</title><p>{finding}</p></sec><sec><title>Limitations</title><p>{LIMIT}</p></sec></body></article>'.encode()
def metadata(i):return json.dumps({"resultList":{"result":[{"doi":candidate(i)["doi"],"isOpenAccess":"Y","pmcid":f"PMC{i}"}]}}).encode()
def link(id,quote):return {"id":id,"quote":quote}
def field(text,id,quote):return {"text":text,"evidence":[link(id,quote)]}
class ScientificTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
  root=Path(self.t.name);self.app=Workbench(root/"ws",root/"engine");self.root=root
  self.p=self.app.ws.create_project("Research");self.q=self.app.ws.create_project("Other")
  r=self.app.literature.start(self.p,"Learning outcomes",True);r["state"]="ready";r["candidates"]=[candidate(1),candidate(2)];self.parent=self.app.literature.save(self.p,r)["id"]
 def call(self,op,**kw):return self.app.call(op,{"project":self.p,**kw})
 def acquire(self):
  with patch("scientific_review.get_public",side_effect=[metadata(1),xml(1),metadata(2),xml(2)]):
   r=self.call("scientific.start",parent=self.parent,confirmed=True)
   r=self.call("scientific.step",id=r["id"],confirmed=True)
   self.app=Workbench(self.root/"ws",self.root/"engine")
   r=self.call("scientific.step",id=r["id"],confirmed=True)
  self.assertEqual(r["state"],"evidence_ready");self.assertEqual(len(r["articles"]),2);self.assertEqual(len(r["evidence"]),6)
  self.app.scientific.evidence_integrity(self.p,self.app.scientific.read(self.p,r["id"]))
  return r
 def model_fixture(self,r):
  studies=[]
  for i in (1,2):
   e=[e for e in r["evidence"] if e["doi"]==candidate(i)["doi"]]
   studies.append({"doi":candidate(i)["doi"],"methodology":field("Randomized two-group study",e[0]["id"],METHOD),"sample_size":field("30 participants",e[0]["id"],METHOD),"finding":field("Better outcomes" if i==1 else "Worse outcomes",e[1]["id"],POS if i==1 else NEG),"limitation":field("Limited generalization",e[2]["id"],LIMIT)})
  return {"studies":studies,"claims":[field("The first study reported better outcomes","E2",POS),field("Unsupported generalization","E5",NEG)],"conflicts":[{"text":"The two studies reported different directions","evidence":[link("E2",POS),link("E5",NEG)],"comparability":"Reported outcomes differ; measurement equivalence is not established."}],"gaps":[{"text":"Would results differ in other institutions?","evidence":[link("E3",LIMIT)],"query":"instructional outcomes institutional settings replication"}]}
 def test_license_identity_and_xml_safety(self):
  for data in (xml(1,license="https://creativecommons.org/licenses/by-nc/4.0/"),xml(1,doi="10.1234/wrong"),b'<!DOCTYPE article [<!ENTITY x "x">]><article/>'):
   with patch("scientific_review.get_public",side_effect=[metadata(1),data]):
    with self.assertRaises(Unavailable):open_article(candidate(1))
 def test_ncbi_fallback_exact_id(self):
  es=json.dumps({"esearchresult":{"idlist":["9","1"]}}).encode()
  summary=json.dumps({"result":{"9":{"articleids":[{"idtype":"doi","value":"10.1234/wrong"},{"idtype":"pmcid","value":"PMC9"}]},"1":{"articleids":[{"idtype":"doi","value":"10.1234/fixture1"},{"idtype":"pmcid","value":"PMC1"}]}}}).encode()
  with patch("scientific_review.time.sleep"),patch("scientific_review.get_public",side_effect=[urllib.error.HTTPError("https://example.test",503,"offline",{},None),es,summary,b"<pmc-articleset>"+xml(1)+b"</pmc-articleset>"]) as get:
   a,raw=open_article(candidate(1));self.assertEqual(a["repository"],"NCBI")
   self.assertIn("id=1&",get.call_args.args[0]);self.assertEqual(a["doi"],candidate(1)["doi"])
 def test_extraction_review_chapter_followup(self):
  with self.assertRaises(PermissionError):self.call("scientific.start",parent=self.parent,confirmed=False)
  r=self.acquire();q=r["id"];b=self.model_fixture(r)
  with self.assertRaises(ValueError):self.app.scientific.status(self.q,q)
  with self.assertRaises(ValueError):self.call("scientific.chapter",id=q)
  with patch("scientific_review.send",return_value=json.dumps(b)) as send:
   with self.assertRaises(PermissionError):self.call("scientific.model",id=q,stage="extract",provider="OpenRouter",model="model-a",confirmed=False)
   send.assert_not_called();r=self.call("scientific.model",id=q,stage="extract",provider="OpenRouter",model="model-a",confirmed=True)
  self.assertEqual(r["state"],"extracted")
  items=review_items(b);verdicts=[{"id":x["id"],"status":"insufficient" if x["id"] in ("C2","X1") else "supported","reason":"Fixture review","evidence":[] if x["id"] in ("C2","X1") else x["evidence"]} for x in items]
  with patch("scientific_review.send",return_value=json.dumps({"verdicts":verdicts})) as send:
   with self.assertRaises(ValueError):self.call("scientific.model",id=q,stage="review",provider="OpenAI",model="model-a",confirmed=True)
   send.assert_not_called();r=self.call("scientific.model",id=q,stage="review",provider="OpenRouter",model="model-b",confirmed=True)
  self.assertEqual(r["state"],"reviewed")
  chapter=self.call("scientific.chapter",id=q);self.assertIn("30 participants",chapter["text"]);self.assertIn("PMC1",chapter["text"]);self.assertNotIn("Unsupported generalization",chapter["text"]);self.assertNotIn("The two studies reported different directions",chapter["text"])
  a=self.call("scientific.save",id=q);self.assertEqual(self.app.ide.read(self.p,a["id"])["revision"]["body"],chapter["text"])
  child=self.call("scientific.followup",id=q,gap="G1",confirmed=True);self.assertEqual(child["query"],b["gaps"][0]["query"]);self.assertEqual(child["state"],"searching")
  with self.assertRaises(ValueError):self.call("scientific.followup",id=q,gap="G1",confirmed=True)
 def test_invalid_claims_and_reviews(self):
  r=self.acquire();b=self.model_fixture(r)
  bad=json.loads(json.dumps(b));bad["studies"][0]["sample_size"]["evidence"][0]["quote"]="The source contained no such sentence."
  with self.assertRaises(ValueError):extraction(json.dumps(bad),r["evidence"])
  bad=json.loads(json.dumps(b));bad["conflicts"][0]["evidence"]=[link("E2",POS)]
  with self.assertRaises(ValueError):extraction(json.dumps(bad),r["evidence"])
  items=review_items(b);v=[{"id":x["id"],"status":"supported","reason":"Fixture","evidence":x["evidence"]} for x in items]
  with self.assertRaises(ValueError):validate_review(json.dumps({"verdicts":v[:-1]}),items,r["evidence"])
  x=next(x for x in v if x["id"]=="X1");x["evidence"]=[link("E2",POS)]
  with self.assertRaises(ValueError):validate_review(json.dumps({"verdicts":v}),items,r["evidence"])
 def test_browser_workflow(self):
  from desktop_bridge import ReactServer
  from playwright.sync_api import sync_playwright,expect
  with ReactServer(self.app) as srv,patch("scientific_review.get_public",side_effect=[metadata(1),xml(1),metadata(2),xml(2)]):
   t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
   try:
    with sync_playwright() as pw:
     b=pw.chromium.launch(headless=True)
     try:
      page=b.new_page(viewport={"width":1440,"height":920});page.set_default_timeout(12000);errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
      page.goto(f"http://127.0.0.1:{srv.server_port}/#{self.app.token}")
      page.get_by_role("button",name="Research",exact=True).click()
      page.get_by_role("navigation",name="Academic workflows").get_by_role("button",name="Discover").click()
      page.get_by_role("combobox",name="Autonomous review history").select_option(self.parent)
      page.get_by_role("button",name="Acquire open-access articles").click()
      page.get_by_role("button",name="Confirm acquisition").click()
      expect(page.get_by_text("evidence ready · 2 full-text articles · 6 excerpts",exact=True)).to_be_visible(timeout=20000)
      panel=page.get_by_role("region",name="Full-text scientific review")
      out=Path(r"D:\ChatGPTResearch\autoresearch-fulltext-qa");out.mkdir(exist_ok=True)
      for w,h in ((1440,920),(900,600)):
       page.set_viewport_size({"width":w,"height":h});panel.scroll_into_view_if_needed();page.screenshot(path=str(out/f"after-{w}.png"))
       self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"),w)
      saved=self.app.scientific.list(self.p,self.parent)[0]["id"]
      r=self.app.scientific.status(self.p,saved);data=self.model_fixture(r)
      with patch("scientific_review.send",return_value=json.dumps(data)):
       panel.get_by_role("combobox",name="Scientific review provider").select_option("OpenRouter")
       panel.get_by_role("textbox",name="Scientific review model").fill("model-a")
       panel.get_by_role("button",name="Extract study details").click()
       panel.get_by_role("button",name="Confirm model request").click()
       expect(panel.get_by_role("button",name="Independently review claims")).to_be_visible(timeout=15000)
      verdicts=[{"id":x["id"],"status":"supported","reason":"Fixture reviewed","evidence":x["evidence"]} for x in review_items(data)]
      with patch("scientific_review.send",return_value=json.dumps({"verdicts":verdicts})):
       panel.get_by_role("textbox",name="Scientific review model").fill("model-b")
       panel.get_by_role("button",name="Independently review claims").click()
       panel.get_by_role("button",name="Confirm model request").click()
       expect(panel.get_by_role("button",name="Preview reviewed chapter")).to_be_visible(timeout=15000)
      panel.get_by_role("button",name="Preview reviewed chapter").click()
      expect(panel.locator("pre").last).to_contain_text("Evidence-grounded literature chapter")
      panel.get_by_role("button",name="Save reviewed chapter").click()
      expect(panel.get_by_role("status")).to_contain_text("Saved manuscript artifact")
      panel.get_by_role("button",name="Investigate gap").click()
      with patch("discovery.scholar_json",side_effect=[{"results":[]},{"data":[]}]),patch("discovery.read_json",return_value={"message":{"items":[]}}):
       panel.get_by_role("button",name="Confirm follow-up").click()
       expect(page.get_by_text("insufficient evidence · 0 candidates · 0 checked · 0 usable abstracts",exact=True)).to_be_visible(timeout=15000)
      followup=self.app.scientific.status(self.p,saved)["followups"][0]["run"]
      self.assertEqual(len(self.app.literature.read(self.p,followup)["searches"]),3)
      self.assertEqual(errors,[])
     finally:b.close()
   finally:srv.shutdown();t.join(5)
