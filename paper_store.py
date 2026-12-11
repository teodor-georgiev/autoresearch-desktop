"""Project-scoped papers, equation/figure library and agent guidance."""
import csv,io,json,math,re,time,uuid
FORMULAS={
 "MAE":r"\mathrm{MAE}=\frac{1}{n}\sum_{i=1}^{n}|y_i-\hat{y}_i|",
 "RMSE":r"\mathrm{RMSE}=\sqrt{\frac{1}{n}\sum_{i=1}^{n}(y_i-\hat{y}_i)^2}",
 "MSE":r"\mathrm{MSE}=\frac{1}{n}\sum_{i=1}^{n}(y_i-\hat{y}_i)^2",
 "WMAE":r"\mathrm{WMAE}=\frac{\sum_i w_i|y_i-\hat{y}_i|}{\sum_i w_i}",
 "Linear regression":r"\hat{y}=\beta_0+\sum_{j=1}^{p}\beta_j x_j",
 "Pearson correlation":r"r=\frac{\sum_i(x_i-\bar{x})(y_i-\bar{y})}{\sqrt{\sum_i(x_i-\bar{x})^2\sum_i(y_i-\bar{y})^2}}",
 "F1 score":r"F_1=2\frac{PR}{P+R}",
 "Ridge objective":r"\min_{\beta}\;\|y-X\beta\|_2^2+\lambda\|\beta\|_2^2",
 "Softmax":r"p_i=\frac{e^{z_i}}{\sum_j e^{z_j}}",
 "Sharpe ratio":r"S=\frac{\mathbb{E}[R-R_f]}{\sigma(R-R_f)}"}
DEFAULT={"title":"Untitled research paper","authors":"","abstract":"","body":"# Introduction\n\n# Related work\n\n# Methods\n\n# Experiments\n\n# Results\n\n# Limitations\n\n# Conclusion","references":""}
SAFE_COMMANDS=set("mathrm mathbf mathit mathbb mathcal mathsf mathtt text operatorname frac dfrac tfrac sqrt sum prod int lim min max arg log ln exp sin cos tan hat bar overline tilde vec dot ddot left right big Big bigg Bigg cdot times div pm mp le leq ge geq neq approx sim equiv in notin subset subseteq cup cap emptyset infty partial nabla alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu xi pi varpi rho sigma tau upsilon phi varphi chi psi omega Gamma Delta Theta Lambda Xi Pi Sigma Phi Psi Omega ell ldots cdots dots quad qquad lvert rvert vert langle rangle lbrace rbrace lfloor rfloor lceil rceil".split())
def validate_formula(s):
 if not isinstance(s,str) or not 1<=len(s)<=500 or any(x in s for x in ("\n","\r","$","%","#","&","~","^^")):raise ValueError("Enter one math expression without dollar delimiters.")
 if any(c not in SAFE_COMMANDS for c in re.findall(r"\\([A-Za-z]+)",s)):raise ValueError("Unsupported LaTeX command.")
 if any(c not in ",;:! {}_|" for c in re.findall(r"\\([^A-Za-z])",s)):raise ValueError("Unsupported LaTeX escape.")
 if re.search(r"[\x00-\x1f]",s):raise ValueError("Control characters not allowed.")
 from matplotlib.mathtext import MathTextParser
 try:MathTextParser("path").parse("$"+s+"$",dpi=100)
 except Exception:raise ValueError("Expression is not supported by the built-in math renderer.") from None
 return s
def parse_graph(kind,source):
 if kind not in ("line","scatter","bar","histogram") or not isinstance(source,str) or len(source)>500000:raise ValueError("Choose a supported graph and bounded CSV input.")
 try:
  rows=list(csv.reader(io.StringIO(source)));cols=1 if kind=="histogram" else 2
  if len(rows)<2 or len(rows)>10001 or len(rows[0])!=cols:raise ValueError
  labels=[s.strip()[:80] for s in rows[0]]
  if any(not x for x in labels):raise ValueError
  data=[]
  for r in rows[1:]:
   if len(r)!=cols:raise ValueError
   v=[float(s) for s in r]
   if not all(math.isfinite(x) and abs(x)<=1e100 for x in v):raise ValueError
   data.append(v)
  return {"labels":labels,"data":data}
 except (csv.Error,ValueError,OverflowError):raise ValueError("CSV needs a header and 1–10,000 finite numeric rows; histogram uses one column, other charts two.") from None
