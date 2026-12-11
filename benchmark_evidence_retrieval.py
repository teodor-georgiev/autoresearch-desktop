"""Evidence Inference clinical-annotation benchmark; no annotation text goes into retrieval."""
import argparse,csv,hashlib,json,re,time,collections
from pathlib import Path
import xml.etree.ElementTree as ET
from scientific_review import excerpt_pool,xml_text
from evidence_retrieval import Index
def normalized(s):return " ".join(re.findall(r"[^\W_]+",s.casefold(),re.UNICODE))
def article(path,id):
 raw=path.read_bytes()
 if re.search(br"<!ENTITY|<!DOCTYPE[^>]*\[",raw,re.I):raise ValueError("unsupported XML")
 x=ET.fromstring(re.sub(br"<!DOCTYPE[^>]*>",b"",raw,count=1,flags=re.I))
 rows=[]
 def walk(node,sec):
  title=xml_text(node.find("title"))
  if title:sec=(sec+" / "+title).strip(" /")
  for child in node:
   if child.tag=="p":
    s=xml_text(child)
    if len(s)>=60:rows.append({"section":sec or "Article body","paragraph":len(rows)+1,"text":s[:12000],"truncated":len(s)>12000})
   elif child.tag=="sec":walk(child,sec)
 body=x.find("body")
 if body is None:raise ValueError("no body")
 walk(body,"")
 return {"doi":id,"pmcid":"PMC"+id,"title":"benchmark","authors":"","year":"","license":"","sha256":hashlib.sha256(raw).hexdigest(),"paragraphs":rows}
def main(root,split,modes):
 started=time.monotonic()
 ids=json.loads((root/"pilot_split.json").read_text())[split]
 prompts={x["PromptID"]:x for x in csv.DictReader((root/"prompts_merged.csv").open(encoding="utf-8-sig",newline=""))}
 records=collections.defaultdict(lambda:collections.defaultdict(list))
 for x in csv.DictReader((root/"annotations_merged.csv").open(encoding="utf-8-sig",newline="")):
  if x["PMCID"] in ids and x["Valid Label"]=="True" and x["Valid Reasoning"]=="True" and x["In Abstract"]=="False" and int(x["Evidence Start"])>=0 and len(x["Annotations"].split())>=5:
   records[x["PMCID"]][x["PromptID"]].append(normalized(x["Annotations"]))
 totals=collections.Counter();hits=collections.Counter();by_doc={};hashes={};failures=[]
 for id in ids:
  try:a=article(root/"xml"/("PMC"+id+".nxml"),id)
  except (OSError,ValueError,ET.ParseError) as e:failures.append({"id":id,"reason":type(e).__name__});continue
  hashes[id]=a["sha256"];idx=Index(a["paragraphs"])
  all_text=[normalized(x["text"]) for x in a["paragraphs"]]
  base=[normalized(x["text"]) for x in excerpt_pool([a])]
  d=collections.Counter()
  for pid,gold in records[id].items():
   if pid not in prompts:continue
   q=prompts[pid];query=" ".join(q[k] for k in ("Outcome","Intervention","Comparator"))
   gold=[g for g in set(gold) if len(g.split())>=5]
   totals["prompts"]+=1;d["prompts"]+=1
   align=any(g in t for g in gold for t in all_text)
   if not align:continue
   totals["alignable"]+=1;d["alignable"]+=1
   for mode in modes:
    selected=base if mode=="baseline" else [normalized(x["text"]) for x in idx.select(query,mode)]
    if any(g in t for g in gold for t in selected):hits[mode]+=1;d[mode]+=1
  by_doc[id]=dict(d)
 out={"split":split,"documents":len(hashes),"requested_documents":len(ids),"failures":failures,"prompts":totals["prompts"],"alignable":totals["alignable"],"hits":dict(hits),"metrics":{m:{"conditional_recall":hits[m]/max(1,totals["alignable"]),"unconditional_recall":hits[m]/max(1,totals["prompts"])} for m in modes},"article_hashes":hashes,"by_document":by_doc,"seconds":time.monotonic()-started,"upstream_commit":(root/"commit.txt").read_text(),"budget":"8 excerpts, <=750 characters; exact normalized span match; at least one approved nonabstract annotation per prompt"}
 print(json.dumps({k:v for k,v in out.items() if k not in ("by_document","article_hashes")},indent=2))
 (root/("benchmark_"+split+".json")).write_text(json.dumps(out,indent=2))
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("split",choices=["validation","test"]);p.add_argument("--modes",nargs="+",default=["baseline","bm25","hybrid"]);a=p.parse_args();main(a.root,a.split,a.modes)
