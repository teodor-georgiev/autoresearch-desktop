import React,{useEffect,useRef,useState} from 'react';
import {Icon} from './icons';
export type Command={id:string;label:string;group:string;icon:string;action:()=>void};
export function CommandPalette({open,onClose,commands}:{open:boolean;onClose:()=>void;commands:Command[]}){
 const dialog=useRef<HTMLDialogElement>(null),input=useRef<HTMLInputElement>(null),[query,setQuery]=useState(''),[active,setActive]=useState(0);
 const results=commands.filter(c=>(c.label+' '+c.group).toLowerCase().includes(query.trim().toLowerCase())).slice(0,30);
 useEffect(()=>{const d=dialog.current;if(!d)return;if(open){setQuery('');setActive(0);if(!d.open)d.showModal();input.current?.focus()}else if(d.open)d.close()},[open]);
 useEffect(()=>{if(open)document.getElementById('command-row-'+active)?.scrollIntoView({block:'nearest'})},[open,active,query]);
 const choose=(c:Command)=>{onClose();c.action()};
 return <dialog ref={dialog} className="command-dialog" aria-label="Quick navigation" onCancel={e=>{e.preventDefault();onClose()}} onClick={e=>{if(e.target===dialog.current)onClose()}}>
 <div className="command-surface"><div className="command-search"><Icon name="search" size={19}/><input ref={input} aria-label="Search commands" placeholder="Find a workspace or project…" value={query} onChange={e=>{setQuery(e.target.value);setActive(0)}} onKeyDown={e=>{if(e.key==='ArrowDown'){e.preventDefault();setActive(i=>Math.min(Math.max(0,results.length-1),i+1))}else if(e.key==='ArrowUp'){e.preventDefault();setActive(i=>Math.max(0,i-1))}else if(e.key==='Enter'&&results[active]){e.preventDefault();choose(results[active])}}}/><button className="command-escape" onClick={onClose}>Esc</button></div>
 <div className="command-results" aria-label="Available commands">{results.length?results.map((c,i)=><React.Fragment key={c.id}>{(i===0||results[i-1].group!==c.group)&&<div className="command-group">{c.group}</div>}<button id={'command-row-'+i} className={'command-row '+(active===i?'command-active':'')} onMouseEnter={()=>setActive(i)} onClick={()=>choose(c)}><Icon name={c.icon} size={17}/><span>{c.label}</span></button></React.Fragment>):<p>No matching commands. Try another search.</p>}</div><div className="command-footer"><span>↑ ↓ Navigate</span><span>Enter Open</span><span>Esc Close</span></div></div></dialog>
}
