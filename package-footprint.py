"""Reproducible package byte counts (not allocated disk blocks)."""
import sys,json
from pathlib import Path
def size(p):return sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) if p.is_dir() else p.stat().st_size
def stats(root):
 p=Path(root);u=p/"win-unpacked";r=u/"resources"
 return {"installer_bytes":size(next(p.glob("*Setup.exe"))),"installed_bytes":size(u),"runtime_bytes":size(r/"runtime"),"locales_bytes":size(u/"locales"),"asar_bytes":size(r/"app.asar")}
if __name__=="__main__":print(json.dumps({x:stats(x) for x in sys.argv[1:]},indent=2))
