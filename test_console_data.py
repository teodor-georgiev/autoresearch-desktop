import json,sqlite3,tempfile,time,unittest
from contextlib import closing
from pathlib import Path
from console_data import read_snapshot,process_state,tail
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.root=Path(self.tmp.name);self.run=self.root/"research_v5/runs/resident-endurance-v1";self.run.mkdir(parents=True)
  self.db=self.run.parent/"goals.sqlite"
  with closing(sqlite3.connect(self.db)) as c:
   c.execute("create table evidence(goal text,kind text,body text,created real)")
   for g,k,b in [("g","resident_result",{"task":"co2","score":1.2,"independent_parity":True}),("other","resident_result",{"score":0}),("g","resident_advisor_receipt",{"task":"co2","receipt":{"state":"completed","provider":"ember"}}),("g","resident_result",{"score":0,"independent_parity":False})]:
    c.execute("insert into evidence values(?,?,?,?)",(g,k,json.dumps(b),time.time()))
   c.commit()
  (self.run/"trial.json").write_text(json.dumps({"goal":"g","start":100,"deadline":200,"call_cap":40,"experiment_cap":120,"provider":"ember"}))
  (self.run/"heartbeat.json").write_text(json.dumps({"goal":"g","pid":123,"time":120,"state":"reasoning","calls":1,"admitted":2,"terminal":1}))
 def test_snapshot(self):
  x=read_snapshot(self.root,clock=130,probe=lambda pid:True)
  self.assertEqual(x["state"],"reasoning");self.assertEqual(len(x["results"]),1);self.assertEqual(len(x["advisors"]),1)
  self.assertEqual(x["remaining"],70)
 def test_stale(self):
  self.assertEqual(process_state({"state":"executing","time":100},True,500),"heartbeat_stale")
  self.assertEqual(process_state({"state":"executing","time":100},False,110),"process_not_verified")
  self.assertEqual(process_state({"state":"deadline_reached","time":100},False,110),"deadline_reached")
 def test_missing_and_invalid(self):
  (self.run/"heartbeat.json").write_text("{")
  x=read_snapshot(self.root,clock=130,probe=lambda pid:True)
  self.assertTrue(x["warnings"]);self.assertEqual(x["state"],"no_heartbeat")
 def test_tail(self):
  p=self.run/"stdout.log";p.write_bytes(b"x"*20000+b"END")
  self.assertLessEqual(len(tail(p,100)),100);self.assertTrue(tail(p,100).endswith("END"))
if __name__=="__main__":unittest.main()
