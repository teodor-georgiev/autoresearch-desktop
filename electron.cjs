const {app,BrowserWindow,dialog}=require('electron');
const {spawn}=require('node:child_process');
const path=require('node:path');
const readline=require('node:readline');
let child;
function stop(){if(child && !child.killed)child.kill();}
app.on('before-quit',stop);
app.on('window-all-closed',()=>app.quit());
async function boot(){
 const workspace=process.env.AUTORESEARCH_WORKSPACE || path.join(process.env.LOCALAPPDATA || app.getPath('home'),'AutoResearch','workspace');
 const repo=process.env.AUTORESEARCH_REPO || path.join(app.getPath('home'),'AutoResearch');
 const backend=app.isPackaged?path.join(process.resourcesPath,'backend'):__dirname;
 child=spawn(process.env.AUTORESEARCH_PYTHON || 'python',['-u',path.join(backend,'desktop_bridge.py'),'--repo',repo,'--workspace',workspace],{windowsHide:true,stdio:['ignore','pipe','pipe']});
 const info=await new Promise((resolve,reject)=>{
  const timer=setTimeout(()=>reject(new Error('Backend startup timed out')),15000);
  const fail=e=>{clearTimeout(timer);reject(e)};
  child.once('error',fail);child.once('exit',()=>fail(new Error('Backend exited')));
  const rl=readline.createInterface({input:child.stdout});
  rl.once('line',line=>{clearTimeout(timer);try{const x=JSON.parse(line);if(!Number.isInteger(x.port)||x.port<1||x.port>65535||!(/^[A-Za-z0-9_-]{40,60}$/).test(x.token))throw Error('Invalid backend handshake');resolve(x);}catch(e){reject(e)}});
  child.stderr.resume();
 });
 const origin='http://127.0.0.1:'+info.port;
 const win=new BrowserWindow({width:1440,height:940,minWidth:900,minHeight:600,backgroundColor:'#101217',webPreferences:{contextIsolation:true,nodeIntegration:false,sandbox:true,webSecurity:true,partition:'autoresearch-session'}});
 win.webContents.session.setPermissionRequestHandler((_w,_p,cb)=>cb(false));
 win.webContents.session.setPermissionCheckHandler(()=>false);
 win.webContents.setWindowOpenHandler(()=>({action:'deny'}));
 const guard=(e,url)=>{try{if(new URL(url).origin!==origin)e.preventDefault()}catch{e.preventDefault()}};
 win.webContents.on('will-navigate',guard);win.webContents.on('will-redirect',guard);
 win.webContents.on('will-attach-webview',e=>e.preventDefault());
 await win.loadURL(origin+'/#'+info.token);
 if(process.env.AUTORESEARCH_SMOKE==='1'){
  const deadline=Date.now()+15000;
  let ready=false;
  while(Date.now()<deadline){
   ready=await win.webContents.executeJavaScript("document.querySelector('header small')?.textContent==='Saved / ready' && document.body.innerText.includes('Your research starts here.')");
   if(ready)break;
   await new Promise(r=>setTimeout(r,200));
  }
  if(!ready){console.error('Electron renderer not ready');stop();app.exit(1);return;}
  console.log('Electron window, React renderer and authenticated Python API verified');
  app.quit();
 }
}
if(process.env.AUTORESEARCH_SMOKE==='1' && process.env.AUTORESEARCH_WORKSPACE)app.setPath('userData',path.join(process.env.AUTORESEARCH_WORKSPACE,'electron-test-profile'));
if(!app.requestSingleInstanceLock()){app.quit()}else{app.on('second-instance',()=>BrowserWindow.getAllWindows()[0]?.focus());app.whenReady().then(boot).catch(e=>{dialog.showErrorBox('AutoResearch could not start',e.message);app.quit()})}
