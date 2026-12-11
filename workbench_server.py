"""Serve an authenticated local workspace in a dedicated browser app window."""
import argparse,json,os,sys,threading,subprocess,webbrowser,time
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from workbench_api import Workbench
STATIC={"/":"index.html","/app.js":"app.js","/styles.css":"styles.css"}
TYPES={".html":"text/html; charset=utf-8",".js":"text/javascript; charset=utf-8",".css":"text/css; charset=utf-8"}
class LocalServer(ThreadingHTTPServer):
 daemon_threads=True
 def __init__(self,app,port=0):
  self.app=app;self.last_activity=time.monotonic()
  super().__init__(("127.0.0.1",port),Handler)
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def respond(self,status,data,mime="application/json"):
  self.send_response(status);self.send_header("Content-Type",mime);self.send_header("Content-Length",str(len(data)))
  self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.send_header("Referrer-Policy","no-referrer")
  self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
  try:self.end_headers();self.wfile.write(data)
  except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):self.close_connection=True
 def result(self,status,v):self.respond(status,json.dumps(v,ensure_ascii=False,allow_nan=False).encode())
 def valid_host(self):return self.headers.get("Host")==f"127.0.0.1:{self.server.server_port}"
 def do_GET(self):
  if not self.valid_host():self.result(403,{"error":"Host rejected"});return
  self.server.last_activity=time.monotonic()
  name=STATIC.get(self.path)
  if not name:self.result(404,{"error":"Not found"});return
  p=Path(__file__).parent/"web"/name;self.respond(200,p.read_bytes(),TYPES[p.suffix])
 def do_POST(self):
  if self.path!="/api" or not self.server.app.authorized(self.headers.get("Host"),self.headers.get("Origin"),self.headers.get("X-Workspace-Token"),self.server.server_port):self.result(403,{"error":"Request rejected"});return
  self.server.last_activity=time.monotonic()
  try:
   n=int(self.headers.get("Content-Length","0"))
   if not 0<n<=36*1024*1024:raise ValueError("Request size rejected")
   if self.headers.get("Content-Type","").split(";")[0]!="application/json":raise ValueError("Expected JSON")
   b=json.loads(self.rfile.read(n));op=b["op"];data=b["data"]
   if op=="shutdown":
    self.result(200,{"ok":True});threading.Thread(target=self.server.shutdown,daemon=True).start();return
   self.result(200,{"result":self.server.app.call(op,data)})
  except (ValueError,TypeError,KeyError,PermissionError) as e:
   self.result(400,{"error":str(e)[:200] if isinstance(e,(ValueError,PermissionError)) else "Invalid request"})
  except Exception as e:self.result(500,{"error":"Operation failed · "+type(e).__name__})
def main():
 a=argparse.ArgumentParser();a.add_argument("--repo",default=os.environ.get("AUTORESEARCH_REPO",str(Path.home()/"AutoResearch")));a.add_argument("--workspace",default=str(Path(os.environ.get("LOCALAPPDATA",str(Path.home())))/"AutoResearch"/"workspace"));a.add_argument("--no-window",action="store_true");args=a.parse_args()
 app=Workbench(args.workspace,args.repo)
 with LocalServer(app) as server:
  url=f"http://127.0.0.1:{server.server_port}/#{app.token}"
  if not args.no_window:
   candidates=[Path(os.environ.get("ProgramFiles(x86)","C:/Program Files (x86)"))/"Microsoft/Edge/Application/msedge.exe",Path(os.environ.get("ProgramFiles","C:/Program Files"))/"Google/Chrome/Application/chrome.exe"]
   browser=next((str(p) for p in candidates if p.is_file()),None)
   if browser:
    profile=Path(args.workspace).parent/"workbench-browser"
    subprocess.Popen([browser,"--app="+url,"--user-data-dir="+str(profile),"--no-first-run","--no-default-browser-check"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
   else:webbrowser.open(url)
  else:print("Loopback server ready",flush=True)
  def idle_watch():
   while time.monotonic()-server.last_activity<1800:time.sleep(30)
   server.shutdown()
  threading.Thread(target=idle_watch,daemon=True).start()
  try:server.serve_forever(poll_interval=.25)
  except KeyboardInterrupt:pass
if __name__=="__main__":main()
