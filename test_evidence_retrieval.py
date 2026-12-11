import unittest
from evidence_retrieval import Index,windows
from scientific_review import excerpt_pool
class EvidenceRetrievalTests(unittest.TestCase):
 def test_window_provenance(self):
  text="unrelated context "*100+"The targeted endpoint improved by twenty percent in the treatment group."
  p={"paragraph":1,"section":"Results","text":text,"truncated":False}
  hits=Index([p]).select("targeted endpoint improved treatment group","hybrid",8)
  self.assertTrue(any("targeted endpoint improved" in x["text"] for x in hits))
  for x in hits:self.assertEqual(x["text"],text[x["offset"]:x["offset"]+len(x["text"])]);self.assertLessEqual(len(x["text"]),750)
 def test_methods_results_discussion(self):
  rows=[{"paragraph":i+1,"section":section,"text":text,"truncated":False} for i,(section,text) in enumerate([("Methods","Thirty participants were randomized into two treatment groups."),("Results","The targeted outcome improved following the intervention."),("Discussion","Sample size was small and replication is required.")]+[("Background","Targeted outcome intervention targeted outcome "*10)]*20)]
  a={"doi":"10.1234/fixture","pmcid":"PMC1","title":"Study","authors":"Author","year":"2020","license":"CC BY","sha256":"a"*64,"paragraphs":rows}
  e=excerpt_pool([a],"targeted outcome intervention")
  self.assertLessEqual(len(e),8);self.assertTrue({"Methods","Results","Discussion"}.issubset({x["section"] for x in e}))
  for x in e:self.assertEqual(x["text"],rows[x["paragraph"]-1]["text"][x["offset"]:x["offset"]+len(x["text"])])
