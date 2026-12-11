const test=require('node:test');const assert=require('node:assert/strict');const fs=require('node:fs');const os=require('node:os');const path=require('node:path');
const {runtimeCommand,BackendSupervisor}=require('./desktop-dist/supervisor.cjs');
const fixturePython=process.env.AUTORESEARCH_TEST_PYTHON|| (fs.existsSync(path.join(__dirname,'bundled-runtime','python.exe'))?path.join(__dirname,'bundled-runtime','python.exe'):'python');
const config={backend:'unused',resources:'unused',workspace:'unused',repo:'unused',packaged:true,env:{}};
test('packaged app fails closed if bundled runtime absent',()=>assert.throws(()=>runtimeCommand(config),/Bundled Workbench runtime missing/));
test('explicit override and dev fallback',()=>{assert.equal(runtimeCommand({...config,env:{AUTORESEARCH_PYTHON:'custom'}}),'custom');assert.equal(runtimeCommand({...config,packaged:false}),'python')});
test('bundled runtime preferred over PATH',()=>{const dir=fs.mkdtempSync(path.join(os.tmpdir(),'ar-test-'));try{const target=path.join(dir,'runtime',process.platform==='win32'?'python.exe':'bin/python3');fs.mkdirSync(path.dirname(target),{recursive:true});fs.writeFileSync(target,'fixture');assert.equal(runtimeCommand({...config,resources:dir}),target)}finally{fs.rmSync(dir,{recursive:true,force:true})}});
test('spawn failure rejects and leaves supervisor reusable',async()=>{const s=new BackendSupervisor({...config,env:{AUTORESEARCH_PYTHON:path.join(os.tmpdir(),'nonexistent-ar-runtime.exe')},timeoutMs:1000});await assert.rejects(s.start(),/Backend could not start/);await assert.rejects(s.start(),/Backend could not start/);s.stop()});

test('valid startup and expected stop',async()=>{
 const dir=fs.mkdtempSync(path.join(os.tmpdir(),'ar-supervisor-'));
 try{
  fs.writeFileSync(path.join(dir,'desktop_bridge.py'),"import json,time; print(json.dumps({'port':12345,'token':'a'*43}),flush=True); time.sleep(60)");
  const s=new BackendSupervisor({...config,backend:dir,env:{AUTORESEARCH_PYTHON:fixturePython},timeoutMs:5000});
  let unexpected=false;s.on('unexpectedExit',()=>unexpected=true);
  try{const info=await s.start();assert.equal(info.port,12345);assert.equal(info.token.length,43);await assert.rejects(s.start(),/already started/);}finally{s.stop()}
  await new Promise(r=>setTimeout(r,150));assert.equal(unexpected,false);
 }finally{fs.rmSync(dir,{recursive:true,force:true})}
});
test('malformed startup is rejected',async()=>{
 const dir=fs.mkdtempSync(path.join(os.tmpdir(),'ar-supervisor-'));
 try{
  fs.writeFileSync(path.join(dir,'desktop_bridge.py'),"import json,time; print(json.dumps({'port':0,'token':'invalid'}),flush=True); time.sleep(60)");
  const s=new BackendSupervisor({...config,backend:dir,env:{AUTORESEARCH_PYTHON:fixturePython},timeoutMs:5000});
  try{await assert.rejects(s.start(),/Invalid backend handshake/)}finally{s.stop()}
 }finally{fs.rmSync(dir,{recursive:true,force:true})}
});
