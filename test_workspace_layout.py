"""Reference-driven workspace layout acceptance and matched baseline captures."""
import json,os,tempfile,threading,unittest
from pathlib import Path
from workbench_api import Workbench
from desktop_bridge import ReactServer
from playwright.sync_api import sync_playwright,expect
class WorkspaceLayoutTests(unittest.TestCase):
 def test_layout_preferences(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=Workbench(root/"ws",root/"engine")
   prefs={"left":310,"right":360,"navOpen":True,"contextOpen":False}
   self.assertEqual(app.call("layout.set",{"layout":prefs}),prefs)
   self.assertEqual(Workbench(root/"ws",root/"engine").call("init",{})["layout"],prefs)
   for bad in (dict(prefs,left=9999),dict(prefs,right=True),dict(prefs,navOpen=1),dict(prefs,extra=1)):
    with self.assertRaises(ValueError):app.call("layout.set",{"layout":bad})
   self.assertEqual(app.call("layout.get",{}),prefs)
 def test_workspace_layout(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=Workbench(root/"ws",root/"engine");q=app.ws.create_project("Other research");p=app.ws.create_project("Forecasting research")
   app.ws.add_message(p,"assistant","Compare chronological validation with a frozen holdout.","Demo")
   with ReactServer(app) as srv:
    t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
    try:
     with sync_playwright() as pw:
      b=pw.chromium.launch(headless=True)
      try:
       page=b.new_page(viewport={"width":1440,"height":920},color_scheme="dark")
       page.goto(f"http://127.0.0.1:{srv.server_port}/#{app.token}")
       expect(page.get_by_role("textbox",name="Research message")).to_be_visible()
       folder=os.environ.get("AUTORESEARCH_LAYOUT_SCREENSHOTS")
       if folder:Path(folder).mkdir(parents=True,exist_ok=True)
       print("Baseline/initial center width",page.locator("main").bounding_box()["width"])
       if folder:page.screenshot(path=str(Path(folder)/"initial.png"))
       if os.environ.get("AUTORESEARCH_LAYOUT_BASELINE")=="1":return
       page.get_by_role("textbox",name="Research message").fill("Unsaved research draft")
       left=page.get_by_role("separator",name="Resize project navigation")
       right=page.get_by_role("separator",name="Resize project context")
       before=page.locator(".nav").bounding_box()["width"]
       box=left.bounding_box();x=box["x"]+box["width"]/2;y=box["y"]+100
       page.mouse.move(x,y);page.mouse.down();page.mouse.move(x+72,y,steps=6);page.mouse.up()
       expect(left).to_have_attribute("aria-valuenow",str(round(before+72)))
       self.assertGreater(page.locator(".nav").bounding_box()["width"],before+60)
       right.focus();right.press("ArrowLeft")
       expect(right).to_have_attribute("aria-valuenow","276")
       expect(page.get_by_role("textbox",name="Research message")).to_have_value("Unsaved research draft")
       if folder:page.screenshot(path=str(Path(folder)/"adjusted.png"))
       page.get_by_role("button",name="Focus workspace").click()
       expect(page.locator(".nav")).to_be_hidden();expect(page.locator(".context")).to_be_hidden()
       print("Focused center width",page.locator("main").bounding_box()["width"])
       self.assertGreaterEqual(page.locator("main").bounding_box()["width"],1400)
       if folder:page.screenshot(path=str(Path(folder)/"focus.png"))
       page.get_by_role("button",name="Exit focus workspace").click()
       expect(page.locator(".nav")).to_be_visible();expect(page.locator(".context")).to_be_visible()
       expect(page.get_by_role("textbox",name="Research message")).to_have_value("Unsaved research draft")
       page.get_by_role("button",name="Other research",exact=True).click()
       expect(page.get_by_role("textbox",name="Research message")).to_have_value("")
       page.get_by_role("button",name="Forecasting research",exact=True).click()
       expect(page.get_by_role("textbox",name="Research message")).to_have_value("Unsaved research draft")
       # Persistence is checked against a new backend instance, not transient browser origin.
       for _ in range(50):
        if app.call("layout.get",{})["right"]==276:break
        page.wait_for_timeout(100)
       saved=Workbench(root/"ws",root/"engine").call("layout.get",{})
       self.assertEqual(saved["left"],round(before+72));self.assertEqual(saved["right"],276)
       page.reload();expect(left).to_have_attribute("aria-valuenow",str(saved["left"]))
       page.set_viewport_size({"width":900,"height":600})
       self.assertGreaterEqual(page.locator("main").bounding_box()["width"],440)
       self.assertGreater(page.locator(".breadcrumb strong").bounding_box()["width"],80)
       expect(page.get_by_role("textbox",name="Research message")).to_be_visible()
       if folder:page.screenshot(path=str(Path(folder)/"compact.png"))
       page.get_by_role("button",name="Toggle project navigation").click();expect(page.locator(".nav")).to_be_hidden()
       page.get_by_role("button",name="Toggle project navigation").click();expect(page.locator(".nav")).to_be_visible()
       page.get_by_role("button",name="Reset workspace layout").click();expect(left).to_be_visible()
      finally:b.close()
    finally:srv.shutdown();t.join(5)
if __name__=="__main__":unittest.main()
