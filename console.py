"""Native AutoResearch Desktop console; local read-only monitoring."""
import argparse,concurrent.futures as cf,datetime,json,os,pathlib,tkinter as tk
from tkinter import ttk
from console_data import read_snapshot
from project_ui import Projects
from paper_ui import PaperStudio
from ui_icons import decorate_tabs,icon
BG="#0e1520";PANEL="#151f2d";BORDER="#263447";FG="#e9f1fb";MUTED="#9babc0";ACCENT="#5bd5b3";WARN="#f2bc72"
def stamp(t):
 try:return datetime.datetime.fromtimestamp(float(t)).strftime("%H:%M:%S")
 except (TypeError,ValueError,OSError):return "-"
def duration(s):
 s=max(0,int(s));return f"{s//3600:02d}:{s%3600//60:02d}:{s%60:02d}"
class Console:
 def __init__(self,root,repo,auto=True,workspace=None):
  self.root=root;self.repo=pathlib.Path(repo);self.executor=cf.ThreadPoolExecutor(max_workers=1);self.future=None;self.closed=False;self.after_id=None
  root.title("AutoResearch Desktop");root.geometry("1180x850");root.minsize(980,740);root.configure(bg=BG);root.protocol("WM_DELETE_WINDOW",self.close)
  style=ttk.Style(root);style.theme_use("clam");style.configure(".",background=BG,foreground=FG,font=("Segoe UI",10));style.configure("TNotebook",background=BG,borderwidth=0);style.configure("TNotebook.Tab",background=PANEL,foreground=MUTED,padding=(9,7));style.map("TNotebook.Tab",background=[("selected",BORDER)],foreground=[("selected",FG)])
  style.configure("Treeview",background=PANEL,fieldbackground=PANEL,foreground=FG,rowheight=29,borderwidth=0);style.configure("Treeview.Heading",background=BORDER,foreground=FG,font=("Segoe UI Semibold",10));style.map("Treeview",background=[("selected","#33546a")]);style.configure("TButton",background=BORDER,foreground=FG,padding=(9,5),bordercolor=BORDER,lightcolor=BORDER,darkcolor=BORDER);style.map("TButton",background=[("active","#34516a")]);style.configure("TEntry",fieldbackground=PANEL,foreground=FG,insertcolor=FG,bordercolor=BORDER,lightcolor=BORDER,darkcolor=BORDER);style.configure("TCombobox",fieldbackground=PANEL,foreground=FG,arrowcolor=FG,background=BORDER,bordercolor=BORDER);style.map("TCombobox",fieldbackground=[("readonly",PANEL)],foreground=[("readonly",FG)],selectbackground=[("readonly",PANEL)],selectforeground=[("readonly",FG)]);root.option_add("*TCombobox*Listbox.background",PANEL);root.option_add("*TCombobox*Listbox.foreground",FG);style.configure("Horizontal.TProgressbar",background=ACCENT,troughcolor=BORDER,borderwidth=0)
  top=tk.Frame(root,bg=BG);top.pack(fill="x",padx=20,pady=(10,6))
  tk.Label(top,text="AUTORESEARCH",font=("Segoe UI Semibold",11),fg=ACCENT,bg=BG).pack(anchor="w")
  row=tk.Frame(top,bg=BG);row.pack(fill="x")
  tk.Label(row,text="Research command center",font=("Segoe UI Semibold",24),fg=FG,bg=BG).pack(side="left")
  ttk.Button(row,text="Open run folder",command=self.open_run).pack(side="right",padx=(8,0));ttk.Button(row,text="Refresh",command=self.refresh).pack(side="right")
  self.subtitle=tk.StringVar(value="Connecting to local research journal");tk.Label(top,textvariable=self.subtitle,bg=BG,fg=MUTED,font=("Segoe UI",10)).pack(anchor="w",pady=(4,0))
  self.status=tk.StringVar(value="Connecting");self.note=tk.StringVar(value="");self.cards={}
  status=tk.Frame(root,bg=PANEL,highlightbackground=BORDER,highlightthickness=1);status.pack(fill="x",padx=24,pady=(0,6))
  tk.Label(status,textvariable=self.status,font=("Segoe UI Semibold",15),fg=ACCENT,bg=PANEL).pack(anchor="w",padx=15,pady=(7,2))
  tk.Label(status,textvariable=self.note,fg=MUTED,bg=PANEL,anchor="w").pack(fill="x",padx=15)
  self.progress=ttk.Progressbar(status,maximum=100);self.progress.pack(fill="x",padx=15,pady=6)
  cards=tk.Frame(root,bg=BG);cards.pack(fill="x",padx=24,pady=(0,6))
  for i,key in enumerate(("Elapsed / remaining","Advisor calls","Verified results","CPU / RAM / disk")):
   cards.grid_columnconfigure(i,weight=1);f=tk.Frame(cards,bg=PANEL,highlightbackground=BORDER,highlightthickness=1);f.grid(row=0,column=i,sticky="nsew",padx=(0 if i==0 else 8,0))
   tk.Label(f,text=key,bg=PANEL,fg=MUTED,font=("Segoe UI",10)).pack(anchor="w",padx=13,pady=(7,2))
   v=tk.StringVar(value="—");self.cards[key]=v;tk.Label(f,textvariable=v,bg=PANEL,fg=FG,font=("Segoe UI Semibold",13)).pack(anchor="w",padx=13,pady=(0,6))
  tabs=ttk.Notebook(root);tabs.pack(fill="both",expand=True,padx=24,pady=(0,6))
  self.projects=Projects(tabs,root,workspace or pathlib.Path(os.environ.get("LOCALAPPDATA",str(pathlib.Path.home())))/"AutoResearch"/"workspace")
  self.paper=PaperStudio(tabs,root,self.projects)
  self.results=self.table(tabs,"Experiments",("Time","Dataset","Recipe","Score","Metric"),(90,135,360,100,120))
  self.advisors=self.table(tabs,"Provider activity",("Time","Dataset","State","Seconds","Provider"),(90,130,145,85,300))
  self.events=self.table(tabs,"Journal",("Time","Event","Detail"),(95,300,300))
  frame=ttk.Frame(tabs);tabs.add(frame,text="Logs");self.log=tk.Text(frame,bg=PANEL,fg=FG,insertbackground=FG,wrap="none",font=("Consolas",10),relief="flat",state="disabled");scroll=ttk.Scrollbar(frame,command=self.log.yview);self.log.configure(yscrollcommand=scroll.set);scroll.pack(side="right",fill="y");self.log.pack(fill="both",expand=True)
  decorate_tabs(tabs,{"Projects & chat":"folder","Providers":"plug","Paper studio":"paper","Experiments":"chart","Provider activity":"activity","Journal":"journal","Logs":"terminal"})
  self.footer=tk.StringVar(value="Local workspace • research monitor is read-only");tk.Label(root,textvariable=self.footer,fg=MUTED,bg=BG,anchor="w").pack(fill="x",padx=24,pady=(0,10))
  if auto:self.refresh()
 def table(self,tabs,name,columns,widths):
  frame=ttk.Frame(tabs);tabs.add(frame,text=name);tree=ttk.Treeview(frame,columns=columns,show="headings",selectmode="browse")
  for c,w in zip(columns,widths):tree.heading(c,text=c);tree.column(c,width=w,minwidth=65,stretch=c in ("Recipe","Provider","Detail"))
  sb=ttk.Scrollbar(frame,command=tree.yview);tree.configure(yscrollcommand=sb.set);sb.pack(side="right",fill="y");tree.pack(fill="both",expand=True);return tree
 def open_run(self):
  p=self.repo/"research_v5/runs/resident-endurance-v1"
  if p.is_dir():os.startfile(str(p))
 def refresh(self):
  if self.closed or self.future is not None:return
  if self.after_id is not None:self.root.after_cancel(self.after_id);self.after_id=None
  self.future=self.executor.submit(read_snapshot,self.repo);self.root.after(100,self.poll)
 def poll(self):
  if self.closed:return
  if not self.future.done():self.root.after(100,self.poll);return
  try:self.render(self.future.result())
  except Exception as e:self.footer.set("Snapshot unavailable: "+type(e).__name__)
  self.future=None;self.after_id=self.root.after(5000,self.refresh)
 def rows(self,tree,data):
  old=tree.selection();tree.delete(*tree.get_children())
  for i,vals in enumerate(data):tree.insert("","end",iid=str(i),values=vals)
  if old and tree.exists(old[0]):tree.selection_set(old[0])
 def render(self,s):
  h=s["heartbeat"];t=s["trial"];r=h.get("resources",{})
  self.status.set(s["state"].replace("_"," ").upper()+"   |   "+("Process verified" if s["alive"] else "No live process verified"))
  self.subtitle.set(str(t.get("provider","Provider not configured"))+"  •  Local desktop  •  PID "+str(s["pid"] or "—"))
  self.note.set("Deadline "+stamp(t.get("deadline"))+"  •  Heartbeat age "+duration(s["heartbeat_age"])+"  •  Read-only monitor")
  self.progress["value"]=100*s["elapsed"]/max(1,s["duration"])
  self.cards["Elapsed / remaining"].set(duration(s["elapsed"])+" / "+duration(s["remaining"]))
  self.cards["Advisor calls"].set(str(h.get("calls",0))+" / "+str(t.get("call_cap","—")))
  self.cards["Verified results"].set(str(len(s["results"]))+"   |   admitted "+str(h.get("admitted",0)))
  self.cards["CPU / RAM / disk"].set(f'{r.get("cpu","—")}% / {r.get("ram_gib",0):.1f} / {r.get("disk_gib",0):.1f} GiB')
  self.rows(self.results,[(stamp(x.get("created")),x.get("task",""),json.dumps(x.get("recipe",{}),separators=(",",":")),str(x.get("score","")),x.get("metric","")) for x in s["results"]])
  self.rows(self.advisors,[(stamp(x.get("created")),x.get("task",""),x.get("receipt",{}).get("state",""),str(round(x.get("receipt",{}).get("seconds",0),1)),x.get("receipt",{}).get("provider","")) for x in s["advisors"]])
  self.rows(self.events,[(stamp(x["created"]),x["kind"],x["state"]) for x in s["events"]])
  log="\n\n".join(k+"\n"+(v or "(empty)") for k,v in s["logs"].items())
  if self.log.get("1.0","end-1c")!=log:self.log.configure(state="normal");self.log.delete("1.0","end");self.log.insert("end",log);self.log.configure(state="disabled")
  self.footer.set((" | ".join(s["warnings"]) if s["warnings"] else "Live journal • refresh every 5 seconds • read-only"))
 def close(self):
  self.closed=True;self.paper.close();self.projects.close();self.executor.shutdown(wait=False,cancel_futures=True);self.root.destroy()
def main():
 p=argparse.ArgumentParser();p.add_argument("--repo",default=os.environ.get("AUTORESEARCH_REPO",str(pathlib.Path.home()/"AutoResearch")));p.add_argument("--workspace");p.add_argument("--smoke",action="store_true");a=p.parse_args()
 if a.smoke:
  root=tk.Tk();root.withdraw();app=Console(root,a.repo,auto=False,workspace=a.workspace);s=read_snapshot(a.repo);app.render(s);root.update_idletasks();assert app.status.get() and app.paper.frame.winfo_exists();print(json.dumps({"state":s["state"],"alive":s["alive"],"pid":s["pid"],"tabs":7,"warnings":s["warnings"],"results":len(s["results"]),"advisors":len(s["advisors"])}));app.close()
 else:
  root=tk.Tk();Console(root,a.repo,workspace=a.workspace);root.mainloop()
if __name__=="__main__":main()
