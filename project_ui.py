"""Project workspace UI with explicit, bounded provider chat."""
import concurrent.futures as cf,os,pathlib,tkinter as tk
from tkinter import ttk,filedialog,simpledialog,messagebox
from workspace import Workspace
from provider_chat import PROFILES,availability,send
class Projects:
 def __init__(self,parent,root,workspace):
  self.root=root;self.store=Workspace(workspace);self.pool=cf.ThreadPoolExecutor(max_workers=1);self.future=None;self.closed=False;self.project=None;self.ids=[];self.files=[];self.states={};self.session_keys={}
  frame=ttk.Frame(parent);parent.add(frame,text="Projects & chat");self.frame=frame
  left=ttk.Frame(frame,padding=10);left.pack(side="left",fill="y");right=ttk.Frame(frame,padding=10);right.pack(side="left",fill="both",expand=True)
  ttk.Label(left,text="PROJECTS").pack(anchor="w");self.list=tk.Listbox(left,width=24,height=9,bg="#151f2d",fg="#e9f1fb",exportselection=False);self.list.pack(fill="x",pady=6);self.list.bind("<<ListboxSelect>>",self.select)
  ttk.Button(left,text="+ New project",command=self.create).pack(fill="x")
  ttk.Label(left,text="LOCAL FILES").pack(anchor="w",pady=(16,2));self.attach=tk.Listbox(left,width=24,height=8,bg="#151f2d",fg="#e9f1fb",exportselection=False);self.attach.pack(fill="both",expand=True)
  ttk.Button(left,text="Upload file",command=self.upload).pack(fill="x",pady=5)
  ttk.Button(left,text="Preview / include text",command=self.include).pack(fill="x")
  row=ttk.Frame(right);row.pack(fill="x");self.provider=tk.StringVar(value="Muse Ember");self.model=tk.StringVar(value=PROFILES["Muse Ember"]["model"])
  cb=ttk.Combobox(row,textvariable=self.provider,values=list(PROFILES),state="readonly",width=15);cb.pack(side="left");cb.bind("<<ComboboxSelected>>",lambda e:self.model.set(PROFILES[self.provider.get()]["model"]))
  ttk.Entry(row,textvariable=self.model).pack(side="left",fill="x",expand=True,padx=6)
  self.chat=tk.Text(right,wrap="word",height=9,bg="#151f2d",fg="#e9f1fb",state="disabled",font=("Segoe UI",10));self.chat.pack(fill="both",expand=True,pady=8)
  self.input=tk.Text(right,height=4,wrap="word",bg="#151f2d",fg="#e9f1fb",insertbackground="white");self.input.pack(fill="x")
  controls=ttk.Frame(right);controls.pack(fill="x",pady=6);ttk.Button(controls,text="Save local note",command=self.note).pack(side="left")
  self.send_button=ttk.Button(controls,text="Send to provider",command=self.send);self.send_button.pack(side="right")
  self.status=tk.StringVar(value="Create a project to begin. Files stay local unless included explicitly.");ttk.Label(right,textvariable=self.status,wraplength=600).pack(anchor="w")
  self.refresh()
  providers=ttk.Frame(parent,padding=16);parent.add(providers,text="Providers");self.provider_page=providers
  ttk.Label(providers,text="Provider connections",font=("Segoe UI Semibold",16)).pack(anchor="w")
  ttk.Label(providers,text="Use the selected provider's environment key or enter a session-only key here. Credentials are never saved by this app. A key present is not a verified connection.",wraplength=680).pack(anchor="w",pady=8)
  self.connection=tk.StringVar();ttk.Label(providers,textvariable=self.connection,justify="left").pack(anchor="w",pady=8)
  actions=ttk.Frame(providers);actions.pack(anchor="w")
  ttk.Button(actions,text="Refresh availability",command=self.health).pack(side="left")
  ttk.Button(actions,text="Connect selected provider",command=self.set_key).pack(side="left",padx=6)
  ttk.Button(actions,text="Forget session key",command=self.forget_key).pack(side="left")
  ttk.Label(providers,text="OpenAI, Claude and OpenRouter may incur API charges. Each send requires confirmation. Muse is restricted to the configured :free model; availability is not guaranteed. Select the provider in Projects & chat before connecting. Chat does not execute tools or submit research jobs.",wraplength=650).pack(anchor="w",pady=14)
  self.health()
 def set_key(self):
  p=self.provider.get()
  key=simpledialog.askstring("Connect "+p,"Paste an API key for this session only. It will not be saved.",show="*",parent=self.root)
  if key and key.strip():
   self.session_keys[p]=key.strip();self.states.pop(p,None);self.health()
 def forget_key(self):
  p=self.provider.get();self.session_keys.pop(p,None);self.states.pop(p,None);self.health()
 def health(self):
  self.connection.set("\n\n".join(f"{p} — "+self.states.get(p, "Session key; not tested" if p in self.session_keys else "Environment key; not tested" if a["key_present"] else "Key missing")+"\n"+a["environment"]+"  |  "+a["model"] for p,a in availability().items()))
 def refresh(self):
  ps=self.store.projects();self.ids=[x["id"] for x in ps];self.list.delete(0,"end")
  for x in ps:self.list.insert("end",x["name"])
  if self.project not in self.ids:self.project=self.ids[0] if self.ids else None
  if self.project:self.list.selection_set(self.ids.index(self.project))
  self.render()
 def select(self,e=None):
  a=self.list.curselection()
  if a:self.project=self.ids[a[0]];self.input.delete("1.0","end");self.render()
 def render(self):
  self.chat.configure(state="normal");self.chat.delete("1.0","end");self.attach.delete(0,"end");self.files=[]
  if self.project:
   for m in self.store.messages(self.project):
    self.chat.insert("end",m["role"].upper()+(" · "+m["provider"] if m["provider"] else "")+"\n"+m["text"]+"\n\n")
   for f in self.store.attachments(self.project):self.files.append(f["id"]);self.attach.insert("end",f["name"]+" ("+str(f["bytes"])+" B)")
  self.chat.configure(state="disabled");self.chat.see("end")
 def create(self):
  name=simpledialog.askstring("New research project","Project name",parent=self.root)
  if name:
   try:self.project=self.store.create_project(name);self.refresh()
   except ValueError as e:messagebox.showerror("Project",str(e),parent=self.root)
 def upload(self):
  if not self.project:return
  p=filedialog.askopenfilename(parent=self.root)
  if p:
   try:self.store.upload(self.project,p);self.render();self.status.set("File stored locally. No upload to an AI service.")
   except (ValueError,OSError) as e:messagebox.showerror("Upload",str(e),parent=self.root)
 def include(self):
  a=self.attach.curselection()
  if not self.project or not a:return
  try:t=self.store.preview(self.project,self.files[a[0]])
  except (ValueError,OSError) as e:messagebox.showerror("Attachment",str(e),parent=self.root);return
  if messagebox.askyesno("Include attachment","Add this local UTF-8 file to the editable message? You can inspect or remove the text before sending.",parent=self.root):self.input.insert("end","\n\n[Local attachment text]\n"+t);self.status.set("Review included text before sending.")
 def note(self):
  if not self.project:return
  t=self.input.get("1.0","end-1c").strip()
  if t:
   try:self.store.add_message(self.project,"note",t);self.input.delete("1.0","end");self.render()
   except ValueError as e:messagebox.showerror("Note",str(e),parent=self.root)
 def send(self):
  if not self.project or self.future is not None:return
  t=self.input.get("1.0","end-1c").strip();provider=self.provider.get();model=self.model.get()
  if not t:return
  if provider!="vLLM" and provider not in self.session_keys and not availability()[provider]["key_present"]:messagebox.showinfo("Provider","Use Connect selected provider on the Providers tab, or set "+PROFILES[provider]["env"]+" in your local environment and reopen the app.",parent=self.root);return
  msg="Send this editable message to "+provider+"? "+("API charges may apply." if PROFILES[provider]["paid"] else "Local compute costs apply." if provider=="vLLM" else "Configured free model only.")+" No other project files or history will be included."
  if not messagebox.askyesno("Confirm external request",msg,parent=self.root):return
  project=self.project;session_key=self.session_keys.get(provider)
  try:self.store.add_message(project,"user",t,provider)
  except ValueError as e:messagebox.showerror("Message",str(e),parent=self.root);return
  self.input.delete("1.0","end");self.render();self.status.set("Awaiting provider response…");self.send_button.configure(state="disabled")
  def call():
   try:
    answer=send(provider,model,t,True,session_key=session_key);self.store.add_message(project,"assistant",answer,provider);return provider,"Response received"
   except Exception as e:
    # Do not log arbitrary remote response bodies or headers.
    reason=str(e) if isinstance(e,(RuntimeError,ValueError,PermissionError)) else type(e).__name__
    if not reason.startswith(("Provider HTTP ","Provider network","Missing ","Prompt must","Invalid provider","Only the configured","Explicit send","Response too","Redirect refused")):reason=type(e).__name__
    self.store.add_message(project,"error",reason,provider);return provider,"Request failed: "+reason
  self.future=self.pool.submit(call);self.root.after(100,self.poll)
 def poll(self):
  if self.closed:return
  if not self.future.done():self.root.after(100,self.poll);return
  try:p,status=self.future.result();self.states[p]=status;self.status.set(status);self.health();self.render()
  except Exception:self.status.set("Unable to persist response")
  self.future=None;self.send_button.configure(state="normal")
 def close(self):
  self.closed=True;self.session_keys.clear();self.pool.shutdown(wait=False,cancel_futures=True)
