"""Electron-only loopback server. Existing API and workspace remain unchanged."""
import argparse, json, os, sqlite3, threading
from pathlib import Path
from workbench_api import Workbench
from workbench_server import LocalServer, Handler

class ReactHandler(Handler):
    def do_POST(self):
        if self.path!="/stream":return super().do_POST()
        if not self.server.app.authorized(self.headers.get("Host"),self.headers.get("Origin"),self.headers.get("X-Workspace-Token"),self.server.server_port):
            self.result(403,{"error":"Request rejected"});return
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=200000 or self.headers.get("Content-Type","").split(";")[0]!="application/json":raise ValueError("Invalid request")
            b=json.loads(self.rfile.read(n))
            if not isinstance(b,dict) or b.get("confirmed") is not True:raise ValueError("Confirmation required")
        except (ValueError,TypeError):
            self.result(400,{"error":"Invalid or unconfirmed request"});return
        self.send_response(200);self.send_header("Content-Type","application/x-ndjson; charset=utf-8");self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.end_headers()
        gen=self.server.app.stream_chat(b)
        def emit(event):
            self.wfile.write((json.dumps(event,ensure_ascii=False)+"\n").encode());self.wfile.flush()
        try:
            for event in gen:emit(event)
        except (BrokenPipeError,ConnectionResetError):pass
        except (ValueError,KeyError,PermissionError,TypeError):
            try:emit({"type":"error","message":"Invalid or unavailable request"})
            except OSError:pass
        finally:gen.close()

    def do_GET(self):
        if not self.valid_host():
            self.result(403, {"error":"Host rejected"})
            return
        names={"/":("index.html","text/html"),"/app.js":("app.js","text/javascript"),"/style.css":("style.css","text/css")}
        item=names.get(self.path)
        if item is None:
            self.result(404, {"error":"Not found"})
            return
        path=Path(__file__).parent/"web-react"/item[0]
        if not path.is_file():
            self.result(404, {"error":"Build frontend first"})
            return
        self.respond(200,path.read_bytes(),item[1]+"; charset=utf-8")

class ReactServer(LocalServer):
    def __init__(self, app):
        super().__init__(app)
        self.RequestHandlerClass=ReactHandler

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",required=True)
    p.add_argument("--workspace",required=True)
    args=p.parse_args()
    app=Workbench(args.workspace,args.repo)
    if os.getenv("AUTORESEARCH_NATIVE")=="tauri" and os.getenv("AUTORESEARCH_SMOKE")!="1":
        def automatic_backup():
            while True:
                try:app.backups.create(False,True)
                except (ValueError,OSError,sqlite3.Error):pass
                threading.Event().wait(3600)
        threading.Thread(target=automatic_backup,daemon=True,name="local-backups").start()
    with ReactServer(app) as srv:
        print(json.dumps({"port":srv.server_port,"token":app.token}),flush=True)
        srv.serve_forever()
