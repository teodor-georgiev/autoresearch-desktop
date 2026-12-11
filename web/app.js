// Local workspace client. All project content is rendered as text, never HTML.
const $=id=>document.getElementById(id);
const initialToken=location.hash.slice(1);
if(initialToken)sessionStorage.setItem("local-workbench-token",initialToken);
const token=initialToken||sessionStorage.getItem("local-workbench-token")||"";
if(initialToken)history.replaceState(null,"",location.pathname);
let projects=[],providers=[],templates={},project=null,data=null,view="chat",drafts=new Map(),paperDrafts=new Map(),guidanceDrafts=new Map(),busy=false,modalAction=null,epoch=0,toastTimer;
let chosenProvider="Muse Ember",chosenModel="";
function el(tag,props={},...children){
 const n=document.createElement(tag);
 for(const [k,v] of Object.entries(props)){
  if(k==="class")n.className=v;
  else if(k==="text")n.textContent=v;
  else if(k==="click")n.addEventListener("click",v);
  else if(k==="change")n.addEventListener("change",v);
  else if(k==="input")n.addEventListener("input",v);
  else if(k==="value")n.value=v;
  else if(k==="disabled")n.disabled=v;
  else if(v!==null&&v!==undefined)n.setAttribute(k,String(v));
 }
 for(const c of children.flat(Infinity))if(c!==null&&c!==undefined)n.append(c instanceof Node?c:document.createTextNode(String(c)));
 return n;
}
const button=(text,click,kind="secondary",props={})=>el("button",{type:"button",class:kind,click,...props},text);
const label=(s,n)=>el("label",{class:"label"},s,n);
const para=(s,cls="muted")=>el("p",{class:cls},s);
const empty=s=>el("div",{class:"empty"},s);
const row=(...children)=>el("div",{class:"row"},children);
const actions=(...children)=>el("div",{class:"actions"},children);
const card=(...children)=>el("div",{class:"card"},children);
function notice(s,notify=false){
 $("notice").textContent=s;
 if(notify){$("toast").textContent=s;$("toast").classList.add("show");clearTimeout(toastTimer);toastTimer=setTimeout(()=>$("toast").classList.remove("show"),4200);}
}
async function api(op,data={}){
 const res=await fetch("/api",{method:"POST",headers:{"Content-Type":"application/json","X-Workspace-Token":token},body:JSON.stringify({op,data})});
 const val=await res.json();
 if(!res.ok)throw Error(val.error||"Request failed");
 return val.result;
}
function attempt(fn){return async (...a)=>{try{return await fn(...a);}catch(e){notice(e.message||"Operation failed",true);}}}
function dialog(title,description,fields,action,submit="Save"){
 $("modal-content").replaceChildren(el("h2",{},title),para(description),...fields);
 $("confirm-modal").textContent=submit;modalAction=action;$("modal").showModal();
}
$("cancel-modal").onclick=()=>$("modal").close();
$("modal-form").onsubmit=async e=>{
 e.preventDefault();const b=$("confirm-modal");b.disabled=true;
 try{await modalAction();$("modal").close();}catch(e){notice(e.message,true);}finally{b.disabled=false;}
};
function confirmAction(title,text,action,submit="Confirm"){dialog(title,text,[],action,submit)}
function field(placeholder,value="",type="text"){return el("input",{type,placeholder,value,autocomplete:"off"})}
function selectField(options,value){const s=el("select",{});for(const [v,t] of options)s.append(el("option",{value:v},t));s.value=value;return s}
function page(title,sub,eyebrow){return el("div",{class:"page"},el("div",{class:"eyebrow"},eyebrow),el("h1",{},title),para(sub,"sub"))}
function activeId(){if(!project)throw Error("Create or select a project first.");return project}
function setView(v){view=v;document.querySelectorAll("#nav button").forEach(n=>n.classList.toggle("selected",n.dataset.view===view));render()}
document.querySelectorAll("#nav button").forEach(n=>n.onclick=()=>setView(n.dataset.view));
$("context-toggle").onclick=()=>$("shell").classList.toggle("context-hidden");
$("exit").onclick=()=>confirmAction("Close local service","This stops the workbench web service only, not the research engine.",async()=>{await api("shutdown");sessionStorage.removeItem("local-workbench-token");$("main").replaceChildren(card(el("h2",{},"Local service closed"),para("Reopen the Workbench from the Windows Start menu.")));notice("Service stopped");},"Close service");
function renderProjects(){
 $("projects").replaceChildren(...projects.map(p=>button("",()=>attempt(()=>chooseProject(p.id))(),"project-button"+(p.id===project?" selected":""),{title:p.name})));
 [...$("projects").children].forEach((b,i)=>b.append(el("span",{class:"folder"},"▱"),el("span",{},projects[i].name)));
 if(!projects.length)$("projects").append(empty("Create your first project."));
 $("project-name").textContent=projects.find(p=>p.id===project)?.name||"No project";
}
async function refreshInit(){
 const d=await api("init");projects=d.projects;providers=d.providers;templates=d.formulas;
 if(!providers.find(p=>p.name===chosenProvider))chosenProvider=providers[0]?.name||"";
 if(!chosenModel)chosenModel=providers.find(p=>p.name===chosenProvider)?.model||"";
 renderProjects();
}
async function chooseProject(id){
 const request=++epoch;
 project=id;data=null;renderProjects();render();
 if(id){
  const next=await api("project.get",{project:id});
  if(request!==epoch)return;
  data=next;
 }
 render();
}
async function reload(id=project){
 if(!id)return;
 const d=await api("project.get",{project:id});
 if(id===project){data=d;render();}
}
$("new-project").onclick=()=>{
 const name=field("e.g. Demand forecasting");name.required=true;
 dialog("Create research project","Each project has its own local chat, manuscripts, library and files.",[label("Project name",name)],async()=>{
 const p=await api("project.create",{name:name.value});await refreshInit();await chooseProject(p.id);setView("chat");notice("Project created",true);
 },"Create project");
};
function render(){
 renderContext();
 if(view==="providers")return renderProviders();
 if(view==="monitor")return renderMonitor();
 if(!project||!data){
  $("main").replaceChildren(el("div",{class:"page"},el("div",{class:"welcome"},el("div",{class:"welcome-logo"},"✳"),el("h1",{},project?"Loading project…":"Your research starts here."),para("Create a workspace for your experiments, conversations, source material and papers.","sub"),button("+ New project",()=>$("new-project").click(),"primary"))));return;
 }
 if(view==="chat")renderChat();else if(view==="paper")renderPaper();else if(view==="library")renderLibrary();
}
function renderContext(){
 const c=$("context-content");c.replaceChildren();
 if(!data){c.append(empty("Select a project to see its local files and guidance."));return;}
 const files=el("section",{class:"context-section"},el("div",{class:"section-title"},"Files",button("+",()=>uploadFile(),"ghost",{title:"Upload file"})));
 if(!data.attachments.length)files.append(para("Add datasets, notes or source files to this project."));
 for(const f of data.attachments){
  files.append(el("div",{class:"file-row"},el("span",{class:"file-icon"},"▤"),el("span",{class:"file-name",title:f.name},f.name),button("View",()=>attempt(()=>previewFile(f))(),"ghost")));
 }
 files.append(button("+ Upload file",uploadFile,"secondary"));
 const guide=el("textarea",{placeholder:"Research constraints, validation rules and agent instructions…",rows:5,value:guidanceDrafts.get(project)??data.guidance,input:e=>guidanceDrafts.set(project,e.target.value)});
 const g=el("section",{class:"context-section"},el("div",{class:"section-title"},"Agent instructions"),guide,actions(button("Save",attempt(async()=>{const p=activeId();await api("guidance.save",{project:p,text:guide.value});if(project===p&&data)data.guidance=guide.value;guidanceDrafts.delete(p);notice("Instructions saved",true)})),button("Include",()=>{const t=guide.value;if(t.trim())appendDraft("\n\n[Project research instructions]\n"+t)})));
 g.append(para("Included in chat only when you choose."));
 const lib=el("section",{class:"context-section"},el("div",{class:"section-title"},"Research assets"),row(para("Equations"),el("span",{},data.formulas.length)),row(para("Figures"),el("span",{},data.graphs.length)),button("Open library →",()=>setView("library"),"ghost"));
 c.append(files,g,lib,el("section",{class:"context-section"},el("div",{class:"section-title"},"Privacy"),para("Files and history remain on this computer. Only the text you explicitly send is shared with a provider.")));
}
function uploadFile(){
 if(!project)return;
 const input=el("input",{type:"file"});input.onchange=attempt(async()=>{
  const f=input.files[0];if(!f)return;
  const p=activeId();if(f.size>25*1024*1024)throw Error("Maximum file size is 25 MiB.");
  const content=await new Promise((ok,no)=>{const reader=new FileReader();reader.onload=()=>ok(reader.result.split(",")[1]);reader.onerror=no;reader.readAsDataURL(f);});
  await api("attachment.add",{project:p,name:f.name,data:content});await reload(p);notice("File stored locally",true);
 });
 input.click();
}
async function previewFile(f){
 const p=activeId();const v=await api("attachment.preview",{project:p,id:f.id});
 const content=el("textarea",{readonly:"",rows:12,value:v.text});
 dialog(f.name,"UTF-8 preview · nothing has been sent to an AI service.",[content],async()=>{if(project!==p)throw Error("Project changed.");appendDraft("\n\n[Attachment: "+f.name+"]\n"+v.text);},"Include in chat");
}
function appendDraft(t){
 if(!project)return;drafts.set(project,(drafts.get(project)||"")+t);setView("chat");$("composer-input")?.focus();
}
function renderChat(){
 const p=project;const wrap=el("div",{class:"chat-page"});const thread=el("div",{class:"thread"});
 if(!data.messages.length){
  const prompts=[
   ["⌁","Plan an experiment","Design a reproducible experiment with a matched baseline.","Design a reproducible experiment with a matched baseline and independent validation."],
   ["∑","Explore the evidence","Analyze results and propose the next hypothesis.","Analyze the available evidence and propose testable research hypotheses."],
   ["▤","Write a research paper","Create a manuscript outline grounded in verified results.","Create an outline for a research paper including methods, results and limitations."],
   ["◫","Review my approach","Check assumptions, leakage risks and evaluation quality.","Review the approach for data leakage, reproducibility and evaluation weaknesses."]
  ];
  thread.append(el("div",{class:"welcome"},el("div",{class:"welcome-logo"},"✳"),el("div",{class:"eyebrow"},"RESEARCH WORKSPACE"),el("h1",{},"What are we researching?"),para("Work with your models, evidence and papers in one place. Start a conversation or use a research prompt.","sub"),el("div",{class:"suggestions"},prompts.map(a=>el("button",{class:"suggestion",click:()=>{drafts.set(p,a[3]);renderChat();$("composer-input").focus();}},el("span",{},a[0]),el("strong",{},a[1]),el("small",{},a[2]))))));
 }else for(const m of data.messages){
  const author=m.role==="assistant"?m.provider||"Assistant":m.role==="error"?"Provider error":m.role==="note"?"Research note":"You";
  thread.append(el("article",{class:"message "+m.role},el("div",{class:"message-header"},el("div",{class:"avatar"},author[0]),el("strong",{},author),el("span",{},new Date(m.created*1000).toLocaleString())),el("div",{class:"message-text"},m.text)));
 }
 const prompt=el("textarea",{id:"composer-input",placeholder:"Ask a research question, describe a hypothesis, or draft a paper…",value:drafts.get(p)||"",input:e=>drafts.set(p,e.target.value),"aria-label":"Research message"});
 const provider=selectField(providers.map(p=>[p.name,p.name]),chosenProvider);provider.setAttribute("aria-label","AI provider");
 const model=field("Model ID",chosenModel);model.className="model-input";model.setAttribute("aria-label","Model ID");
 model.oninput=()=>chosenModel=model.value;provider.onchange=()=>{chosenProvider=provider.value;chosenModel=providers.find(x=>x.name===chosenProvider)?.model||"";model.value=chosenModel};
 const save=button("Save note",attempt(async()=>{const text=prompt.value.trim();if(!text)return;await api("note.add",{project:p,text});drafts.delete(p);await reload(p);notice("Local note saved",true)}),"ghost");
 const sendBtn=button(busy?"Sending…":"Send ↑",()=>{
  const text=prompt.value.trim();if(!text||busy)return;
  const v=provider.value,m=model.value;
  confirmAction("Send to "+v,"Only the current message will be sent. "+(v==="Muse Ember"?"This uses the configured free model; availability is not guaranteed.":"API charges may apply.")+" No other history or files are included.",async()=>{
   $("modal").close();busy=true;drafts.delete(p);if(project===p)renderChat();notice("Waiting for "+v+"…");
   try{const r=await api("chat.send",{project:p,provider:v,model:m,text,confirmed:true});await reload(p);providers=await api("providers");notice(r.ok?"Response received":r.message,true);}
   finally{busy=false;if(project===p&&view==="chat")renderChat();}
  },"Send message");
 },"primary",{disabled:busy});
 const composer=el("div",{class:"composer-wrap"},el("div",{class:"composer"},prompt,el("div",{class:"composer-tools"},el("div",{class:"left"},button("+",uploadFile,"ghost",{title:"Upload local file"}),provider,model),actions(save,sendBtn))),el("div",{class:"composer-info"},"Local by default · review messages before external requests"));
 wrap.append(thread,composer);$("main").replaceChildren(wrap);if(data.messages.length)thread.scrollTop=thread.scrollHeight;
}
function renderPaper(){
 const p=activeId();const s=paperDrafts.get(p)||data.paper;const node=page("Paper studio","Write and export a structured research manuscript. Equations and figures are stored in the project library.","SCIENTIFIC WRITING");
 const title=field("Paper title",s.title),authors=field("Authors",s.authors),abstract=el("textarea",{rows:4,value:s.abstract,placeholder:"Abstract"}),body=el("textarea",{class:"paper-body",value:s.body,"aria-label":"Manuscript sections"}),references=el("textarea",{rows:4,value:s.references});
 const get=()=>({title:title.value,authors:authors.value,abstract:abstract.value,body:body.value,references:references.value});
 for(const f of [title,authors,abstract,body,references])f.oninput=()=>paperDrafts.set(p,get());
 const save=async()=>{const d=get();await api("paper.save",{project:p,paper:d});if(project===p&&data)data.paper=d;paperDrafts.delete(p);notice("Manuscript saved",true)};
 const exportAs=fmt=>attempt(async()=>{await save();const v=await api("paper.export",{project:p,format:fmt});download(v.name,v.data);notice("Export created",true)});
 node.append(actions(button("Save draft",attempt(save),"primary"),button("LaTeX",exportAs("tex")),button("Export PDF",exportAs("pdf")),button("Export ZIP",exportAs("zip"))),card(label("Title",title),label("Authors",authors),label("Abstract",abstract),label("Sections · use # and ## headings",body),label("References",references)),para("PDF is a structured draft renderer, not full LaTeX compilation. ZIP contains TeX source and figure assets."));
 $("main").replaceChildren(node);
}
function download(name,b64){const bytes=Uint8Array.from(atob(b64),x=>x.charCodeAt(0));const url=URL.createObjectURL(new Blob([bytes]));const a=el("a",{href:url,download:name});a.click();setTimeout(()=>URL.revokeObjectURL(url),2000)}
function renderLibrary(){
 const p=activeId();const node=page("Research library","Build a reusable collection of mathematical expressions and publication-ready figures.","PROJECT ASSETS");
 function addFormula(){
  const template=selectField([["","Custom"],...Object.keys(templates).map(x=>[x,x])],"MAE"),name=field("Equation name","MAE"),expression=el("textarea",{rows:4,value:templates.MAE||""});
  template.onchange=()=>{name.value=template.value;expression.value=templates[template.value]||""};
  dialog("Add equation","Use supported LaTeX math syntax without dollar delimiters.",[label("Template",template),label("Name",name),label("Expression",expression)],async()=>{await api("formula.add",{project:p,name:name.value,latex:expression.value});await reload(p);notice("Equation added",true)},"Add equation");
 }
 function addGraph(){
  const name=field("Figure title"),kind=selectField(["line","scatter","bar","histogram"].map(x=>[x,x]),"line"),csv=el("textarea",{rows:7,placeholder:"Epoch,MAE\n1,4.2\n2,3.8"});
  const file=el("input",{type:"file",accept:".csv,text/csv"});file.onchange=attempt(async()=>{const f=file.files[0];if(f){if(f.size>500000)throw Error("CSV exceeds 500 KB.");csv.value=await f.text();}});
  dialog("Create graph","Paste numeric CSV or choose a local CSV file. One column for histograms; two for other charts.",[label("Title",name),label("Chart type",kind),label("Local CSV",file),csv],async()=>{await api("graph.add",{project:p,name:name.value,chart:kind.value,csv:csv.value});await reload(p);notice("Figure added",true)},"Create figure");
 }
 const preview=el("div",{class:"card"},para("Select a library item to render its preview."));
 async function show(x){
  const r=await api("library.preview",{project:p,id:x.id});preview.replaceChildren(el("h3",{},x.name),el("img",{class:"preview-img",src:"data:image/png;base64,"+r.data,alt:x.name}));
 }
 function items(title,list){
  const c=card(el("h2",{},title));if(!list.length)c.append(empty("Nothing saved yet."));
  for(const x of list)c.append(el("div",{class:"library-row"},el("span",{class:"name"},x.name),button("Preview",attempt(()=>show(x)),"ghost"),button("Remove",()=>confirmAction("Remove asset","Remove this item from the current project library?",async()=>{await api("library.remove",{project:p,id:x.id});await reload(p)},"Remove"),"ghost")));
  return c;
 }
 node.append(actions(button("+ Equation",addFormula,"primary"),button("+ Graph",addGraph)),items("Equations",data.formulas),items("Figures",data.graphs),preview);$("main").replaceChildren(node);
}
function renderProviders(){
 const node=page("Providers","Connect your preferred reasoning models using session-only API keys. Provider responses are verified only after a successful request.","MODEL CONNECTIONS");
 for(const p of providers){
  const connect=()=>{
   const key=field("API key","","password");key.required=true;
   dialog("Connect "+p.name,"The key stays in local service memory until forgotten or the service closes.",[label("Session API key",key)],async()=>{providers=await api("provider.key",{provider:p.name,key:key.value});key.value="";renderProviders();notice("Session key accepted; not tested",true)},"Connect");
  };
  node.append(card(row(el("div",{class:"provider-title"},el("div",{class:"provider-mark"},p.name[0]),el("div",{},el("h3",{},p.name),el("small",{},p.model))),el("span",{class:"chip"},p.state)),para(p.paid?"Paid API usage may apply.":"Configured free-model route only."),actions(button("Connect key",connect,"secondary"),button("Forget session key",attempt(async()=>{providers=await api("provider.forget",{provider:p.name});renderProviders()}),"ghost"))));
 }
 node.append(para("Existing environment keys are also supported. No live calls are made by this settings screen."));$("main").replaceChildren(node);
}
async function renderMonitor(){
 const node=page("Experiments","Observe the attached research engine and its verified evidence. This workspace does not start or stop training.","ENGINE MONITOR");node.append(para("Reading the local journal…"));$("main").replaceChildren(node);
 try{
  const s=await api("monitor");if(view!=="monitor")return;
  const fresh=page("Experiments","Read-only evidence from the connected research engine. Separate from provider chat.","ENGINE MONITOR");
  const h=s.heartbeat||{},r=h.resources||{};
  const metric=(label,value,detail)=>card(el("small",{},label),el("div",{class:"value"},value),para(detail));
  const stats=el("div",{class:"cards"},metric("Worker state",s.state.replaceAll("_"," "),s.alive?"Process verified":"No verified live process"),metric("Verified experiments",s.results.length,"Independent score parity only"),metric("Advisor calls",h.calls??0,"Recorded provider attempts"),metric("Resources",(r.cpu??"—")+"%",r.ram_gib!==undefined?Number(r.ram_gib).toFixed(1)+" GiB available RAM":"No heartbeat resource sample"));
  const tbl=el("table",{},el("thead",{},el("tr",{},["Dataset","Recipe","Score","Metric"].map(x=>el("th",{},x)))),el("tbody",{},s.results.map(x=>el("tr",{},el("td",{},x.task||""),el("td",{},JSON.stringify(x.recipe||{})),el("td",{},String(x.score??"")),el("td",{},x.metric||"")))));
  const log=card(el("h2",{},"Execution logs"),el("pre",{},Object.entries(s.logs).map(([k,v])=>k+"\n"+(v||"(empty)")).join("\n\n")));
  fresh.append(actions(button("Refresh",()=>renderMonitor())),stats,card(el("h2",{},"Verified results"),s.results.length?el("div",{class:"table-wrap"},tbl):empty("No verified results recorded for this resident trial.")),log);
  if(s.warnings.length)fresh.append(para(s.warnings.join(" · ")));
  $("main").replaceChildren(fresh);
 }catch(e){node.append(el("div",{class:"error-box"},e.message))}
}
async function init(){
 if(!token){$("main").replaceChildren(el("div",{class:"page"},el("h1",{},"Session unavailable"),para("Reopen the application from its launcher.")));return;}
 await refreshInit();await chooseProject(projects[0]?.id||null);notice("Local workspace ready");
}
attempt(init)();
