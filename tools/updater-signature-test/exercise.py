"""Disposable fixture-only Tauri signing compatibility test. Never uses production keys."""
import os,subprocess,sys,tempfile,shutil,base64
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def run(args,env=None):
 return subprocess.run([str(a) for a in args],env=env,capture_output=True,timeout=120)
def require(args,env=None):
 r=run(args,env)
 if r.returncode:raise RuntimeError(f"Command failed: {args[0]} ({r.returncode})")
def main():
 env={k:v for k,v in os.environ.items() if not k.startswith("TAURI_SIGNING_")}
 npx=shutil.which("npx.cmd" if os.name=="nt" else "npx")
 cargo=shutil.which("cargo")
 if not npx or not cargo:raise RuntimeError("Node and Cargo required")
 # Temporary keys only; signer stdout/stderr suppressed to avoid key material in logs.
 with tempfile.TemporaryDirectory(prefix="ar-signature-fixture-") as d:
  root=Path(d);key=root/"fixture.key";other=root/"other.key";payload=root/"fixture.bin"
  payload.write_bytes(b"AutoResearch disposable signing test payload" * 32768) # exercises multiple streaming verification chunks
  cli=[npx,"--yes","@tauri-apps/cli@2.13.0","signer"]
  for k in (key,other):require([*cli,"generate","--ci","--password","fixture-only","--write-keys",k],env)
  require([*cli,"sign","--private-key-path",key,"--password","fixture-only","--app-version","0.1.2",payload],env)
  sig=Path(str(payload)+".sig");pub=Path(str(key)+".pub")
  target=root/"target";env["CARGO_TARGET_DIR"]=str(target)
  require([cargo,"build","--locked","--manifest-path",ROOT/"Cargo.toml"],env)
  exe=target/"debug"/("autoresearch-updater-signature-test.exe" if os.name=="nt" else "autoresearch-updater-signature-test")
  def check(label,public=pub,signature=sig,artifact=payload,version="0.1.2",expected=0):
   r=run([exe,public,signature,artifact,version],env)
   if r.returncode!=expected:raise AssertionError(label+": unexpected verification result")
   print(label+": PASS",flush=True)
  check("Valid Tauri signature")
  check("Wrong version rejected",version="0.1.3",expected=1)
  check("Wrong public key rejected",public=Path(str(other)+".pub"),expected=1)
  bad=root/"tampered.bin";bad.write_bytes(payload.read_bytes()+b"changed")
  check("Tampered payload rejected",artifact=bad,expected=1)
  changed=root/"altered.sig";comment=base64.b64decode(sig.read_text().strip()).replace(b"version:0.1.2",b"version:0.1.3")
  changed.write_bytes(base64.b64encode(comment))
  check("Tampered signed version rejected",signature=changed,version="0.1.3",expected=1)
  check("Missing signature rejected",signature=root/"missing.sig",expected=1)
 print("6/6 offline signature checks passed; temporary keys removed")
if __name__=="__main__":main()
