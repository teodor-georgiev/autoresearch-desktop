"""Verify actual chat waiting and streaming phases, persisted timing and failures."""
import tempfile,threading,time,unittest,os
from pathlib import Path
from unittest.mock import patch
from workbench_api import Workbench
from desktop_bridge import ReactServer
from playwright.sync_api import sync_playwright,expect
class ChatTiming(unittest.TestCase):
 def test_timing_receipts(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=Workbench(root/"ws",root/"engine");p=app.ws.create_project("Timing");q=app.ws.create_project("Other")
   app.ws.add_message(p,"note","Legacy message")
   args={"project":p,"provider":"OpenAI","model":"test","text":"Research request","confirmed":True}
   def fake(*a,**kw):
    time.sleep(.04);yield "First";time.sleep(.04);yield " final."
   with patch("workbench_api.stream",side_effect=fake):events=list(app.stream_chat(args))
   self.assertEqual(events[-1]["type"],"done")
   m=app.ws.messages(p)[-1];self.assertEqual(m["model"],"test");self.assertGreaterEqual(m["first_chunk_ms"],30);self.assertGreaterEqual(m["duration_ms"],m["first_chunk_ms"]+30)
   self.assertEqual(m["response_mode"],"stream")
   app2=Workbench(root/"ws",root/"engine");self.assertEqual(app2.ws.message_page(p)["messages"][-1],m);self.assertEqual(app2.ws.messages(q),[])
   self.assertIsNone(app2.ws.messages(p)[0]["duration_ms"])
   with patch("workbench_api.send",return_value="Nonstream reply"):self.assertTrue(app.call("chat.send",args)["ok"])
   m=app.ws.messages(p)[-1];self.assertIsNone(m["first_chunk_ms"]);self.assertEqual(m["response_mode"],"single")
   def failed(*a,**kw):
    yield "Partial";raise RuntimeError("Provider stream error")
   with patch("workbench_api.stream",side_effect=failed):list(app.stream_chat(args))
   m=app.ws.messages(p)[-1];self.assertEqual(m["role"],"error");self.assertIsNotNone(m["duration_ms"])
 def test_browser_wait_stream_complete(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=Workbench(root/"ws",root/"engine");p=app.ws.create_project("Timing fixture")
   ready=threading.Event();finish=threading.Event()
   def fake(*a,**kw):
    if not ready.wait(15):raise RuntimeError("Fixture timeout")
    yield "First chunk"
    if not finish.wait(15):raise RuntimeError("Fixture timeout")
    yield " and final."
   with ReactServer(app) as srv,patch("workbench_api.stream",side_effect=fake):
    t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
    try:
     with sync_playwright() as pw:
      b=pw.chromium.launch(headless=True)
      try:
       page=b.new_page(viewport={"width":900,"height":600},reduced_motion="reduce");errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
       page.goto(f"http://127.0.0.1:{srv.server_port}/#{app.token}")
       page.get_by_role("textbox",name="Research message").fill("Test response timing")
       page.get_by_role("button",name="Send ↑").click();page.get_by_role("button",name="Send message").click()
       expect(page.get_by_text("Waiting for response",exact=True)).to_be_visible(timeout=5000)
       expect(page.locator(".loading-dots span")).to_have_count(3)
       expect(page.locator(".response-elapsed")).not_to_have_text("0.0 s",timeout=3000)
       folder=os.environ.get("AUTORESEARCH_TIMING_SCREENSHOTS")
       if folder:Path(folder).mkdir(parents=True,exist_ok=True);page.screenshot(path=str(Path(folder)/"waiting.png"))
       ready.set();expect(page.get_by_text("Streaming response",exact=True)).to_be_visible();expect(page.get_by_text("First chunk",exact=True)).to_be_visible()
       if folder:page.screenshot(path=str(Path(folder)/"streaming.png"))
       finish.set();expect(page.get_by_text("First chunk and final.",exact=True)).to_be_visible()
       expect(page.locator(".response-receipt")).to_contain_text("Response time")
       expect(page.locator(".response-active")).to_have_count(0)
       page.reload();expect(page.locator(".response-receipt")).to_contain_text("First chunk")
       self.assertEqual(errors,[])
       if folder:page.screenshot(path=str(Path(folder)/"completed.png"))
      finally:ready.set();finish.set();b.close()
    finally:srv.shutdown();t.join(5)
if __name__=="__main__":unittest.main()
