"""Project-scoped reference exchange, review screening and research records."""
import csv,hashlib,io,json,re,time,uuid
from research_ide import plain
from urllib.parse import urlsplit
LITERATURE={"literature","openalex","semantic_scholar","ris"}
def required(s,n):
 if not isinstance(s,str) or not s.strip() or len(s)>n:raise ValueError("Enter bounded non-empty text")
 return s.strip()
def optional(s,n):
 if not isinstance(s,str) or len(s)>n:raise ValueError("Text exceeds limit")
 return s.strip()
def identity(r):
 doi=plain(r.get("doi"),300).casefold().removeprefix("https://doi.org/")
 title=re.sub(r"[^\w]+"," ",plain(r.get("title"),1000).casefold()).strip()
 return "doi:"+doi if doi else "title:"+title+"|"+plain(r.get("year"),20)
def ris_rows(body):
 required(body,2_000_000);record=None;rows=[]
 for line in body.splitlines():
  m=re.match(r"^([A-Z0-9]{2})  - ?(.*)$",line)
  if not m:continue
  tag,val=m.groups();val=plain(val,1000)
  if tag=="TY":
   if record is not None:raise ValueError("Unterminated RIS record")
   record={}
  elif tag=="ER":
   if record is None:raise ValueError("Unexpected RIS terminator")
   get=lambda *tags:next((record[t][0] for t in tags if record.get(t)),"")
   title=get("TI","T1","CT")
   if not title:raise ValueError("RIS record missing title")
   doi=get("DO").removeprefix("https://doi.org/")
   if not re.fullmatch(r"10[.]\d{4,9}/[^\s]+",doi):doi=""
   year=re.search(r"\b\d{4}\b",get("PY","Y1","DA"))
   url=get("UR")
   try:
    u=urlsplit(url);url=url if u.scheme=="https" and u.hostname and not (u.username or u.password or u.query or u.fragment) else ""
   except ValueError:url=""
   rows.append({"title":title,"authors":"; ".join(record.get("AU",record.get("A1",[])))[:1000] or "Unknown author","year":year.group() if year else "n.d.","venue":get("JO","JF","T2"),"doi":doi,"url":"https://doi.org/"+doi if doi else url})
   record=None
   if len(rows)>500:raise ValueError("Maximum 500 RIS records per import")
  elif record is not None:record.setdefault(tag,[]).append(val)
 if record is not None or not rows:raise ValueError("Enter complete RIS records")
 return rows
def ris_export(rows):
 lines=[]
 for r in rows:
  lines.extend(["TY  - GEN","TI  - "+plain(r["title"],1000)])
  for a in r["authors"].split("; "):lines.append("AU  - "+plain(a,1000))
  if r["year"]!="n.d.":lines.append("PY  - "+plain(r["year"],20))
  if r["venue"]:lines.append("T2  - "+plain(r["venue"],500))
  if r["doi"]:lines.append("DO  - "+plain(r["doi"],300))
  if r["url"]:lines.append("UR  - "+plain(r["url"],1000))
  lines.extend(["ER  -",""])
 return "\n".join(lines)
