"""Check theme persistence, system preference, research navigation and screenshots."""
from browser_navigation_fixture import open_workspace_tool
import tempfile,threading,unittest,os
from pathlib import Path
from workbench_api import Workbench
from desktop_bridge import ReactServer
from playwright.sync_api import sync_playwright,expect
from test_thesis_context import make_pdf
from thesis_context import FIELDS
def luminance(rgb):
 v=[x/255 for x in rgb]
 return sum(w*(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4) for x,w in zip(v,(.2126,.7152,.0722)))
def contrast(a,b):
 x,y=sorted([luminance(a),luminance(b)])
 return (y+.05)/(x+.05)
class AppearanceTests(unittest.TestCase):
 def test_themes_and_flow(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=Workbench(root/"ws",root/"engine");p=app.ws.create_project("PhD research — demonstration")
   brief={k:"" for k in FIELDS};brief.update(topic="Forecasting under distribution shift",purpose="Assess model robustness",question="Does temporal validation reduce leakage?",methodology="MAE on frozen holdout windows",citation_style="APA 7")
   app.thesis.save_brief(p,brief);f=root/"thesis.pdf";make_pdf(f,1);a=app.ws.upload(p,f);app.thesis.scan(p,a)
   with ReactServer(app) as srv:
    t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
    try:
     with sync_playwright() as pw:
      b=pw.chromium.launch(headless=True)
      try:
       page=b.new_page(viewport={"width":1440,"height":920},color_scheme="light")
       page.goto(f"http://127.0.0.1:{srv.server_port}/#{app.token}")
       expect(page.locator("html")).to_have_attribute("data-theme","light")
       expect(page.get_by_role("button",name="Set research brief")).to_be_visible()
       folder=os.environ.get("AUTORESEARCH_APPEARANCE_SCREENSHOTS")
       if folder:Path(folder).mkdir(parents=True,exist_ok=True)
       for theme in ("light","dark"):
        page.get_by_role("combobox",name="Appearance theme").select_option(theme)
        expect(page.locator("html")).to_have_attribute("data-theme",theme)
        # Verify real CSS token contrast, not merely theme labels.
        colors=page.locator("html").evaluate("""el=>{const s=getComputedStyle(el);return Object.fromEntries(['--fg','--bg','--muted','--surface','--primary','--on-primary','--accent'].map(k=>[k,s.getPropertyValue(k).trim()]))}""")
        def rgb(k):
         h=colors[k].lstrip('#');h=''.join(x*2 for x in h) if len(h)==3 else h
         return tuple(bytes.fromhex(h))
        for a1,b1 in (("--fg","--bg"),("--muted","--surface"),("--on-primary","--primary"),("--accent","--bg")):
         ratio=contrast(rgb(a1),rgb(b1));self.assertGreaterEqual(ratio,4.5,(theme,a1,b1,ratio))
         print(theme,a1,b1,round(ratio,2))
        if folder:page.screenshot(path=str(Path(folder)/f"{theme}-chat.png"))
        page.get_by_role("button",name="Set research brief").click()
        expect(page.get_by_text("1/1 pages indexed",exact=False)).to_be_visible()
        if folder:page.screenshot(path=str(Path(folder)/f"{theme}-thesis.png"))
        open_workspace_tool(page,"Chat")
       self.assertEqual(Workbench(root/"ws",root/"engine").call("appearance.get",{})["theme"],"dark")
       page.reload();expect(page.locator("html")).to_have_attribute("data-theme","dark")
       page.get_by_role("combobox",name="Appearance theme").select_option("system")
       expect(page.locator("html")).to_have_attribute("data-theme","light")
       page.emulate_media(color_scheme="dark");expect(page.locator("html")).to_have_attribute("data-theme","dark")
       page.set_viewport_size({"width":900,"height":600})
       page.get_by_role("button",name="Datasets",exact=True).click()
       expect(page.get_by_role("textbox",name="Dataset name")).to_be_visible()
      finally:b.close()
    finally:srv.shutdown();t.join(5)
if __name__=="__main__":unittest.main()
