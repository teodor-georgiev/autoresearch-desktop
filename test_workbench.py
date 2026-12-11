import unittest,tempfile
from pathlib import Path
from workspace import Workspace
from workbench_api import Workbench
class TestWorkbench(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
  self.root=Path(self.t.name);self.app=Workbench(self.root/"workspace",self.root/"engine")
 def test_project_note_and_paper(self):
  p=self.app.call("project.create",{"name":"Demo"})["id"]
  self.app.call("note.add",{"project":p,"text":"result pending"})
  self.assertEqual(self.app.call("project.get",{"project":p})["messages"][0]["text"],"result pending")
  self.app.call("guidance.save",{"project":p,"text":"Use chronological CV"})
  self.assertEqual(self.app.call("project.get",{"project":p})["guidance"],"Use chronological CV")
 def test_guard(self):
  self.assertTrue(self.app.authorized("127.0.0.1:8123","http://127.0.0.1:8123",self.app.token,8123))
  self.assertFalse(self.app.authorized("evil.example","http://127.0.0.1:8123",self.app.token,8123))
  self.assertFalse(self.app.authorized("127.0.0.1:8123","https://evil.example",self.app.token,8123))
  self.assertFalse(self.app.authorized("127.0.0.1:8123","http://127.0.0.1:8123","bad",8123))
 def test_no_execution(self):
  with self.assertRaises(ValueError):self.app.call("shell",{"command":"echo hello"})
 def test_upload_and_preview(self):
  import base64
  p=self.app.call("project.create",{"name":"Demo"})["id"]
  q=self.app.call("attachment.add",{"project":p,"name":"data.txt","data":base64.b64encode(b"sample").decode()})["id"]
  self.assertEqual(self.app.call("attachment.preview",{"project":p,"id":q})["text"],"sample")
  with self.assertRaises(ValueError):self.app.call("attachment.add",{"project":p,"name":"../escape.txt","data":""})
if __name__=="__main__":unittest.main()
