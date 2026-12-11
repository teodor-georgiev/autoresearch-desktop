"""Bounded model-generated IDE tool plans. No implicit network, host shell or retries."""
import json,re,time,uuid
from provider_chat import send
from research_ide import KINDS,safe_name
from research_live import ROLES
ACTIONS={"search_literature":{"op","query"},"search_web":{"op","query"},"save_artifact":{"op","name","kind","body"},"doi":{"op","doi"},"arxiv":{"op","identifier"},"github":{"op","repo"},"github_file":{"op","repo","commit","path"},"run_python":{"op","name"},"run_r":{"op","name"}}
def validate(plan):
 if not isinstance(plan,dict) or set(plan)!={"actions"} or not isinstance(plan["actions"],list) or not 1<=len(plan["actions"])<=4:raise ValueError("Expected 1–4 typed IDE actions")
 saves={}
 for a in plan["actions"]:
  if not isinstance(a,dict) or a.get("op") not in ACTIONS or set(a)!=ACTIONS[a["op"]] or any(not isinstance(v,str) for v in a.values()):raise ValueError("Invalid tool action")
  op=a["op"]
  if op=="save_artifact":
   name=safe_name(a["name"])
   if name in saves or a["kind"] not in KINDS or len(a["body"].encode())>200000:raise ValueError("Invalid or duplicate artifact")
   saves[name]=a["kind"]
  elif op in ("run_python","run_r"):
   suffix=".r" if op=="run_r" else ".py"
   if a["name"] not in saves or saves[a["name"]]!="code" or not a["name"].lower().endswith(suffix):raise ValueError("Run must refer to a matching code file saved earlier in this plan")
  elif any(len(v)>500 for v in a.values()):raise ValueError("Source identifier too long")
 return plan["actions"]
class IDEAgent:
 def __init__(self,ws,ide,sandbox,live):
  self.ws=ws;self.ide=ide;self.sandbox=sandbox;self.live=live
  with ws.db() as c:c.executescript("""CREATE TABLE IF NOT EXISTS ide_plans(id TEXT PRIMARY KEY,project TEXT,role TEXT,provider TEXT,model TEXT,actions TEXT NOT NULL,state TEXT NOT NULL,receipts TEXT NOT NULL,created REAL,FOREIGN KEY(project) REFERENCES projects(id));""")
 def list(self,p):
  with self.ws.db() as c:
   self.ws.require(c,p);return [{**dict(r),"actions":json.loads(r["actions"]),"receipts":json.loads(r["receipts"])} for r in c.execute("SELECT * FROM ide_plans WHERE project=? ORDER BY created DESC LIMIT 20",(p,))]
 def propose(self,p,role,prompt,confirmed,keys):
  if confirmed is not True:raise PermissionError("Confirm provider plan request")
  if role not in ROLES or not isinstance(prompt,str) or not 1<=len(prompt)<=30000:raise ValueError("Invalid agent request")
  a=next(x for x in self.live.profiles(p) if x["role"]==role)
  instruction=("Return JSON only, object {actions:[...]} with one to four actions using exactly these fields: "+json.dumps({k:sorted(v) for k,v in ACTIONS.items()})+
   ". save_artifact creates a new code, manuscript, note, data, or report file. run_python and run_r may reference only preceding .py and .R code artifacts respectively in this plan. R execution requires a configured R container; do not assume it is available. search_literature queries Crossref; search_web queries Brave if a key is configured. Search results are saved for later review, not automatically trusted. No shell, credentials, private repositories or arbitrary URL tools. DOI/arxiv/GitHub sources must be explicit and publicly accessible. Do not invent citations or claim actions have executed. User will review exact actions before execution. "+ROLES[role]+"\nUser request:\n"+prompt)
  raw=send(a["provider"],a["model"],instruction,True,session_key=keys.get(a["provider"]),effort=a["effort"])
  if raw.startswith("```"):
   m=re.fullmatch(r"```(?:json)?\s*([\s\S]*?)\s*```",raw.strip())
   if not m:raise ValueError("Invalid plan response")
   raw=m[1]
  actions=validate(json.loads(raw))
  q=uuid.uuid4().hex
  with self.ws.db() as c:
   self.ws.require(c,p);c.execute("INSERT INTO ide_plans VALUES(?,?,?,?,?,?,?,?,?)",(q,p,role,a["provider"],a["model"],json.dumps(actions),"proposed","[]",time.time()))
  return {"id":q,"actions":actions,"state":"proposed"}
 def apply(self,p,q,confirmed):
  if confirmed is not True:raise PermissionError("Confirm exact tool plan")
  with self.ws.db() as c:
   self.ws.require(c,p);c.execute("BEGIN IMMEDIATE");r=c.execute("SELECT * FROM ide_plans WHERE project=? AND id=?",(p,q)).fetchone()
   if not r or r["state"]!="proposed":raise ValueError("Plan unavailable or already executed")
   actions=validate({"actions":json.loads(r["actions"])})
   c.execute("UPDATE ide_plans SET state='applying' WHERE id=? AND project=?",(q,p))
  receipts=[];saved={};state="completed"
  for i,a in enumerate(actions):
   try:
    op=a["op"]
    if op=="save_artifact":
     result=self.ide.save(p,a["name"],a["kind"],a["body"],source="assistant");saved[a["name"]]=result
    elif op in ("search_literature","search_web"):result=self.discovery.search(p,"literature" if op=="search_literature" else "web",a["query"],True)
    elif op=="doi":result=self.ide.doi(p,a["doi"],True)
    elif op=="arxiv":result=self.ide.arxiv(p,a["identifier"],True)
    elif op=="github":result=self.ide.github(p,a["repo"],True)
    elif op=="github_file":result=self.ide.github_file(p,a["repo"],a["commit"],a["path"],True)
    else:
     ref=saved[a["name"]];result=self.sandbox.run(p,ref["id"],ref["revision"],True)
     if result["state"]!="completed":raise RuntimeError("Sandbox run did not complete successfully")
    receipts.append({"index":i,"op":op,"state":"completed","result":result})
   except Exception as e:
    receipts.append({"index":i,"op":a["op"],"state":"failed","reason":str(e)[:200] if isinstance(e,(ValueError,PermissionError)) else type(e).__name__});state="partial_failure"
   with self.ws.db() as c:c.execute("UPDATE ide_plans SET receipts=? WHERE project=? AND id=?",(json.dumps(receipts),p,q))
   if state!="completed":break
  with self.ws.db() as c:c.execute("UPDATE ide_plans SET state=? WHERE project=? AND id=?",(state,p,q))
  return {"id":q,"state":state,"receipts":receipts}