class PaperStore:
 def __init__(self,workspace):
  self.ws=workspace
  with self.ws.db() as c:c.executescript("""CREATE TABLE IF NOT EXISTS papers(project TEXT PRIMARY KEY,body TEXT NOT NULL,updated REAL NOT NULL,FOREIGN KEY(project) REFERENCES projects(id));CREATE TABLE IF NOT EXISTS paper_library(id TEXT PRIMARY KEY,project TEXT NOT NULL,kind TEXT NOT NULL,name TEXT NOT NULL,body TEXT NOT NULL,created REAL NOT NULL,FOREIGN KEY(project) REFERENCES projects(id));CREATE TABLE IF NOT EXISTS agent_guidance(project TEXT PRIMARY KEY,body TEXT NOT NULL,updated REAL NOT NULL,FOREIGN KEY(project) REFERENCES projects(id));""")
 def load(self,project):
  with self.ws.db() as c:
   self.ws.require(c,project);r=c.execute("SELECT body FROM papers WHERE project=?",(project,)).fetchone()
   return json.loads(r[0]) if r else dict(DEFAULT)
 def save(self,project,paper):
  if set(paper)!=set(DEFAULT) or any(not isinstance(v,str) or len(v)>60000 for v in paper.values()) or not paper["title"].strip() or len(paper["title"])>300 or len(paper["authors"])>500:raise ValueError("Invalid paper fields or document too large.")
  with self.ws.db() as c:
   self.ws.require(c,project);c.execute("INSERT INTO papers VALUES(?,?,?) ON CONFLICT(project) DO UPDATE SET body=excluded.body,updated=excluded.updated",(project,json.dumps(paper),time.time()))
 def instructions(self,project,text=None):
  with self.ws.db() as c:
   self.ws.require(c,project)
   if text is not None:
    if not isinstance(text,str) or len(text)>12000:raise ValueError("Instructions exceed 12,000 characters.")
    c.execute("INSERT INTO agent_guidance VALUES(?,?,?) ON CONFLICT(project) DO UPDATE SET body=excluded.body,updated=excluded.updated",(project,text,time.time()))
    return text
   r=c.execute("SELECT body FROM agent_guidance WHERE project=?",(project,)).fetchone();return r[0] if r else ""
 def add(self,project,kind,name,body):
  if not isinstance(name,str) or not 1<=len(name.strip())<=120:raise ValueError("Enter a library item name.")
  q=uuid.uuid4().hex
  with self.ws.db() as c:
   self.ws.require(c,project);c.execute("INSERT INTO paper_library VALUES(?,?,?,?,?,?)",(q,project,kind,name.strip(),json.dumps(body),time.time()))
  return q
 def add_formula(self,p,name,s):return self.add(p,"formula",name,{"latex":validate_formula(s)})
 def add_graph(self,p,name,kind,source):return self.add(p,"graph",name,{"chart":kind,**parse_graph(kind,source)})
 def library(self,p,kind):
  with self.ws.db() as c:
   self.ws.require(c,p);return [{"id":r["id"],"name":r["name"],**json.loads(r["body"])} for r in c.execute("SELECT * FROM paper_library WHERE project=? AND kind=? ORDER BY created,id",(p,kind))]
 def formulas(self,p):return self.library(p,"formula")
 def graphs(self,p):return self.library(p,"graph")
 def remove(self,p,q):
  with self.ws.db() as c:
   self.ws.require(c,p);c.execute("DELETE FROM paper_library WHERE project=? AND id=?",(p,q))
