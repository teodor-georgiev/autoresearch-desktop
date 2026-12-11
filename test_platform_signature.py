import unittest,subprocess
from pathlib import Path
from unittest.mock import patch
from verify_platform_signature import windows,macos
class PlatformSignatureTests(unittest.TestCase):
 def test_windows_pin_required(self):
  with patch("verify_platform_signature.run") as run:
   with self.assertRaises(ValueError):windows(Path("app.exe"),"bad")
   run.assert_not_called()
   self.assertTrue(windows(Path("app.exe"),"A"*40)["publisher_verified"])
   run.side_effect=subprocess.CalledProcessError(1,["powershell"])
   with self.assertRaises(subprocess.CalledProcessError):windows(Path("app.exe"),"A"*40)
 def test_macos_ad_hoc_rejected(self):
  with patch("verify_platform_signature.run",return_value=subprocess.CompletedProcess([],0,"","TeamIdentifier=not set\n")):
   with self.assertRaises(ValueError):macos(Path("app.app"),Path("app.dmg"),"A"*10)
 def test_macos_notarization_required(self):
  result=subprocess.CompletedProcess([],0,"","Authority=Developer ID Application: Example\nTeamIdentifier=AAAAAAAAAA\n")
  with patch("verify_platform_signature.run",side_effect=[result,result,result,subprocess.CalledProcessError(1,["stapler"])]):
   with self.assertRaises(subprocess.CalledProcessError):macos(Path("app.app"),Path("app.dmg"),"A"*10)
  with patch("verify_platform_signature.run",return_value=result):
   self.assertTrue(macos(Path("app.app"),Path("app.dmg"),"A"*10)["notarized"])
if __name__=="__main__":unittest.main()
