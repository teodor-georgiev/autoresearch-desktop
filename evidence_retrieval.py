"""Bounded lexical retrieval for scholarly body passages. No model or network dependency."""
import math,re,collections
STOP=set("a an and are as at be been being by for from had has have in into is it its of on or that the their this to was were which with would".split())
def terms(s):
 return [w for w in re.findall(r"[^\W_]+",s.casefold(),re.UNICODE) if w not in STOP and len(w)>1]
def section_kind(s):
 s=s.casefold()
 return 0 if re.search(r"method|material|design|participant|sample",s) else 1 if re.search(r"result|finding",s) else 2 if re.search(r"discuss|limit|conclu",s) else 3
def windows(paragraphs,size=750,overlap=150):
 out=[]
 for p in paragraphs:
  s=p["text"]
  for start in range(0,len(s),size-overlap):
   end=min(len(s),start+size)
   if start and end-start<60:break
   out.append({**p,"text":s[start:end],"offset":start,"truncated":p.get("truncated",False) or start>0 or end<len(s)})
   if end==len(s):break
 return out
class Index:
 def __init__(self,paragraphs):
  self.rows=windows(paragraphs)
  self.counts=[collections.Counter(terms(x["text"])) for x in self.rows]
  self.length=[sum(x.values()) for x in self.counts]
  self.mean=sum(self.length)/max(1,len(self.length)) or 1
  df=collections.Counter(w for c in self.counts for w in c)
  self.idf={w:math.log(1+(len(self.rows)-n+.5)/(n+.5)) for w,n in df.items()}
 def select(self,query,mode="hybrid",k=8):
  words=set(terms(query))
  scores=[sum(self.idf.get(w,0)*c[w]*2.2/(c[w]+1.2*(.25+.75*l/self.mean)) for w in words if c[w]) for c,l in zip(self.counts,self.length)]
  def rank(i):return (scores[i],-i)
  chosen=[]
  if mode=="hybrid":
   # Preserve one strong excerpt each from methods, results and discussion.
   for group in (0,1,2):
    ix=[i for i,x in enumerate(self.rows) if section_kind(x["section"])==group]
    if ix:chosen.append(max(ix,key=rank))
  for i in sorted(range(len(self.rows)),key=rank,reverse=True):
   if len(chosen)>=k:break
   if i in chosen:continue
   if any(self.rows[i]["paragraph"]==self.rows[j]["paragraph"] and abs(self.rows[i]["offset"]-self.rows[j]["offset"])<300 for j in chosen):continue
   chosen.append(i)
  return [self.rows[i] for i in chosen[:k]]
