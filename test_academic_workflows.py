"""Browser acceptance for general academic workflows and retained advanced tools."""
import tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
from playwright.sync_api import sync_playwright,expect
from workbench_api import Workbench
from desktop_bridge import ReactServer
class AcademicWorkflows(unittest.TestCase):
 def test_five_workflows(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=Workbench(root/"ws",root/"engine");p=app.ws.create_project("Academic research")
   paper={"message":{"items":[{"DOI":"10.1234/fixture","title":["Qualitative methodology"],"author":[{"family":"Smith"}],"type":"journal-article"}]}}
   with ReactServer(app) as srv,patch("discovery.read_json",return_value=paper):
    t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
    try:
     with sync_playwright() as pw:
      b=pw.chromium.launch(headless=True)
      try:
       page=b.new_page(viewport={"width":1440,"height":920});errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
       page.goto(f"http://127.0.0.1:{srv.server_port}/#{app.token}")
       nav=page.get_by_role("navigation",name="Academic workflows");expect(nav.get_by_role("button")).to_have_count(5)
       expect(page.get_by_role("navigation",name="All workspace tools")).to_have_count(0)
       page.get_by_role("textbox",name="Research message").fill("Preserve my draft")
       nav.get_by_role("button",name="Discover").click()
       expect(page.get_by_role("heading",name="Discover research")).to_be_visible()
       page.get_by_role("textbox",name="Research search query").fill("qualitative research")
       page.locator(".discovery").get_by_role("button",name="Search",exact=True).click()
       expect(page.get_by_text("Qualitative methodology",exact=True)).to_be_visible()
       page.get_by_role("button",name="Save citation",exact=True).click()
       expect(page.get_by_role("button",name="Saved",exact=True)).to_be_visible()
       nav.get_by_role("button",name="Understand").click()
       expect(page.get_by_role("heading",name="Thesis research context")).to_be_visible()
       nav.get_by_role("button",name="Analyze").click()
       expect(page.get_by_role("heading",name="Analyze research")).to_be_visible()
       expect(page.get_by_role("heading",name="JupyterLab notebooks")).to_be_visible()
       expect(page.get_by_role("heading",name="vLLM local inference")).to_have_count(0)
       page.get_by_role("button",name="Create notebook",exact=True).click()
       expect(page.get_by_text("Created Research notebook.ipynb",exact=True)).to_be_visible()
       nav.get_by_role("button",name="Write").click()
       expect(page.get_by_role("heading",name="Paper studio")).to_be_visible()
       nav.get_by_role("button",name="Research agent").click()
       expect(page.get_by_role("textbox",name="Research message")).to_have_value("Preserve my draft")
       page.get_by_role("button",name="All tools",exact=True).click()
       secondary=page.get_by_role("navigation",name="All workspace tools")
       expect(secondary.get_by_role("button")).to_have_count(8)
       secondary.get_by_role("button",name="Research IDE",exact=True).click()
       expect(page.get_by_role("heading",name="Research IDE")).to_be_visible()
       page.get_by_role("button",name="All tools",exact=True).click()
       page.keyboard.press("Control+k")
       page.get_by_role("textbox",name="Search commands").fill("Experiments")
       page.get_by_role("textbox",name="Search commands").press("Enter")
       expect(page.get_by_role("heading",name="Experiment monitor")).to_be_visible()
       page.set_viewport_size({"width":900,"height":600});nav.get_by_role("button",name="Analyze").click()
       expect(page.get_by_role("heading",name="Analyze research")).to_be_visible()
       self.assertEqual(errors,[])
      finally:b.close()
    finally:srv.shutdown();t.join(5)
   self.assertEqual(len(app.ide.citations(p)),1)