class AcademicSuite:
 def __init__(self,ws,ide,discovery,thesis):
  self.ws=ws;self.ide=ide;self.discovery=discovery;self.thesis=thesis
  with ws.db() as c:c.executescript("""CREATE TABLE IF NOT EXISTS review_protocol(project TEXT PRIMARY KEY,body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS review_studies(project TEXT NOT NULL,id TEXT NOT NULL,body TEXT NOT NULL,decision TEXT NOT NULL,reason TEXT NOT NULL,stage TEXT NOT NULL,PRIMARY KEY(project,id));
CREATE TABLE IF NOT EXISTS review_imports(project TEXT NOT NULL,search TEXT NOT NULL,records INTEGER NOT NULL,duplicates INTEGER NOT NULL,PRIMARY KEY(project,search));
CREATE TABLE IF NOT EXISTS review_decisions(project TEXT NOT NULL,id TEXT NOT NULL,study TEXT NOT NULL,stage TEXT NOT NULL,decision TEXT NOT NULL,reason TEXT NOT NULL,created REAL NOT NULL,PRIMARY KEY(project,id));
CREATE TABLE IF NOT EXISTS qualitative_codes(project TEXT NOT NULL,id TEXT NOT NULL,body TEXT NOT NULL,PRIMARY KEY(project,id));
CREATE TABLE IF NOT EXISTS manuscript_versions(project TEXT NOT NULL,id TEXT NOT NULL,body TEXT NOT NULL,created REAL NOT NULL,PRIMARY KEY(project,id));
CREATE TABLE IF NOT EXISTS supervisor_notes(project TEXT NOT NULL,id TEXT NOT NULL,revision TEXT NOT NULL,body TEXT NOT NULL,resolved INTEGER NOT NULL,PRIMARY KEY(project,id));""")
 def reference_rows(self,p):
  with self.ws.db() as c:
   self.ws.require(c,p);return [dict(r) for r in c.execute("SELECT * FROM citations WHERE project=? ORDER BY created,id",(p,))]
 def import_ris(self,p,body):
  rows=ris_rows(body);before={r["id"] for r in self.reference_rows(p)}
  for r in rows:self.ide.add_citation(p,r,source="RIS import (unverified)")
  after={r["id"] for r in self.reference_rows(p)}
  q=hashlib.sha256((p+"\0RIS\0"+body).encode()).hexdigest()
  with self.ws.db() as c:c.execute("INSERT OR IGNORE INTO discovery_searches VALUES(?,?,?,?,?,?)",(q,p,"ris","Zotero / RIS import",json.dumps(rows,ensure_ascii=False),time.time()))
  return {"records":len(rows),"added":len(after-before),"duplicates":len(rows)-len(after-before),"search":q}
 def export_ris(self,p):return {"name":"references.ris","text":ris_export(self.reference_rows(p))}
 def protocol(self,p,b):
  data={k:required(b.get(k),4000) for k in ("question","inclusion","exclusion")}
  with self.ws.db() as c:
   self.ws.require(c,p);c.execute("INSERT INTO review_protocol VALUES(?,?) ON CONFLICT(project) DO UPDATE SET body=excluded.body",(p,json.dumps(data,ensure_ascii=False)))
  return data
 def review(self,p):
  with self.ws.db() as c:
   self.ws.require(c,p);r=c.execute("SELECT body FROM review_protocol WHERE project=?",(p,)).fetchone()
   studies=[{**json.loads(x["body"]),"id":x["id"],"decision":x["decision"],"reason":x["reason"],"stage":x["stage"]} for x in c.execute("SELECT * FROM review_studies WHERE project=? ORDER BY id",(p,))]
   imports=[dict(x) for x in c.execute("SELECT search,records,duplicates FROM review_imports WHERE project=?",(p,))]
  return {"protocol":json.loads(r[0]) if r else {"question":"","inclusion":"","exclusion":""},"studies":studies,"imports":imports,"counts":{"identified":sum(x["records"] for x in imports),"duplicates":sum(x["duplicates"] for x in imports),"unique":len(studies),"pending":sum(x["decision"]=="pending" for x in studies),"included":sum(x["decision"]=="included" for x in studies),"excluded":sum(x["decision"]=="excluded" for x in studies)}}
 def review_import(self,p,search):
  result=self.discovery.read(p,search)
  if result["source"] not in LITERATURE:raise ValueError("Select a scholarly search")
  with self.ws.db() as c:
   self.ws.require(c,p);c.execute("BEGIN IMMEDIATE")
   if not c.execute("SELECT 1 FROM review_imports WHERE project=? AND search=?",(p,search)).fetchone():
    existing=[json.loads(r[0]) for r in c.execute("SELECT body FROM review_studies WHERE project=?",(p,))]
    seen={identity(r) for r in existing};titles={identity({**r,"doi":""}) for r in existing};no_doi={identity(r) for r in existing if not r.get("doi")};duplicates=0
    for row in result["results"]:
     key=identity(row);title=identity({**row,"doi":""})
     if key in seen or title in no_doi or (not row.get("doi") and title in titles):duplicates+=1;continue
     seen.add(key);titles.add(title)
     if not row.get("doi"):no_doi.add(title)
     q=hashlib.sha256(key.encode()).hexdigest()
     row={**row,"source":result["source"],"search":search}
     c.execute("INSERT INTO review_studies VALUES(?,?,?,?,?,?)",(p,q,json.dumps(row,ensure_ascii=False),"pending","","title_abstract"))
    c.execute("INSERT INTO review_imports VALUES(?,?,?,?)",(p,search,len(result["results"]),duplicates))
  return self.review(p)
 def screen(self,p,q,decision,stage,reason):
  if decision not in ("pending","included","excluded") or stage not in ("title_abstract","full_text"):raise ValueError("Invalid screening decision")
  reason=required(reason,2000) if decision=="excluded" else optional(reason,2000)
  with self.ws.db() as c:
   self.ws.require(c,p)
   if not c.execute("UPDATE review_studies SET decision=?,stage=?,reason=? WHERE project=? AND id=?",(decision,stage,reason,p,q)).rowcount:raise ValueError("Unknown study")
   c.execute("INSERT INTO review_decisions VALUES(?,?,?,?,?,?,?)",(p,uuid.uuid4().hex,q,stage,decision,reason,time.time()))
  return self.review(p)
 def decision_history(self,p):
  with self.ws.db() as c:
   self.ws.require(c,p);return [dict(x) for x in c.execute("SELECT id,study,stage,decision,reason,created FROM review_decisions WHERE project=? ORDER BY created,id",(p,))]
 def review_csv(self,p):
  r=self.review(p);buf=io.StringIO();w=csv.writer(buf)
  w.writerow(["title","doi","year","source","search","stage","decision","reason"])
  def cell(v):
   v=str(v or "");return "'"+v if v.lstrip().startswith(("=","+","-","@")) else v
  for s in r["studies"]:w.writerow([cell(s.get(k)) for k in ("title","doi","year","source","search","stage","decision","reason")])
  return {"name":"review-screening.csv","text":buf.getvalue()}
 def review_bundle(self,p):
  r=self.review(p);r["decision_history"]=self.decision_history(p)
  return {"name":"review-record.json","text":json.dumps(r,ensure_ascii=False,indent=2)}
 def graph(self,p,search):
  r=self.discovery.read(p,search)
  if r["source"] not in ("openalex","semantic_scholar"):raise ValueError("Select OpenAlex or Semantic Scholar search")
  nodes=[{"id":x["external_id"],"title":x["title"]} for x in r["results"] if x.get("external_id")]
  ids={x["id"] for x in nodes}
  edges=[{"source":x["external_id"],"target":ref} for x in r["results"] if x.get("external_id") for ref in dict.fromkeys(x.get("references",[])) if ref in ids and ref!=x["external_id"]]
  return {"nodes":nodes,"edges":edges,"scope":"Direct references between papers in this saved search only"}
 def codes(self,p):
  with self.ws.db() as c:
   self.ws.require(c,p);return [{"id":x["id"],**json.loads(x["body"])} for x in c.execute("SELECT * FROM qualitative_codes WHERE project=? ORDER BY id",(p,))]
 def code(self,p,b):
  source=required(b.get("artifact"),100);revision=required(b.get("revision"),100)
  r=self.ide.read(p,source,revision);quote=required(b.get("quote"),4000)
  if quote not in r["revision"]["body"]:raise ValueError("Quotation not found in saved source revision")
  data={"artifact":source,"revision":revision,"name":r["artifact"]["name"],"quote":quote,"code":required(b.get("code"),150),"theme":optional(b.get("theme",""),150),"memo":optional(b.get("memo",""),2000)}
  q=hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()
  with self.ws.db() as c:c.execute("INSERT OR IGNORE INTO qualitative_codes VALUES(?,?,?)",(p,q,json.dumps(data,ensure_ascii=False)))
  return self.codes(p)
 def snapshot(self,p,paper):
  q=hashlib.sha256(json.dumps(paper,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
  with self.ws.db() as c:
   self.ws.require(c,p);c.execute("INSERT OR IGNORE INTO manuscript_versions VALUES(?,?,?,?)",(p,q,json.dumps(paper,ensure_ascii=False),time.time()))
  return q
 def revisions(self,p):
  with self.ws.db() as c:
   self.ws.require(c,p);return [{"id":r["id"],"created":r["created"],"title":json.loads(r["body"])["title"]} for r in c.execute("SELECT * FROM manuscript_versions WHERE project=? ORDER BY created DESC LIMIT 100",(p,))]
 def revision(self,p,q):
  with self.ws.db() as c:
   self.ws.require(c,p);r=c.execute("SELECT body FROM manuscript_versions WHERE project=? AND id=?",(p,q)).fetchone()
   if not r:raise ValueError("Unknown manuscript revision")
  return json.loads(r[0])
 def notes(self,p):
  with self.ws.db() as c:
   self.ws.require(c,p);return [{"id":r["id"],"revision":r["revision"],"resolved":bool(r["resolved"]),**json.loads(r["body"])} for r in c.execute("SELECT * FROM supervisor_notes WHERE project=?",(p,))]
 def note(self,p,b):
  revision=required(b.get("revision"),100);paper=self.revision(p,revision);anchor=required(b.get("anchor"),1000)
  if anchor not in paper["body"]:raise ValueError("Select text in the saved manuscript revision")
  data={"anchor":anchor,"comment":required(b.get("comment"),2000),"author":required(b.get("author"),100)}
  with self.ws.db() as c:c.execute("INSERT INTO supervisor_notes VALUES(?,?,?,?,0)",(p,uuid.uuid4().hex,revision,json.dumps(data,ensure_ascii=False)))
  return self.notes(p)
 def resolve(self,p,q,value):
  if type(value) is not bool:raise ValueError("Invalid status")
  with self.ws.db() as c:
   self.ws.require(c,p)
   if not c.execute("UPDATE supervisor_notes SET resolved=? WHERE project=? AND id=?",(int(value),p,q)).rowcount:raise ValueError("Unknown comment")
  return self.notes(p)
 def overlap(self,p,body):
  required(body,60000)
  def tokens(s):return re.findall(r"[^\W_]+",s.casefold(),re.UNICODE)
  words=tokens(body);ngrams={tuple(words[i:i+10]) for i in range(len(words)-9)}
  out=[]
  with self.ws.db() as c:
   self.ws.require(c,p)
   for r in c.execute("SELECT t.body,t.page,a.name FROM thesis_pages t JOIN attachments a ON a.id=t.attachment AND a.project=t.project WHERE t.project=? AND t.scanned=0 LIMIT 5000",(p,)):
    w=tokens(r["body"]);matches={tuple(w[i:i+10]) for i in range(len(w)-9)}&ngrams
    if matches:out.append({"name":r["name"],"page":r["page"],"matches":len(matches),"example":" ".join(sorted(matches)[0])})
  return {"matches":sorted(out,key=lambda r:-r["matches"])[:50],"scope":"Exact normalized 10-word overlaps with up to 5,000 locally indexed PDF pages only; not a plagiarism or originality verdict."}
