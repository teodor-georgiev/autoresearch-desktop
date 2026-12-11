"""Opt-in bounded code execution in a configured, pre-pulled container, never on host."""
import os,re,shutil,subprocess,threading,time,uuid,json
from pathlib import Path
from research_ide import digest
class SandboxRunner:
 def __init__(self,ws,ide):
  self.ws=ws;self.ide=ide;self.lock=threading.Lock()
  with ws.db() as c:c.executescript("""CREATE TABLE IF NOT EXISTS code_runs(id TEXT PRIMARY KEY,project TEXT,artifact TEXT,revision TEXT,state TEXT,receipt TEXT,created REAL,FOREIGN KEY(project) REFERENCES projects(id));""")
 def status(self):
  image=os.environ.get("AUTORESEARCH_SANDBOX_IMAGE","")
  docker=shutil.which("docker")
  return {"configured":bool(docker and re.fullmatch(r"[a-z0-9][a-z0-9./:_-]*@sha256:[a-f0-9]{64}",image)),"docker_cli":bool(docker),"image":image if re.fullmatch(r"[a-z0-9][a-z0-9./:_-]*@sha256:[a-f0-9]{64}",image) else None,"daemon_verified":False}
 def list(self,p):
  with self.ws.db() as c:
   self.ws.require(c,p);return [{**dict(r),"receipt":json.loads(r["receipt"])} for r in c.execute("SELECT * FROM code_runs WHERE project=? ORDER BY created DESC LIMIT 50",(p,))]
 def run(self,p,a,rev,confirmed):
  if confirmed is not True:raise PermissionError("Confirm isolated execution of the saved code revision")
  data=self.ide.read(p,a,rev)
  if data["artifact"]["kind"]!="code" or not data["artifact"]["name"].endswith(".py"):raise ValueError("Select a saved Python code artifact")
  body=data["revision"]["body"].encode()
  if digest(body)!=data["revision"]["sha256"]:raise ValueError("Revision integrity check failed")
  status=self.status()
  if not status["configured"]:raise ValueError("Container runner not configured. Install Docker and set AUTORESEARCH_SANDBOX_IMAGE to a trusted pre-pulled Python image pinned by digest.")
  docker=shutil.which("docker");image=status["image"]
  if not self.lock.acquire(False):raise ValueError("Another sandbox run is active")
  try:
   rid=uuid.uuid4().hex;name="autoresearch-"+rid;started=time.monotonic()
   with self.ws.db() as c:
    self.ws.require(c,p);c.execute("BEGIN IMMEDIATE")
    if c.execute("SELECT 1 FROM code_runs WHERE state IN ('running','unreconciled') LIMIT 1").fetchone():raise ValueError("Unreconciled sandbox run; no duplicate execution")
    c.execute("INSERT INTO code_runs VALUES(?,?,?,?,?,?,?)",(rid,p,a,data["revision"]["id"],"running",json.dumps({"container":name,"image":image}),time.time()))
   # No mounts, no credentials, no network, no host execution, no image pull.
   args=[docker,"run","--rm","--interactive","--name",name,"--pull","never","--network","none","--read-only","--cap-drop","ALL","--security-opt","no-new-privileges","--user","65534:65534","--memory","1g","--memory-swap","1g","--cpus","1","--pids-limit","64","--tmpfs","/tmp:rw,noexec,nosuid,size=64m","--entrypoint","python",image,"-I","-B","-"]
   out=bytearray();state="failed";code=None;reason="";proc=None;reader=None
   def drain():
    while True:
     chunk=proc.stdout.read(4096)
     if not chunk:break
     out.extend(chunk)
     if len(out)>65536:del out[:-65536]
   def feed():
    try:proc.stdin.write(body);proc.stdin.close()
    except (OSError,ValueError):pass
   try:
    proc=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    reader=threading.Thread(target=drain,daemon=True);reader.start()
    writer=threading.Thread(target=feed,daemon=True);writer.start()
    code=proc.wait(timeout=45);state="completed" if code==0 else "failed"
   except subprocess.TimeoutExpired:
    reason="Time limit";state="timeout"
   except OSError:reason="Container launch failed"
   finally:
    if proc and proc.poll() is None:proc.kill();proc.wait()
    if reader:reader.join(2)
    # A CLI timeout can leave a container alive. Remove only this generated name.
    cleanup=False
    try:
     r=subprocess.run([docker,"rm","-f",name],capture_output=True,timeout=10)
     cleanup=r.returncode==0 or b"No such container" in r.stderr
    except (OSError,subprocess.TimeoutExpired):pass
    if not cleanup:state="unreconciled"
   receipt={"exit_code":code,"state":state,"runtime_seconds":round(time.monotonic()-started,3),"output_tail":out.decode("utf-8",errors="replace"),"reason":reason,"container":name,"image":image,"code_sha256":digest(body),"cleanup_verified":cleanup}
   with self.ws.db() as c:c.execute("UPDATE code_runs SET state=?,receipt=? WHERE id=? AND project=?",(state,json.dumps(receipt),rid,p))
   return {"id":rid,**receipt}
  finally:self.lock.release()
