"""Read a single PDF page in a bounded subprocess; source PDF remains unchanged."""
import io,json,sys
from pypdf import PdfReader
if __name__=="__main__":
 try:
  raw=sys.stdin.buffer.read(25*1024*1024+1)
  if len(raw)>25*1024*1024:raise ValueError()
  reader=PdfReader(io.BytesIO(raw),strict=False);page=int(sys.argv[1])
  if reader.is_encrypted or not 1<=page<=len(reader.pages):raise ValueError()
  value=(reader.pages[page-1].extract_text() or "")[:32000]
  sys.stdout.buffer.write(json.dumps({"page":page,"pages":len(reader.pages),"text":value,"scanned":not bool(value.strip())},ensure_ascii=False).encode("utf-8"))
 except Exception:sys.exit(1)
