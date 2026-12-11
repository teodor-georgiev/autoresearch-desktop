"""Measure compact research UX against a reproducible synthetic workspace."""
from browser_navigation_fixture import open_workspace_tool
import json,os,tempfile,threading,unittest
from pathlib import Path
from workbench_api import Workbench
from desktop_bridge import ReactServer
from playwright.sync_api import sync_playwright,expect
class CompactUX(unittest.TestCase):
 def test_compact_workspace(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=Workbench(root/"ws",root/"engine");p=app.ws.create_project("Research design fixture")
   for i in range(8):
    f=root/f"document-{i}.txt";f.write_text(f"Research evidence {i}");app.ws.upload(p,f)
   with ReactServer(app) as srv:
    t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
    try:
     with sync_playwright() as pw:
      b=pw.chromium.launch(headless=True)
      try:
       page=b.new_page(viewport={"width":1440,"height":920},color_scheme="light")
       errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
       page.goto(f"http://127.0.0.1:{srv.server_port}/#{app.token}")
       expect(page.get_by_role("textbox",name="Research message")).to_be_visible()
       folder=os.environ.get("AUTORESEARCH_UX_SCREENSHOTS")
       if folder:Path(folder).mkdir(parents=True,exist_ok=True)
       metrics={}
       for w,h in [(1440,920),(900,600)]:
        page.set_viewport_size({"width":w,"height":h})
        metrics[str(w)]={"composer":round(page.locator(".composer").bounding_box()["height"],1),"thread":round(page.locator(".thread").bounding_box()["height"],1)}
        if folder:page.screenshot(path=str(Path(folder)/f"chat-{w}.png"))
       print("UX metrics",json.dumps(metrics))
       if os.environ.get("AUTORESEARCH_UX_BASELINE")=="1":return
       self.assertLessEqual(metrics["1440"]["composer"],150)
       self.assertGreater(metrics["900"]["thread"],250)
       page.set_viewport_size({"width":1440,"height":920})
       page.get_by_role("textbox",name="Search project files").fill("document-7")
       expect(page.get_by_text("document-7.txt",exact=True)).to_be_visible()
       expect(page.get_by_text("document-0.txt",exact=True)).to_have_count(0)
       page.get_by_role("textbox",name="Search project files").fill("")
       page.get_by_role("button",name="Toggle project context").click();expect(page.locator(".context")).to_be_hidden()
       page.get_by_role("button",name="Toggle project context").click();expect(page.locator(".context")).to_be_visible()
       page.get_by_role("button",name="Attach file").click()
       # File chooser is tested via the same hidden native upload input.
       page.locator(".context input[type=file]").set_input_files({"name":"from-chat.txt","mimeType":"text/plain","buffer":b"evidence"})
       expect(page.get_by_text("from-chat.txt",exact=True)).to_be_visible()
       page.get_by_role("textbox",name="Research message").fill("A compact note")
       page.get_by_role("button",name="Save note").click();expect(page.get_by_text("A compact note",exact=True)).to_be_visible()
       page.get_by_role("button",name="Agents",exact=True).click()
       expect(page.get_by_role("textbox",name="Director model")).to_be_visible()
       if folder:page.screenshot(path=str(Path(folder)/"agents.png"))
       page.get_by_role("button",name="Datasets",exact=True).click()
       expect(page.get_by_role("textbox",name="Dataset name")).to_be_visible()
       if folder:page.screenshot(path=str(Path(folder)/"datasets.png"))
       open_workspace_tool(page,"Paper studio")
       expect(page.locator(".content label textarea").first).to_be_visible()
       if folder:page.screenshot(path=str(Path(folder)/"paper.png"))
       self.assertEqual(errors,[])
      finally:b.close()
    finally:srv.shutdown();t.join(5)
if __name__=="__main__":unittest.main()
