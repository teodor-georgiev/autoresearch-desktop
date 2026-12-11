"""Matched local renderer benchmark: synthetic 2,000-message project."""
import argparse,json,sys,tempfile,threading,time,statistics
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("--source",required=True)
p.add_argument("--runs",type=int,default=5)
p.add_argument("--out",required=True)
args=p.parse_args()
sys.path.insert(0,str(Path(args.source).resolve()))
from desktop_bridge import ReactServer
from workbench_api import Workbench
from playwright.sync_api import sync_playwright
with tempfile.TemporaryDirectory() as d:
 root=Path(d);app=Workbench(root/"workspace",root/"engine");project=app.ws.create_project("Benchmark")
 with app.ws.db() as c:
  c.executemany("INSERT INTO messages VALUES(?,?,?,?,?,?)",[(f"{i:032x}",project,"note",f"Message {i:04d} "+("synthetic observation "*24),None,float(i)) for i in range(2000)])
 with ReactServer(app) as srv:
  thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
  try:
   with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True)
    records=[]
    for _ in range(args.runs):
     page=browser.new_page(viewport={"width":1440,"height":920})
     sizes=[]
     def capture(r):
      if r.url.endswith("/api"):
       try:
        if r.request.post_data_json["op"]=="project.get":sizes.append(len(r.body()))
       except Exception:pass
     page.on("response",capture)
     start=time.perf_counter()
     page.goto(f"http://127.0.0.1:{srv.server_port}/#{app.token}")
     page.locator(".message").filter(has_text="Message 1999").wait_for(state="attached")
     page.get_by_role("textbox",name="Research message").wait_for()
     ms=(time.perf_counter()-start)*1000
     render=page.evaluate("""async()=>{const input=document.querySelector('[aria-label="Research message"]');const times=[];for(let i=0;i<20;i++){const t=performance.now();const set=Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set;set.call(input,'draft '+i);input.dispatchEvent(new Event('input',{bubbles:true}));await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));times.push(performance.now()-t)}return times.sort((a,b)=>a-b)[10]}""")
     records.append({"load_ms":round(ms,2),"message_nodes":page.locator(".message").count(),"dom_nodes":page.locator("*").count(),"project_bytes":sum(sizes),"input_frame_ms":round(render,2)})
     page.close()
    browser.close()
   result={"runs":records,"median":{k:statistics.median(r[k] for r in records) for k in records[0]}}
   Path(args.out).write_text(json.dumps(result,indent=2))
   print(json.dumps(result))
  finally:srv.shutdown();thread.join(5)
