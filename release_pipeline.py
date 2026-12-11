"""Promote only exact-commit, native-startup-tested release artifacts."""
import hashlib,json,os,platform,re,shutil,subprocess,sys,time
from pathlib import Path
REPO="teodor-georgiev/autoresearch-desktop"
ROOT=Path(__file__).resolve().parent
def sha256(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
 return h.hexdigest()
def ver():
 return json.loads((ROOT/"src-tauri/tauri.conf.json").read_text(encoding="utf-8-sig"))["version"]
def gh(*args,json_result=False):
 r=subprocess.run(["gh",*args,"--repo",REPO],capture_output=True,text=True,check=True)
 return json.loads(r.stdout) if json_result else r.stdout.strip()
def receipt():
 system={"Darwin":"macos","Linux":"linux"}[platform.system()]
 arch={"x86_64":"x64","aarch64":"arm64","arm64":"arm64"}[platform.machine().lower()]
 root=ROOT/"src-tauri/target/release/bundle"
 ext="deb" if system=="linux" else "dmg"
 packages=list(root.rglob("*."+ext))
 if len(packages)!=1:raise ValueError("Expected exactly one platform package")
 p=packages[0]
 if ver() not in p.name:raise ValueError("Native package version mismatch")
 proof=json.loads((Path(os.environ["RUNNER_TEMP"])/"workspace/receipt.json").read_text())
 if proof.get("ready") is not True or proof.get("shell")!="tauri":raise ValueError("Missing native startup proof")
 result={"commit":os.environ["GITHUB_SHA"],"version":ver(),"platform":system,"arch":arch,"filename":p.name,"sha256":sha256(p),"bytes":p.stat().st_size,"receipt":proof}
 (ROOT/"unix-build-receipt.json").write_text(json.dumps(result,indent=2))
 print(json.dumps(result))
def collect(folder,system,commit,version,out):
 folder=Path(folder);out=Path(out)
 if system=="windows":
  proof=json.loads((folder/"tauri-build-receipt.json").read_text(encoding="utf-8-sig"))
  ext="exe";arch="x64";n=proof["installer_bytes"]
  if proof["receipt"].get("bundled") is not True:raise ValueError("Windows runtime not bundled")
 else:
  proof=json.loads((folder/"unix-build-receipt.json").read_text(encoding="utf-8-sig"))
  ext="deb" if system=="linux" else "dmg";arch=proof["arch"];n=proof["bytes"]
  if proof["platform"]!=system or proof["version"]!=version or arch not in ("x64","arm64"):raise ValueError("Platform/version mismatch")
 if proof["commit"]!=commit or proof["receipt"].get("ready") is not True or proof["receipt"].get("shell")!="tauri":raise ValueError("Unverified commit or startup")
 packages=list(folder.rglob("*."+ext))
 if len(packages)!=1:raise ValueError("Ambiguous native package")
 p=packages[0]
 if version not in p.name or p.stat().st_size!=n or sha256(p)!=proof["sha256"].lower():raise ValueError("Package checksum or version mismatch")
 if system!="windows" and p.name!=proof["filename"]:raise ValueError("Package identity mismatch")
 out.mkdir(parents=True,exist_ok=True)
 dest=out/f"AutoResearch-{version}-{system}-{arch}.{ext}"
 shutil.copy2(p,dest)
 (out/f"{system}-build-receipt.json").write_text(json.dumps(proof,indent=2))
 return dest
def select_release_run(runs,commit,ref):
 return next((r for r in runs if r["headSha"]==commit and r.get("headBranch")==ref),None)
def find_run(workflow,commit):
 runs=gh("run","list","--workflow",workflow,"--commit",commit,"--event","push","--limit","30","--json","databaseId,headSha,headBranch,status,conclusion",json_result=True)
 return select_release_run(runs,commit,"release/v"+ver())
def publish():
 commit=os.environ["GITHUB_SHA"];version=ver();tag="v"+version
 request=json.loads((ROOT/"release-request.json").read_text())
 if request!={"version":version} or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+",version) or not re.fullmatch(r"[a-f0-9]{40}",commit):raise ValueError("Invalid explicit release request")
 if os.environ.get("GITHUB_REPOSITORY")!=REPO or os.environ.get("GITHUB_REF")!="refs/tags/release/"+tag:raise ValueError("Wrong release repository/branch")
 deadline=time.monotonic()+42*60
 while True:
  w=find_run("tauri-windows.yml",commit);u=find_run("tauri-unix.yml",commit)
  if w and u and w["status"]==u["status"]=="completed":break
  if time.monotonic()>deadline:raise TimeoutError("Native candidate builds did not finish")
  print("Awaiting exact-commit builds",w and w["status"],u and u["status"],flush=True);time.sleep(20)
 if w["conclusion"]!="success":raise RuntimeError("Windows native check failed; keep previous release")
 jobs=gh("run","view",str(u["databaseId"]),"--json","jobs",json_result=True)["jobs"]
 success={j["name"] for j in jobs if j["conclusion"]=="success"}
 if not any("ubuntu-24.04" in n for n in success):raise RuntimeError("Linux native check failed; keep previous release")
 out=ROOT/"release-output";out.mkdir(exist_ok=False)
 download=ROOT/"release-input";download.mkdir(exist_ok=False)
 platforms=[("windows",w,"autoresearch-tauri-windows"),("linux",u,"autoresearch-ubuntu-24.04")]
 if any("macos-15" in n for n in success):platforms.append(("macos",u,"autoresearch-macos-15"))
 for system,run,name in platforms:
  folder=download/system
  gh("run","download",str(run["databaseId"]),"--name",name,"--dir",str(folder))
  collect(folder,system,commit,version,out)
  if system=="linux":
   for f in ("prepare-unix-runtime.sh","runtime-requirements.txt"):
    src=folder/f
    if sha256(src)!=sha256(ROOT/f):raise ValueError("Runtime setup source mismatch")
    shutil.copy2(src,out/f)
 files=list(out.iterdir())
 (out/"SHA256SUMS.txt").write_text("".join(f"{sha256(p)}  {p.name}\n" for p in sorted(files)),encoding="ascii")
 notes=f"Verified source commit {commit}. Includes Settings, update discovery, OpenRouter and OpenCode. Windows and Linux native checks passed. "
 notes+=("macOS native check passed. " if len(platforms)==3 else "macOS omitted: native check did not pass. ")
 notes+="Unix requires Python 3.12 and the provided setup script. Packages are not publisher-signed; no automatic installation. SHA-256 checksums and startup receipts included."
 # Publish from a draft only after remote asset verification; never replace an existing release.
 releases=gh("release","list","--limit","100","--json","tagName,isDraft",json_result=True)
 if any(r["tagName"]==tag for r in releases):raise ValueError("Release already exists; refusing overwrite")
 gh("release","create",tag,"--target",commit,"--draft","--title",f"AutoResearch Workbench {version}","--notes",notes)
 gh("release","upload",tag,*map(str,out.iterdir()))
 rid=gh("release","view",tag,"--json","databaseId",json_result=True)["databaseId"]
 raw=json.loads(subprocess.check_output(["gh","api",f"repos/{REPO}/releases/{rid}"],text=True))
 for p in out.iterdir():
  assets=[a for a in raw["assets"] if a["name"]==p.name]
  if len(assets)!=1 or assets[0]["size"]!=p.stat().st_size or assets[0]["digest"]!="sha256:"+sha256(p):raise ValueError("Remote asset verification failed")
 print(gh("release","edit",tag,"--draft=false","--latest"),flush=True)
 print(gh("release","view",tag,"--json","url,isDraft,isPrerelease,tagName"),flush=True)
if __name__=="__main__":
 if sys.argv[1:]==["receipt"]:receipt()
 elif sys.argv[1:]==["publish"]:publish()
 else:raise SystemExit("Expected receipt or publish")
