"""Electron-only loopback server. Existing API and workspace remain unchanged."""
import argparse, json, os
from pathlib import Path
from workbench_api import Workbench
from workbench_server import LocalServer, Handler

class ReactHandler(Handler):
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
    with ReactServer(app) as srv:
        print(json.dumps({"port":srv.server_port,"token":app.token}),flush=True)
        srv.serve_forever()
