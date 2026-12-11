"""Verify external login boundaries, authenticated read imports and library access."""
from browser_navigation_fixture import open_workspace_tool
import base64,hashlib,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import connections
from workbench_api import Workbench
from desktop_bridge import ReactServer
from playwright.sync_api import sync_playwright,expect
class ConnectionsTests(unittest.TestCase):
 def test_status_and_login_boundary(self):
  with patch("connections.executable",return_value=None):
   self.assertTrue(all(x["state"]=="not_installed" for x in connections.status()))
  with patch("connections.executable",return_value="fixture.exe"),patch("connections.subprocess.run",return_value=SimpleNamespace(returncode=0)) as run,patch("connections.subprocess.Popen") as popen:
   self.assertEqual(connections.check("github")["state"],"status_ok")
   self.assertEqual(run.call_args.args[0],["fixture.exe","auth","status","--hostname","github.com"])
   with self.assertRaises(PermissionError):connections.launch_login("github",False)
   popen.assert_not_called()
   with patch("connections.os.name","nt"),patch("connections.subprocess.CREATE_NEW_CONSOLE",16,create=True):
    self.assertEqual(connections.launch_login("github",True),{"launched":True,"authenticated":False})
   self.assertEqual(popen.call_args.args[0],["fixture.exe","auth","login","--hostname","github.com","--web"])
 def test_native_terminal_contract(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=Workbench(root/"ws",root/"engine");p=app.ws.create_project("CLI")
   with patch("connections.executable",return_value="codex.exe"),patch("connections.subprocess.Popen") as popen:
    with self.assertRaises(PermissionError):connections.launch_native(app.ws,p,"codex",False)
    popen.assert_not_called()
    if __import__("os").name=="nt":
     r=connections.launch_native(app.ws,p,"codex",True)
     self.assertEqual(r["mode"],"external_terminal")
     self.assertEqual(popen.call_args.args[0],["codex.exe"])
     self.assertEqual(Path(popen.call_args.kwargs["cwd"]),root/"ws"/"cli-workspaces"/p)
     self.assertEqual(list(Path(r["workspace"]).iterdir()),[])
 def test_browser_link_allowlist(self):
  with patch("connections.webbrowser.open",return_value=True) as browser:
   with self.assertRaises(PermissionError):connections.open_link("bielefeld_login",False)
   with self.assertRaises(ValueError):connections.open_link("https://example.com",True)
   with self.assertRaises(ValueError):connections.open_link("doi",True,"https://bad.example")
   browser.assert_not_called()
   self.assertEqual(connections.open_link("bielefeld_login",True)["authentication"],"not_verified")
   self.assertEqual(browser.call_args.args[0],"https://www.uni-bielefeld.de/ub/library/help/login/")
   connections.open_link("doi",True,"10.1234/abc")
   self.assertEqual(browser.call_args.args[0],"https://doi.org/10.1234/abc")
 def test_private_repository_read(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=Workbench(root/"ws",root/"engine");p=app.ws.create_project("A");q=app.ws.create_project("B")
   raw={"full_name":"owner/private","private":True,"default_branch":"main"}
   data=b"print(42)";blob=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\x00"+data).hexdigest()
   f={"type":"file","encoding":"base64","path":"main.py","content":base64.b64encode(data).decode(),"sha":blob}
   with patch("research_ide.github_read",side_effect=[raw,f]) as read:
    with self.assertRaises(PermissionError):app.ide.github(p,"owner/private",False,True)
    self.assertEqual(app.ide.github(p,"owner/private",True,True)["visibility"],"private")
    with self.assertRaises(ValueError):app.ide.github_file(q,"owner/private","a"*40,"main.py",True,True)
    with self.assertRaises(ValueError):app.ide.github_file(p,"owner/private","a"*40,"main.py",True)
    a=app.ide.github_file(p,"owner/private","a"*40,"main.py",True,True)
    self.assertEqual(app.ide.read(p,a["id"])["revision"]["body"],"print(42)")
    self.assertEqual(read.call_count,2);self.assertEqual(app.ide.repositories(q),[])
 def test_cli_read_contract(self):
  with patch("connections.executable",return_value="gh.exe"),patch("connections.subprocess.run",return_value=SimpleNamespace(returncode=0,stdout=b'{"private":true}')) as run:
   self.assertTrue(connections.github_read("repos/owner/repo",1024)["private"])
   self.assertEqual(run.call_args.args[0],["gh.exe","api","--hostname","github.com","--method","GET","repos/owner/repo"])
   for bad in ("user","https://evil.example","--method","repos/owner/repo?x=1"):
    with self.assertRaises(ValueError):connections.github_read(bad,1024)
 def test_browser_connection_panel(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=Workbench(root/"ws",root/"engine");app.ws.create_project("Connections fixture")
   with ReactServer(app) as srv,patch("connections.executable",return_value=None),patch("connections.webbrowser.open",return_value=True) as opened:
    t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
    try:
     with sync_playwright() as pw:
      b=pw.chromium.launch(headless=True)
      try:
       page=b.new_page(viewport={"width":1440,"height":920});page.goto(f"http://127.0.0.1:{srv.server_port}/#{app.token}")
       page.get_by_role("button",name="Providers",exact=True).click()
       expect(page.get_by_text("Native CLI not detected",exact=True)).to_have_count(4)
       page.get_by_role("button",name="Worldwide institution directory",exact=True).click()
       expect(page.locator("header small")).to_have_text("Saved / ready")
       self.assertEqual(opened.call_args.args[0],connections.LINKS["ror"])
       open_workspace_tool(page,"Research IDE")
       page.get_by_role("button",name="GitHub",exact=True).click()
       expect(page.get_by_role("checkbox",name="Use authorized GitHub CLI account")).to_have_count(2)
       page.get_by_role("button",name="Literature",exact=True).click()
       expect(page.get_by_role("heading",name="Institutional literature access")).to_be_visible()
      finally:b.close()
    finally:srv.shutdown();t.join(5)
if __name__=="__main__":unittest.main()
