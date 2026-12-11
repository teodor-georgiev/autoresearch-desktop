"""Capture the actual thesis panel and attached chat using synthetic materials."""
import json,shutil,threading
from pathlib import Path
from workbench_api import Workbench
from desktop_bridge import ReactServer
from test_thesis_context import make_pdf
from thesis_context import FIELDS
from playwright.sync_api import sync_playwright,expect
root=Path("thesis-preview").resolve();root.mkdir(exist_ok=True)
if (root/"workspace").exists():raise SystemExit("Preview workspace already exists")
app=Workbench(root/"workspace",root/"fixture-engine");p=app.ws.create_project("PhD — forecasting research")
brief={k:"" for k in FIELDS};brief.update(topic="Forecasting under distribution shift",purpose="Develop a reproducible forecasting method and assess robustness.",question="Does chronological holdout validation prevent temporal leakage?",methodology="Compare candidate models using MAE on frozen holdout windows.",constraints="Preserve the holdout; record all experiments; cite original sources.",citation_style="APA 7")
app.thesis.save_brief(p,brief);f=root/"example-thesis.pdf";make_pdf(f,15);a=app.ws.upload(p,f)
app.thesis.scan(p,a);app.thesis.scan(p,a)
app.ws.add_message(p,"user","Review my thesis methodology and suggest the next research experiments.","Preview")
with ReactServer(app) as srv:
 t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(headless=True)
   try:
    page=browser.new_page(viewport={"width":1500,"height":1080},device_scale_factor=1)
    page.goto(f"http://127.0.0.1:{srv.server_port}/#{app.token}")
    page.get_by_role("button",name="Thesis context",exact=True).click()
    expect(page.get_by_text("15/15 pages indexed",exact=False)).to_be_visible(timeout=20000)
    page.screenshot(path=str(root/"thesis-context.png"),animations="disabled")
    page.get_by_role("textbox",name="Search thesis evidence").fill("chronological holdout")
    page.get_by_role("button",name="Search indexed pages").click()
    page.get_by_role("checkbox",name="example-thesis.pdf — page 15").check()
    page.get_by_role("button",name="Prepare model context (1 pages)").click()
    page.get_by_role("button",name="Attach context to chat and agents").click()
    expect(page.get_by_text("Thesis context · 1 pages",exact=False)).to_be_visible()
    page.get_by_role("textbox",name="Research message").fill("Recommend literature, assess the methodology and propose reproducible experiments.")
    page.screenshot(path=str(root/"thesis-chat.png"),animations="disabled")
   finally:browser.close()
 finally:srv.shutdown();t.join(5)
stage=root/"resources";(stage/"backend").mkdir(parents=True,exist_ok=True)
names="desktop_bridge.py workbench_server.py workbench_api.py workspace.py console_data.py paper_store.py paper_export.py provider_chat.py provider_stream.py task_control.py research_archive.py research_live.py research_ide.py ide_agent.py sandbox_runner.py pdf_page.py pdf_preview.py kaggle_intake.py kaggle_worker.py native_batch.py thesis_context.py thesis_scan.py requirements.txt".split()
for n in names:shutil.copy2(n,stage/"backend"/n)
shutil.copytree("web-react",stage/"backend/web-react")
print(json.dumps({"project":p,"workspace":str(root/"workspace"),"resources":str(stage),"screenshots":[str(root/"thesis-context.png"),str(root/"thesis-chat.png")]}))
