"""Extract a bounded batch of PDF pages; preserve page numbers and omissions."""
import io,json,sys
from pypdf import PdfReader
if __name__=="__main__":
 try:
  raw=sys.stdin.buffer.read(25*1024*1024+1)
  if len(raw)>25*1024*1024:raise ValueError()
  reader=PdfReader(io.BytesIO(raw),strict=False);start=int(sys.argv[1]);total=len(reader.pages)
  if reader.is_encrypted or not 1<=start<=total<=1000:raise ValueError()
  pages=[]
  for i in range(start,min(start+12,total+1)):
   body=reader.pages[i-1].extract_text() or ""
   pages.append({"page":i,"text":body[:32000],"truncated":len(body)>32000,"scanned":not bool(body.strip())})
  sys.stdout.buffer.write(json.dumps({"total":total,"pages":pages},ensure_ascii=False).encode())
 except Exception:sys.exit(1)
