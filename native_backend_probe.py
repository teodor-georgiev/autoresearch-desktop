"""Check the real packaged backend handshake without revealing the session token."""
import json,os,queue,subprocess,sys,threading,tempfile
from pathlib import Path
def probe(python,backend,timeout=90):
 with tempfile.TemporaryDirectory() as d:
  env=dict(os.environ);env.pop("PYTHONHOME",None);env.pop("PYTHONPATH",None)
  env.update(PYTHONNOUSERSITE="1",PYTHONDONTWRITEBYTECODE="1",MPLBACKEND="Agg")
  p=subprocess.Popen([str(python),"-u",str(backend),"--repo",str(Path(d)/"engine"),"--workspace",str(Path(d)/"workspace")],env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=None,text=True)
  q=queue.Queue()
  threading.Thread(target=lambda:q.put(p.stdout.readline()),daemon=True).start()
  try:
   try:line=q.get(timeout=timeout)
   except queue.Empty:raise RuntimeError("Packaged backend handshake timed out") from None
   h=json.loads(line)
   if type(h.get("port")) is not int or not 1<=h["port"]<=65535 or not isinstance(h.get("token"),str) or not 40<=len(h["token"])<=60:raise ValueError("Invalid handshake")
   print("Packaged backend handshake verified",flush=True)
  finally:
   p.terminate()
   try:p.wait(timeout=5)
   except subprocess.TimeoutExpired:p.kill();p.wait()
   p.stdout.close()
if __name__=="__main__":
 if len(sys.argv)!=3:raise SystemExit("Expected Python executable and backend path")
 probe(Path(sys.argv[1]),Path(sys.argv[2]))
