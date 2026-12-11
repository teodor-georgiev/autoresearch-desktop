"""Worldwide research discovery via official public APIs; no institutional credentials."""
import json,os,re,time,uuid,webbrowser,urllib.request,urllib.parse
from research_ide import get_public,plain
from provider_chat import NoRedirect
def query_text(q):
 if not isinstance(q,str) or not 2<=len(q.strip())<=300 or any(ord(c)<32 for c in q):raise ValueError("Enter a search query of 2–300 characters")
 return q.strip()
def safe_url(url):
 if not isinstance(url,str) or len(url)>1800:return ""
 try:u=urllib.parse.urlsplit(url)
 except ValueError:return ""
 return url if u.scheme=="https" and u.hostname and not u.username and not u.password and not u.fragment else ""
def read_json(base,params,key=None):
 url=base+"?"+urllib.parse.urlencode(params)
 if key:
  req=urllib.request.Request(url,headers={"Accept":"application/json","X-Subscription-Token":key})
  with urllib.request.build_opener(NoRedirect()).open(req,timeout=20) as r:data=r.read(2*1024*1024+1)
  if len(data)>2*1024*1024:raise ValueError("Search response too large")
 else:data=get_public(url,2*1024*1024,"application/json")
 return json.loads(data)
def scholar_json(base,params,header,key):
 if not key:return read_json(base,params)
 req=urllib.request.Request(base+"?"+urllib.parse.urlencode(params),headers={"Accept":"application/json",header:key})
 try:
  with urllib.request.build_opener(NoRedirect()).open(req,timeout=20) as r:data=r.read(2*1024*1024+1)
 except urllib.error.HTTPError as e:raise RuntimeError("Scholarly API HTTP "+str(e.code)) from None
 except urllib.error.URLError:raise RuntimeError("Scholarly API network failure") from None
 if len(data)>2*1024*1024:raise ValueError("Scholarly response too large")
 return json.loads(data)
def alex_abstract(index):
 if not isinstance(index,dict):return ""
 words={}
 for word,positions in list(index.items())[:3000]:
  if not isinstance(word,str) or not isinstance(positions,list):continue
  for i in positions[:2000]:
   if type(i) is int and 0<=i<3000:words[i]=word[:100]
 return " ".join(words[i] for i in sorted(words))[:5000]
def scholar_row(title,authors,year,venue,doi,url,rid,count,refs,abstract=""):
 doi=plain(doi,300)
 if not re.fullmatch(r"10[.]\d{4,9}/[^\s]+",doi):doi=""
 return {"title":plain(title,1000) or "Untitled","authors":"; ".join(plain(a,180) for a in authors if a)[:1000] or "Unknown author","year":plain(year,20) or "n.d.","venue":plain(venue),"doi":doi,"url":url,"external_id":rid,"references":refs,"abstract":plain(abstract,5000),"cited_by":count if type(count) is int and count>=0 else None}
