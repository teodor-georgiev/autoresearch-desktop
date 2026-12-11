"""FTS migration, isolation, synchronization and bounded synthetic comparison."""
import tempfile,unittest,time,statistics,json
from pathlib import Path
from workbench_api import Workbench
class RetrievalTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.root=Path(self.t.name);self.app=Workbench(self.root/"ws",self.root/"engine");self.p=self.app.ws.create_project("Research");self.q=self.app.ws.create_project("Other")
 def tearDown(self):self.t.cleanup()
 def add(self,p,n,body):
  f=self.root/(p+".pdf");f.write_bytes(b"%PDF-fixture")
  a=self.app.ws.upload(p,f)
  with self.app.ws.db() as c:
   sha=c.execute("SELECT sha256 FROM attachments WHERE id=?",(a,)).fetchone()[0]
   c.execute("INSERT INTO thesis_documents VALUES(?,?,?,?,?)",(p,a,sha,n,time.time()))
   c.executemany("INSERT INTO thesis_pages VALUES(?,?,?,?,?,?)",[(p,a,i,body(i),0,0) for i in range(1,n+1)])
  return a
 def test_migration_update_and_isolation(self):
  a=self.add(self.p,3,lambda i:["Forecast validation","General background","Regularization improves robustness"][i-1])
  self.add(self.q,1,lambda i:"Regularization improves robustness private material")
  r=self.app.thesis.search(self.p,"regularization")
  self.assertEqual([x["page"] for x in r],[3]);self.assertEqual(r[0]["retrieval"],"bm25")
  self.assertNotIn("private material",str(r))
  self.assertEqual(self.app.thesis.search(self.p,'regularization" OR project:*')[0]["page"],3)
  with self.app.ws.db() as c:
   c.execute("UPDATE thesis_pages SET body='Temporal leakage prevention' WHERE project=? AND attachment=? AND page=3",(self.p,a))
   c.execute("INSERT INTO thesis_pages VALUES(?,?,?,?,?,?)",(self.p,a,4,"New evidence on calibration",0,0))
  self.assertEqual(self.app.thesis.search(self.p,"regularization"),[])
  self.assertEqual(self.app.thesis.search(self.p,"calibration")[0]["page"],4)
  reopened=Workbench(self.root/"ws",self.root/"engine");self.assertEqual(reopened.thesis.search(self.p,"leakage")[0]["page"],3)
  with reopened.ws.db() as c:c.execute("DELETE FROM thesis_pages WHERE project=? AND attachment=? AND page=4",(self.p,a))
  self.assertEqual(reopened.thesis.search(self.p,"calibration"),[])
 def test_synthetic_comparison(self):
  topics=["heteroskedasticity","autocorrelation","cointegration","calibration","regularization","stationarity","endogeneity","multicollinearity","seasonality","bootstrap","quantiles","heterogeneity","censoring","imputation","clustering","normalization","differencing","crossvalidation","aggregation","segmentation"]
  # Fixed synthetic relevance: exact topic pages; distractors repeat a general word.
  self.add(self.p,600,lambda i:("forecasting "+topics[i-1]+" method and evaluation") if i<=20 else ("forecasting "*30+"background unrelated general literature "*35))
  queries=[("forecasting "+t,i+1) for i,t in enumerate(topics)]
  started=time.perf_counter();self.app.thesis.search(self.p,queries[0][0]);build=time.perf_counter()-started
  results={}
  for method in ("legacy","indexed"):
   times=[];ranks=[]
   for q,target in queries:
    s=time.perf_counter();hits=self.app.thesis.search(self.p,q,method=method);times.append((time.perf_counter()-s)*1000)
    ranks.append(next((i+1 for i,x in enumerate(hits) if x["page"]==target),0))
   results[method]={"mrr_at_12":sum(1/r if r else 0 for r in ranks)/len(ranks),"recall_at_12":sum(bool(r) for r in ranks)/len(ranks),"median_ms":statistics.median(times)}
  print("Synthetic retrieval comparison",json.dumps({"pages":600,"queries":20,"initial_index_seconds":build,"metrics":results}))
  self.assertGreaterEqual(results["indexed"]["recall_at_12"],results["legacy"]["recall_at_12"])
  self.assertEqual(results["indexed"]["recall_at_12"],1.0)
if __name__=="__main__":unittest.main()
