import json,os,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import connections
from workbench_api import Workbench
from provider_chat import build_request,send
from provider_stream import stream
class TestResearchTools(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.root=Path(self.tmp.name);self.app=Workbench(self.root/"ws",self.root/"engine")
  self.p=self.app.ws.create_project("One");self.q=self.app.ws.create_project("Two")
 def test_notebook(self):
  self.app.call("notebook.create",{"project":self.p,"name":"Experiment"})
  d=self.root/"ws"/"notebooks"/self.p
  self.assertEqual(json.loads((d/"Experiment.ipynb").read_text())["nbformat"],4)
  with self.assertRaises(FileExistsError):self.app.call("notebook.create",{"project":self.p,"name":"Experiment"})
  for bad in ("../escape","a/b",""):
   with self.assertRaises(ValueError):connections.notebook_create(self.app.ws,self.p,bad)
  with self.assertRaises(PermissionError):connections.notebook_launch(self.app.ws,self.p,False)
  self.assertFalse((self.root/"ws"/"notebooks"/self.q).exists())
  if os.name=="nt":
   with patch("connections.shutil.which",return_value="fixture.exe"),patch("connections.subprocess.Popen") as popen:
    self.assertTrue(connections.notebook_launch(self.app.ws,self.p,True)["launched"])
    self.assertIn("--ip=127.0.0.1",popen.call_args.args[0])
    self.assertIn("--ServerApp.root_dir="+str(d),popen.call_args.args[0])
 def test_hub(self):
  with patch("discovery.read_json",return_value=[{"id":"org/model","tags":["license:apache-2.0"],"downloads":99,"sha":"abc"},{"id":"../bad"},{"id":"org/private","private":True}]) as read:
   for source in ("hf_models","hf_datasets"):
    with self.assertRaises(PermissionError):self.app.discovery.search(self.p,source,"model",False)
    r=self.app.discovery.search(self.p,source,"model",True)
    self.assertEqual(len(r["results"]),1)
    self.assertIn("apache-2.0",r["results"][0]["excerpt"])
    self.assertEqual(r["results"][0]["revision"],"abc")
    self.assertEqual(read.call_args.args[0],"https://huggingface.co/api/"+("models" if source=="hf_models" else "datasets"))
    with self.assertRaises(ValueError):self.app.discovery.read(self.q,r["id"])
 def test_local_api(self):
  seen=[]
  class Handler(BaseHTTPRequestHandler):
   def do_GET(self):
    seen.append((self.path,self.headers.get("Authorization")))
    self.reply(b'{"data":[{"id":"test-model"}]}')
   def do_POST(self):
    body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
    seen.append((self.path,self.headers.get("Authorization"),body))
    if body.get("stream"):
     self.reply(b'data: {"choices":[{"delta":{"content":"hi"}}]}\n\ndata: [DONE]\n\n',"text/event-stream")
    else:self.reply(b'{"choices":[{"message":{"content":"hi"}}]}')
   def reply(self,data,kind="application/json"):
    self.send_response(200);self.send_header("Content-Type",kind);self.end_headers();self.wfile.write(data)
   def log_message(self,*a):pass
  server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
  t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
  try:
   with patch.dict(os.environ,{"AUTORESEARCH_VLLM_PORT":str(server.server_port),"VLLM_API_KEY":"","HTTP_PROXY":"http://127.0.0.1:1"}):
    self.assertEqual(self.app.call("vllm.models",{"confirmed":True})["models"],["test-model"])
    self.assertEqual(send("vLLM","test-model","hello",True),"hi")
    self.assertEqual(list(stream("vLLM","test-model","hello",session_key="test-key")),["hi"])
    self.assertEqual(seen[0],("/v1/models",None));self.assertEqual(seen[1][1],None)
    self.assertEqual(seen[2][1],"Bearer test-key")
    self.assertIn("max_tokens",seen[1][2])
   with patch.dict(os.environ,{"AUTORESEARCH_VLLM_PORT":"evil.example"}):
    with self.assertRaises(ValueError):build_request("vLLM","test-model","hi")
  finally:server.shutdown();server.server_close();t.join(3)

 def test_browser_research_tools(self):
  from desktop_bridge import ReactServer
  from playwright.sync_api import sync_playwright,expect
  with ReactServer(self.app) as srv,patch("discovery.read_json",return_value=[{"id":"org/model","tags":["license:apache-2.0"]}]),patch("connections.vllm_models",return_value={"models":["test-model"],"endpoint":"http://127.0.0.1:8000/v1"}):
   t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
   try:
    with sync_playwright() as pw:
     browser=pw.chromium.launch(headless=True)
     try:
      page=browser.new_page(viewport={"width":1440,"height":920})
      page.goto(f"http://127.0.0.1:{srv.server_port}/#{self.app.token}")
      page.get_by_role("button",name="Providers",exact=True).click()
      page.get_by_role("button",name="Create notebook",exact=True).click()
      expect(page.get_by_text("Created Research notebook.ipynb",exact=True)).to_be_visible()
      page.get_by_role("button",name="Discover local models",exact=True).click()
      expect(page.get_by_text("test-model",exact=True)).to_be_visible()
      page.get_by_role("combobox",name="Discovery source").select_option("hf_models")
      page.get_by_role("textbox",name="Research search query").fill("model")
      page.get_by_role("button",name="Search",exact=True).click()
      expect(page.get_by_text("org/model",exact=True)).to_be_visible()
     finally:browser.close()
   finally:srv.shutdown();t.join(5)
