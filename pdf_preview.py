"""Bounded local PDF text preview, no external service or OCR."""
import sys,io
from pathlib import Path
from pypdf import PdfReader
def extract(data):
 if len(data)>5*1024*1024:raise ValueError("PDF preview limited to 5 MiB")
 r=PdfReader(io.BytesIO(data),strict=False)
 if r.is_encrypted:raise ValueError("Encrypted PDF cannot be previewed")
 out=[];n=0
 for page in r.pages[:10]:
  text=page.extract_text() or ""
  text=text[:32768-n];out.append(text);n+=len(text)
  if n>=32768:break
 text="\n\n".join(out).strip()[:32768]
 if not text:raise ValueError("No extractable text; scanned PDFs require OCR")
 return text
if __name__=="__main__":
 try:
  data=sys.stdin.buffer.read(5*1024*1024+1)
  sys.stdout.buffer.write(extract(data).encode("utf-8"))
 except Exception as e:
  sys.stderr.write(type(e).__name__);sys.exit(1)
