import React,{useEffect,useState} from 'react';
import {Icon} from './icons';
type Api=<T>(op:string,data?:Record<string,unknown>)=>Promise<T>;
type Snapshot={id:string;bytes:number;created:number};
type State={automatic:boolean;backups:Snapshot[];limit:number;last_error:string|null;directory:string};
export function BackupPanel({api,busy,run}:{api:Api;busy:boolean;run:(fn:()=>Promise<void>)=>Promise<void>}){
 const [state,setState]=useState<State|null>(null),[error,setError]=useState(''),[selected,setSelected]=useState(''),[recovered,setRecovered]=useState('');
 const refresh=async()=>setState(await api<State>('backup.status'));
 useEffect(()=>{void refresh().catch(e=>setError(String(e)))},[]);
 return <article><h3><Icon name="database"/> Backup and recovery</h3><p>Local snapshots of all projects, chat, source files and saved research. Archives are not encrypted; copy them to protected storage for device-loss recovery.</p>
 {error&&<p role="alert">{error}</p>}{state?.last_error&&<p role="alert">{state.last_error}</p>}
 <div className="setting-row"><div><label htmlFor="backup-auto">Automatic daily backup</label><small>Runs while the native app is open. Stops at {state?.limit||7} snapshots; never deletes them.</small></div><input id="backup-auto" type="checkbox" checked={state?.automatic??false} disabled={busy||!state} onChange={e=>{const enabled=e.target.checked;void run(async()=>setState(await api<State>('backup.configure',{enabled})))}}/></div>
 <div className="setting-row"><div><strong>{state?.backups.length??0} saved backups</strong><small>Up to 1 GiB of database and attachments per archive.</small></div><button disabled={busy||!state||state.backups.length>=state.limit} onClick={()=>run(async()=>{try{setState(await api<State>('backup.create',{confirmed:true}))}finally{await refresh()}})}>Create backup</button></div>
 {state?.directory&&<small className="update-path">{state.directory}</small>}
 {state?.backups.map(b=><div className="setting-row" key={b.id}><div><strong>{new Date(b.created*1000).toLocaleString()}</strong><small>{(b.bytes/1048576).toFixed(2)} MiB · {b.id.slice(0,8)}</small></div><button disabled={busy} onClick={()=>{setSelected(b.id);setRecovered('')}}>Recover copy</button></div>)}
 {selected&&<div><p>Verify this archive and recover into a new workspace? The current workspace will not change.</p><button disabled={busy} onClick={()=>setSelected('')}>Cancel</button> <button disabled={busy} onClick={()=>run(async()=>{const r=await api<{workspace:string}>('backup.recover',{id:selected,confirmed:true});setRecovered(r.workspace);setSelected('')})}>Confirm recovery</button></div>}
 {recovered&&<p className="update-path" role="status">Recovered workspace: {recovered}<br/><small>Open a separate app instance with AUTORESEARCH_WORKSPACE set to this path. Current workspace unchanged.</small></p>}
 <button disabled={busy} onClick={()=>run(refresh)}>Refresh backups</button></article>
}
