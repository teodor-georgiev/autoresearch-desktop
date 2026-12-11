import json, tempfile, unittest, os
from pathlib import Path
from unittest.mock import patch
from workspace import Workspace
from provider_chat import build_request, send, PROFILES
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.w=Workspace(self.root/"workspace")
 def test_projects(self):
  a=self.w.create_project("Forecasting");b=self.w.create_project("Other")
  self.w.add_message(a,"user","hello")
  self.assertEqual(len(self.w.messages(a)),1);self.assertEqual(self.w.messages(b),[])
  self.assertEqual(len(Workspace(self.root/"workspace").projects()),2)
 def test_attachment(self):
  a=self.w.create_project("One");b=self.w.create_project("Two");p=self.root/"data.txt";p.write_text("test data")
  q=self.w.upload(a,p);self.assertEqual(self.w.preview(a,q),"test data")
  with self.assertRaises(ValueError):self.w.preview(b,q)
  self.assertEqual(len(self.w.attachments(a)),1)
  self.assertEqual(len(self.w.attachments(b)),0)
 def test_explicit_context(self):
  for name in PROFILES:
   req=build_request(name,PROFILES[name]["model"],"hello")
   self.assertNotIn("secret attachment",json.dumps(req["body"]))
   self.assertTrue(req["url"].startswith("http://127.0.0.1:") if name=="vLLM" else req["url"].startswith("https://"))
  with self.assertRaises(ValueError):build_request("unknown","test","hello")
 def test_no_paid_without_confirmation(self):
  with patch.dict(os.environ,{"OPENAI_API_KEY":"fixture-key"}):
   with self.assertRaises(PermissionError):send("OpenAI","gpt-4.1-mini","hi",False,transport=lambda *a: self.fail("network"))
 def test_mock_response(self):
  with patch.dict(os.environ,{"ANTHROPIC_API_KEY":"fixture-key"}):
   r=send("Claude","claude-sonnet-4-6","hi",True,transport=lambda req,key:{"content":[{"type":"text","text":"reply"}]})
   self.assertEqual(r,"reply")
 def test_session_key(self):
  r=send("Muse Ember",PROFILES["Muse Ember"]["model"],"hi",True,transport=lambda req,key:{"choices":[{"message":{"content":"ok" if key=="session-fixture" else "bad"}}]},session_key="session-fixture")
  self.assertEqual(r,"ok")
 def test_free_only(self):
  with self.assertRaises(ValueError):build_request("Muse Ember","paid-model","hi")
if __name__=="__main__":unittest.main()
