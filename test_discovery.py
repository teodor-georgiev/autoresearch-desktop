"""Discovery, international settings and agent search receipt verification."""
from browser_navigation_fixture import open_workspace_tool
import tempfile,unittest,threading,os,json
from pathlib import Path
from unittest.mock import patch
from workbench_api import Workbench
from desktop_bridge import ReactServer
from playwright.sync_api import sync_playwright,expect
PAPER={"message":{"items":[{"DOI":"10.1234/fixture","title":["Forecasting validation"],"author":[{"given":"A.","family":"Smith"}],"published":{"date-parts":[[2026]]},"container-title":["Journal"],"type":"journal-article"}]}}
UNIV={"items":[{"id":"https://ror.org/012345678","names":[{"types":["ror_display"],"value":"Example University"}],"types":["education"],"links":[{"type":"website","value":"https://example.edu"}],"locations":[{"geonames_details":{"country_name":"Japan"}}]}]}
class DiscoveryTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.root=Path(self.t.name);self.app=Workbench(self.root/"ws",self.root/"engine");self.p=self.app.ws.create_project("Research");self.q=self.app.ws.create_project("Other")
 def tearDown(self):self.t.cleanup()
 def test_search_save_and_project_isolation(self):
  with patch("discovery.read_json",return_value=PAPER) as read:
   with self.assertRaises(PermissionError):self.app.discovery.search(self.p,"literature","forecast",False)
   read.assert_not_called();r=self.app.discovery.search(self.p,"literature","forecast",True)
  self.assertEqual(r["results"][0]["doi"],"10.1234/fixture")
  self.app.discovery.save(self.p,r["id"],0);self.assertEqual(len(self.app.ide.citations(self.p)),1)
  with self.assertRaises(ValueError):self.app.discovery.read(self.q,r["id"])
  self.assertEqual(self.app.discovery.status(self.q)["history"],[])
  reopened=Workbench(self.root/"ws",self.root/"engine");self.assertEqual(reopened.discovery.read(self.p,r["id"])["results"],r["results"])
 def test_institution_and_browser(self):
  with patch("discovery.read_json",return_value=UNIV):
   r=self.app.discovery.search(self.p,"institution","Example University",True)
  self.assertEqual(self.app.discovery.select(self.p,r["id"],0)["country"],"Japan")
  self.assertEqual(self.app.discovery.status(self.q)["institution"],None)
  with patch("discovery.webbrowser.open",return_value=True) as browser:
   with self.assertRaises(PermissionError):self.app.discovery.open(self.p,r["id"],0,False)
   self.app.discovery.open(self.p,r["id"],0,True);browser.assert_called_once_with("https://example.edu",new=2)
 def test_web_and_agent_search(self):
  with patch.dict(os.environ,{"BRAVE_SEARCH_API_KEY":""}):
   with self.assertRaises(ValueError):self.app.discovery.search(self.p,"web","forecast",True)
  with patch.dict(os.environ,{"BRAVE_SEARCH_API_KEY":"fixture-key"}),patch("discovery.read_json",return_value={"web":{"results":[{"title":"Public source","url":"https://example.org","description":"Example"},{"title":"Bad","url":"javascript:alert(1)"}]}}):
   r=self.app.discovery.search(self.p,"web","forecast",True);self.assertEqual(len(r["results"]),1)
  with patch("ide_agent.send",return_value=json.dumps({"actions":[{"op":"search_literature","query":"forecast validation"}]})),patch("discovery.read_json",return_value=PAPER):
   plan=self.app.ide_agent.propose(self.p,"Director","Search literature",True,{})
   out=self.app.ide_agent.apply(self.p,plan["id"],True)
  self.assertEqual(out["state"],"completed");self.assertEqual(out["receipts"][0]["result"]["results"][0]["doi"],"10.1234/fixture")
 def test_language_persistence(self):
  self.app.call("language.set",{"language":"ja"})
  self.assertEqual(Workbench(self.root/"ws",self.root/"engine").call("init",{})["language"],"ja")
  with self.assertRaises(ValueError):self.app.call("language.set",{"language":"invalid"})
 def test_browser_discovery_and_language(self):
  with ReactServer(self.app) as srv,patch("discovery.read_json",return_value=PAPER):
   t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
   try:
    with sync_playwright() as pw:
     b=pw.chromium.launch(headless=True)
     try:
      page=b.new_page(viewport={"width":1440,"height":920});page.goto(f"http://127.0.0.1:{srv.server_port}/#{self.app.token}")
      open_workspace_tool(page,"Research IDE");page.get_by_role("button",name="Literature",exact=True).click()
      page.get_by_role("textbox",name="Research search query").fill("forecasting")
      page.locator(".discovery").get_by_role("button",name="Search",exact=True).click()
      expect(page.get_by_text("Forecasting validation",exact=True)).to_be_visible(timeout=20000)
      page.get_by_role("button",name="Save citation",exact=True).click();expect(page.get_by_role("button",name="Saved",exact=True)).to_be_visible()
      page.get_by_role("button",name="Providers",exact=True).click()
      select=page.get_by_role("combobox",name="Interface language");expect(select.locator("option")).to_have_count(30)
      select.select_option("ja");expect(page.get_by_role("button",name="研究エージェント",exact=True)).to_be_visible()
      page.reload();expect(page.get_by_role("button",name="研究エージェント",exact=True)).to_be_visible()
     finally:b.close()
   finally:srv.shutdown();t.join(5)
if __name__=="__main__":unittest.main()
