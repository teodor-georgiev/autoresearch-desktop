#![cfg_attr(all(windows, not(debug_assertions)), windows_subsystem = "windows")]
mod update_signature;
use fs2::FileExt;
// Build-time public trust anchor only; runtime environment cannot change it.
const UPDATE_KEY: Option<&str> = option_env!("AUTORESEARCH_UPDATER_PUBLIC_KEY");
use serde::Deserialize;
#[cfg(windows)]
use std::os::windows::process::CommandExt;
use std::{
    env,
    fs::{self, File, OpenOptions},
    io::{BufRead, BufReader},
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    sync::{mpsc, Mutex},
    thread,
    time::Duration,
};
use tauri::{Manager, RunEvent, WebviewUrl, WebviewWindowBuilder};

#[derive(Deserialize)]
struct Handshake {
    port: u16,
    token: String,
}
struct Backend(Child);
impl Drop for Backend {
    fn drop(&mut self) {
        let _ = self.0.kill();
        let _ = self.0.wait();
    }
}
struct Runtime {
    child: Mutex<Backend>,
    _lock: File,
}
fn invalid(message: &str) -> std::io::Error {
    std::io::Error::other(message)
}
fn start(
    resources: &Path,
    workspace: &Path,
    repo: &Path,
) -> Result<(Backend, Handshake), Box<dyn std::error::Error>> {
    let python = env::var_os("AUTORESEARCH_PYTHON")
        .map(PathBuf::from)
        .unwrap_or_else(|| {
            if cfg!(windows) {
                resources.join("runtime/python.exe")
            } else {
                default_data_root().join("runtime/bin/python")
            }
        });
    if !python.is_file() {
        return Err(invalid("Python runtime missing; see platform setup instructions").into());
    }
    let mut cmd = Command::new(python);
    cmd.arg("-u")
        .arg(resources.join("backend/desktop_bridge.py"))
        .arg("--repo")
        .arg(repo)
        .arg("--workspace")
        .arg(workspace)
        .env_remove("PYTHONHOME")
        .env_remove("PYTHONPATH")
        .env("PYTHONNOUSERSITE", "1")
        .env("PYTHONDONTWRITEBYTECODE", "1")
        .env("MPLBACKEND", "Agg")
        .env("AUTORESEARCH_APP_VERSION", env!("CARGO_PKG_VERSION"))
        .env("AUTORESEARCH_NATIVE", "tauri")
        .env_remove("AUTORESEARCH_UPDATER_VERIFIER")
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(if env::var("AUTORESEARCH_SMOKE").as_deref() == Ok("1") {
            Stdio::inherit()
        } else {
            Stdio::null()
        });
    if UPDATE_KEY.is_some_and(|key| !key.trim().is_empty()) {
        cmd.env("AUTORESEARCH_UPDATER_VERIFIER", env::current_exe()?);
    }
    #[cfg(windows)]
    cmd.creation_flags(0x08000000);
    let mut child = Backend(cmd.spawn()?);
    let stdout = child
        .0
        .stdout
        .take()
        .ok_or_else(|| invalid("Backend stdout missing"))?;
    let (tx, rx) = mpsc::channel();
    thread::spawn(move || {
        let mut lines = BufReader::new(stdout);
        let mut line = String::new();
        let result = lines.read_line(&mut line).map(|_| line);
        let _ = tx.send(result);
        let _ = std::io::copy(&mut lines, &mut std::io::sink());
    });
    // A fresh macOS scientific runtime can spend time initializing fonts and imports.
    let timeout = if cfg!(target_os = "macos") { 90 } else { 45 };
    let line = rx
        .recv_timeout(Duration::from_secs(timeout))
        .map_err(|_| {
            invalid("Python backend handshake did not arrive within startup deadline")
        })??;
    if line.len() > 4096 {
        return Err(invalid("Invalid backend handshake").into());
    }
    let h: Handshake = serde_json::from_str(&line)?;
    if h.port == 0
        || !(40..=60).contains(&h.token.len())
        || !h
            .token
            .bytes()
            .all(|c| c.is_ascii_alphanumeric() || c == b'_' || c == b'-')
    {
        return Err(invalid("Invalid backend handshake").into());
    }
    Ok((child, h))
}
fn user_home() -> PathBuf {
    env::var_os(if cfg!(windows) { "USERPROFILE" } else { "HOME" })
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("."))
}
fn default_data_root() -> PathBuf {
    let home = user_home();
    if cfg!(windows) {
        env::var_os("LOCALAPPDATA")
            .map(PathBuf::from)
            .unwrap_or(home)
            .join("AutoResearch")
    } else if cfg!(target_os = "macos") {
        home.join("Library/Application Support/AutoResearch")
    } else {
        env::var_os("XDG_DATA_HOME")
            .map(PathBuf::from)
            .unwrap_or_else(|| home.join(".local/share"))
            .join("AutoResearch")
    }
}
fn main() {
    let args: Vec<_> = env::args_os().collect();
    if args.get(1).is_some_and(|v| v == "--verify-update") {
        let valid = args.len() == 5
            && UPDATE_KEY.is_some_and(|key| {
                args[4].to_str().is_some_and(|version| {
                    update_signature::verify(key, Path::new(&args[2]), Path::new(&args[3]), version)
                        .is_ok()
                })
            });
        std::process::exit(if valid { 0 } else { 1 });
    }
    let app=tauri::Builder::default().setup(|app|{
  let home=user_home();
  let workspace=env::var_os("AUTORESEARCH_WORKSPACE").map(PathBuf::from).unwrap_or_else(||default_data_root().join("workspace"));
  let repo=env::var_os("AUTORESEARCH_REPO").map(PathBuf::from).unwrap_or_else(||home.join("AutoResearch"));
  fs::create_dir_all(&workspace)?;
  let lock=OpenOptions::new().create(true).read(true).write(true).truncate(false).open(workspace.join("tauri.lock"))?;
  FileExt::try_lock_exclusive(&lock).map_err(|_|invalid("A Tauri Workbench already owns this workspace"))?;
  let resources=env::var_os("AUTORESEARCH_TAURI_RESOURCES").map(PathBuf::from).unwrap_or(app.path().resource_dir()?);
  let (child,h)=start(&resources,&workspace,&repo)?;
  app.manage(Runtime{child:Mutex::new(child),_lock:lock});
  let url=format!("http://127.0.0.1:{}/#{}",h.port,h.token).parse()?;
  let port=h.port;
  let smoke=env::var("AUTORESEARCH_SMOKE").as_deref()==Ok("1");
  let receipt=env::var_os("AUTORESEARCH_SMOKE_RECEIPT").map(PathBuf::from);
  let mut builder=WebviewWindowBuilder::new(app,"main",WebviewUrl::External(url))
   .title("AutoResearch Workbench").inner_size(1440.,940.).min_inner_size(900.,600.)
   .on_navigation(move|url|url.scheme()=="http"&&url.host_str()==Some("127.0.0.1")&&url.port()==Some(port))
   .on_new_window(|_,_|tauri::webview::NewWindowResponse::Deny)
   .on_permission_request(|_,_|tauri::webview::PermissionResponse::Deny);
  if smoke{
   builder=builder.initialization_script("const t=setInterval(()=>{if(document.querySelector('header small')?.textContent==='Saved / ready'&&document.body?.innerText.includes('Your research starts here.')){clearInterval(t);document.title='AUTORESEARCH_SMOKE_READY';}},100);")
    .on_document_title_changed(move|window,title|{
      if title=="AUTORESEARCH_SMOKE_READY"{
       let ok=receipt.as_ref().map(|p|fs::write(p,format!(r#"{{"ready":true,"shell":"tauri","bundled":{}}}"#,cfg!(windows)&&env::var_os("AUTORESEARCH_PYTHON").is_none())).is_ok()).unwrap_or(false);
       window.app_handle().exit(if ok{0}else{1});
      }
    });
  }
  builder.build()?;
  let handle=app.handle().clone();
  thread::spawn(move||loop{
   thread::sleep(Duration::from_secs(1));
   let state=handle.state::<Runtime>();
   let dead=state.child.lock().map(|mut c|!matches!(c.0.try_wait(),Ok(None))).unwrap_or(true);
   if dead{handle.exit(1);break;}
  });
  if smoke{let h=app.handle().clone();thread::spawn(move||{thread::sleep(Duration::from_secs(45));h.exit(1);});}
  Ok(())
 }).build(tauri::generate_context!()).expect("Workbench startup failed");
    app.run(|handle, event| {
        if matches!(event, RunEvent::Exit) {
            if let Some(state) = handle.try_state::<Runtime>() {
                if let Ok(mut c) = state.child.lock() {
                    let _ = c.0.kill();
                    let _ = c.0.wait();
                }
            }
        }
    });
}
