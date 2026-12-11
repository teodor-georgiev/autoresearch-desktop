"""Explicit external connections. Never read or expose CLI credentials or browser cookies."""
import os,shutil,subprocess,webbrowser,re,json
from urllib.parse import quote
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
TOOLS={
 "codex":{"label":"Codex CLI","exe":"codex","status":["login","status"],"login":["login"],"docs":"https://developers.openai.com/codex/cli/"},
 "claude":{"label":"Claude Code","exe":"claude","status":["auth","status"],"login":["auth","login"],"docs":"https://code.claude.com/docs/en/overview"},
 "opencode":{"label":"OpenCode CLI","exe":"opencode","status":["--version"],"login":["auth","login"],"docs":"https://opencode.ai/docs/"},
 "github":{"label":"GitHub CLI","exe":"gh","status":["auth","status","--hostname","github.com"],"login":["auth","login","--hostname","github.com","--web"],"docs":"https://cli.github.com/manual/gh_auth_login"}
}
LINKS={
 "chatgpt_setup":"https://developers.openai.com/siwc/quickstart",
 "claude_console":"https://platform.claude.com/",
 "codex_docs":TOOLS["codex"]["docs"],"claude_docs":TOOLS["claude"]["docs"],"github_docs":TOOLS["github"]["docs"],"opencode_docs":TOOLS["opencode"]["docs"],"openrouter_keys":"https://openrouter.ai/keys","openrouter_models":"https://openrouter.ai/models",
 "bielefeld_catalogue":"https://www.uni-bielefeld.de/ub/search/",
 "bielefeld_databases":"https://www.uni-bielefeld.de/ub/search/databases/",
 "bielefeld_login":"https://www.uni-bielefeld.de/ub/library/help/login/",
 "bielefeld_vpn":"https://www.uni-bielefeld.de/einrichtungen/bits/services/infra/vpn/",
 "jupyter_docs":"https://jupyterlab.readthedocs.io/en/stable/getting_started/installation.html",
 "hf_docs":"https://huggingface.co/docs/hub/",
 "vllm_docs":"https://docs.vllm.ai/en/stable/",
 "ror":"https://ror.org/search",
 "base":"https://www.base-search.net/"
}
def executable(tool):
 if tool not in TOOLS:raise ValueError("Unknown CLI")
 name=TOOLS[tool]["exe"]
 # On Windows only native executables: no shell or .cmd expansion.
 found=shutil.which(name+".exe" if os.name=="nt" else name)
 return str(Path(found).resolve()) if found else None
