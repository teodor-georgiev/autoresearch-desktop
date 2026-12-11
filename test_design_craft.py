"""Keyboard navigation, accessible dialog, safe code rendering and layout regression."""
import tempfile,threading,unittest,os
from pathlib import Path
from workbench_api import Workbench
from desktop_bridge import ReactServer
from playwright.sync_api import sync_playwright,expect
class DesignCraft(unittest.TestCase):
 def test_palette_and_chat(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=Workbench(root/"ws",root/"engine");q=app.ws.create_project("Literature project");p=app.ws.create_project("Forecasting project")
   body="Compare a chronological baseline.\n\n```python\nprint(42)\n```\n\n<em>Untrusted markup</em>"
   app.ws.add_message(p,"assistant",body,"Fixture",timing=("test-model",12400,2100,"stream"))
   with ReactServer(app) as srv:
    t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
    try:
     with sync_playwright() as pw:
      b=pw.chromium.launch(headless=True)
      try:
       page=b.new_page(viewport={"width":1440,"height":920},color_scheme="dark");errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
       page.goto(f"http://127.0.0.1:{srv.server_port}/#{app.token}")
       expect(page.locator(".chat-code code")).to_have_text("print(42)\n")
       expect(page.locator(".message-body")).to_contain_text("<em>Untrusted markup</em>")
       self.assertEqual(page.locator(".message-body em").count(),0)
       expect(page.get_by_role("button",name="Copy response")).to_have_count(2)
       folder=os.environ.get("AUTORESEARCH_CRAFT_SCREENSHOTS")
       if folder:Path(folder).mkdir(parents=True,exist_ok=True);page.screenshot(path=str(Path(folder)/"chat-dark.png"))
       for w,h in ((1440,920),(900,600)):
        page.set_viewport_size({"width":w,"height":h})
        page.keyboard.press("Control+k")
        dialog=page.get_by_role("dialog",name="Quick navigation")
        expect(dialog).to_be_visible();search=page.get_by_role("textbox",name="Search commands");expect(search).to_be_focused()
        search.fill("thesis")
        expect(dialog.get_by_role("button",name="Thesis context")).to_be_visible()
        if folder:page.screenshot(path=str(Path(folder)/f"palette-{w}.png"))
        search.press("Enter");expect(dialog).to_be_hidden();expect(page.get_by_role("heading",name="Thesis research context")).to_be_visible()
        page.get_by_role("button",name="Quick navigation").click();search.fill("not-a-real-command");expect(dialog).to_contain_text("No matching commands");search.press("Escape");expect(dialog).to_be_hidden()
        page.keyboard.press("Control+k");search.fill("Literature project");search.press("Enter");expect(page.get_by_role("textbox",name="Research message")).to_be_visible();expect(page.locator(".breadcrumb strong")).to_have_text("Literature project")
        page.keyboard.press("Control+k");search.fill("Forecasting project");search.press("Enter")
       page.get_by_role("combobox",name="Appearance theme").select_option("light");expect(page.locator("html")).to_have_attribute("data-theme","light")
       page.keyboard.press("Control+k");expect(page.get_by_role("dialog")).to_be_visible()
       if folder:page.screenshot(path=str(Path(folder)/"palette-light.png"))
       page.keyboard.press("Escape")
       self.assertEqual(errors,[])
      finally:b.close()
    finally:srv.shutdown();t.join(5)
if __name__=="__main__":unittest.main()
