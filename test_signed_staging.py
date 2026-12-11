"""Fail-closed signed download policy and atomic package staging."""
import hashlib,io,os,tempfile,unittest,subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from updates import Updates,parse_release,stage_signed_asset
from workspace import Workspace
from test_updates import release,PAYLOAD,SHA
SIG=b"fixture signature";SIG_SHA=hashlib.sha256(SIG).hexdigest()
def signed_release():
 raw=release()
 a=raw["assets"][0];raw["assets"].append({"name":a["name"]+".sig","browser_download_url":a["browser_download_url"]+".sig","size":len(SIG),"digest":"sha256:"+SIG_SHA})
 return raw
class SignedStagingTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
  self.root=Path(self.t.name)
  self.u=Updates(Workspace(self.root/"workspace"));self.u.current="0.1.0";self.u.system="windows";self.u.arch="x64";self.u.verifier="native.exe"
 def test_signature_metadata(self):
  r=signed_release()
  self.assertEqual(parse_release(r,"0.1.0","windows","x64")["asset"]["signature"]["sha256"],SIG_SHA)
  for key,val in (("size",16385),("digest","sha256:bad"),("browser_download_url","https://evil.example/x.sig")):
   r=signed_release();r["assets"][1][key]=val
   self.assertNotIn("signature",parse_release(r,"0.1.0","windows","x64")["asset"])
 def test_required_missing_signature(self):
  with patch("updates.release_data",return_value=release()),patch("updates.stage_asset") as stage:
   self.assertEqual(self.u.check()["state"],"signature_missing")
   with self.assertRaises(ValueError):self.u.download(True,"v0.2.0",SHA)
   stage.assert_not_called()
 def test_atomic_verified_stage(self):
  a=parse_release(signed_release(),"0.1.0","windows","x64")["asset"]
  with patch("updates.urllib.request.build_opener") as opener,patch("updates.subprocess.run",return_value=SimpleNamespace(returncode=0)) as run:
   opener.return_value.open.side_effect=lambda req,**kw:io.BytesIO(SIG if req.full_url.endswith(".sig") else PAYLOAD)
   out=Path(stage_signed_asset(a,self.root/"stage","native.exe","v0.2.0"))
   self.assertEqual(out.read_bytes(),PAYLOAD)
   self.assertEqual(run.call_args.args[0][0:2],["native.exe","--verify-update"])
   self.assertEqual(run.call_args.args[0][-1],"0.2.0")
   self.assertEqual(list(out.parent.iterdir()),[out])
   out.write_bytes(b"previous staged package")
   run.return_value.returncode=1
   with self.assertRaises(ValueError):stage_signed_asset(a,self.root/"stage","native.exe","v0.2.0")
   self.assertEqual(out.read_bytes(),b"previous staged package")
   self.assertEqual(list(out.parent.iterdir()),[out])
 def test_verifier_timeout_rejected(self):
  a=parse_release(signed_release(),"0.1.0","windows","x64")["asset"]
  with patch("updates.urllib.request.build_opener") as opener,patch("updates.subprocess.run",side_effect=subprocess.TimeoutExpired("native",60)):
   opener.return_value.open.side_effect=lambda req,**kw:io.BytesIO(SIG if req.full_url.endswith(".sig") else PAYLOAD)
   with self.assertRaises(ValueError):stage_signed_asset(a,self.root/"stage","native.exe","v0.2.0")
   self.assertEqual(list((self.root/"stage").iterdir()),[])
 def test_receipt_separates_signatures(self):
  with patch("updates.release_data",return_value=signed_release()),patch("updates.stage_signed_asset",return_value="fixture.exe"):
   r=self.u.download(True,"v0.2.0",SHA)
   self.assertTrue(r["staged"]["updater_signature_verified"])
   self.assertFalse(r["staged"]["publisher_signature_verified"])
   self.assertEqual(r["installation"],"manual_only")
if __name__=="__main__":unittest.main()
