"""Capture the actual current frontend with synthetic project content only."""
import os,sys,threading,shutil,json
from pathlib import Path
from workbench_api import Workbench
from desktop_bridge import ReactServer
from matplotlib.figure import Figure
from matplotlib.backends.backend_pdf import PdfPages
from playwright.sync_api import sync_playwright
root=Path("ide-preview").resolve();root.mkdir(exist_ok=True)
workspace=root/"workspace"
if workspace.exists():raise SystemExit("Preview workspace already exists")
app=Workbench(workspace,root/"fixture-engine");p=app.ws.create_project("PhD — forecasting methods")
app.ws.create_project("Literature review")
app.ws.create_project("Demand forecasting")
code="""import statistics

# Reproducible baseline: chronological split
series = [12, 14, 13, 16, 15, 17, 18, 19]
train, holdout = series[:-2], series[-2:]
prediction = statistics.mean(train[-3:])
mae = statistics.mean(abs(y - prediction) for y in holdout)
print({"metric": "MAE", "score": mae})

# Synthetic demonstration, not a research claim.
"""
r=app.ide.save(p,"baseline.py","code",code)
app.ide.save(p,"chapter-01.md","manuscript","# Research question\n\nEvaluate a simple baseline against chronological validation.\n\nSynthetic demonstration.")
app.ide.save(p,"validation.csv","data","fold,mae\n1,4.2\n2,3.8\n3,4.0\n")
app.ide.save(p,"experiment-notes.md","note","# Experiment notes\n\nFreeze the holdout; preserve configurations and receipts.")
app.ws.add_message(p,"user","Prepare a chronological forecasting baseline and document the experiment.","Preview")
app.ws.add_message(p,"assistant","The baseline script and example validation table are saved in the Research IDE.","Preview")
app.paper.instructions(p,"Preserve chronological splits. Cite source pages. Record every experiment and never promote unverified results.")
pdf=root/"example-thesis.pdf"
with PdfPages(pdf) as f:
 for title,body in [("Research question","How should a forecasting model be evaluated?"),("Methodology","Use a chronological holdout. Compare models on identical evaluation windows. Record errors, configuration and source versions."),("Limitations","Synthetic example only. No scientific result is claimed.")]:
  fig=Figure(figsize=(7,5));fig.text(.1,.85,title,fontsize=18);fig.text(.1,.6,body,wrap=True,fontsize=11);f.savefig(fig)
a=app.ws.upload(p,pdf);app.ide.note_page(p,a,2,"Check the temporal split and cite the relevant page. Synthetic example.")
app.ide.add_citation(p,{"title":"Example literature reference (synthetic)","authors":"Example, A.","year":"2026","venue":"Demonstration only"})
# Re-select the intended project via the real app.
with ReactServer(app) as srv:
 t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(headless=True)
   try:
    page=browser.new_page(viewport={"width":1440,"height":920},device_scale_factor=1)
    page.goto(f"http://127.0.0.1:{srv.server_port}/#{app.token}")
    page.get_by_role("button",name="PhD — forecasting methods",exact=True).click()
    page.get_by_role("button",name="Research IDE",exact=True).click()
    page.get_by_role("button",name="baseline.py",exact=False).click()
    page.get_by_role("combobox",name="Artifact revision").wait_for()
    page.screenshot(path=str(root/"research-ide.png"),animations="disabled")
    page.get_by_role("button",name="Literature",exact=True).click()
    page.get_by_role("combobox",name="Literature PDF").select_option(a)
    page.get_by_role("spinbutton",name="PDF page").fill("2")
    page.get_by_role("button",name="Read page").click()
    page.get_by_text("example-thesis.pdf · page 2 / 3",exact=True).wait_for()
    page.screenshot(path=str(root/"literature-reader.png"),animations="disabled")
   finally:browser.close()
 finally:srv.shutdown();t.join(5)
# Separate preview backend resources for the already installed Tauri shell.
stage=root/"resources";(stage/"backend").mkdir(parents=True,exist_ok=True)
names="desktop_bridge.py workbench_server.py workbench_api.py workspace.py console_data.py paper_store.py paper_export.py provider_chat.py provider_stream.py task_control.py research_archive.py research_live.py research_ide.py ide_agent.py sandbox_runner.py pdf_page.py pdf_preview.py kaggle_intake.py kaggle_worker.py native_batch.py requirements.txt".split()
for n in names:shutil.copy2(n,stage/"backend"/n)
shutil.copytree("web-react",stage/"backend/web-react")
print(json.dumps({"project":p,"workspace":str(workspace),"screenshots":[str(root/"research-ide.png"),str(root/"literature-reader.png")],"resources":str(stage)}))