def check(tool):
 exe=executable(tool)
 if not exe:return {"id":tool,"label":TOOLS[tool]["label"],"state":"not_installed","installed":False}
 try:
  r=subprocess.run([exe,*TOOLS[tool]["status"]],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=8,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
  state=("installed_unverified" if tool=="opencode" else "status_ok") if r.returncode==0 else "not_verified"
 except (OSError,subprocess.TimeoutExpired):state="not_verified"
 return {"id":tool,"label":TOOLS[tool]["label"],"state":state,"installed":True,"launch_supported":os.name=="nt"}
def status():
 with ThreadPoolExecutor(max_workers=4) as pool:return list(pool.map(check,TOOLS))
def launch_login(tool,confirmed):
 if confirmed is not True:raise PermissionError("Confirm opening the official CLI login")
 exe=executable(tool)
 if not exe:raise ValueError("Install the official native CLI first")
 if os.name!="nt":raise ValueError("Run the official login command in your terminal")
 # User completes the provider's own flow in a separate console. No output captured.
 subprocess.Popen([exe,*TOOLS[tool]["login"]],creationflags=subprocess.CREATE_NEW_CONSOLE,close_fds=True)
 return {"launched":True,"authenticated":False}
def launch_native(ws,project,tool,confirmed):
 if confirmed is not True:raise PermissionError("Confirm opening an external coding terminal")
 if tool not in ("codex","claude","opencode"):raise ValueError("Unsupported coding terminal")
 exe=executable(tool)
 if not exe:raise ValueError("Install the official native CLI first")
 if os.name!="nt":raise ValueError("Open the official CLI in your terminal")
 with ws.db() as c:ws.require(c,project)
 if not isinstance(project,str) or not re.fullmatch("[a-f0-9]{32}",project):raise ValueError("Invalid project identifier")
 cwd=ws.root/"cli-workspaces"/project
 cwd.mkdir(parents=True,exist_ok=True)
 subprocess.Popen([exe],cwd=str(cwd),creationflags=subprocess.CREATE_NEW_CONSOLE,close_fds=True)
 return {"launched":True,"mode":"external_terminal","workspace":str(cwd)}
def open_link(key,confirmed,doi=None):
 if confirmed is not True:raise PermissionError("Confirm opening external website")
 if key=="doi":
  if not isinstance(doi,str) or not re.fullmatch(r"10\.\d{4,9}/[a-zA-Z0-9._;()/:-]{1,250}",doi):raise ValueError("Enter a DOI identifier")
  url="https://doi.org/"+quote(doi,safe="/")
 else:
  if key not in LINKS:raise ValueError("Unknown connection link")
  url=LINKS[key]
 if not webbrowser.open(url,new=2):raise RuntimeError("System browser did not accept the URL")
 return {"opened":True,"authentication":"not_verified"}
def github_read(endpoint,limit):
 """Only fixed read endpoints built by the repository importer. No tokens returned."""
 if not isinstance(endpoint,str) or not re.fullmatch(r"repos/[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+(?:/contents/[a-zA-Z0-9_.%/ -]+\?ref=[a-f0-9]{40})?",endpoint):raise ValueError("Unsupported GitHub read endpoint")
 exe=executable("github")
 if not exe:raise ValueError("GitHub CLI not installed")
 try:
  r=subprocess.run([exe,"api","--hostname","github.com","--method","GET",endpoint],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=25,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
 except (OSError,subprocess.TimeoutExpired):raise RuntimeError("GitHub CLI read unavailable") from None
 if r.returncode:raise RuntimeError("GitHub CLI read failed; check official login and repository permission")
 if len(r.stdout)>limit:raise ValueError("GitHub response exceeds limit")
 return json.loads(r.stdout)

def notebook_status():
 exe=shutil.which("jupyter-lab.exe" if os.name=="nt" else "jupyter-lab")
 return {"installed":bool(exe),"launch_supported":os.name=="nt"}
def notebook_directory(ws,project):
 if not isinstance(project,str) or not re.fullmatch("[a-f0-9]{32}",project):raise ValueError("Invalid project identifier")
 with ws.db() as c:ws.require(c,project)
 root=ws.root.resolve()
 cwd=root/"notebooks"/project
 cwd.mkdir(parents=True,exist_ok=True)
 if cwd.resolve()!=cwd:raise ValueError("Notebook directory cannot be redirected")
 return cwd
def notebook_create(ws,project,name):
 if not isinstance(name,str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9 _-]{0,79}",name):raise ValueError("Enter a notebook name (letters, numbers, spaces, underscores or dashes)")
 cwd=notebook_directory(ws,project)
 path=cwd/(name+".ipynb")
 notebook={"cells":[],"metadata":{"kernelspec":{"display_name":"Python 3","language":"python","name":"python3"}},"nbformat":4,"nbformat_minor":5}
 with path.open("x",encoding="utf-8") as f:json.dump(notebook,f,indent=2)
 return {"name":path.name,"created":True}
def notebook_launch(ws,project,confirmed):
 if confirmed is not True:raise PermissionError("Confirm launching JupyterLab")
 if os.name!="nt":raise ValueError("Run JupyterLab from the project notebook directory in your terminal")
 exe=shutil.which("jupyter-lab.exe")
 if not exe:raise ValueError("Install JupyterLab in your Python environment and add its Scripts directory to PATH")
 cwd=notebook_directory(ws,project)
 subprocess.Popen([str(Path(exe).resolve()),"--ip=127.0.0.1","--ServerApp.root_dir="+str(cwd)],cwd=str(cwd),creationflags=subprocess.CREATE_NEW_CONSOLE,close_fds=True)
 return {"launched":True,"ready":False}
def vllm_models(session_key=None):
 from provider_chat import vllm_base,provider_opener,provider_key
 import urllib.request
 key=provider_key("vLLM",session_key)
 headers={"Accept":"application/json"}
 if key:headers["Authorization"]="Bearer "+key
 with provider_opener("vLLM").open(urllib.request.Request(vllm_base()+"/models",headers=headers),timeout=5) as r:data=r.read(1024*1024+1)
 if len(data)>1024*1024:raise ValueError("Model list too large")
 raw=json.loads(data)
 return {"models":[x["id"] for x in raw.get("data",[])[:100] if isinstance(x,dict) and isinstance(x.get("id"),str) and re.fullmatch(r"[a-zA-Z0-9._:/-]{1,120}",x["id"])],"endpoint":vllm_base()}
