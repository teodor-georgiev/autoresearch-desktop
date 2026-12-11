import json,os,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from workspace import Workspace
from workspace_backup import WorkspaceBackup
class BackupTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
  self.root=Path(self.t.name);self.w=Workspace(self.root/"ws");self.b=WorkspaceBackup(self.w)
  self.p=self.w.create_project("Research");self.q=self.w.create_project("Other")
  self.w.add_message(self.p,"user","original");f=self.root/"file.txt";f.write_text("source evidence");self.a=self.w.upload(self.p,f)
 def test_roundtrip(self):
  with self.assertRaises(PermissionError):self.b.create(False)
  b=self.b.create(True)["backups"][0]["id"]
  self.w.add_message(self.p,"note","after backup")
  with self.assertRaises(PermissionError):self.b.recover(b,False)
  r=self.b.recover(b,True);restored=Workspace(r["workspace"])
  self.assertEqual(len(restored.projects()),2)
  self.assertEqual([x["text"] for x in restored.messages(self.p)],["original"])
  self.assertEqual(restored.messages(self.q),[])
  self.assertEqual(restored.download(self.p,self.a)[1],b"source evidence")
  self.assertEqual(len(self.w.messages(self.p)),2)
  self.assertFalse(WorkspaceBackup(restored).status()["automatic"])
 def test_full_workbench_index_recovery(self):
  import time
  from workbench_api import Workbench
  app=Workbench(self.w.root,self.root/"engine")
  with app.ws.db() as c:
   sha=c.execute("SELECT sha256 FROM attachments WHERE id=?",(self.a,)).fetchone()[0]
   c.execute("INSERT INTO thesis_documents VALUES(?,?,?,?,?)",(self.p,self.a,sha,1,time.time()))
   c.execute("INSERT INTO thesis_pages VALUES(?,?,?,?,?,?)",(self.p,self.a,1,"Temporal validation prevents leakage",0,0))
  self.assertEqual(app.thesis.search(self.p,"leakage")[0]["page"],1)
  q=app.backups.create(True)["backups"][0]["id"]
  r=app.backups.recover(q,True);restored=Workbench(r["workspace"],self.root/"engine")
  self.assertEqual(restored.thesis.search(self.p,"leakage")[0]["page"],1)
  self.assertEqual(restored.ws.download(self.p,self.a)[1],b"source evidence")
 def test_corrupted_attachment(self):
  (self.w.root/"files"/self.p/self.a).write_bytes(b"corrupt")
  with self.assertRaises(ValueError):self.b.create(True)
  self.assertEqual(self.b.list(),[])
 def test_corrupted_archive(self):
  q=self.b.create(True)["backups"][0]["id"];p=self.b.root/(q+".zip")
  with zipfile.ZipFile(p) as z:entries={n:z.read(n) for n in z.namelist()}
  entries["files/"+self.p+"/"+self.a]=b"wrong evidence!"
  with zipfile.ZipFile(p,"w") as z:
   for n,v in entries.items():z.writestr(n,v)
  with self.assertRaises(ValueError):self.b.recover(q,True)
  self.assertEqual(list((self.w.root/"recovered").iterdir()),[])
 def test_unsafe_path(self):
  q=self.b.create(True)["backups"][0]["id"];p=self.b.root/(q+".zip")
  with zipfile.ZipFile(p,"a") as z:z.writestr("../outside","bad")
  with self.assertRaises(ValueError):self.b.recover(q,True)
  with self.assertRaises(ValueError):self.b.recover("../outside",True)
  self.assertFalse((self.w.root/"outside").exists())
 def test_auto_and_capacity(self):
  with patch.dict(os.environ,{"AUTORESEARCH_NATIVE":"tauri"}),patch("workspace_backup.MAX_ARCHIVES",1):
   self.assertEqual(self.b.create(False,True)["backups"],[])
   self.b.configure(True)
   self.assertEqual(len(self.b.create(False,True)["backups"]),1)
   self.assertEqual(len(self.b.create(False,True)["backups"]),1)
   with self.assertRaises(ValueError):self.b.create(True)
   self.assertEqual(len(self.b.list()),1)
   self.assertTrue(WorkspaceBackup(self.w).status()["automatic"])
 def test_external_files_excluded(self):
  (self.w.root/"unrelated.env").write_text("fixture private credential")
  q=self.b.create(True)["backups"][0]["id"]
  with zipfile.ZipFile(self.b.root/(q+".zip")) as z:self.assertNotIn("unrelated.env",z.namelist())
 def test_size_cap(self):
  with patch("workspace_backup.MAX_BYTES",1):
   with self.assertRaises(ValueError):self.b.create(True)
  self.assertEqual(self.b.list(),[])
if __name__=="__main__":unittest.main()
