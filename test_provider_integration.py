import tempfile,unittest,os
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import connections
from provider_chat import build_request,send,availability
from provider_stream import parse_sse
from workspace import Workspace
class ProviderIntegration(unittest.TestCase):
 def test_openrouter_request(self):
  r=build_request("OpenRouter","openrouter/free","test")
  self.assertEqual(r["url"],"https://openrouter.ai/api/v1/chat/completions")
  self.assertEqual(r["body"]["model"],"openrouter/free")
  self.assertTrue(availability()["OpenRouter"]["paid"])
  with self.assertRaises(PermissionError):send("OpenRouter","openrouter/free","hi",False,session_key="fixture",transport=lambda *a:self.fail("network"))
  self.assertEqual(send("OpenRouter","vendor/model","hi",True,session_key="fixture",transport=lambda r,k:{"choices":[{"message":{"content":"ok"}}]}),"ok")
 def test_openrouter_stream(self):
  self.assertEqual(list(parse_sse([b'data: {"choices":[{"delta":{"content":"ok"}}]}',b"",b"data: [DONE]",b""],"OpenRouter")),["ok"])
 def test_opencode_status(self):
  with patch("connections.executable",return_value="fixture.exe"),patch("connections.subprocess.run",return_value=SimpleNamespace(returncode=0)) as run:
   self.assertEqual(connections.check("opencode")["state"],"installed_unverified")
   self.assertEqual(run.call_args.args[0],["fixture.exe","--version"])
 def test_opencode_launch(self):
  with tempfile.TemporaryDirectory() as d:
   ws=Workspace(Path(d));project=ws.create_project("test")
   with patch("connections.executable",return_value="fixture.exe"),patch("connections.subprocess.Popen") as popen:
    with self.assertRaises(PermissionError):connections.launch_login("opencode",False)
    with self.assertRaises(PermissionError):connections.launch_native(ws,project,"opencode",False)
    popen.assert_not_called()
    if os.name=="nt":
     connections.launch_login("opencode",True)
     self.assertEqual(popen.call_args.args[0],["fixture.exe","auth","login"])
     r=connections.launch_native(ws,project,"opencode",True)
     self.assertEqual(popen.call_args.args[0],["fixture.exe"])
     self.assertEqual(Path(r["workspace"]),Path(d)/"cli-workspaces"/project)
