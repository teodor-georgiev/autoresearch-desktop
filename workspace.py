"""Project-local journal and attachments; no provider credentials or execution."""
import sqlite3,uuid,time,hashlib,os,sys,subprocess
from pathlib import Path
from contextlib import contextmanager,closing
MAX_FILE=25*1024*1024
class Workspace:
 def __init__(self,root):
  self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True)
  with self.db() as c:c.executescript("""CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY,name TEXT NOT NULL,created REAL NOT NULL); CREATE TABLE IF NOT EXISTS messages(id TEXT PRIMARY KEY,project TEXT NOT NULL,role TEXT NOT NULL,text TEXT NOT NULL,provider TEXT,created REAL NOT NULL,FOREIGN KEY(project) REFERENCES projects(id)); CREATE TABLE IF NOT EXISTS attachments(id TEXT PRIMARY KEY,project TEXT NOT NULL,name TEXT NOT NULL,bytes INTEGER NOT NULL,sha256 TEXT NOT NULL,created REAL NOT NULL,FOREIGN KEY(project) REFERENCES projects(id)); CREATE INDEX IF NOT EXISTS messages_project_order ON messages(project,created,id); CREATE TABLE IF NOT EXISTS message_timings(message TEXT PRIMARY KEY,model TEXT NOT NULL,duration_ms INTEGER NOT NULL,first_chunk_ms INTEGER,response_mode TEXT NOT NULL,FOREIGN KEY(message) REFERENCES messages(id));""")
 @contextmanager
 def db(self):
  with closing(sqlite3.connect(self.root/"workspace.sqlite",timeout=5)) as c:
   c.row_factory=sqlite3.Row;c.execute("PRAGMA foreign_keys=ON")
   with c:yield c
 def create_project(self,name):
  name=name.strip()
  if not 1<=len(name)<=100:raise ValueError("Project name must have 1–100 characters.")
  q=uuid.uuid4().hex
  with self.db() as c:c.execute("INSERT INTO projects VALUES(?,?,?)",(q,name,time.time()))
  return q
 def projects(self):
  with self.db() as c:return [dict(r) for r in c.execute("SELECT * FROM projects ORDER BY created DESC")]
 def require(self,c,project):
  if not isinstance(project,str) or not c.execute("SELECT 1 FROM projects WHERE id=?",(project,)).fetchone():raise ValueError("Unknown project")
 def messages(self,project):
  with self.db() as c:
   self.require(c,project)
   return [dict(r) for r in c.execute("SELECT m.*,t.model,t.duration_ms,t.first_chunk_ms,t.response_mode FROM messages m LEFT JOIN message_timings t ON t.message=m.id WHERE m.project=? ORDER BY m.created,m.id",(project,))]
 def message_page(self,project,limit=60,before=None):
  if type(limit) is not int or not 1<=limit<=200:raise ValueError("Invalid history page size")
  with self.db() as c:
   self.require(c,project)
   params=[project]
   sql="SELECT m.*,t.model,t.duration_ms,t.first_chunk_ms,t.response_mode FROM messages m LEFT JOIN message_timings t ON t.message=m.id WHERE m.project=?"
   if before is not None:
    if not isinstance(before,str):raise ValueError("Invalid history cursor")
    cursor=c.execute("SELECT created,id FROM messages WHERE project=? AND id=?",(project,before)).fetchone()
    if cursor is None:raise ValueError("Unknown history cursor")
    sql+=" AND (m.created,m.id)<(?,?)";params.extend((cursor["created"],cursor["id"]))
   rows=[dict(r) for r in c.execute(sql+" ORDER BY m.created DESC,m.id DESC LIMIT ?",(*params,limit+1))]
  more=len(rows)>limit
  rows=list(reversed(rows[:limit]))
  return {"messages":rows,"has_more":more}
 def add_message(self,project,role,text,provider=None,timing=None):
  if timing is not None:
   model,duration,first,mode=timing
   if role not in ("assistant","error") or not isinstance(model,str) or not 1<=len(model)<=256 or type(duration) is not int or duration<0 or (first is not None and (type(first) is not int or not 0<=first<=duration)) or mode not in ("stream","single"):raise ValueError("Invalid response timing")
  if role not in ("user","assistant","note","error") or not isinstance(text,str) or not 1<=len(text)<=50000:raise ValueError("Invalid message")
  q=uuid.uuid4().hex
  with self.db() as c:
   self.require(c,project);c.execute("INSERT INTO messages VALUES(?,?,?,?,?,?)",(q,project,role,text,provider,time.time()))
   if timing is not None:c.execute("INSERT INTO message_timings VALUES(?,?,?,?,?)",(q,*timing))
  return q
 def attachments(self,project):
  with self.db() as c:
   self.require(c,project);return [dict(r) for r in c.execute("SELECT * FROM attachments WHERE project=? ORDER BY created DESC",(project,))]
 def upload(self,project,source):
  p=Path(source)
  if not p.is_file() or p.is_symlink() or p.stat().st_size>MAX_FILE:raise ValueError("Select a regular file no larger than 25 MiB.")
  with self.db() as c:self.require(c,project)
  q=uuid.uuid4().hex;d=self.root/"files"/project;d.mkdir(parents=True,exist_ok=True);target=d/q;tmp=d/(q+".tmp")
  n=0;h=hashlib.sha256()
  try:
   with p.open("rb") as src,tmp.open("xb") as dst:
    while chunk:=src.read(65536):
     n+=len(chunk)
     if n>MAX_FILE:raise ValueError("File exceeds size limit")
     h.update(chunk);dst.write(chunk)
   os.replace(tmp,target)
   with self.db() as c:c.execute("INSERT INTO attachments VALUES(?,?,?,?,?,?)",(q,project,p.name,n,h.hexdigest(),time.time()))
  except Exception:
   tmp.unlink(missing_ok=True);target.unlink(missing_ok=True);raise
  return q
 def download(self,project,attachment):
  with self.db() as c:
   self.require(c,project);r=c.execute("SELECT * FROM attachments WHERE project=? AND id=?",(project,attachment)).fetchone()
  if not r:raise ValueError("Attachment is not in this project")
  p=self.root/"files"/project/attachment
  if p.stat().st_size!=r["bytes"] or r["bytes"]>MAX_FILE:raise ValueError("Attachment integrity check failed")
  data=p.read_bytes()
  if hashlib.sha256(data).hexdigest()!=r["sha256"]:raise ValueError("Attachment integrity check failed")
  return r["name"],data
 def preview(self,project,attachment):
  with self.db() as c:
   self.require(c,project);r=c.execute("SELECT * FROM attachments WHERE project=? AND id=?",(project,attachment)).fetchone()
  if not r:raise ValueError("Attachment is not in this project")
  if Path(r["name"]).suffix.lower()==".pdf":
   if r["bytes"]>5*1024*1024:raise ValueError("PDF preview limited to 5 MiB")
   _,data=self.download(project,attachment)
   try:
    proc=subprocess.run([sys.executable,str(Path(__file__).with_name("pdf_preview.py"))],input=data,capture_output=True,timeout=15,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
   except subprocess.TimeoutExpired:raise ValueError("PDF text extraction timed out") from None
   if proc.returncode or len(proc.stdout)>131072:raise ValueError("PDF preview unavailable: encrypted, scanned or invalid document")
   return proc.stdout.decode("utf-8")
  if r["bytes"]>32768:raise ValueError("Chat preview supports text files up to 32 KiB")
  if Path(r["name"]).suffix.lower() not in (".txt",".md",".csv",".json",".py",".yaml",".yml",".log",".tsv"):raise ValueError("Binary or unsupported attachment stays local")
  b=(self.root/"files"/project/attachment).read_bytes()
  if len(b)!=r["bytes"] or hashlib.sha256(b).hexdigest()!=r["sha256"]:raise ValueError("Attachment integrity check failed")
  try:return b.decode("utf-8-sig")
  except UnicodeError:raise ValueError("Preview requires UTF-8 text")
