import base64,io,tempfile,threading,unittest,time
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from workbench_api import Workbench
from desktop_bridge import ReactServer
from browser_navigation_fixture import open_workspace_tool
from playwright.sync_api import sync_playwright,expect
class VisualStudioTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  self.app=Workbench(self.root/"ws",self.root/"engine");self.p=self.app.ws.create_project("Thesis research")
 def call(self,op,**kw):return self.app.call(op,{"project":self.p,**kw})
 def test_local_image_and_draft_preview(self):
  x=self.call("library.draft_preview",kind="equation",latex=r"\frac{a}{b}")
  self.assertTrue(base64.b64decode(x["data"]).startswith(b"\x89PNG"))
  self.assertEqual(self.app.paper.formulas(self.p),[])
  g=self.call("library.draft_preview",kind="figure",name="Sample",chart="line",csv="x,y\n1,2\n2,3")
  self.assertTrue(base64.b64decode(g["data"]).startswith(b"\x89PNG"))
  self.assertEqual(self.app.paper.graphs(self.p),[])
  with self.assertRaises(ValueError):self.call("library.draft_preview",kind="figure",name="Sample",chart="line",csv="not a csv")
  path=self.root/"source.png";Image.new("RGB",(1500,1000),"white").save(path);q=self.app.ws.upload(self.p,path)
  result=self.call("attachment.image",id=q)
  with Image.open(io.BytesIO(base64.b64decode(result["data"]))) as im:self.assertLessEqual(im.width,1200);self.assertLessEqual(im.height,900)
  other=self.app.ws.create_project("Other")
  with self.assertRaises(ValueError):self.app.call("attachment.image",{"project":other,"id":q})
  bad=self.root/"fake.png";bad.write_text("<svg/>");q=self.app.ws.upload(self.p,bad)
  with self.assertRaises(ValueError):self.call("attachment.image",id=q)
 def test_browser_visual_workflow(self):
  with ReactServer(self.app) as srv:
   t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
   try:
    with sync_playwright() as pw:
     b=pw.chromium.launch(headless=True)
     try:
      page=b.new_page(viewport={"width":1440,"height":920},color_scheme="dark");page.set_default_timeout(12000)
      errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
      page.goto(f"http://127.0.0.1:{srv.server_port}/#{self.app.token}")
      open_workspace_tool(page,"Research library")
      page.get_by_role("combobox",name="Equation template").select_option(label="Pearson correlation")
      page.get_by_role("textbox",name="Figure name").fill("Observed outcomes")
      expect(page.get_by_role("textbox",name="Equation name")).to_have_value("Pearson correlation")
      page.get_by_role("textbox",name="Numeric CSV").fill("Week,Score\n1,52\n2,57\n3,61\n4,60\n5,69\n6,75")
      from paper_export import equation_png
      def delayed(s):time.sleep(.8);return equation_png(s)
      with patch("workbench_api.equation_png",side_effect=delayed):
       page.get_by_role("button",name="Render equation").click()
       expect(page.get_by_label("Elapsed operation time")).to_be_visible()
       expect(page.get_by_role("img",name="Equation draft preview")).to_be_visible()
      expect(page.get_by_label("Last operation duration")).to_be_visible()
      page.get_by_role("button",name="Render figure").click()
      expect(page.get_by_role("img",name="Figure draft preview")).to_be_visible()
      self.assertEqual(self.app.paper.formulas(self.p),[]);self.assertEqual(self.app.paper.graphs(self.p),[])
      page.get_by_role("button",name="Add equation").click()
      page.get_by_role("button",name="Create figure").click()
      expect(page.get_by_role("heading",name="Figures (1)")).to_be_visible()
      out=Path(r"D:\ChatGPTResearch\autoresearch-visual-qa");out.mkdir(exist_ok=True)
      page.locator(".content").evaluate("(e)=>e.scrollTop=0")
      page.screenshot(path=str(out/"studio-dark.png"))
      image=io.BytesIO();Image.new("RGB",(500,250),"white").save(image,format="PNG")
      page.get_by_label("Upload research image").set_input_files({"name":"experiment-photo.png","mimeType":"image/png","buffer":image.getvalue()})
      page.get_by_role("button",name="View image",exact=True).click()
      expect(page.get_by_role("img",name="experiment-photo.png",exact=True)).to_be_visible()
      page.get_by_role("button",name="Close image",exact=True).first.click()
      page.get_by_role("combobox",name="Appearance").select_option("light")
      page.locator(".content").evaluate("(e)=>e.scrollTop=0")
      page.screenshot(path=str(out/"studio-light.png"))
      page.set_viewport_size({"width":900,"height":600})
      self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"),900)
      expect(page.get_by_role("button",name="Render figure")).to_be_enabled()
      page.get_by_role("button",name="Render figure").scroll_into_view_if_needed()
      page.screenshot(path=str(out/"studio-compact.png"))
      page.set_viewport_size({"width":1440,"height":920})
      page.get_by_role("textbox",name="Project name").fill("Other project")
      page.get_by_role("button",name="+",exact=True).click()
      open_workspace_tool(page,"Research library")
      expect(page.get_by_role("textbox",name="Equation name")).to_have_value("")
      page.get_by_role("button",name="Thesis research",exact=True).click()
      expect(page.get_by_role("textbox",name="Equation name")).to_have_value("Pearson correlation")
      expect(page.get_by_role("textbox",name="Figure name")).to_have_value("Observed outcomes")
      self.assertEqual(errors,[])
     finally:b.close()
   finally:srv.shutdown();t.join(5)
