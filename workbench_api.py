"""Local-only workbench API; reuse the existing workspace and research journal."""
import base64, hmac, json, os, re, secrets, tempfile, threading, time
from pathlib import Path
from workspace import Workspace
from paper_store import PaperStore, FORMULAS, parse_graph
from paper_export import latex_source, export_pdf, export_bundle, plot_png, equation_png
from provider_chat import PROFILES, availability, send
from console_data import read_snapshot
from provider_stream import stream
from task_control import TaskControl
from research_archive import ResearchArchive
from kaggle_intake import KaggleIntake
from research_live import ResearchLive
from research_ide import ResearchIDE
from sandbox_runner import SandboxRunner
from ide_agent import IDEAgent
from thesis_context import ThesisContext
from provider_chat import efforts
import connections
from discovery import Discovery
from updates import Updates
from academic_suite import AcademicSuite
from literature_agent import LiteratureAgent
from scientific_review import ScientificReview
from word_export import word_export

class Workbench:
 def __init__(self,workspace,repo):
  self.ws=Workspace(workspace);self.paper=PaperStore(self.ws);self.repo=Path(repo)
  self.tasks=TaskControl(repo,workspace);self.archive=ResearchArchive(self.ws,repo);self.kaggle=KaggleIntake(self.ws,repo);self.live=ResearchLive(self.ws,self.archive);self.ide=ResearchIDE(self.ws);self.sandbox=SandboxRunner(self.ws,self.ide);self.ide_agent=IDEAgent(self.ws,self.ide,self.sandbox,self.live);self.thesis=ThesisContext(self.ws);self.discovery=Discovery(self.ws,self.ide);self.ide_agent.discovery=self.discovery;self.updates=Updates(self.ws);self.academic=AcademicSuite(self.ws,self.ide,self.discovery,self.thesis);self.literature=LiteratureAgent(self.ws,self.academic,self.discovery,self.ide);self.scientific=ScientificReview(self.ws,self.literature,self.ide,self.academic)
  self.token=secrets.token_urlsafe(32);self.keys={};self.states={};self.lock=threading.Lock();self.busy=threading.Lock()
 def authorized(self,host,origin,token,port):
  expected=f"127.0.0.1:{port}"
  return host==expected and origin=="http://"+expected and isinstance(token,str) and hmac.compare_digest(token,self.token)
 def providers(self):
  with self.lock:
   return [{"name":p,"model":v["model"],"paid":v["paid"],"environment":v["environment"],"state":self.states.get(p,"Key available · not tested" if p in self.keys or v["key_present"] else ("Local server · not tested" if p=="vLLM" else "Not connected"))} for p,v in availability().items()]
 def stream_chat(self,b):
  if not isinstance(b,dict) or b.get("confirmed") is not True:raise PermissionError("Confirm provider request first")
  p=b["project"];name=b["provider"];text=b["text"];model=b["model"]
  from provider_chat import build_request
  effort=b.get('effort','default');prompt=self.thesis.compose(p,text,b.get('context_id'));build_request(name,model,prompt,effort)
  if not self.busy.acquire(blocking=False):raise ValueError("A provider request is already active")
  try:
   with self.lock:key=self.keys.get(name)
   self.ws.add_message(p,"user",text,name)
   reply=[];size=0;started=time.monotonic();first=None;completed=False
   def timing():return (model,round((time.monotonic()-started)*1000),first,"stream")
   try:
    for chunk in stream(name,model,prompt,session_key=key,**({'effort':effort} if effort!='default' else {})):
     if chunk and first is None:first=round((time.monotonic()-started)*1000)
     size+=len(chunk)
     if size>50000:raise ValueError("Response too large")
     reply.append(chunk);yield {"type":"delta","text":chunk}
    result="".join(reply)
    if not result.strip():raise ValueError("Empty provider response")
    self.ws.add_message(p,"assistant",result,name,timing=timing())
    with self.lock:self.states[name]="Response verified"
    completed=True;yield {"type":"done"}
   except GeneratorExit:
    if not completed:self.ws.add_message(p,"error","Stream disconnected; response incomplete",name,timing=timing())
    raise
   except Exception as e:
    msg=str(e) if isinstance(e,RuntimeError) and str(e).startswith(("Provider ","Missing ")) else type(e).__name__
    with self.lock:self.states[name]="Request failed · "+msg
    self.ws.add_message(p,"error",msg,name,timing=timing())
    yield {"type":"error","message":msg}
  finally:self.busy.release()
 def call(self,op,b):
  if not isinstance(b,dict):raise ValueError("Invalid request")
  p=b.get("project")
  if op=="updates.status":return self.updates.status()
  if op=="updates.check":return self.updates.check(b.get("automatic",False))
  if op=="updates.configure":return self.updates.configure(b.get("enabled"))
  if op=="updates.download":return self.updates.download(b.get("confirmed"),b.get("version"),b.get("sha256"))
  if op=="updates.open":return self.updates.open_releases(b.get("confirmed"))
  if op=="settings.streaming":
   enabled=b.get("enabled")
   if type(enabled) is not bool:raise ValueError("Invalid streaming preference")
   self.updates.write("streaming",enabled);return {"enabled":enabled}
  if op in ("language.get","language.set","init"):
   with self.ws.db() as c:
    c.execute("CREATE TABLE IF NOT EXISTS app_preferences(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
    if op=="language.set":
     language=b.get("language")
     if language not in ["en","de","bg","fr","es","it","pt","nl","pl","cs","sk","ro","hu","el","uk","ru","sv","no","da","fi","tr","ar","he","hi","zh","ja","ko","vi","id","th"]:raise ValueError("Unsupported interface language")
     c.execute("INSERT INTO app_preferences VALUES('language',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(language,))
    r=c.execute("SELECT value FROM app_preferences WHERE key='language'").fetchone()
   language=r[0] if r else "en"
   if op!="init":return {"language":language}
  if op in ("layout.get","layout.set","init"):
   with self.ws.db() as c:
    c.execute("CREATE TABLE IF NOT EXISTS app_preferences(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
    if op=="layout.set":
     layout=b.get("layout")
     if not isinstance(layout,dict) or set(layout)!={"left","right","navOpen","contextOpen"} or type(layout["left"]) is not int or not 176<=layout["left"]<=360 or type(layout["right"]) is not int or not 200<=layout["right"]<=480 or type(layout["navOpen"]) is not bool or type(layout["contextOpen"]) is not bool:raise ValueError("Invalid workspace layout")
     c.execute("INSERT INTO app_preferences VALUES('layout',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps(layout),))
    r=c.execute("SELECT value FROM app_preferences WHERE key='layout'").fetchone()
   layout=json.loads(r[0]) if r else {"left":220,"right":260,"navOpen":True,"contextOpen":True}
   if op!="init":return layout
  if op in ("appearance.get","appearance.set","init"):
   with self.ws.db() as c:
    c.execute("CREATE TABLE IF NOT EXISTS app_preferences(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
    if op=="appearance.set":
     theme=b.get("theme")
     if theme not in ("light","dark","system"):raise ValueError("Invalid appearance")
     c.execute("INSERT INTO app_preferences VALUES('theme',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(theme,))
    r=c.execute("SELECT value FROM app_preferences WHERE key='theme'").fetchone()
   theme=r[0] if r else "system"
   if op!="init":return {"theme":theme}
   return {"projects":self.ws.projects(),"providers":self.providers(),"formulas":FORMULAS,"theme":theme,"layout":layout,"language":language,"streaming":self.updates.read("streaming",True),"update":self.updates.status()}
  if op=="project.create":return {"id":self.ws.create_project(b["name"])}
  if op=="project.get":
   history=self.ws.message_page(p,b["limit"]) if "limit" in b else {"messages":self.ws.messages(p)}
   return {**history,"attachments":self.ws.attachments(p),"guidance":self.paper.instructions(p),"paper":self.paper.load(p),"formulas":self.paper.formulas(p),"graphs":self.paper.graphs(p)}
  if op=="thesis.evidence.list":return self.thesis.evidence_list(p)
  if op=="thesis.evidence.add":return self.thesis.evidence_add(p,b["attachment"],b["page"],b["body"])
  if op=="thesis.evidence.remove":return self.thesis.evidence_remove(p,b["id"])
  if op=="thesis.status":return self.thesis.status(p)
  if op=="thesis.brief":return self.thesis.save_brief(p,b["brief"])
  if op=="thesis.scan":return self.thesis.scan(p,b["attachment"])
  if op=="thesis.search":return self.thesis.search(p,b["query"])
  if op=="thesis.packet":return self.thesis.packet(p,b.get("selection",[]),b.get("query",""))
  if op=="thesis.packet.get":return self.thesis.read_packet(p,b["id"])
  if op=="references.ris.import":return self.academic.import_ris(p,b["text"])
  if op=="references.ris.export":return self.academic.export_ris(p)
  if op=="scientific.list":return self.scientific.list(p,b["parent"])
  if op=="scientific.read":return self.scientific.status(p,b["id"])
  if op=="scientific.start":return self.scientific.start(p,b["parent"],b.get("confirmed"))
  if op=="scientific.step":return self.scientific.step(p,b["id"],b.get("confirmed"))
  if op=="scientific.model":
   with self.lock:key=self.keys.get(b["provider"])
   return self.scientific.model_step(p,b["id"],b["stage"],b["provider"],b["model"],b.get("confirmed"),key)
  if op=="scientific.followup":return self.scientific.followup(p,b["id"],b["gap"],b.get("confirmed"))
  if op=="scientific.chapter":return self.scientific.chapter(p,b["id"])
  if op=="scientific.save":return self.scientific.save_chapter(p,b["id"])
  if op=="literature.runs":return self.literature.list(p)
  if op=="literature.read":return self.literature.read(p,b["id"])
  if op=="literature.start":return self.literature.start(p,b["query"],b.get("confirmed"))
  if op=="literature.step":return self.literature.step(p,b["id"],b.get("confirmed"))
  if op=="literature.synthesize":
   with self.lock:key=self.keys.get(b["provider"])
   return self.literature.synthesize(p,b["id"],b["provider"],b["model"],b.get("confirmed"),key)
  if op=="literature.draft":return self.literature.draft(p,b["id"])
  if op=="literature.save":return self.literature.save_draft(p,b["id"])
  if op=="review.get":return self.academic.review(p)
  if op=="review.protocol":return self.academic.protocol(p,b["protocol"])
  if op=="review.import":return self.academic.review_import(p,b["search"])
  if op=="review.screen":return self.academic.screen(p,b["id"],b["decision"],b["stage"],b.get("reason",""))
  if op=="review.history":return self.academic.decision_history(p)
  if op=="review.bundle":return self.academic.review_bundle(p)
  if op=="review.export":return self.academic.review_csv(p)
  if op=="review.graph":return self.academic.graph(p,b["search"])
  if op=="qualitative.list":return self.academic.codes(p)
  if op=="qualitative.add":return self.academic.code(p,b)
  if op=="manuscript.revisions":return self.academic.revisions(p)
  if op=="manuscript.revision":return self.academic.revision(p,b["id"])
  if op=="manuscript.comments":return self.academic.notes(p)
  if op=="manuscript.comment":return self.academic.note(p,b)
  if op=="manuscript.resolve":return self.academic.resolve(p,b["id"],b["resolved"])
  if op=="manuscript.overlap":return self.academic.overlap(p,b["body"])
  if op=="discovery.status":return self.discovery.status(p)
  if op=="discovery.search":return self.discovery.search(p,b["source"],b["query"],b.get("confirmed"))
  if op=="discovery.read":return self.discovery.read(p,b["id"])
  if op=="discovery.select":return self.discovery.select(p,b["id"],b["index"])
  if op=="discovery.save":return self.discovery.save(p,b["id"],b["index"])
  if op=="discovery.institution.open":return self.discovery.institution_browser(p,b["kind"],b.get("confirmed"))
  if op=="discovery.open":return self.discovery.open(p,b["id"],b["index"],b.get("confirmed"))
  if op=="notebook.status":return connections.notebook_status()
  if op=="notebook.create":return connections.notebook_create(self.ws,p,b["name"])
  if op=="notebook.launch":return connections.notebook_launch(self.ws,p,b.get("confirmed"))
  if op=="vllm.models":
   if b.get("confirmed") is not True:raise PermissionError("Confirm local model discovery")
   with self.lock:key=self.keys.get("vLLM")
   return connections.vllm_models(key)
  if op=="connections.status":return connections.status()
  if op=="connections.open":return connections.open_link(b["key"],b.get("confirmed"),b.get("doi"))
  if op=="connections.login":return connections.launch_login(b["tool"],b.get("confirmed"))
  if op=="connections.native":return connections.launch_native(self.ws,p,b["tool"],b.get("confirmed"))
  if op=="ide.plans":return self.ide_agent.list(p)
  if op=="ide.plan":
   if not self.busy.acquire(blocking=False):raise ValueError("A provider request is already active")
   try:
    with self.lock:keys=dict(self.keys)
    return self.ide_agent.propose(p,b["role"],self.thesis.compose(p,b["text"],b.get("context_id")),b.get("confirmed"),keys)
   finally:self.busy.release()
  if op=="ide.apply":return self.ide_agent.apply(p,b["id"],b.get("confirmed"))
  if op=="ide.list":return self.ide.list(p)
  if op=="ide.read":return self.ide.read(p,b["id"],b.get("revision"))
  if op=="ide.save":return self.ide.save(p,b["name"],b["kind"],b["body"],b.get("id"),b.get("parent"))
  if op=="ide.from_message":return self.ide.from_message(p,b["message"],b["name"],b["kind"])
  if op=="ide.csv":return self.ide.profile_csv(p,b["id"],b.get("revision"))
  if op=="ide.pdf_page":return self.ide.page(p,b["attachment"],b["page"])
  if op=="ide.page_note":return self.ide.note_page(p,b["attachment"],b["page"],b["text"])
  if op=="paper.citation_audit":return self.ide.audit_citations(p,b["body"],b["references"])
  if op=="ide.citation.verify":return self.ide.verify_citation(p,b["id"],b.get("confirmed"))
  if op=="ide.citations":return self.ide.citations(p)
  if op=="ide.citation.add":return self.ide.add_citation(p,b)
  if op=="ide.doi":return self.ide.doi(p,b["doi"],b.get("confirmed"))
  if op=="ide.bibliography":return self.ide.bibliography(p,b["style"])
  if op=="ide.arxiv":return self.ide.arxiv(p,b["identifier"],b.get("confirmed"))
  if op=="ide.repositories":return self.ide.repositories(p)
  if op=="ide.github":return self.ide.github(p,b["repo"],b.get("confirmed"),b.get("authenticated",False))
  if op=="ide.github_file":return self.ide.github_file(p,b["repo"],b["commit"],b["path"],b.get("confirmed"),b.get("authenticated",False))
  if op=="sandbox.status":return self.sandbox.status()
  if op=="sandbox.list":return self.sandbox.list(p)
  if op=="sandbox.run":return self.sandbox.run(p,b["id"],b["revision"],b.get("confirmed"))
  if op=="research.activity":return self.live.activity(p,b.get("after"))
  if op=="agents.list":return self.live.profiles(p)
  if op=="agents.save":return self.live.save_profile(p,b["role"],b["provider"],b["model"],b.get("effort","default"))
  if op=="agents.efforts":return efforts(b.get("provider"),b.get("model"))
  if op=="datasets.list":return self.live.datasets(p)
  if op=="datasets.add":return self.live.add_dataset(p,b)
  if op=="agents.review":
   if not self.busy.acquire(blocking=False):raise ValueError("A provider request is already active")
   try:
    with self.lock:keys=dict(self.keys)
    return self.live.review(p,b["roles"],self.thesis.compose(p,b["text"],b.get("context_id")),b.get("confirmed"),keys,b.get("include_memory",False))
   finally:self.busy.release()
  if op=="kaggle.settings":return {"enabled":self.kaggle.enabled(p)}
  if op=="kaggle.configure":return self.kaggle.configure(p,b["enabled"])
  if op=="kaggle.list":return self.kaggle.list(p)
  if op=="kaggle.start":return self.kaggle.start(p,b["competition"],b.get("files"),b.get("confirmed"))
  if op=="research.list":return self.archive.list(p)
  if op=="research.link":return self.archive.link(p,b["goal"])
  if op=="research.capture":return self.archive.capture(p,b["goal"])
  if op=="research.get":return self.archive.get(p,b["id"])
  if op=="research.competitions":return self.archive.competitions(p)
  if op=="messages.page":return self.ws.message_page(p,b.get("limit",60),b.get("before"))
  if op=="note.add":return {"id":self.ws.add_message(p,"note",b["text"])}
  if op=="guidance.save":return {"text":self.paper.instructions(p,b["text"])}
  if op=="paper.save":self.paper.save(p,b["paper"]);return {"saved":True,"revision":self.academic.snapshot(p,b["paper"])}
  if op=="formula.add":return {"id":self.paper.add_formula(p,b["name"],b["latex"])}
  if op=="graph.add":return {"id":self.paper.add_graph(p,b["name"],b["chart"],b["csv"])}
  if op=="library.remove":self.paper.remove(p,b["id"]);return {"removed":True}
  if op=="library.draft_preview":
   with self.ws.db() as c:self.ws.require(c,p)
   kind=b["kind"]
   if kind=="equation":data=equation_png(b["latex"])
   elif kind=="figure":
    name=b["name"]
    if not isinstance(name,str) or not name.strip() or len(name)>200:raise ValueError("Enter a figure name (up to 200 characters)")
    data=plot_png({"name":name,"chart":b["chart"],**parse_graph(b["chart"],b["csv"])})
   else:raise ValueError("Unsupported preview kind")
   return {"data":base64.b64encode(data).decode()}
  if op=="attachment.image":
   import io
   from PIL import Image,ImageOps
   name,raw=self.ws.download(p,b["id"])
   if len(raw)>12*1024*1024 or Path(name).suffix.lower() not in (".png",".jpg",".jpeg",".webp"):raise ValueError("Preview supports PNG, JPEG or WebP up to 12 MiB")
   try:
    with Image.open(io.BytesIO(raw)) as im:
     if im.format not in ("PNG","JPEG","WEBP") or im.width*im.height>16_000_000:raise ValueError("Unsupported image format or dimensions")
     image=ImageOps.exif_transpose(im);image.thumbnail((1200,900));out=io.BytesIO()
     image.convert("RGBA" if "A" in image.getbands() else "RGB").save(out,format="PNG")
   except (OSError,Image.DecompressionBombError):raise ValueError("Unable to decode image") from None
   return {"name":name,"data":base64.b64encode(out.getvalue()).decode()}
  if op=="library.preview":
   for x in self.paper.formulas(p):
    if x["id"]==b["id"]:return {"data":base64.b64encode(equation_png(x["latex"])).decode()}
   for x in self.paper.graphs(p):
    if x["id"]==b["id"]:return {"data":base64.b64encode(plot_png(x)).decode()}
   raise ValueError("Item not found")
  if op=="paper.export":
   d=(self.paper.load(p),self.paper.formulas(p),self.paper.graphs(p));fmt=b["format"]
   if fmt=="tex":data=latex_source(*d).encode()
   elif fmt in ("pdf","zip","docx"):
    with tempfile.TemporaryDirectory() as t:
     path=Path(t)/("paper."+fmt);({"pdf":export_pdf,"zip":export_bundle,"docx":word_export}[fmt])(path,*d);data=path.read_bytes()
   else:raise ValueError("Unsupported export")
   out={"name":"paper."+fmt,"data":base64.b64encode(data).decode()}
   if b.get("save_to_project") is True:
    with tempfile.TemporaryDirectory() as t:
     path=Path(t)/out["name"];path.write_bytes(data);out["attachment"]=self.ws.upload(p,path)
   return out
  if op=="attachment.add":
   n=b["name"]
   if not isinstance(n,str) or not 1<=len(n)<=180 or n in (".","..") or re.search(r'[\\/:*?"<>|\x00-\x1f]',n) or n[-1] in ". ":raise ValueError("Invalid attachment name")
   data=base64.b64decode(b["data"],validate=True)
   if len(data)>25*1024*1024:raise ValueError("File exceeds 25 MiB")
   with tempfile.TemporaryDirectory() as d:
    path=Path(d)/n;path.write_bytes(data);q=self.ws.upload(p,path)
   return {"id":q}
  if op=="attachment.download":
   name,data=self.ws.download(p,b["id"]);return {"name":name,"data":base64.b64encode(data).decode()}
  if op=="attachment.preview":return {"text":self.ws.preview(p,b["id"])}
  if op=="providers":return self.providers()
  if op in ("provider.key","provider.forget"):
   name=b["provider"]
   if name not in PROFILES:raise ValueError("Unknown provider")
   with self.lock:
    if op=="provider.key":
     k=b["key"].strip()
     if not 1<=len(k)<=4096 or any(ord(c)<32 for c in k):raise ValueError("Invalid key")
     self.keys[name]=k
    else:self.keys.pop(name,None)
    self.states.pop(name,None)
   return self.providers()
  if op=="chat.send":
   if b.get("confirmed") is not True:raise PermissionError("Confirm provider request first")
   name=b["provider"];text=b["text"];model=b["model"]
   if name not in PROFILES:raise ValueError("Unknown provider")
   if not isinstance(model,str) or not 1<=len(model)<=256:raise ValueError("Invalid model ID")
   if not self.busy.acquire(blocking=False):raise ValueError("A provider request is already active")
   try:
    with self.lock:key=self.keys.get(name)
    self.ws.add_message(p,"user",text,name)
    started=time.monotonic()
    def timing():return (model,round((time.monotonic()-started)*1000),None,"single")
    try:reply=send(name,model,self.thesis.compose(p,text,b.get("context_id")),True,session_key=key,**({'effort':b['effort']} if b.get('effort','default')!='default' else {}))
    except Exception as e:
     msg=str(e) if isinstance(e,RuntimeError) and str(e).startswith(("Provider HTTP ","Provider network failure","Missing ")) else type(e).__name__
     with self.lock:self.states[name]="Request failed · "+msg
     self.ws.add_message(p,"error",msg,name,timing=timing())
     return {"ok":False,"message":msg}
    self.ws.add_message(p,"assistant",reply,name,timing=timing())
    with self.lock:self.states[name]="Response verified"
    return {"ok":True}
   finally:self.busy.release()
  if op=="tasks.list":return self.tasks.list()
  if op=="tasks.start":
   if p is not None:
    if b.get("confirmed") is not True:raise PermissionError("Confirm native task execution")
    self.archive.link(p,b["goal"])
   return self.tasks.start(b["goal"],b["budget"],b.get("confirmed"),p,b.get("lanes",1))
  if op=="tasks.stop_resident":return self.tasks.stop_resident(b.get("confirmed"))
  if op=="monitor":
   s=read_snapshot(self.repo)
   # Do not expose raw paths or unbounded internal trace data.
   return {k:s[k] for k in ("state","alive","pid","trial","heartbeat","elapsed","remaining","duration","results","advisors","events","logs","warnings")}
  raise ValueError("Unknown operation")