class Discovery:
 def __init__(self,ws,ide):
  self.ws=ws;self.ide=ide
  with ws.db() as c:c.executescript("""CREATE TABLE IF NOT EXISTS discovery_searches(id TEXT PRIMARY KEY,project TEXT NOT NULL,source TEXT NOT NULL,query TEXT NOT NULL,results TEXT NOT NULL,created REAL NOT NULL,FOREIGN KEY(project) REFERENCES projects(id));CREATE TABLE IF NOT EXISTS institutions(project TEXT PRIMARY KEY,body TEXT NOT NULL,FOREIGN KEY(project) REFERENCES projects(id));""")
 def status(self,p):
  with self.ws.db() as c:
   self.ws.require(c,p);r=c.execute("SELECT body FROM institutions WHERE project=?",(p,)).fetchone()
   history=[dict(x) for x in c.execute("SELECT id,source,query,created FROM discovery_searches WHERE project=? ORDER BY created DESC LIMIT 20",(p,))]
  return {"institution":json.loads(r[0]) if r else None,"history":history,"web_available":bool(os.getenv("BRAVE_SEARCH_API_KEY"))}
 def search(self,p,source,q,confirmed):
  if confirmed is not True:raise PermissionError("Confirm sending this search query to the selected public service")
  q=query_text(q)
  with self.ws.db() as c:self.ws.require(c,p)
  rows=[]
  if source=="literature":
   raw=read_json("https://api.crossref.org/works",{"query.bibliographic":q,"rows":12,"select":"DOI,title,author,published,container-title,type"})
   for x in raw.get("message",{}).get("items",[])[:12]:
    doi=plain(x.get("DOI"),300)
    if not re.fullmatch(r"10\.\d{4,9}/[^\s]+",doi):continue
    year=x.get("published",{}).get("date-parts",[[]])[0]
    authors="; ".join(plain(a.get("family"))+", "+plain(a.get("given")) for a in x.get("author",[])[:30])
    rows.append({"title":plain((x.get("title") or [""])[0],1000),"authors":authors[:1000] or "Unknown author","year":str(year[0]) if year else "n.d.","venue":plain((x.get("container-title") or [""])[0]),"doi":doi,"url":"https://doi.org/"+urllib.parse.quote(doi,safe="/"),"type":plain(x.get("type"))})
  elif source in ("openalex","semantic_scholar"):
   if source=="openalex":
    base="https://api.openalex.org/works";params={"search":q,"per_page":20,"select":"id,doi,display_name,publication_year,authorships,primary_location,cited_by_count,referenced_works,abstract_inverted_index"}
    raw=scholar_json(base,params,"Authorization","Bearer "+os.environ["OPENALEX_API_KEY"] if os.getenv("OPENALEX_API_KEY") else None)
    for x in raw.get("results",[])[:20]:
     rid=plain(x.get("id"),100)
     if not re.fullmatch(r"https://openalex.org/W[0-9]+",rid):continue
     doi=plain(x.get("doi"),300).removeprefix("https://doi.org/")
     rows.append(scholar_row(x.get("display_name"),[a.get("author",{}).get("display_name") for a in x.get("authorships",[])[:50]],x.get("publication_year"),((x.get("primary_location") or {}).get("source") or {}).get("display_name"),doi,rid,rid,x.get("cited_by_count"),[r for r in x.get("referenced_works",[])[:250] if isinstance(r,str) and re.fullmatch(r"https://openalex.org/W[0-9]+",r)],alex_abstract(x.get("abstract_inverted_index"))))
   else:
    base="https://api.semanticscholar.org/graph/v1/paper/search";params={"query":q,"limit":20,"fields":"title,authors,year,venue,externalIds,citationCount,references.paperId,abstract"}
    raw=scholar_json(base,params,"x-api-key",os.getenv("SEMANTIC_SCHOLAR_API_KEY"))
    for x in raw.get("data",[])[:20]:
     rid=plain(x.get("paperId"),100)
     if not re.fullmatch(r"[a-fA-F0-9]{40}",rid):continue
     rows.append(scholar_row(x.get("title"),[a.get("name") for a in x.get("authors",[])[:50]],x.get("year"),x.get("venue"),(x.get("externalIds") or {}).get("DOI"),"https://www.semanticscholar.org/paper/"+rid,rid,x.get("citationCount"),[r["paperId"] for r in (x.get("references") or [])[:250] if isinstance(r,dict) and isinstance(r.get("paperId"),str) and re.fullmatch(r"[a-fA-F0-9]{40}",r["paperId"])],x.get("abstract")))
  elif source=="institution":
   raw=read_json("https://api.ror.org/v2/organizations",{"query":q})
   for x in raw.get("items",[])[:20]:
    names=x.get("names",[]);name=next((n.get("value") for n in names if "ror_display" in n.get("types",[])),None) or next((n.get("value") for n in names),"")
    website=next((safe_url(l.get("value")) for l in x.get("links",[]) if l.get("type")=="website" and safe_url(l.get("value"))),"")
    country=next((l.get("geonames_details",{}).get("country_name","") for l in x.get("locations",[])),"")
    rid=x.get("id","")
    if not re.fullmatch(r"https://ror\.org/0[a-z0-9]{8}",rid):continue
    rows.append({"title":plain(name),"country":plain(country),"ror":rid,"url":website,"type":", ".join(x.get("types",[]))[:120]})
  elif source in ("hf_models","hf_datasets"):
   kind="models" if source=="hf_models" else "datasets"
   raw=read_json("https://huggingface.co/api/"+kind,{"search":q,"limit":20,"sort":"downloads","direction":-1})
   if not isinstance(raw,list):raise ValueError("Invalid Hub response")
   for x in raw[:20]:
    if not isinstance(x,dict) or x.get("private"):continue
    rid=x.get("id") or x.get("modelId")
    if not isinstance(rid,str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}(?:/[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95})?",rid):continue
    if any(part in (".","..") for part in rid.split("/")):continue
    tags=x.get("tags",[])
    license_tag=next((t[8:] for t in tags if isinstance(t,str) and t.startswith("license:")),"Not reported") if isinstance(tags,list) else "Not reported"
    rows.append({"title":rid,"url":"https://huggingface.co/"+("datasets/" if kind=="datasets" else "")+rid,"excerpt":"License: "+plain(license_tag,120)+" | Downloads: "+plain(str(x.get("downloads","unknown")),40)+" | Gated: "+plain(str(x.get("gated","unknown")),40),"revision":plain(x.get("sha"),100),"type":kind})
  elif source=="web":
   key=os.getenv("BRAVE_SEARCH_API_KEY")
   if not key:raise ValueError("Configure BRAVE_SEARCH_API_KEY in the backend environment")
   raw=read_json("https://api.search.brave.com/res/v1/web/search",{"q":q,"count":10},key)
   for x in raw.get("web",{}).get("results",[])[:10]:
    url=safe_url(x.get("url"))
    if url:rows.append({"title":plain(x.get("title"),500),"url":url,"excerpt":plain(x.get("description"),1200)})
  else:raise ValueError("Unknown discovery service")
  qid=uuid.uuid4().hex;created=time.time()
  with self.ws.db() as c:c.execute("INSERT INTO discovery_searches VALUES(?,?,?,?,?,?)",(qid,p,source,q,json.dumps(rows,ensure_ascii=False),created))
  return {"id":qid,"source":source,"query":q,"results":rows,"created":created}
 def read(self,p,qid):
  with self.ws.db() as c:
   self.ws.require(c,p);r=c.execute("SELECT * FROM discovery_searches WHERE project=? AND id=?",(p,qid)).fetchone()
  if not r:raise ValueError("Unknown project search")
  return {**dict(r),"results":json.loads(r["results"])}
 def item(self,p,qid,index):
  result=self.read(p,qid)
  if type(index) is not int or not 0<=index<len(result["results"]):raise ValueError("Invalid search result")
  return result["source"],result["results"][index]
 def select(self,p,qid,index):
  source,row=self.item(p,qid,index)
  if source!="institution":raise ValueError("Select an institution result")
  with self.ws.db() as c:c.execute("INSERT INTO institutions VALUES(?,?) ON CONFLICT(project) DO UPDATE SET body=excluded.body",(p,json.dumps(row,ensure_ascii=False)))
  return row
 def institution_browser(self,p,kind,confirmed):
  if confirmed is not True:raise PermissionError("Confirm opening institution website")
  row=self.status(p)["institution"]
  if not row:raise ValueError("Select an institution first")
  if kind=="website":url=safe_url(row.get("url"))
  elif kind=="library":url="https://www.google.com/search?"+urllib.parse.urlencode({"q":row["title"]+" "+row.get("country","")+" university library off-campus institutional access"})
  else:raise ValueError("Unknown institution link")
  if not url or not webbrowser.open(url,new=2):raise RuntimeError("Browser launch failed")
  return {"opened":True,"authentication":"not_verified"}
 def save(self,p,qid,index):
  source,row=self.item(p,qid,index)
  if source not in ("literature","openalex","semantic_scholar"):raise ValueError("Select a literature result")
  return self.ide.add_citation(p,row,source={"literature":"Crossref","openalex":"OpenAlex","semantic_scholar":"Semantic Scholar"}[source]+" search metadata")
 def open(self,p,qid,index,confirmed):
  if confirmed is not True:raise PermissionError("Confirm opening result in browser")
  _,row=self.item(p,qid,index);url=safe_url(row.get("url"))
  if not url:raise ValueError("No HTTPS website recorded")
  if not webbrowser.open(url,new=2):raise RuntimeError("Browser launch failed")
  return {"opened":True,"authentication":"not_verified"}
