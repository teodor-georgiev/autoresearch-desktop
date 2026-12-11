"""Stage the same trimmed standalone runtime and backend as Electron, without Chromium."""
import shutil,fnmatch,json,hashlib,os
from pathlib import Path
root=Path(__file__).resolve().parent
stage=root/"src-tauri/stage"
if stage.exists():raise SystemExit("stage already exists; use a clean staging directory")
runtime=root/"bundled-runtime"
if os.name=="nt" and not (runtime/"python.exe").is_file():raise SystemExit("Run prepare-runtime.ps1 first")
# Keep equivalent filters to electron-builder.yml; do not strip scientific dependencies.
excluded=["include/**","libs/**","tcl/**","Scripts/**","Lib/idlelib/**","Lib/tkinter/**","Lib/turtledemo/**","Lib/ensurepip/**","Lib/venv/**","Lib/site-packages/pip/**","Lib/site-packages/bin/**","DLLs/tcl86t.dll","DLLs/tk86t.dll","DLLs/_tkinter.pyd","DLLs/_test*.pyd","DLLs/_ctypes_test.pyd"]
def skip(rel):
 s=rel.as_posix()
 return any(k in rel.parts for k in ("__pycache__","tests","test")) or s.endswith(".pyc") or any(fnmatch.fnmatch(s,pat) for pat in excluded)
for p in runtime.rglob("*") if os.name=="nt" else []:
 if p.is_file() and not skip(p.relative_to(runtime)):
  out=stage/"runtime"/p.relative_to(runtime);out.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,out)
names="desktop_bridge.py workbench_server.py workbench_api.py workspace.py console_data.py paper_store.py paper_export.py word_export.py academic_suite.py literature_agent.py scientific_review.py evidence_retrieval.py provider_chat.py provider_stream.py connections.py discovery.py updates.py task_control.py research_archive.py research_live.py research_ide.py thesis_context.py thesis_retrieval.py thesis_scan.py ide_agent.py sandbox_runner.py pdf_page.py pdf_preview.py kaggle_intake.py kaggle_worker.py native_batch.py requirements.txt".split()
(stage/"backend").mkdir(parents=True,exist_ok=True)
for name in names:shutil.copy2(root/name,stage/"backend"/name)
(stage/"backend/app-version.json").write_text(json.dumps({"version":json.loads((root/"src-tauri/tauri.conf.json").read_text(encoding="utf-8-sig"))["version"]}),encoding="utf-8")
shutil.copytree(root/"web-react",stage/"backend/web-react")
if os.name=="nt":assert (stage/"runtime/LICENSE.txt").exists()
else:
 (stage/"runtime").mkdir(exist_ok=True);(stage/"runtime/README.txt").write_text("Unix: run prepare-unix-runtime.sh; Python is user-local, not bundled.\n")
files=[p for p in stage.rglob("*") if p.is_file()]
print(json.dumps({"stage_bytes":sum(p.stat().st_size for p in files),"files":len(files),"kaggle_cli_bundled":False,"chromium_bundled":False}))
