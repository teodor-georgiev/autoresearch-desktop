"""Update policy, version checks, integrity validation and persistence."""
import hashlib,io,os,tempfile,unittest,urllib.request
from pathlib import Path
from unittest.mock import patch
from updates import Updates,parse_release,stage_asset,AssetRedirect,RELEASES,version
from workspace import Workspace
PAYLOAD=b"fixture package bytes"
SHA=hashlib.sha256(PAYLOAD).hexdigest()
def release(tag="v0.2.0"):
 name=f"AutoResearch-{tag.lstrip('v')}-windows-x64.exe"
 return {"tag_name":tag,"draft":False,"prerelease":False,"assets":[{"name":name,"browser_download_url":f"{RELEASES}/download/{tag}/{name}","size":len(PAYLOAD),"digest":"sha256:"+SHA}]}
class UpdateTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  self.ws=Workspace(self.root/"workspace");self.u=Updates(self.ws);self.u.current="0.1.0";self.u.system="windows";self.u.arch="x64"
 def test_version_selection(self):
  self.assertEqual(parse_release(None,"0.1.0","windows","x64")["state"],"no_release")
  self.assertEqual(parse_release(release("v0.1.0"),"0.1.0","windows","x64")["state"],"current")
  self.assertEqual(parse_release(release("v0.0.9"),"0.1.0","windows","x64")["state"],"current")
  self.assertEqual(version("v0.10.0"),(0,10,0))
  self.assertEqual(parse_release(release(),"0.1.0","windows","x64")["asset"]["sha256"],SHA)
  self.assertIsNone(parse_release(release(),"0.1.0","linux","x64")["asset"])
  for invalid in ("v0.2.0-rc.1","v00.2.0","../0.2.0","0.2"):
   with self.assertRaises(ValueError):version(invalid)
 def test_unsafe_metadata(self):
  for key,val in (("digest","sha256:bad"),("browser_download_url","https://evil.example/installer.exe"),("size",0),("size",True),("size",999999999)):
   raw=release();raw["assets"][0][key]=val
   self.assertIsNone(parse_release(raw,"0.1.0","windows","x64")["asset"])
  for key in ("draft","prerelease"):
   raw=release();raw[key]=True
   with self.assertRaises(ValueError):parse_release(raw,"0.1.0","windows","x64")
 def test_automatic_schedule_and_preferences(self):
  with patch.dict(os.environ,{"AUTORESEARCH_NATIVE":"tauri"}),patch("updates.release_data",return_value=release()) as fetch:
   self.assertEqual(self.u.check(True)["state"],"available");self.assertEqual(fetch.call_count,1)
   self.u.check(True);self.assertEqual(fetch.call_count,1)
   self.u.configure(False);self.u.check(True);self.assertEqual(fetch.call_count,1)
   self.assertFalse(Updates(self.ws).status()["automatic"])
   self.u.check();self.assertEqual(fetch.call_count,2)
  with self.assertRaises(ValueError):self.u.configure(1)
 def test_offline_and_development(self):
  with patch.dict(os.environ,{"AUTORESEARCH_NATIVE":""}),patch("updates.release_data",side_effect=OSError("offline")) as fetch:
   self.u.check(True);fetch.assert_not_called()
   self.assertEqual(self.u.check()["state"],"check_failed")
 def test_staging_integrity(self):
  asset=parse_release(release(),"0.1.0","windows","x64")["asset"];root=self.root/"stage"
  with patch("updates.urllib.request.build_opener") as opener:
   opener.return_value.open.side_effect=lambda *a,**k:io.BytesIO(PAYLOAD)
   out=Path(stage_asset(asset,root));self.assertEqual(out.read_bytes(),PAYLOAD)
   opener.return_value.open.side_effect=lambda *a,**k:io.BytesIO(b"x"*len(PAYLOAD))
   with self.assertRaises(ValueError):stage_asset(asset,root)
   self.assertEqual(out.read_bytes(),PAYLOAD);self.assertEqual(list(root.glob(".update-*")),[])
 def test_confirmed_download_no_execution(self):
  with patch("updates.release_data",return_value=release()),patch("updates.stage_asset",return_value=str(self.root/"staged.exe")) as stage:
   with self.assertRaises(PermissionError):self.u.download(False,"v0.2.0",SHA)
   with self.assertRaises(ValueError):self.u.download(True,"v0.3.0",SHA)
   stage.assert_not_called()
   receipt=self.u.download(True,"v0.2.0",SHA)["staged"]
   self.assertFalse(receipt["publisher_signature_verified"]);self.assertEqual(receipt["sha256"],SHA)
   self.assertEqual(self.u.status()["installation"],"manual_only")
 def test_redirect_policy(self):
  req=urllib.request.Request(RELEASES+"/download/v0.2.0/test.exe")
  for url in ("http://release-assets.githubusercontent.com/file","https://evil.example/file","https://release-assets.githubusercontent.com:444/file"):
   with self.assertRaises(ValueError):AssetRedirect().redirect_request(req,None,302,"",{},url)
if __name__=="__main__":unittest.main()
