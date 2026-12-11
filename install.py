"""User-local install; no admin or changes to the running researcher."""
import argparse,hashlib,json,os,pathlib,shutil,subprocess,sys
def main():
 a=argparse.ArgumentParser();a.add_argument("--repo",default=os.environ.get("AUTORESEARCH_REPO",str(pathlib.Path.home()/"AutoResearch")));x=a.parse_args()
 root=pathlib.Path(x.repo).resolve()
 import tkinter,psutil,matplotlib
 exe=pathlib.Path(sys.executable).resolve();pythonw=exe.with_name("pythonw.exe")
 if not pythonw.is_file():raise ValueError("pythonw unavailable")
 src=pathlib.Path(__file__).resolve().parent
 dst=pathlib.Path(os.environ["LOCALAPPDATA"])/"Programs"/"AutoResearch Desktop"
 dst.mkdir(parents=True,exist_ok=True)
 files={}
 for n in ("console.py","console_data.py","workspace.py","provider_chat.py","project_ui.py","paper_store.py","paper_export.py","paper_ui.py","ui_icons.py"):
  b=(src/n).read_bytes();tmp=dst/(n+".tmp");tmp.write_bytes(b);os.replace(tmp,dst/n);files[n]=hashlib.sha256(b).hexdigest()
 launcher=dst/"AutoResearch Desktop.cmd"
 launcher.write_text('@echo off\nstart "" "'+str(pythonw)+'" "'+str(dst/"console.py")+'" --repo "'+str(root)+'"\n',encoding="utf-8")
 menu=pathlib.Path(os.environ["APPDATA"])/"Microsoft"/"Windows"/"Start Menu"/"Programs"
 menu.mkdir(parents=True,exist_ok=True)
 # Use a normal per-user shortcut, no autorun or service registration.
 lnk=menu/"AutoResearch Desktop.lnk"
 env=dict(os.environ,AR_LINK=str(lnk),AR_EXE=str(pythonw),AR_ARGS='"'+str(dst/"console.py")+'" --repo "'+str(root)+'"',AR_CWD=str(dst))
 cmd='$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:AR_LINK);$s.TargetPath=$env:AR_EXE;$s.Arguments=$env:AR_ARGS;$s.WorkingDirectory=$env:AR_CWD;$s.Description="AutoResearch live monitoring console";$s.Save();$q=(New-Object -ComObject WScript.Shell).CreateShortcut($env:AR_LINK);if($q.TargetPath -ne $env:AR_EXE -or $q.Arguments -ne $env:AR_ARGS){throw "Shortcut mismatch"}'
 r=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",cmd],env=env,capture_output=True,text=True,timeout=15)
 if r.returncode or not lnk.is_file():raise RuntimeError("Start menu shortcut creation failed: "+r.stderr[:300])
 smoke=subprocess.run([str(exe),str(dst/"console.py"),"--repo",str(root),"--smoke"],capture_output=True,text=True,timeout=15)
 if smoke.returncode:raise RuntimeError("Installed UI smoke failed: "+smoke.stderr[:300])
 receipt={"installed":True,"location":str(dst),"shortcut":str(lnk),"launcher":str(launcher),"repo":str(root),"python":str(pythonw),"source_hashes":files,"smoke":json.loads(smoke.stdout),"monitor_read_only":True,"auto_start":False}
 (dst/"installation.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
 print(json.dumps(receipt,indent=2))
if __name__=="__main__":main()
