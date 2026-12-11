import json,tempfile,unittest
from pathlib import Path
from release_pipeline import collect,sha256,ver,ROOT,select_release_run
class ReleasePipelineTests(unittest.TestCase):
 def test_isolated_release_selection(self):
  sha="a"*40;ref="release/v"+ver()
  runs=[{"headSha":sha,"headBranch":"feature/tauri-webview2","databaseId":1},{"headSha":"b"*40,"headBranch":ref,"databaseId":2},{"headSha":sha,"headBranch":ref,"databaseId":3}]
  self.assertEqual(select_release_run(runs,sha,ref)["databaseId"],3)
  self.assertIsNone(select_release_run(runs[:2],sha,ref))
 def test_version_consistency(self):
  v=ver()
  self.assertEqual(json.loads((ROOT/"package.json").read_text(encoding="utf-8-sig"))["version"],v)
  self.assertEqual(json.loads((ROOT/"package-lock.json").read_text(encoding="utf-8-sig"))["packages"][""]["version"],v)
  self.assertIn(f'version = "{v}"',(ROOT/"src-tauri/Cargo.toml").read_text())
  self.assertIn(f'name = "autoresearch-workbench"\nversion = "{v}"',(ROOT/"src-tauri/Cargo.lock").read_text())
 def test_collect_exact_commit_and_digest(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);src=root/"fixture";src.mkdir();p=src/f"test_{ver()}_amd64.deb";p.write_bytes(b"fixture")
   proof={"commit":"a"*40,"version":ver(),"platform":"linux","arch":"x64","filename":p.name,"sha256":sha256(p),"bytes":p.stat().st_size,"receipt":{"ready":True,"shell":"tauri"}}
   f=src/"unix-build-receipt.json";f.write_text(json.dumps(proof))
   self.assertEqual(collect(src,"linux","a"*40,ver(),root/"out").read_bytes(),b"fixture")
   with self.assertRaises(ValueError):collect(src,"linux","b"*40,ver(),root/"out")
   p.write_bytes(b"corrupt")
   with self.assertRaises(ValueError):collect(src,"linux","a"*40,ver(),root/"out")
 def test_windows_bundled_gate(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);p=root/f"test_{ver()}_x64.exe";p.write_bytes(b"installer")
   f=root/"tauri-build-receipt.json";proof={"commit":"a"*40,"sha256":sha256(p),"installer_bytes":p.stat().st_size,"receipt":{"ready":True,"shell":"tauri","bundled":False}}
   f.write_text(json.dumps(proof))
   with self.assertRaises(ValueError):collect(root,"windows","a"*40,ver(),root/"out")
   proof["receipt"]["bundled"]=True;f.write_text(json.dumps(proof))
   self.assertTrue(collect(root,"windows","a"*40,ver(),root/"out").exists())
if __name__=="__main__":unittest.main()
