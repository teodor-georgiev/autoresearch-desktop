"""Public release checking and integrity-checked staging; never executes a package."""
import hashlib,json,os,platform,re,shutil,subprocess,tempfile,threading,time,urllib.request,urllib.error,urllib.parse,webbrowser
from pathlib import Path
from provider_chat import NoRedirect
REPO="teodor-georgiev/autoresearch-desktop"
API="https://api.github.com/repos/"+REPO+"/releases/latest"
RELEASES="https://github.com/"+REPO+"/releases"
CAP=350*1024*1024
INTERVAL=86400
def version(s):
 if not isinstance(s,str) or not re.fullmatch(r"v?(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})",s):raise ValueError("Invalid stable version")
 return tuple(map(int,s.lstrip("v").split(".")))
def app_version():
 raw=os.getenv("AUTORESEARCH_APP_VERSION")
 if not raw:
  for f in (Path(__file__).with_name("app-version.json"),Path(__file__).parent/"src-tauri/tauri.conf.json"):
   if f.is_file():raw=json.loads(f.read_text(encoding="utf-8-sig"))["version"];break
 raw=raw or "0.1.0"
 version(raw);return raw
def target():
 machine=platform.machine().lower()
 arch="x64" if machine in ("amd64","x86_64") else "arm64" if machine in ("arm64","aarch64") else "unsupported"
 return {"Windows":"windows","Darwin":"macos","Linux":"linux"}.get(platform.system(),"unsupported"),arch
def release_data():
 req=urllib.request.Request(API,headers={"User-Agent":"AutoResearch-Workbench","Accept":"application/vnd.github+json"})
 try:
  with urllib.request.build_opener(NoRedirect()).open(req,timeout=12) as r:
   b=r.read(1024*1024+1)
 except urllib.error.HTTPError as e:
  if e.code==404:return None
  raise
 if len(b)>1024*1024:raise ValueError("Release metadata too large")
 return json.loads(b)
def parse_release(raw,current,system,arch):
 if raw is None:return {"state":"no_release","latest":None,"asset":None}
 if not isinstance(raw,dict) or raw.get("draft") is not False or raw.get("prerelease") is not False:raise ValueError("Not a stable release")
 tag=raw.get("tag_name");latest=version(tag)
 if latest<=version(current):return {"state":"current","latest":tag,"asset":None}
 # Explicit release asset naming convention, exact platform and architecture.
 ext={"windows":"exe","macos":"dmg","linux":"deb"}.get(system)
 name=f"AutoResearch-{tag.lstrip('v')}-{system}-{arch}.{ext}"
 asset=None
 if ext and arch in ("x64","arm64"):
  for a in raw.get("assets",[]):
   if a.get("name")!=name:continue
   url=RELEASES+"/download/"+tag+"/"+name
   size=a.get("size");digest=a.get("digest")
   if a.get("browser_download_url")==url and type(size) is int and 0<size<=CAP and isinstance(digest,str) and re.fullmatch("sha256:[0-9a-f]{64}",digest):
    asset={"name":name,"url":url,"size":size,"sha256":digest[7:]}
   break
 if asset:
  name=asset["name"]+".sig"
  for a in raw.get("assets",[]):
   if a.get("name")!=name:continue
   url=RELEASES+"/download/"+tag+"/"+name
   size=a.get("size");digest=a.get("digest")
   if a.get("browser_download_url")==url and type(size) is int and 0<size<=16384 and isinstance(digest,str) and re.fullmatch("sha256:[0-9a-f]{64}",digest):
    asset["signature"]={"name":name,"url":url,"size":size,"sha256":digest[7:]}
   break
 return {"state":"available","latest":tag,"asset":asset}
class AssetRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  u=urllib.parse.urlsplit(newurl)
  if u.scheme!="https" or u.hostname not in ("release-assets.githubusercontent.com","objects.githubusercontent.com") or u.username or u.password or u.port not in (None,443):raise ValueError("Untrusted release redirect")
  return super().redirect_request(req,fp,code,msg,headers,newurl)
def stage_asset(asset,root,verify=None):
 root.mkdir(parents=True,exist_ok=True)
 if shutil.disk_usage(root).free<asset["size"]+64*1024*1024:raise ValueError("Not enough disk space for update")
 fd,tmp=tempfile.mkstemp(prefix=".update-",dir=root)
 dest=root/asset["name"];digest=hashlib.sha256();count=0;started=time.monotonic()
 try:
  with os.fdopen(fd,"wb") as out:
   req=urllib.request.Request(asset["url"],headers={"User-Agent":"AutoResearch-Workbench"})
   with urllib.request.build_opener(AssetRedirect()).open(req,timeout=20) as r:
    while True:
     chunk=r.read(256*1024)
     if not chunk:break
     count+=len(chunk)
     if count>asset["size"] or time.monotonic()-started>180:raise ValueError("Update download exceeded limits")
     digest.update(chunk);out.write(chunk)
   if count!=asset["size"] or digest.hexdigest()!=asset["sha256"]:raise ValueError("Update integrity check failed")
   out.flush();os.fsync(out.fileno())
  if verify:verify(Path(tmp))
  os.replace(tmp,dest)
  return str(dest)
 finally:
  if os.path.exists(tmp):os.unlink(tmp)
