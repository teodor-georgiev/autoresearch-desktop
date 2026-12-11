"""Read-only, fail-closed platform publisher verification. No signing keys handled."""
import json,os,re,subprocess,sys
from pathlib import Path
def run(args,env=None):
 return subprocess.run(args,capture_output=True,text=True,check=True,timeout=60,env=env)
def windows(package,thumbprint):
 if not re.fullmatch(r"[A-Fa-f0-9]{40}",thumbprint):raise ValueError("Approved Authenticode certificate thumbprint required")
 # Pass data through environment, never interpolate paths into PowerShell source.
 code="$s=Get-AuthenticodeSignature -LiteralPath $env:AR_VERIFY_PACKAGE; if($s.Status -ne 'Valid' -or $s.SignerCertificate.Thumbprint -ne $env:AR_VERIFY_THUMBPRINT){exit 1}; Write-Output 'Publisher signature verified'"
 run(["powershell.exe","-NoProfile","-NonInteractive","-Command",code],env={**os.environ,"AR_VERIFY_PACKAGE":str(package),"AR_VERIFY_THUMBPRINT":thumbprint.upper()})
 return {"platform":"windows","publisher_verified":True}
def macos(app,dmg,team):
 if not re.fullmatch(r"[A-Z0-9]{10}",team):raise ValueError("Approved Apple Team ID required")
 run(["codesign","--verify","--deep","--strict",str(app)])
 details=run(["codesign","-dv","--verbose=4",str(app)]).stderr
 if not re.search(r"^Authority=Developer ID Application:",details,re.M) or not re.search(r"^TeamIdentifier="+team+r"$",details,re.M):raise ValueError("Developer ID or team mismatch")
 run(["spctl","--assess","--type","execute",str(app)])
 run(["xcrun","stapler","validate",str(dmg)])
 return {"platform":"macos","publisher_verified":True,"notarized":True}
if __name__=="__main__":
 if len(sys.argv)==4 and sys.argv[1]=="windows":r=windows(Path(sys.argv[2]).resolve(),sys.argv[3])
 elif len(sys.argv)==5 and sys.argv[1]=="macos":r=macos(Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve(),sys.argv[4])
 else:raise SystemExit("windows PACKAGE APPROVED_THUMBPRINT or macos APP DMG APPROVED_TEAM")
 print(json.dumps(r))
