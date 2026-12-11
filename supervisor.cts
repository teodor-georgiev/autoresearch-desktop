import {spawn, ChildProcess} from 'node:child_process';
import {existsSync} from 'node:fs';
import {join} from 'node:path';
import {createInterface} from 'node:readline';
import {EventEmitter} from 'node:events';

type Config={backend:string;resources:string;workspace:string;repo:string;packaged:boolean;timeoutMs?:number;env?:NodeJS.ProcessEnv};
type Handshake={port:number;token:string};
export function runtimeCommand(c:Config):string{
 const override=c.env?.AUTORESEARCH_PYTHON;
 if(override)return override;
 const bundled=join(c.resources,'runtime',process.platform==='win32'?'python.exe':'bin/python3');
 if(c.packaged){if(!existsSync(bundled))throw Error('Bundled Workbench runtime missing; reinstall the application');return bundled;}
 return 'python';
}
export class BackendSupervisor extends EventEmitter{
 private child:ChildProcess|null=null;
 private stopping=false;
 constructor(private config:Config){super();}
 async start():Promise<Handshake>{
  if(this.child)throw Error('Backend already started');
  this.stopping=false;
  const c=this.config,cmd=runtimeCommand(c);
  const env={...process.env,...c.env,PYTHONNOUSERSITE:'1',PYTHONDONTWRITEBYTECODE:'1',PYTHONUNBUFFERED:'1',MPLBACKEND:'Agg'};
  delete (env as NodeJS.ProcessEnv).PYTHONHOME;delete (env as NodeJS.ProcessEnv).PYTHONPATH;
  const child=spawn(cmd,['-u',join(c.backend,'desktop_bridge.py'),'--repo',c.repo,'--workspace',c.workspace],{windowsHide:true,stdio:['ignore','pipe','pipe'],env});
  this.child=child;
  child.stderr?.resume();
  return await new Promise<Handshake>((resolve,reject)=>{
   let ready=false,settled=false;
   const finish=(error?:Error,info?:Handshake)=>{if(settled)return;settled=true;clearTimeout(timer);if(error){this.stop();reject(error)}else{ready=true;resolve(info!)}};
   const timer=setTimeout(()=>finish(Error('Backend startup timed out')),c.timeoutMs??30000);
   child.once('error',e=>finish(Error('Backend could not start: '+e.message)));
   child.once('exit',(code,signal)=>{if(this.child===child)this.child=null;if(!ready)finish(Error('Backend exited before startup'));else if(!this.stopping)this.emit('unexpectedExit',{code,signal})});
   const lines=createInterface({input:child.stdout!});
   lines.once('line',line=>{try{const x=JSON.parse(line);if(!Number.isInteger(x.port)||x.port<1||x.port>65535||!(/^[A-Za-z0-9_-]{40,60}$/).test(x.token))throw Error('Invalid backend handshake');finish(undefined,x)}catch(e){finish(e instanceof Error?e:Error('Invalid backend handshake'))}});
  });
 }
 stop(){this.stopping=true;const c=this.child;this.child=null;if(c&&!c.killed)c.kill();}
}
