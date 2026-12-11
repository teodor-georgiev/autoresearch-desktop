"""Matched startup measurements with no system Python on PATH; synthetic workspaces."""
import os,subprocess,sys,time,json,tempfile,statistics
from pathlib import Path
roots=[Path(x).resolve() for x in sys.argv[1:]]
results={str(x.name):[] for x in roots}
for _ in range(5):
 for root in roots:
  with tempfile.TemporaryDirectory() as d:
   env=dict(os.environ);env.pop("AUTORESEARCH_PYTHON",None)
   env.update(AUTORESEARCH_SMOKE="1",AUTORESEARCH_WORKSPACE=d,AUTORESEARCH_REPO=str(Path(d)/"engine"),AUTORESEARCH_SMOKE_RECEIPT=str(Path(d)/"receipt.json"),Path=os.pathsep.join([str(Path(os.environ["SystemRoot"])/"System32"),os.environ["SystemRoot"]]))
   exe=root/"win-unpacked/AutoResearch Workbench.exe"
   start=time.perf_counter();p=subprocess.Popen([str(exe)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
   try:
    while not Path(env["AUTORESEARCH_SMOKE_RECEIPT"]).exists():
     if p.poll() is not None:raise RuntimeError("App exited without ready receipt")
     if time.perf_counter()-start>40:raise TimeoutError("Startup")
     time.sleep(.025)
    ms=(time.perf_counter()-start)*1000
    data=json.loads(Path(env["AUTORESEARCH_SMOKE_RECEIPT"]).read_text())
    assert data["ready"] and data["bundled"] and data["packaged"]
    assert p.wait(timeout=15)==0
    results[root.name].append(round(ms,2))
   finally:
    if p.poll() is None:p.kill();p.wait()
out={k:{"runs_ms":v,"median_ms":statistics.median(v)} for k,v in results.items()}
Path("startup-comparison.json").write_text(json.dumps(out,indent=2));print(json.dumps(out))
