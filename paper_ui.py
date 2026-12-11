"""Paper Studio: local structured authoring and explicit exports."""
import base64,concurrent.futures as cf,tkinter as tk
from tkinter import ttk,messagebox,filedialog,simpledialog
from paper_store import PaperStore,FORMULAS
from ui_icons import decorate_tabs,icon
from paper_export import latex_source,export_bundle,export_pdf,plot_png,equation_png,atomic_output
class PaperStudio:
 def __init__(self,parent,root,projects):
  self.root=root;self.projects=projects;self.store=PaperStore(projects.store);self.project=None;self.ids=[];self.items=[];self.image=None;self.pool=cf.ThreadPoolExecutor(max_workers=1);self.future=None;self.closed=False;self.dirty=False
  f=ttk.Frame(parent,padding=10);parent.add(f,text="Paper studio");self.frame=f
  top=ttk.Frame(f);top.pack(fill="x",pady=(0,8))
  ttk.Label(top,text="Paper Studio",font=("Segoe UI Semibold",16)).pack(side="left")
  self.choice=tk.StringVar();self.picker=ttk.Combobox(top,textvariable=self.choice,state="readonly",width=24);self.picker.pack(side="right");self.picker.bind("<<ComboboxSelected>>",self.select)
  ttk.Button(top,text="Refresh projects",command=self.refresh).pack(side="right",padx=8)
  tabs=ttk.Notebook(f);tabs.pack(fill="both",expand=True)
  editor=ttk.Frame(tabs,padding=8);tabs.add(editor,text="Manuscript")
  self.fields={}
  for key,label in (("title","Title"),("authors","Authors")):
   row=ttk.Frame(editor);row.pack(fill="x",pady=2);ttk.Label(row,text=label,width=10).pack(side="left");v=tk.StringVar();self.fields[key]=v;ttk.Entry(row,textvariable=v).pack(side="left",fill="x",expand=True);v.trace_add("write",self.changed)
  self.editors=ttk.Notebook(editor)
  for key,label in (("abstract","Abstract"),("body","Sections"),("references","References")):
   panel=ttk.Frame(self.editors);self.editors.add(panel,text=label);t=self.text(panel,5);self.fields[key]=t;t.bind("<<Modified>>",self.modified)
  buttons=ttk.Frame(editor);buttons.pack(fill="x",pady=4)
  self.button_icons=[]
  for label,cmd,k in (("Save paper",self.save,"save"),("LaTeX source",self.source,"paper"),("Export ZIP",lambda:self.export("zip"),"export"),("Export PDF",lambda:self.export("pdf"),"export")):
   im=icon(buttons,k);self.button_icons.append(im);ttk.Button(buttons,text=label,command=cmd,image=im,compound="left").pack(side="left",padx=(0,6))
  self.editors.pack(fill="both",expand=True,pady=4)
  library=ttk.Frame(tabs,padding=8);tabs.add(library,text="Equations & graphs")
  left=ttk.Frame(library);left.pack(side="left",fill="y");right=ttk.Frame(library);right.pack(side="left",fill="both",expand=True,padx=10)
  self.list=tk.Listbox(left,width=27,height=8,bg="#151f2d",fg="#e9f1fb",exportselection=False);self.list.pack(fill="both",expand=True)
  self.list.bind("<<ListboxSelect>>",self.preview)
  self.template=tk.StringVar(value="MAE");ttk.Combobox(left,textvariable=self.template,values=list(FORMULAS),state="readonly",width=23).pack(fill="x",pady=4)
  for label,cmd in (("Add equation template",self.add_template),("Add custom equation",self.add_equation),("Add CSV graph",self.add_graph),("Remove library item",self.remove)):ttk.Button(left,text=label,command=cmd).pack(fill="x",pady=2)
  self.preview_label=ttk.Label(right,text="Select an equation or figure to preview.",anchor="center");self.preview_label.pack(fill="both",expand=True)
  instructions=ttk.Frame(tabs,padding=8);tabs.add(instructions,text="Agent instructions")
  ttk.Label(instructions,text="Project-specific research guidance. Save locally, then explicitly insert into a chat draft.",wraplength=680).pack(anchor="w",pady=(0,5))
  self.guidance=self.text(instructions,8);self.guidance.bind("<<Modified>>",self.modified)
  row=ttk.Frame(instructions);row.pack(fill="x",pady=4)
  ttk.Button(row,text="Save instructions",command=self.save).pack(side="left")
  ttk.Button(row,text="Insert into project chat",command=self.insert_guidance).pack(side="left",padx=8)
  self.status=tk.StringVar(value="Select an existing project. Create projects in Projects & chat.");ttk.Label(f,textvariable=self.status,wraplength=780).pack(anchor="w",pady=(5,0))
  decorate_tabs(tabs,{"Manuscript":"paper","Equations & graphs":"formula","Agent instructions":"bot"})
  self.refresh()
 def text(self,parent,height):
  t=tk.Text(parent,height=height,bg="#151f2d",fg="#e9f1fb",insertbackground="white",wrap="word",undo=True,font=("Segoe UI",10));sb=ttk.Scrollbar(parent,command=t.yview);t.configure(yscrollcommand=sb.set);sb.pack(side="right",fill="y");t.pack(fill="both",expand=True);return t
 def changed(self,*a):
  if self.project:self.dirty=True
 def modified(self,e):
  if e.widget.edit_modified():self.changed();e.widget.edit_modified(False)
 def refresh(self):
  ps=self.projects.store.projects();self.ids=[p["id"] for p in ps];self.picker["values"]=[p["name"] for p in ps]
  if self.project in self.ids:self.picker.current(self.ids.index(self.project));return
  if self.ids:self.picker.current(0);self.select()
 def select(self,e=None):
  i=self.picker.current()
  if i<0:return
  q=self.ids[i]
  if q==self.project:return
  if self.dirty and not messagebox.askyesno("Switch project","Discard unsaved manuscript/instruction edits?",parent=self.root):
   if self.project in self.ids:self.picker.current(self.ids.index(self.project))
   return
  self.project=q;self.load()
 def load(self):
  p=self.store.load(self.project)
  for k,w in self.fields.items():
   if isinstance(w,tk.StringVar):w.set(p[k])
   else:w.delete("1.0","end");w.insert("1.0",p[k]);w.edit_modified(False)
  self.guidance.delete("1.0","end");self.guidance.insert("1.0",self.store.instructions(self.project));self.guidance.edit_modified(False);self.dirty=False;self.reload_library()
 def draft(self):
  return {k:w.get() if isinstance(w,tk.StringVar) else w.get("1.0","end-1c") for k,w in self.fields.items()}
 def save(self):
  if not self.project:return False
  try:self.store.save(self.project,self.draft());self.store.instructions(self.project,self.guidance.get("1.0","end-1c"));self.dirty=False;self.status.set("Saved to this project's local workspace.");return True
  except (ValueError,OSError) as e:messagebox.showerror("Paper studio",str(e),parent=self.root);return False
 def reload_library(self):
  self.items=[("Equation",f) for f in self.store.formulas(self.project)]+[("Graph",g) for g in self.store.graphs(self.project)]
  self.list.delete(0,"end")
  for k,x in self.items:self.list.insert("end",k+" · "+x["name"])
  self.image=None;self.preview_label.configure(image="",text="Select an equation or figure to preview.")
 def run_edit(self,fn):
  if not self.project:return
  try:fn();self.reload_library()
  except (ValueError,OSError) as e:messagebox.showerror("Library",str(e),parent=self.root)
 def add_template(self):
  k=self.template.get();self.run_edit(lambda:self.store.add_formula(self.project,k,FORMULAS[k]))
 def add_equation(self):
  if not self.project:return
  name=simpledialog.askstring("Equation","Name",parent=self.root)
  if not name:return
  s=simpledialog.askstring("LaTeX equation","Enter one math expression (no dollar delimiters)",parent=self.root)
  if s:self.run_edit(lambda:self.store.add_formula(self.project,name,s))
 def add_graph(self):
  if not self.project:return
  p=filedialog.askopenfilename(parent=self.root,filetypes=[("CSV data","*.csv")])
  if not p:return
  kind=simpledialog.askstring("Graph type","line, scatter, bar, or histogram",initialvalue="line",parent=self.root)
  if not kind:return
  name=simpledialog.askstring("Figure caption","Caption",initialvalue="Research results",parent=self.root)
  if not name:return
  def add():
   from pathlib import Path
   src=Path(p)
   if src.stat().st_size>500000:raise ValueError("CSV exceeds 500 KB.")
   self.store.add_graph(self.project,name,kind.strip().lower(),src.read_text(encoding="utf-8-sig"))
  self.run_edit(add)
 def preview(self,e=None):
  a=self.list.curselection()
  if not a:return
  k,x=self.items[a[0]]
  try:
   b=equation_png(x["latex"]) if k=="Equation" else plot_png(x)
   image=tk.PhotoImage(data=base64.b64encode(b));factor=max(1,(image.width()+479)//480,(image.height()+229)//230);self.image=image.subsample(factor,factor);self.preview_label.configure(image=self.image,text="")
  except Exception:self.preview_label.configure(image="",text="Preview unavailable.")
 def remove(self):
  a=self.list.curselection()
  if a and messagebox.askyesno("Remove library item","Remove this item from this project?",parent=self.root):self.run_edit(lambda:self.store.remove(self.project,self.items[a[0]][1]["id"]))
 def data(self):
  return self.draft(),self.store.formulas(self.project),self.store.graphs(self.project)
 def source(self):
  if not self.project:return
  try:s=latex_source(*self.data())
  except ValueError as e:messagebox.showerror("LaTeX",str(e),parent=self.root);return
  w=tk.Toplevel(self.root);w.title("Editable LaTeX source");w.geometry("780x540");editor=self.text(w,18);editor.insert("1.0",s)
  def save_tex():
   p=filedialog.asksaveasfilename(parent=w,defaultextension=".tex",filetypes=[("LaTeX source","*.tex")])
   if p:
    try:atomic_output(p,lambda q:q.write_text(editor.get("1.0","end-1c"),encoding="utf-8"))
    except OSError as e:messagebox.showerror("Export",str(e),parent=w)
  ttk.Button(w,text="Save .tex (use ZIP for figures)",command=save_tex).pack(pady=5)
 def export(self,kind):
  if not self.project or self.future is not None:return
  if not self.save():return
  suffix="."+kind;p=filedialog.asksaveasfilename(parent=self.root,defaultextension=suffix,filetypes=[(kind.upper(), "*"+suffix)])
  if not p:return
  data=self.data();self.status.set("Exporting local "+kind.upper()+"…")
  self.future=self.pool.submit(export_bundle if kind=="zip" else export_pdf,p,*data);self.root.after(100,self.poll)
 def poll(self):
  if self.closed:return
  if not self.future.done():self.root.after(100,self.poll);return
  try:self.future.result();self.status.set("Export saved. PDF is a structured draft; ZIP contains full TeX source and assets.")
  except Exception as e:self.status.set("Export failed: "+type(e).__name__)
  self.future=None
 def insert_guidance(self):
  if not self.project or not self.save():return
  if not messagebox.askyesno("Insert guidance","Add the saved instructions to this project's editable chat draft? Nothing will be sent.",parent=self.root):return
  if self.projects.project!=self.project:
   if self.projects.input.get("1.0","end-1c").strip() and not messagebox.askyesno("Switch chat project","Discard the unsent draft in the other project?",parent=self.root):return
   self.projects.input.delete("1.0","end")
   self.projects.project=self.project;self.projects.refresh()
  self.projects.input.insert("end","\n\n[Project research instructions]\n"+self.store.instructions(self.project));self.status.set("Instructions inserted into the local chat draft.")
 def close(self):
  self.closed=True;self.pool.shutdown(wait=False,cancel_futures=True)
