"""Persistent IDE artifacts, source library and explicitly requested public imports."""
import base64,csv,hashlib,io,json,re,statistics,math,sys,subprocess,tempfile,time,urllib.request,urllib.parse,uuid
from pathlib import Path
from provider_chat import NoRedirect
from connections import github_read
from research_live import text

KINDS={"code","manuscript","note","data","report"}
STYLES={"APA","Harvard","IEEE","BibTeX"}
def digest(b):return hashlib.sha256(b).hexdigest()
def safe_name(value):
 value=text(value,160)
 if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_. -]{0,159}",value) or value.endswith((".", " ")):raise ValueError("Invalid artifact name")
 return value
def get_public(url,limit,accept):
 req=urllib.request.Request(url,headers={"User-Agent":"AutoResearch-Workbench/0.1 (research source import)","Accept":accept})
 with urllib.request.build_opener(NoRedirect()).open(req,timeout=20) as r:
  data=r.read(limit+1)
 if len(data)>limit:raise ValueError("Public source exceeds download limit")
 return data
def plain(value,maxlen=500):
 return re.sub(r"[\x00-\x1f]+"," ",str(value or ""))[:maxlen].strip()
class ResearchIDE:
 def __init__(self,ws):
  self.ws=ws
  with ws.db() as c:c.executescript("""CREATE TABLE IF NOT EXISTS ide_artifacts(id TEXT PRIMARY KEY,project TEXT NOT NULL,name TEXT NOT NULL,kind TEXT NOT NULL,created REAL NOT NULL,FOREIGN KEY(project) REFERENCES projects(id));CREATE TABLE IF NOT EXISTS ide_revisions(id TEXT PRIMARY KEY,artifact TEXT NOT NULL,parent TEXT,body TEXT NOT NULL,sha256 TEXT NOT NULL,source TEXT NOT NULL,created REAL NOT NULL,FOREIGN KEY(artifact) REFERENCES ide_artifacts(id));CREATE INDEX IF NOT EXISTS ide_revision_order ON ide_revisions(artifact,created);CREATE TABLE IF NOT EXISTS citations(id TEXT PRIMARY KEY,project TEXT NOT NULL,title TEXT NOT NULL,authors TEXT NOT NULL,year TEXT NOT NULL,venue TEXT NOT NULL,doi TEXT NOT NULL,url TEXT NOT NULL,source TEXT NOT NULL,created REAL NOT NULL,FOREIGN KEY(project) REFERENCES projects(id));CREATE TABLE IF NOT EXISTS page_notes(project TEXT NOT NULL,attachment TEXT NOT NULL,page INTEGER NOT NULL,body TEXT NOT NULL,updated REAL NOT NULL,PRIMARY KEY(project,attachment,page),FOREIGN KEY(project) REFERENCES projects(id));CREATE TABLE IF NOT EXISTS repository_links(project TEXT NOT NULL,repo TEXT NOT NULL,metadata TEXT NOT NULL,updated REAL NOT NULL,PRIMARY KEY(project,repo),FOREIGN KEY(project) REFERENCES projects(id));""")
 def list(self,p):
  with self.ws.db() as c:
   self.ws.require(c,p)
   return [dict(r) for r in c.execute("""SELECT a.id,a.name,a.kind,a.created,(SELECT id FROM ide_revisions WHERE artifact=a.id ORDER BY created DESC,id DESC LIMIT 1) AS revision FROM ide_artifacts a WHERE project=? ORDER BY created DESC LIMIT 200""",(p,))]
 def save(self,p,name,kind,body,artifact=None,parent=None,source="manual"):
  name=safe_name(name)
  if kind not in KINDS or not isinstance(body,str) or len(body.encode("utf-8"))>1024*1024:raise ValueError("Unsupported artifact kind or body larger than 1 MiB")
  if source not in ("manual","assistant","github"):raise ValueError("Invalid provenance")
  rev=uuid.uuid4().hex;now=time.time()
  with self.ws.db() as c:
   self.ws.require(c,p);c.execute("BEGIN IMMEDIATE")
   if artifact:
    r=c.execute("SELECT kind,name FROM ide_artifacts WHERE id=? AND project=?",(artifact,p)).fetchone()
    if not r or r["kind"]!=kind or r["name"]!=name:raise ValueError("Artifact identity mismatch")
    latest=c.execute("SELECT id FROM ide_revisions WHERE artifact=? ORDER BY created DESC,id DESC LIMIT 1",(artifact,)).fetchone()
    if not latest or latest[0]!=parent:raise ValueError("Revision conflict; reload before saving")
   else:
    if parent is not None:raise ValueError("New artifact cannot have a parent")
    artifact=uuid.uuid4().hex;c.execute("INSERT INTO ide_artifacts VALUES(?,?,?,?,?)",(artifact,p,name,kind,now))
   c.execute("INSERT INTO ide_revisions VALUES(?,?,?,?,?,?,?)",(rev,artifact,parent,body,digest(body.encode()),source,now))
  return {"id":artifact,"revision":rev}
 def read(self,p,a,revision=None):
  with self.ws.db() as c:
   self.ws.require(c,p);row=c.execute("SELECT * FROM ide_artifacts WHERE project=? AND id=?",(p,a)).fetchone()
   if not row:raise ValueError("Unknown project artifact")
   sql="SELECT * FROM ide_revisions WHERE artifact=?";args=[a]
   if revision:sql+=" AND id=?";args.append(revision)
   v=c.execute(sql+" ORDER BY created DESC,id DESC LIMIT 1",args).fetchone()
   if not v:raise ValueError("Unknown revision")
   versions=[dict(r) for r in c.execute("SELECT id,parent,sha256,source,created FROM ide_revisions WHERE artifact=? ORDER BY created DESC,id DESC LIMIT 100",(a,))]
  return {"artifact":dict(row),"revision":dict(v),"versions":versions}
 def from_message(self,p,message,name,kind):
  with self.ws.db() as c:
   self.ws.require(c,p);r=c.execute("SELECT text FROM messages WHERE project=? AND id=? AND role='assistant'",(p,message)).fetchone()
  if not r:raise ValueError("Select an assistant message in this project")
  body=r["text"]
  if kind=="code":
   blocks=re.findall(r"```[^\n]*\n([\s\S]*?)```",body)
   if len(blocks)!=1:raise ValueError("Code import requires exactly one fenced code block; otherwise copy the desired block")
   body=blocks[0]
  return self.save(p,name,kind,body,source="assistant")
 def page(self,p,attachment,page):
  if type(page) is not int or page<1:raise ValueError("Page starts at 1")
  with self.ws.db() as c:
   self.ws.require(c,p);r=c.execute("SELECT name,bytes FROM attachments WHERE project=? AND id=?",(p,attachment)).fetchone()
   if not r or not r["name"].lower().endswith(".pdf"):raise ValueError("Select a project PDF")
   if r["bytes"]>25*1024*1024:raise ValueError("PDF exceeds attachment limit")
   note=c.execute("SELECT body FROM page_notes WHERE project=? AND attachment=? AND page=?",(p,attachment,page)).fetchone()
  _,data=self.ws.download(p,attachment)
  try:
   proc=subprocess.run([sys.executable,str(Path(__file__).with_name("pdf_page.py")),str(page)],input=data,capture_output=True,timeout=20,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
  except subprocess.TimeoutExpired:raise ValueError("PDF extraction timed out") from None
  if proc.returncode or len(proc.stdout)>150000:raise ValueError("PDF page unavailable (invalid, encrypted or out of range)")
  return {**json.loads(proc.stdout),"name":r["name"],"note":note[0] if note else ""}
 def note_page(self,p,a,page,body):
  if not isinstance(body,str) or len(body)>32000:raise ValueError("Page note too large")
  self.page(p,a,page)
  with self.ws.db() as c:c.execute("INSERT INTO page_notes VALUES(?,?,?,?,?) ON CONFLICT(project,attachment,page) DO UPDATE SET body=excluded.body,updated=excluded.updated",(p,a,page,body,time.time()))
  return {"saved":True}
 def citations(self,p):
  with self.ws.db() as c:
   self.ws.require(c,p);return [dict(r) for r in c.execute("SELECT * FROM citations WHERE project=? ORDER BY created,id LIMIT 500",(p,))]
 def add_citation(self,p,b,source="manual"):
  title=text(b.get("title"),1000);authors=text(b.get("authors"),1000);year=text(b.get("year"),20);venue=plain(b.get("venue"),500);doi=plain(b.get("doi"),300);url=plain(b.get("url"),1000)
  if doi and not re.fullmatch(r"10\.\d{4,9}/[^\s]+",doi):raise ValueError("Invalid DOI")
  if url:
   u=urllib.parse.urlsplit(url)
   if u.scheme!="https" or not u.hostname or u.username or u.password or u.query or u.fragment:raise ValueError("Use credential-free HTTPS citation URLs")
  q=digest(json.dumps([p,doi.lower() if doi else title.lower(),authors if not doi else ""],ensure_ascii=False).encode())
  with self.ws.db() as c:
   self.ws.require(c,p);c.execute("INSERT OR IGNORE INTO citations VALUES(?,?,?,?,?,?,?,?,?,?)",(q,p,title,authors,year,venue,doi,url,source,time.time()))
  return {"id":q}
 def doi(self,p,doi,confirmed):
  if confirmed is not True:raise PermissionError("Confirm public DOI metadata lookup")
  doi=text(doi,300)
  if not re.fullmatch(r"10\.\d{4,9}/[a-zA-Z0-9._;()/:-]+",doi):raise ValueError("Enter DOI identifier")
  with self.ws.db() as c:self.ws.require(c,p)
  r=json.loads(get_public("https://api.crossref.org/works/"+urllib.parse.quote(doi,safe=""),2*1024*1024,"application/json"))["message"]
  if str(r.get("DOI","")).lower()!=doi.lower():raise ValueError("DOI response identity mismatch")
  year=r.get("published",{}).get("date-parts",[[]])[0]
  authors="; ".join(plain(a.get("family"))+", "+plain(a.get("given")) for a in r.get("author",[])[:100])
  return self.add_citation(p,{"title":plain((r.get("title") or [""])[0],1000),"authors":authors[:1000] or "Unknown author","year":str(year[0]) if year else "n.d.","venue":plain((r.get("container-title") or [""])[0]),"doi":doi,"url":"https://doi.org/"+doi},source="Crossref DOI metadata")
 def bibliography(self,p,style):
  if style not in STYLES:raise ValueError("Unknown citation style")
  rows=self.citations(p);lines=[]
  if style in ("APA","Harvard"):rows.sort(key=lambda r:(r["authors"].lower(),r["year"],r["title"]))
  for i,r in enumerate(rows,1):
   a,y,t,v,d=r["authors"],r["year"],r["title"],r["venue"],("https://doi.org/"+r["doi"] if r["doi"] else r["url"])
   if style=="IEEE":s=f"[{i}] {a}, “{t},” {v}, {y}. {d}"
   elif style=="BibTeX":
    esc=lambda x:re.sub(r"[{}\\%#&_$~^]", "",x)
    s="@misc{ref"+r["id"][:10]+",\n  author = {"+esc(a.replace("; "," and "))+"},\n  title = {"+esc(t)+"},\n  year = {"+esc(y)+"},\n  doi = {"+esc(r["doi"])+"},\n  url = {"+esc(d)+"}\n}"
   elif style=="Harvard":s=f"{a} ({y}) '{t}', {v}. {d}"
   else:s=f"{a} ({y}). {t}. {v}. {d}"
   lines.append(s.strip())
  return {"style":style,"text":"\n\n".join(lines),"format":"basic bibliography template; not full CSL"}
 def arxiv(self,p,identifier,confirmed):
  if confirmed is not True:raise PermissionError("Confirm public arXiv PDF download")
  identifier=text(identifier,40)
  if not re.fullmatch(r"\d{4}\.\d{4,5}v[1-9]\d{0,3}",identifier):raise ValueError("Use a versioned modern arXiv identifier, e.g. 2401.12345v1")
  with self.ws.db() as c:self.ws.require(c,p)
  url="https://arxiv.org/pdf/"+identifier
  data=get_public(url,25*1024*1024,"application/pdf")
  if not data.startswith(b"%PDF-"):raise ValueError("Source did not return PDF")
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)/("arxiv-"+identifier+".pdf");f.write_bytes(data);q=self.ws.upload(p,f)
  return {"attachment":q,"source":url,"sha256":digest(data)}
 def repositories(self,p):
  with self.ws.db() as c:
   self.ws.require(c,p);return [{"repo":r["repo"],"metadata":json.loads(r["metadata"]),"updated":r["updated"]} for r in c.execute("SELECT * FROM repository_links WHERE project=? ORDER BY updated DESC LIMIT 100",(p,))]
 def github(self,p,repo,confirmed,authenticated=False):
  if type(authenticated) is not bool:raise ValueError('Invalid GitHub access mode')
  if confirmed is not True:raise PermissionError("Confirm public GitHub repository lookup")
  repo=text(repo,200).removeprefix("https://github.com/").rstrip("/")
  if not re.fullmatch(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+",repo) or any(x in (".","..") for x in repo.split("/")):raise ValueError("Enter owner/repository")
  with self.ws.db() as c:self.ws.require(c,p)
  raw=github_read("repos/"+repo,1024*1024) if authenticated else json.loads(get_public("https://api.github.com/repos/"+repo,1024*1024,"application/vnd.github+json"))
  if (raw.get("private") and not authenticated) or str(raw.get("full_name","")).lower()!=repo.lower():raise ValueError("Repository identity or access mismatch")
  metadata={k:plain(raw.get(k),1000) for k in ("full_name","description","default_branch","html_url","pushed_at")}
  metadata["license"]=plain((raw.get("license") or {}).get("spdx_id"));metadata["access"]="authenticated" if authenticated else "public";metadata["visibility"]="private" if raw.get("private") else "public"
  with self.ws.db() as c:c.execute("INSERT INTO repository_links VALUES(?,?,?,?) ON CONFLICT(project,repo) DO UPDATE SET metadata=excluded.metadata,updated=excluded.updated",(p,repo.lower(),json.dumps(metadata),time.time()))
  return metadata
 def github_file(self,p,repo,commit,path,confirmed,authenticated=False):
  if type(authenticated) is not bool:raise ValueError('Invalid GitHub access mode')
  if confirmed is not True:raise PermissionError("Confirm public source file import")
  if not isinstance(repo,str) or repo not in [r["repo"] for r in self.repositories(p)]:raise ValueError("Link repository first")
  if not isinstance(commit,str) or not re.fullmatch("[a-f0-9]{40}",commit):raise ValueError("Pin exact Git commit SHA")
  path=text(path,500)
  if any(not re.fullmatch(r"[a-zA-Z0-9_. -]+",x) or x in (".","..") for x in path.split("/")):raise ValueError("Invalid repository file path")
  entry=next(r for r in self.repositories(p) if r["repo"]==repo)
  if authenticated and entry["metadata"].get("access")!="authenticated":raise ValueError("Link using authenticated access first")
  if not authenticated and entry["metadata"].get("visibility")=="private":raise ValueError("Select authenticated access")
  endpoint="repos/"+repo+"/contents/"+urllib.parse.quote(path,safe="/")+"?ref="+commit
  raw=github_read(endpoint,2*1024*1024) if authenticated else json.loads(get_public("https://api.github.com/"+endpoint,2*1024*1024,"application/vnd.github+json"))
  if raw.get("type")!="file" or raw.get("encoding")!="base64" or raw.get("path")!=path:raise ValueError("Unsupported GitHub file")
  data=base64.b64decode(raw["content"])
  if len(data)>1024*1024:raise ValueError("Source file too large")
  if hashlib.sha1(("blob "+str(len(data))+"\0").encode()+data).hexdigest()!=raw.get("sha"):raise ValueError("Git blob hash mismatch")
  body=data.decode("utf-8")
  # Provenance saved alongside the imported source, not appended to executable bytes.
  result=self.save(p,safe_name(Path(path).name),"code",body,source="github")
  self.save(p,"Source provenance "+result["id"][:8]+".json","note",json.dumps({"artifact":result["id"],"repository":repo,"commit":commit,"path":path,"git_blob":raw["sha"],"sha256":digest(data)},indent=2))
  return result
 def profile_csv(self,p,a,revision=None):
  r=self.read(p,a,revision);body=r["revision"]["body"]
  if len(body)>1024*1024:raise ValueError("CSV too large")
  reader=csv.reader(io.StringIO(body));header=next(reader,[])
  if not 1<=len(header)<=50:raise ValueError("CSV must have 1–50 columns")
  rows=[];num=[[] for _ in header];missing=[0]*len(header);n=0;bad=0
  for row in reader:
   if n>=20000:break
   n+=1
   if len(row)!=len(header):bad+=1;continue
   if len(rows)<20:rows.append(row)
   for i,x in enumerate(row):
    if not x.strip():missing[i]+=1;continue
    try:v=float(x)
    except ValueError:continue
    if math.isfinite(v):num[i].append(v)
  return {"rows":n,"sample_capped":n==20000,"malformed":bad,"columns":[{"name":h,"missing":missing[i],"numeric":len(num[i]),"min":min(num[i]) if num[i] else None,"max":max(num[i]) if num[i] else None,"mean":statistics.fmean(num[i]) if num[i] else None} for i,h in enumerate(header)],"preview":rows}

 def audit_citations(self,p,body,references):
  """Conservative syntax checks against the actual manuscript bibliography."""
  with self.ws.db() as c:self.ws.require(c,p)
  if any(not isinstance(v,str) or len(v)>120000 for v in (body,references)):raise ValueError("Invalid citation audit input")
  # Explicit numbered, BibTeX and common parenthetical author-year syntax only.
  entries=[v.strip() for v in references.splitlines() if v.strip()]
  numbers=set(re.findall(r"(?m)^\s*\[(\d+)\]",references))
  keys=set(re.findall(r"@\w+\s*\{\s*([^,\s]+)\s*,",references))
  pairs=set()
  for e in entries:
   m=re.match(r"([^\W\d_][\w'’.-]*)[\s,].*?\b((?:19|20)\d{2}[a-z]?)\b",e,re.UNICODE)
   if m:pairs.add((m[1].casefold(),m[2]))
  checks=[]
  def add(kind,key,found,m):
   checks.append({"kind":kind,"citation":key,"status":"matched" if found else "missing_reference","line":body.count("\n",0,m.start())+1})
  for m in re.finditer(r"\[(\d+(?:\s*,\s*\d+)*)\](?!\s*\()",body):
   for k in m[1].split(","):add("numbered",k.strip(),k.strip() in numbers,m)
  for m in re.finditer(r"\\cite(?:t|p)?(?:\[[^\]\n]*\])?\{([^{}\n]+)\}|\[@([\w:.-]+)\]",body):
   for k in (m[1] or m[2]).split(","):add("key",k.strip(),k.strip() in keys,m)
  for m in re.finditer(r"\(([^()\n]{1,250})\)",body):
   for part in m[1].split(";"):
    a=re.fullmatch(r"\s*([^\W\d_][\w'’.-]*)(?:\s+et\s+al\.?|\s+(?:&|and)\s+[\w'’.-]+)?\s*,?\s+((?:19|20)\d{2}[a-z]?)(?:,\s*p{1,2}\.\s*\d+(?:[-–]\d+)?)?\s*",part,re.UNICODE)
    if a:add("author-year",a[1]+" "+a[2],(a[1].casefold(),a[2]) in pairs,m)
  checks.sort(key=lambda r:r["line"])
  return {"checks":checks[:1000],"total":len(checks),"missing":sum(v["status"]=="missing_reference" for v in checks),"truncated":len(checks)>1000,"scope":"Syntax only; common parenthetical author-year, simple numbered and explicit BibTeX keys. Unrecognized citations are not checked."}
 def verify_citation(self,p,q,confirmed):
  if confirmed is not True:raise PermissionError("Confirm public DOI metadata lookup")
  r=next((x for x in self.citations(p) if x["id"]==q),None)
  if not r:raise ValueError("Unknown project citation")
  doi=r["doi"]
  if not doi:return {"status":"no_doi","fields":{}}
  if not re.fullmatch(r"10\.\d{4,9}/[a-zA-Z0-9._;()/:-]+",doi):return {"status":"unsupported_doi","fields":{}}
  try:
   data=json.loads(get_public("https://api.crossref.org/works/"+urllib.parse.quote(doi,safe=""),2*1024*1024,"application/json"))["message"]
  except urllib.error.HTTPError as e:
   return {"status":"not_found" if e.code==404 else "lookup_failed","fields":{}}
  except (OSError,ValueError,KeyError,TypeError):
   return {"status":"lookup_failed","fields":{}}
  if str(data.get("DOI","")).casefold()!=doi.casefold():return {"status":"identity_mismatch","fields":{}}
  norm=lambda s:" ".join(re.findall(r"\w+",s.casefold(),re.UNICODE))
  title=plain((data.get("title") or [""])[0],1000)
  year=data.get("published",{}).get("date-parts",[[]])[0]
  family=plain((data.get("author") or [{}])[0].get("family"))
  fields={"title":None if not title else norm(title)==norm(r["title"]),"year":None if not year else str(year[0])==r["year"],"first_author":None if not family else (" "+norm(family)+" ") in (" "+norm(r["authors"].split(";")[0])+" ")}
  status="metadata_mismatch" if False in fields.values() else "metadata_incomplete" if None in fields.values() else "metadata_matched"
  return {"status":status,"fields":fields,"doi":doi,"registry":"Crossref","checked_at":time.time()}
