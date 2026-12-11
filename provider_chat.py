"""Explicit user-authorized text chat over official provider APIs. No tool use."""
import os,json,re,urllib.request,urllib.error
PROFILES={
 "OpenAI":{"env":"OPENAI_API_KEY","url":"https://api.openai.com/v1/chat/completions","model":"gpt-4.1-mini","paid":True},
 "vLLM":{"env":"VLLM_API_KEY","url":"http://127.0.0.1:8000/v1/chat/completions","model":"local-model","paid":False},
 "OpenRouter":{"env":"OPENROUTER_API_KEY","url":"https://openrouter.ai/api/v1/chat/completions","model":"openrouter/free","paid":True},
 "Claude":{"env":"ANTHROPIC_API_KEY","url":"https://api.anthropic.com/v1/messages","model":"claude-sonnet-4-6","paid":True},
 "Muse Ember":{"env":"OPENROUTER_API_KEY","url":"https://openrouter.ai/api/v1/chat/completions","model":"meta/muse-ember-1.1:free","paid":False}}
def vllm_base():
 port=os.environ.get("AUTORESEARCH_VLLM_PORT","8000")
 if not re.fullmatch(r"[0-9]{1,5}",port) or not 1<=int(port)<=65535:raise ValueError("Invalid local vLLM port")
 return f"http://127.0.0.1:{int(port)}/v1"
def provider_key(provider,session_key=None):
 key=(session_key if session_key is not None else os.environ.get(PROFILES[provider]["env"],"")).strip()
 if not key and provider!="vLLM":raise RuntimeError("Missing "+PROFILES[provider]["env"])
 return key
def provider_opener(provider):
 # Never send loopback requests through a configured HTTP proxy.
 return urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()) if provider=="vLLM" else urllib.request.build_opener(NoRedirect())
def efforts(provider,model):
 if provider=="OpenAI" and model in ("o3","o4-mini","gpt-5","gpt-5-mini","gpt-5-nano"):return ["default","low","medium","high"]
 if provider=="Claude" and model in ("claude-sonnet-4-6","claude-opus-4-6"):return ["default","low","medium","high"]
 return ["default"]
def build_request(provider,model,prompt,effort="default"):
 if provider not in PROFILES or not isinstance(model,str) or not re.fullmatch(r"[a-zA-Z0-9._:/-]{1,120}",model):raise ValueError("Invalid provider or model")
 if not isinstance(prompt,str) or not 1<=len(prompt)<=40000:raise ValueError("Prompt must have 1–40,000 characters.")
 if provider=="Muse Ember" and model!=PROFILES[provider]["model"]:raise ValueError("Only the configured free Muse model is allowed")
 profile=PROFILES[provider]
 body={"model":model,"messages":[{"role":"user","content":prompt}],("max_tokens" if provider in ("Claude","vLLM") else "max_completion_tokens"):1500}
 if effort not in efforts(provider,model):raise ValueError("Unsupported reasoning effort for this model")
 if effort!="default":
  if provider=="Claude":body.update(thinking={"type":"adaptive","display":"omitted"},output_config={"effort":effort},max_tokens=4096)
  else:body.update(reasoning_effort=effort,max_completion_tokens=4096)
 return {"url":vllm_base()+"/chat/completions" if provider=="vLLM" else profile["url"],"provider":provider,"body":body}
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a,**kw):raise ValueError("Redirect refused")
def request(req,key):
 headers={"Content-Type":"application/json"}
 if req["provider"]=="Claude":headers.update({"x-api-key":key,"anthropic-version":"2023-06-01"})
 elif key:headers["Authorization"]="Bearer "+key
 opener=provider_opener(req["provider"])
 try:
  with opener.open(urllib.request.Request(req["url"],data=json.dumps(req["body"]).encode(),headers=headers,method="POST"),timeout=75) as r:
   b=r.read(1024*1024+1)
  if len(b)>1024*1024:raise ValueError("Response too large")
  return json.loads(b)
 except urllib.error.HTTPError as e:raise RuntimeError("Provider HTTP "+str(e.code)) from None
 except urllib.error.URLError:raise RuntimeError("Provider network failure") from None
def send(provider,model,prompt,confirmed,transport=request,session_key=None,effort="default"):
 req=build_request(provider,model,prompt,effort)
 if not confirmed:raise PermissionError("Explicit send confirmation required")
 key=provider_key(provider,session_key)
 result=transport(req,key)
 if provider=="Claude":text="".join(x.get("text","") for x in result.get("content",[]) if x.get("type")=="text")
 else:text=result["choices"][0]["message"]["content"]
 if not isinstance(text,str) or not text.strip() or len(text)>50000:raise ValueError("Invalid provider response")
 return text
def availability():
 return {p:{"key_present":bool(os.environ.get(v["env"],"").strip()),"environment":v["env"],"model":os.environ.get("AUTORESEARCH_VLLM_MODEL",v["model"]) if p=="vLLM" else v["model"],"paid":v["paid"]} for p,v in PROFILES.items()}
