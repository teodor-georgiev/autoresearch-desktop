"""Exercise the actual settings recovery workflow with a synthetic workspace."""
import os,tempfile,threading,unittest
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from workbench_api import Workbench
from desktop_bridge import ReactServer
class BackupBrowserTests(unittest.TestCase):
 def test_backup_settings(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=Workbench(root/"ws",root/"engine");p=app.ws.create_project("Backup demo");app.ws.add_message(p,"user","Synthetic evidence")
   with ReactServer(app) as srv:
    t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
    try:
     with sync_playwright() as pw:
      b=pw.chromium.launch(headless=True)
      try:
       page=b.new_page(viewport={"width":1440,"height":920});page.goto(f"http://127.0.0.1:{srv.server_port}/#{app.token}")
       page.get_by_role("button",name="Settings",exact=True).click()
       expect(page.get_by_role("heading",name="Backup and recovery")).to_be_visible(timeout=20000)
       auto=page.get_by_label("Automatic daily backup");expect(auto).not_to_be_checked()
       auto.click();expect(auto).to_be_checked()
       page.get_by_role("button",name="Create backup",exact=True).click()
       expect(page.get_by_text("1 saved backups",exact=True)).to_be_visible(timeout=20000)
       page.get_by_role("button",name="Recover copy").click();page.get_by_role("button",name="Confirm recovery").click()
       expect(page.get_by_text("Recovered workspace:",exact=False)).to_be_visible(timeout=20000)
       self.assertEqual(len(app.ws.messages(p)),1)
       folder=os.getenv("AUTORESEARCH_BACKUP_SCREENSHOTS")
       if folder:
        Path(folder).mkdir(parents=True,exist_ok=True);page.get_by_role("heading",name="Backup and recovery").scroll_into_view_if_needed();page.screenshot(path=str(Path(folder)/"backup-1440.png"))
       page.reload();page.get_by_role("button",name="Settings",exact=True).click()
       expect(page.get_by_label("Automatic daily backup")).to_be_checked()
       page.set_viewport_size({"width":900,"height":600});expect(page.get_by_role("button",name="Recover copy")).to_be_visible()
       if folder:page.get_by_role("heading",name="Backup and recovery").scroll_into_view_if_needed();page.screenshot(path=str(Path(folder)/"backup-900.png"))
      finally:b.close()
    finally:srv.shutdown();t.join(5)
if __name__=="__main__":unittest.main()
