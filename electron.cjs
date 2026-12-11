const {app,BrowserWindow,dialog}=require('electron');
const {BackendSupervisor}=require('./desktop-dist/supervisor.cjs');
const path=require('node:path');
const fs=require('node:fs');
let supervisor;
function stop(){supervisor?.stop();}
app.on('before-quit',stop);
app.on('window-all-closed',()=>app.quit());
async function boot(){
 const workspace=process.env.AUTORESEARCH_WORKSPACE || path.join(process.env.LOCALAPPDATA || app.getPath('home'),'AutoResearch','workspace');
 const repo=process.env.AUTORESEARCH_REPO || path.join(app.getPath('home'),'AutoResearch');
 const backend=app.isPackaged?path.join(process.resourcesPath,'backend'):__dirname;
 supervisor=new BackendSupervisor({backend,resources:process.resourcesPath,workspace,repo,packaged:app.isPackaged,env:process.env});
 supervisor.on('unexpectedExit',()=>{if(process.env.AUTORESEARCH_SMOKE==='1'){app.exit(1);return;}dialog.showErrorBox('Workbench backend stopped','The local service exited. Reopen Workbench to reconnect. Research workers are not automatically restarted.');app.quit();});
 const info=await supervisor.start();
 const origin='http://127.0.0.1:'+info.port;
 const icon=app.isPackaged?path.join(process.resourcesPath,'app.ico'):path.join(__dirname,'assets','app.ico');
 const win=new BrowserWindow({icon,width:1440,height:940,minWidth:900,minHeight:600,backgroundColor:'#101217',webPreferences:{contextIsolation:true,nodeIntegration:false,sandbox:true,webSecurity:true,partition:'autoresearch-session'}});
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
  if(process.env.AUTORESEARCH_SMOKE_RECEIPT)fs.writeFileSync(process.env.AUTORESEARCH_SMOKE_RECEIPT,JSON.stringify({ready:true,packaged:app.isPackaged,bundled:app.isPackaged&&!process.env.AUTORESEARCH_PYTHON}));
  console.log('Electron window, React renderer and authenticated Python API verified');
  app.quit();
 }
}
if(process.env.AUTORESEARCH_SMOKE==='1' && process.env.AUTORESEARCH_WORKSPACE)app.setPath('userData',path.join(process.env.AUTORESEARCH_WORKSPACE,'electron-test-profile'));
if(!app.requestSingleInstanceLock()){app.quit()}else{app.on('second-instance',()=>BrowserWindow.getAllWindows()[0]?.focus());app.whenReady().then(boot).catch(e=>{if(process.env.AUTORESEARCH_SMOKE==='1'){console.error(e.message);stop();app.exit(1);return;}dialog.showErrorBox('AutoResearch could not start',e.message);app.quit()})}
