import json,tempfile,unittest,urllib.error,threading
from pathlib import Path
from unittest.mock import patch
from workbench_api import Workbench
from literature_agent import verify,validate_synthesis
ABSTRACT="The experiment compared two instructional methods. Students reported improved access to course materials."
OA={"results":[{"id":"https://openalex.org/W123","doi":"https://doi.org/10.1234/fixture","display_name":"Learning resources","publication_year":2024,"authorships":[{"author":{"display_name":"Jane Smith"}}],"abstract_inverted_index":{w:[i for i,x in enumerate(ABSTRACT.split()) if x==w] for w in ABSTRACT.split()}},{"id":"https://openalex.org/W124","display_name":"No DOI","publication_year":2025,"authorships":[]}]}
CROSS={"message":{"items":[{"DOI":"10.1234/fixture","title":["Learning resources"],"author":[{"given":"Jane","family":"Smith"}],"published":{"date-parts":[[2024]]}},{"DOI":"10.1234/other","title":["Another study"],"published":{"date-parts":[[2020]]}}]}}
META={"message":{"DOI":"10.1234/fixture","title":["Learning resources"],"author":[{"family":"Smith"}],"published":{"date-parts":[[2024]]}}}
SYN={"claims":[{"text":"Students reported improved access.","evidence":[{"id":"S1","quote":"Students reported improved access to course materials."}]}],"gaps":[{"text":"Would other instructional settings yield similar reports?","evidence":[{"id":"S1","quote":"The experiment compared two instructional methods."}]}]}
class LiteratureTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
  self.root=Path(self.t.name);self.app=Workbench(self.root/"ws",self.root/"engine");self.p=self.app.ws.create_project("Literature");self.q=self.app.ws.create_project("Other")
 def call(self,op,**kw):return self.app.call(op,{"project":self.p,**kw})
 def run_review(self):
  with patch("discovery.scholar_json",side_effect=[OA,urllib.error.HTTPError("https://example.test",429,"rate",{},None)]),patch("discovery.read_json",return_value=CROSS),patch("literature_agent.get_public",return_value=json.dumps(META).encode()) as check:
   r=self.call("literature.start",query="learning resources",confirmed=True)
   r=self.call("literature.step",id=r["id"],confirmed=True)
   self.app=Workbench(self.root/"ws",self.root/"engine")
   for _ in range(15):
    if r["state"] not in ("searching","verifying"):break
    r=self.call("literature.step",id=r["id"],confirmed=True)
   self.assertEqual(check.call_count,1)
  self.assertEqual(r["state"],"ready");self.assertEqual(len(r["candidates"]),3);self.assertEqual(len(r["evidence"]),1)
  self.assertEqual(r["evidence"][0]["text"],ABSTRACT)
  self.assertEqual(r["searches"][2]["http"],429)
  self.assertEqual(self.app.academic.review(self.p)["counts"]["unique"],3)
  return r
 def test_resumable_review_and_synthesis(self):
  with self.assertRaises(PermissionError):self.call("literature.start",query="learning",confirmed=False)
  r=self.run_review()
  with self.assertRaises(ValueError):self.app.call("literature.read",{"project":self.q,"id":r["id"]})
  with patch("literature_agent.send",return_value=json.dumps(SYN)) as model:
   with self.assertRaises(PermissionError):self.call("literature.synthesize",id=r["id"],provider="OpenRouter",model="openrouter/free",confirmed=False)
   model.assert_not_called()
   out=self.call("literature.synthesize",id=r["id"],provider="OpenRouter",model="openrouter/free",confirmed=True)
   self.assertEqual(out["state"],"draft_ready");model.assert_called_once()
   with self.assertRaises(ValueError):self.call("literature.synthesize",id=r["id"],provider="OpenRouter",model="openrouter/free",confirmed=True)
  d=self.call("literature.draft",id=r["id"]);self.assertIn("https://doi.org/10.1234/fixture",d["text"]);self.assertNotIn("10.1234/other",d["text"])
  a=self.call("literature.save",id=r["id"])
  self.assertEqual(self.app.ide.read(self.p,a["id"])["revision"]["body"],d["text"])
 def test_quote_validation(self):
  r=self.run_review();bad=json.loads(json.dumps(SYN));bad["claims"][0]["evidence"][0]["quote"]="This sentence is not in the abstract."
  with self.assertRaises(ValueError):validate_synthesis(json.dumps(bad),r["evidence"])
  bad["claims"][0]["evidence"][0]["id"]="S99"
  with self.assertRaises(ValueError):validate_synthesis(json.dumps(bad),r["evidence"])
 def test_registry_mismatch(self):
  row={"doi":"10.1234/fixture","title":"Different title","authors":"Jane Smith","year":"2024","sources":["openalex"],"abstract_source":"openalex"}
  with patch("literature_agent.get_public",return_value=json.dumps(META).encode()):
   self.assertEqual(verify(row)["status"],"metadata_mismatch")
  row["sources"]=["literature"]
  self.assertEqual(verify(row)["status"],"single_registry")
