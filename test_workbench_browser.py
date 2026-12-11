"""Run actual browser interactions against a temporary synthetic workspace."""
import base64, json, os, tempfile, threading, unittest
from pathlib import Path
from unittest.mock import patch
from workbench_api import Workbench
from workbench_server import LocalServer
class BrowserTest(unittest.TestCase):
 def test_browser(self):
  from playwright.sync_api import sync_playwright
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=Workbench(root/"ws",root/"engine")
   with LocalServer(app) as srv:
    worker=threading.Thread(target=srv.serve_forever,daemon=True);worker.start()
    try:
     with sync_playwright() as pw:
      browser=pw.chromium.launch(headless=True)
      try:
       page=browser.new_page(viewport={"width":1440,"height":920},device_scale_factor=1,accept_downloads=True)
       errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
       url=f"http://127.0.0.1:{srv.server_port}/#{app.token}"
       page.goto(url);page.get_by_role("button",name="+ New project",exact=True).click()
       page.get_by_placeholder("e.g. Demand forecasting").fill("Example research study")
       page.get_by_role("button",name="Create project",exact=True).click()
       page.get_by_role("heading",name="What are we researching?").wait_for()
       page.get_by_role("textbox",name="Research message").fill("Synthetic note: no measured results.")
       page.get_by_role("button",name="Save note",exact=True).click()
       page.get_by_text("Synthetic note: no measured results.",exact=True).wait_for()
       page.locator("#context textarea").fill("Freeze the validation split; report uncertainty.")
       page.locator("#context").get_by_role("button",name="Save",exact=True).click()
       page.get_by_text("Instructions saved",exact=True).first.wait_for()
       with page.expect_file_chooser() as fc:page.get_by_role("button",name="+ Upload file",exact=True).click()
       fc.value.set_files({"name":"example.csv","mimeType":"text/csv","buffer":b"epoch,mae\n1,4.2\n2,3.8\n3,3.5\n"})
       page.get_by_text("example.csv",exact=True).wait_for()
       page.locator("#context").get_by_role("button",name="View",exact=True).click()
       page.get_by_role("button",name="Include in chat",exact=True).click()
       assert "epoch,mae" in page.get_by_role("textbox",name="Research message").input_value()
       page.get_by_role("button",name="Providers",exact=False).first.click()
       page.get_by_role("button",name="Connect key",exact=True).first.click()
       page.get_by_placeholder("API key").fill("fixture-key")
       page.get_by_role("button",name="Connect",exact=True).click()
       page.get_by_text("Key available · not tested",exact=True).first.wait_for()
       page.locator('[data-view="chat"]').click()
       page.get_by_role("combobox",name="AI provider").select_option("OpenAI")
       page.get_by_role("textbox",name="Research message").fill("Synthetic request")
       with patch("workbench_api.send",return_value="Mock provider response; no live inference.") as mocked:
        page.get_by_role("button",name="Send ↑",exact=True).click()
        page.get_by_role("button",name="Send message",exact=True).click()
        page.get_by_text("Mock provider response; no live inference.",exact=True).wait_for(timeout=15000)
        assert mocked.call_count==1
       page.locator('[data-view="paper"]').click()
       page.get_by_placeholder("Paper title").fill("Synthetic paper")
       page.get_by_placeholder("Authors").fill("Example author")
       page.get_by_placeholder("Abstract").fill("Synthetic data only.")
       page.get_by_role("button",name="Save draft",exact=True).click()
       page.get_by_text("Manuscript saved",exact=True).first.wait_for()
       page.locator('[data-view="library"]').click()
       page.get_by_role("button",name="+ Equation",exact=True).click()
       page.get_by_role("button",name="Add equation",exact=True).click()
       page.locator("#main .library-row .name").get_by_text("MAE",exact=True).wait_for()
       page.get_by_role("button",name="Preview",exact=True).click()
       page.get_by_role("img",name="MAE").wait_for()
       page.locator('[data-view="paper"]').click()
       with page.expect_download(timeout=20000) as dl:page.get_by_role("button",name="Export PDF",exact=True).click()
       assert dl.value.suggested_filename=="paper.pdf"
       dl.value.save_as(root/"paper.pdf");assert (root/"paper.pdf").read_bytes().startswith(b"%PDF-")
       page.locator('[data-view="monitor"]').click();page.get_by_text("No verified results recorded for this resident trial.",exact=True).wait_for()
       page.reload();page.get_by_role("heading",name="Example research study").count()
       page.get_by_text("Mock provider response; no live inference.",exact=True).wait_for()
       assert not errors,errors
       print("Browser project/chat/upload/guidance/provider mock/paper/PDF/library/monitor/reload passed")
      finally:browser.close()
    finally:srv.shutdown();worker.join(5)
if __name__=="__main__":unittest.main()
