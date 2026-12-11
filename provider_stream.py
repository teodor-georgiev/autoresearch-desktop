"""Bounded streaming over the existing provider endpoints; never retries a request."""
import json,os,urllib.request,urllib.error,time
from provider_chat import PROFILES,build_request,NoRedirect

def parse_sse(lines,provider):
    total=0; finished=False; data=[]
    for raw in lines:
        total+=len(raw)
        if total>2*1024*1024:raise ValueError("Stream too large")
        line=raw.decode("utf-8").rstrip("\r\n")
        if line.startswith("data:"):data.append(line[5:].lstrip())
        elif not line and data:
            payload="\n".join(data);data=[]
            if payload=="[DONE]":finished=True;break
            event=json.loads(payload)
            if event.get("type")=="error" or event.get("error"):raise RuntimeError("Provider stream error")
            if provider=="Claude":
                if event.get("type")=="message_stop":finished=True;break
                if event.get("type")=="content_block_delta" and event.get("delta",{}).get("type")=="text_delta":
                    text=event["delta"].get("text","")
                else:text=""
            else:
                choices=event.get("choices",[])
                text=choices[0].get("delta",{}).get("content","") if choices else ""
            if isinstance(text,str) and text:yield text
    if not finished:raise RuntimeError("Provider stream ended without completion")

def stream(provider,model,prompt,session_key=None,effort="default"):
    req=build_request(provider,model,prompt,effort);req["body"]["stream"]=True
    key=(session_key if session_key is not None else os.environ.get(PROFILES[provider]["env"],"")).strip()
    if not key:raise RuntimeError("Missing "+PROFILES[provider]["env"])
    headers={"Content-Type":"application/json","Accept":"text/event-stream"}
    if provider=="Claude":headers.update({"x-api-key":key,"anthropic-version":"2023-06-01"})
    else:headers["Authorization"]="Bearer "+key
    opener=urllib.request.build_opener(NoRedirect())
    try:
        with opener.open(urllib.request.Request(req["url"],data=json.dumps(req["body"]).encode(),headers=headers,method="POST"),timeout=75) as response:
            if "text/event-stream" not in response.headers.get("Content-Type",""):raise RuntimeError("Provider did not return a stream")
            start=time.monotonic()
            def lines():
                while True:
                    if time.monotonic()-start>180:raise TimeoutError("Stream deadline")
                    raw=response.readline(262145)
                    if len(raw)>262144:raise ValueError("Stream line too large")
                    if not raw:break
                    yield raw
            yield from parse_sse(lines(),provider)
    except urllib.error.HTTPError as e:raise RuntimeError("Provider HTTP "+str(e.code)) from None
    except urllib.error.URLError:raise RuntimeError("Provider network failure") from None