def stage_signed_asset(asset,root,verifier,release_version):
 signature=asset.get("signature")
 if not signature:raise ValueError("A signed update is required; release signature is missing")
 root.mkdir(parents=True,exist_ok=True)
 with tempfile.TemporaryDirectory(prefix=".signature-",dir=root) as d:
  sig=stage_asset(signature,Path(d))
  def verify(path):
   try:
    r=subprocess.run([str(verifier),"--verify-update",sig,str(path),release_version.lstrip("v")],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=60,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
   except (OSError,subprocess.TimeoutExpired):raise ValueError("Native signature verifier unavailable") from None
   if r.returncode:raise ValueError("Update signature or signed version rejected")
  return stage_asset(asset,root,verify)
class Updates:
 def __init__(self,ws):
  self.ws=ws;self.lock=threading.Lock();self.current=app_version();self.system,self.arch=target()
  self.verifier=os.getenv("AUTORESEARCH_UPDATER_VERIFIER") if os.getenv("AUTORESEARCH_NATIVE")=="tauri" else None
  with ws.db() as c:c.execute("CREATE TABLE IF NOT EXISTS update_preferences(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
 def read(self,key,default):
  with self.ws.db() as c:r=c.execute("SELECT value FROM update_preferences WHERE key=?",(key,)).fetchone()
  return json.loads(r[0]) if r else default
 def write(self,key,value):
  with self.ws.db() as c:c.execute("INSERT INTO update_preferences VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(key,json.dumps(value)))
 def status(self):
  r=self.read("check",{"state":"not_checked","checked":None,"latest":None,"asset":None})
  if r.get("current")!=self.current:r={"state":"not_checked","checked":None,"latest":None,"asset":None}
  if self.verifier and r.get("state")=="available" and not (r.get("asset") or {}).get("signature"):r={**r,"state":"signature_missing"}
  return {**r,"signature_policy":"required" if self.verifier else "checksum_only","current":self.current,"platform":self.system,"arch":self.arch,"automatic":self.read("automatic",True),"native":os.getenv("AUTORESEARCH_NATIVE")=="tauri","installation":"manual_only","staged":self.read("staged",None)}
 def configure(self,enabled):
  if type(enabled) is not bool:raise ValueError("Invalid update preference")
  self.write("automatic",enabled);return self.status()
 def check(self,automatic=False):
  if type(automatic) is not bool:raise ValueError("Invalid check mode")
  with self.lock:
   s=self.status()
   if automatic and (not s["native"] or not s["automatic"] or (s["checked"] and time.time()-s["checked"]<INTERVAL)):return s
   try:r=parse_release(release_data(),self.current,self.system,self.arch)
   except (OSError,ValueError,TypeError,KeyError,AttributeError):r={"state":"check_failed","latest":None,"asset":None}
   r.update(current=self.current,checked=time.time())
   self.write("check",r);return self.status()
 def download(self,confirmed,expected_version,expected_sha256):
  if confirmed is not True:raise PermissionError("Confirm download of the selected release")
  with self.lock:
   # Always refresh trusted metadata before staging; no arbitrary URL or path accepted.
   r=parse_release(release_data(),self.current,self.system,self.arch)
   if r["state"]!="available" or not r["asset"]:raise ValueError("No compatible integrity-checked release package")
   if r["latest"]!=expected_version or r["asset"]["sha256"]!=expected_sha256:raise ValueError("Release changed; check again before downloading")
   path=stage_signed_asset(r["asset"],self.ws.root/"updates",self.verifier,r["latest"]) if self.verifier else stage_asset(r["asset"],self.ws.root/"updates")
   receipt={"version":r["latest"],"path":path,"sha256":r["asset"]["sha256"],"bytes":r["asset"]["size"],"publisher_signature_verified":False,"updater_signature_verified":bool(self.verifier)}
   self.write("staged",receipt);return self.status()
 def open_releases(self,confirmed):
  if confirmed is not True:raise PermissionError("Confirm opening release page")
  if not webbrowser.open(RELEASES,new=2):raise RuntimeError("Browser launch failed")
  return {"opened":True}
