"""Regression tests for bounded history and isolated unsaved drafts."""
from browser_navigation_fixture import open_workspace_tool
import tempfile,threading,unittest
from pathlib import Path
from desktop_bridge import ReactServer
from workbench_api import Workbench
from playwright.sync_api import sync_playwright

class HistoryTests(unittest.TestCase):
 def test_cursor_order_and_isolation(self):
  with tempfile.TemporaryDirectory() as d:
   app=Workbench(Path(d)/"ws",Path(d)/"engine")
   a=app.ws.create_project("Alpha");b=app.ws.create_project("Beta")
   with app.ws.db() as c:
    c.executemany("INSERT INTO messages VALUES(?,?,?,?,?,?)",[(f"{i:032x}",a,"note",str(i),None,10) for i in range(125)])
   expected=app.ws.messages(a);all_rows=[]
   before=None
   while True:
    page=app.call("messages.page",{"project":a,"limit":60,"before":before})
    all_rows=page["messages"]+all_rows
    if not page["has_more"]:break
    before=page["messages"][0]["id"]
   self.assertEqual(expected,all_rows)
   self.assertEqual(len(app.call("project.get",{"project":a,"limit":60})["messages"]),60)
   self.assertEqual(len(app.call("project.get",{"project":a})["messages"]),125)
   with self.assertRaises(ValueError):app.call("messages.page",{"project":b,"before":expected[0]["id"]})
   with self.assertRaises(ValueError):app.call("messages.page",{"project":a,"limit":201})

 def test_drafts_and_history_browser(self):
  with tempfile.TemporaryDirectory() as d:
   app=Workbench(Path(d)/"ws",Path(d)/"engine")
   b=app.ws.create_project("Beta");a=app.ws.create_project("Alpha")
   with app.ws.db() as c:
    c.executemany("INSERT INTO messages VALUES(?,?,?,?,?,?)",[(f"{i:032x}",a,"note",f"History {i:03d}",None,float(i)) for i in range(125)])
   with ReactServer(app) as srv:
    thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
    try:
     with sync_playwright() as pw:
      browser=pw.chromium.launch(headless=True)
      try:
       page=browser.new_page(viewport={"width":1440,"height":920})
       page.goto(f"http://127.0.0.1:{srv.server_port}/#{app.token}")
       page.get_by_text("History 124",exact=True).wait_for(state="attached")
       self.assertEqual(page.locator(".message").count(),60)
       page.get_by_role("button",name="Load older messages").click()
       page.get_by_text("History 005",exact=True).wait_for(state="attached")
       self.assertEqual(page.locator(".message").count(),120)
       page.get_by_role("button",name="Load older messages").click()
       page.get_by_text("History 000",exact=True).wait_for(state="attached")
       self.assertEqual(page.locator(".message").count(),125)
       page.get_by_role("textbox",name="Research message").fill("Unsaved Alpha chat")
       page.locator(".context textarea").fill("Unsaved Alpha guidance")
       open_workspace_tool(page,"Paper studio")
       page.locator(".content label textarea").first.fill("Unsaved Alpha paper")
       page.get_by_role("button",name="Beta",exact=True).click()
       page.locator(".content label textarea").first.wait_for()
       open_workspace_tool(page,"Chat")
       page.get_by_role("textbox",name="Research message").fill("Beta only")
       page.get_by_role("button",name="Alpha",exact=True).click()
       page.get_by_text("History 124",exact=True).wait_for(state="attached")
       self.assertEqual(page.get_by_role("textbox",name="Research message").input_value(),"Unsaved Alpha chat")
       self.assertEqual(page.locator(".context textarea").input_value(),"Unsaved Alpha guidance")
       open_workspace_tool(page,"Paper studio")
       self.assertEqual(page.locator(".content label textarea").first.input_value(),"Unsaved Alpha paper")
       page.locator("input[type=file]").set_input_files({"name":"note.txt","mimeType":"text/plain","buffer":b"test"})
       page.get_by_text("note.txt",exact=True).wait_for()
       self.assertEqual(page.locator(".content label textarea").first.input_value(),"Unsaved Alpha paper")
       page.get_by_role("textbox",name="Search projects").fill("Beta")
       self.assertEqual(page.get_by_role("button",name="Alpha",exact=True).count(),0)
       page.get_by_role("button",name="Toggle project context").click()
       self.assertFalse(page.locator(".context").is_visible())
      finally:browser.close()
    finally:srv.shutdown();thread.join(5)
if __name__=="__main__":unittest.main()
