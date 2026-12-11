import React,{useEffect,useRef,useState} from 'react';
import {ScientificPanel} from './scientific-panel';
type Api=<T>(op:string,data?:Record<string,unknown>)=>Promise<T>;
type Provider={name:string;model:string;paid:boolean;state:string};
type Evidence={id:string;title:string;doi:string;authors:string;year:string;source:string;text:string;level:string};
type Entry={source:string;status:string;count?:number;error?:string;http?:number};
type Candidate={title:string;doi:string;sources:string[];check?:{status:string}};
type ReviewRun={id:string;query:string;state:string;searches:Entry[];candidates:Candidate[];evidence:Evidence[];limitation:string;synthesis:unknown};
type History={id:string;query:string;state:string};
type Draft={name:string;text:string};
export function AutonomousLiterature({project,api,busy,run,providers}:{project:string;api:Api;busy:boolean;run:(fn:()=>Promise<void>)=>Promise<void>;providers:Provider[]}){
 const [query,setQuery]=useState(''),[current,setCurrent]=useState<ReviewRun|null>(null),[history,setHistory]=useState<History[]>([]),[provider,setProvider]=useState(''),[model,setModel]=useState(''),[draft,setDraft]=useState<Draft|null>(null),[error,setError]=useState(''),[confirm,setConfirm]=useState(''),[localRunning,setLocalRunning]=useState(false),[notice,setNotice]=useState('');
 const stop=useRef(false);
 const reload=async()=>setHistory(await api<History[]>('literature.runs',{project}));
 useEffect(()=>{stop.current=false;void reload().catch(e=>setError(String(e)));return()=>{stop.current=true}},[project]);
 const execute=async(start:boolean)=>{setLocalRunning(true);stop.current=false;setDraft(null);try{
  let r=start?await api<ReviewRun>('literature.start',{project,query,confirmed:true}):current!;
  setCurrent(r);
  for(let i=0;i<16&&!stop.current&&['searching','verifying'].includes(r.state);i++){
   r=await api<ReviewRun>('literature.step',{project,id:r.id,confirmed:true});setCurrent(r);
  }
  await reload();
 }finally{setLocalRunning(false)}};
 const active=current&&['searching','verifying'].includes(current.state);
 const checked=current?.candidates.filter(c=>c.check).length||0;
 return <article><h3>Autonomous literature researcher</h3><p>Run a bounded multi-source search, independently match citations and prepare traceable evidence. Searches are exploratory, not exhaustive. Screening decisions remain yours.</p>
 {error&&<p role="alert">{error}</p>}
 <label>Research question<input aria-label="Autonomous review question" value={query} onChange={e=>{setQuery(e.target.value);setConfirm('')}} placeholder="Public research question or search terms"/></label>
 <div className="row"><button className="primary" disabled={busy||localRunning||query.trim().length<2} onClick={()=>setConfirm('start')}>Start autonomous review</button><button disabled={busy||!active||localRunning} onClick={()=>run(()=>execute(false))}>Resume review</button>{localRunning&&<button onClick={()=>{stop.current=true}}>Pause after current step</button>}</div>
 {confirm==='start'&&<div><p>Send this search query to OpenAlex, Crossref and Semantic Scholar. Check up to 12 citations against Crossref; no model requests or paid inference in this step.</p><button onClick={()=>setConfirm('')}>Cancel</button><button onClick={()=>{setConfirm('');void run(()=>execute(true))}}>Confirm public review</button></div>}
 <label>Saved review runs<select aria-label="Autonomous review history" value={current?.id||''} disabled={busy} onChange={e=>{const id=e.target.value;setDraft(null);if(id)void run(async()=>setCurrent(await api<ReviewRun>('literature.read',{project,id})))}}><option value="">Choose run</option>{history.map(h=><option key={h.id} value={h.id}>{h.state}: {h.query}</option>)}</select></label>
 {current&&<><strong>{current.state.replace(/_/g,' ')} · {current.candidates.length} candidates · {checked} checked · {current.evidence.length} usable abstracts</strong><progress max={15} value={current.searches.length+checked}/><small>{current.limitation}</small>{current.searches.map(s=><p key={s.source}>{s.source}: {s.status} {s.count!=null?'('+s.count+' records)':s.http?'HTTP '+s.http:s.error||''}</p>)}
 <details><summary>Inspect citation checks ({checked})</summary>{current.candidates.filter(c=>c.check).map((c,i)=><div className="research-goal" key={i}><strong>{c.title}</strong><small>{c.doi||'No DOI'} · {c.check?.status} · {c.sources.join(', ')}</small></div>)}</details>
 {current.candidates.some(c=>c.check?.status==='independently_matched')&&!active&&<ScientificPanel key={current.id} project={project} parent={current.id} api={api} busy={busy} run={run} providers={providers} onFollowup={async (id,execute)=>{setDraft(null);let child=await api<ReviewRun>('literature.read',{project,id});setCurrent(child);if(execute){stop.current=false;setLocalRunning(true);try{for(let i=0;i<16&&!stop.current&&['searching','verifying'].includes(child.state);i++){child=await api<ReviewRun>('literature.step',{project,id:child.id,confirmed:true});setCurrent(child)}}finally{setLocalRunning(false)}}await reload()}}/>}
 {current.evidence.length>0&&<><details><summary>Inspect exact evidence sent to the model</summary><p>{current.query}</p>{current.evidence.map(e=><div className="research-goal" key={e.id}><strong>{e.id}: {e.title}</strong><small>{e.doi} · {e.source} abstract</small><p>{e.text}</p></div>)}</details>
 <div className="row"><button disabled={busy} onClick={()=>run(async()=>setDraft(await api<Draft>('literature.draft',{project,id:current.id})))}>Preview evidence-backed draft</button><button disabled={busy} onClick={()=>run(async()=>{const r=await api<{id:string}>('literature.save',{project,id:current.id});setNotice('Saved manuscript artifact '+r.id.slice(0,8)+' in Research IDE')})}>Save review draft</button></div>
 {current.state==='ready'&&<><label>Synthesis provider<select aria-label="Literature synthesis provider" value={provider} onChange={e=>{setProvider(e.target.value);setModel(providers.find(p=>p.name===e.target.value)?.model||'');setConfirm('')}}><option value="">Choose model provider</option>{providers.map(p=><option key={p.name}>{p.name}</option>)}</select></label><input aria-label="Literature synthesis model" value={model} onChange={e=>{setModel(e.target.value);setConfirm('')}} placeholder="Exact model ID"/><button disabled={busy||!provider||!model} onClick={()=>setConfirm('synthesis')}>Generate synthesis and gap hypotheses</button>
 {confirm==='synthesis'&&<div><p>Send the displayed question and abstracts to {provider} / {model} in one model request. API charges may apply. Exact evidence quotes will be validated; scientific interpretation still needs review.</p><button onClick={()=>setConfirm('')}>Cancel</button><button onClick={()=>{setConfirm('');void run(async()=>{try{setCurrent(await api<ReviewRun>('literature.synthesize',{project,id:current.id,provider,model,confirmed:true}));setDraft(await api<Draft>('literature.draft',{project,id:current.id}))}finally{setCurrent(await api<ReviewRun>('literature.read',{project,id:current.id}));await reload()}})}}>Confirm synthesis request</button></div>}</>}
 {draft&&<pre style={{whiteSpace:'pre-wrap',maxHeight:480,overflow:'auto'}}>{draft.text}</pre>}</>}
 {notice&&<p role="status">{notice}</p>}</>}
 </article>
}
