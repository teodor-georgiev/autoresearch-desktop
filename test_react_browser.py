from browser_navigation_fixture import open_workspace_tool
import tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
from desktop_bridge import ReactServer
from workbench_api import Workbench
from playwright.sync_api import sync_playwright
class ReactBrowser(unittest.TestCase):
 def test_workflow(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=Workbench(root/"workspace",root/"engine")
   with ReactServer(app) as srv:
    worker=threading.Thread(target=srv.serve_forever,daemon=True);worker.start()
    try:
     with sync_playwright() as pw:
      browser=pw.chromium.launch(headless=True)
      try:
       page=browser.new_page(accept_downloads=True,viewport={"width":1440,"height":920})
       errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
       page.goto(f"http://127.0.0.1:{srv.server_port}/#{app.token}")
       page.get_by_role("textbox",name="Project name").fill("Migration fixture")
       page.get_by_role("button",name="+",exact=True).click()
       page.get_by_role("textbox",name="Research message").fill("Synthetic note")
       page.get_by_role("button",name="Save note").click()
       page.get_by_text("Synthetic note",exact=True).wait_for()
       page.locator(".context textarea").fill("Frozen holdout")
       page.locator(".context").get_by_role("button",name="Save",exact=True).click()
       page.get_by_role("status").get_by_text("Saved / ready",exact=True).wait_for()
       page.locator("input[type=file]").set_input_files({"name":"fixture.csv","mimeType":"text/csv","buffer":b"x,y\n1,2\n"})
       page.get_by_text("fixture.csv",exact=True).wait_for()
       page.get_by_role("button",name="View",exact=True).click()
       page.get_by_role("button",name="Include in chat").click()
       assert "x,y" in page.get_by_role("textbox",name="Research message").input_value()
       page.get_by_role("button",name="Providers",exact=True).click()
       page.get_by_placeholder("Session API key").fill("fixture-key")
       page.get_by_role("button",name="Connect key").click()
       page.get_by_text("Key available · not tested",exact=False).first.wait_for()
       open_workspace_tool(page,"Chat")
       page.get_by_role("textbox",name="Research message").fill("Synthetic request")
       page.get_by_role("checkbox",name="Stream").uncheck()
       with patch("workbench_api.send",return_value="Mock reply") as mocked:
        page.get_by_role("button",name="Send ↑").click()
        page.get_by_role("button",name="Send message").click()
        page.get_by_text("Mock reply",exact=True).wait_for()
        assert mocked.call_count==1
       open_workspace_tool(page,"Paper studio")
       page.locator(".content label textarea").first.fill("Migration paper")
       page.get_by_role("button",name="Save draft").click()
       with page.expect_download() as dl:page.get_by_role("button",name="Export PDF").click()
       dl.value.save_as(root/"paper.pdf");assert (root/"paper.pdf").read_bytes().startswith(b"%PDF-")
       open_workspace_tool(page,"Research library")
       page.locator(".content select").filter(has=page.get_by_role("option",name="MAE",exact=True)).select_option(label="MAE")
       page.get_by_role("button",name="Add equation").click()
       page.get_by_role("button",name="Preview",exact=True).click()
       page.get_by_role("img",name="Asset preview").wait_for()
       open_workspace_tool(page,"Experiments")
       page.get_by_text("Verified experiments",exact=True).wait_for()
       page.reload();page.get_by_text("Mock reply",exact=True).wait_for()
       assert not errors,errors
      finally:browser.close()
    finally:srv.shutdown();worker.join(5)
if __name__=="__main__":unittest.main()
