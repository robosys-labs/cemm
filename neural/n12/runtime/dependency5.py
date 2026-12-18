"""Sentence-local neural dependency charts; predictions never enter the source ledger."""
from functools import lru_cache
from dataclasses import dataclass
import json, numpy as np
from neuro_infer import session,vocabulary,ROOT
from neuro_features import encode_text
from alignment import key
from joint_review import IRREG

IRREG5={**IRREG,'came':'come','went':'go','ran':'run','went':'go','gone':'go','told':'tell','found':'find',
    'fell':'fall','felt':'feel','held':'hold','met':'meet','lost':'lose','got':'get','gave':'give','written':'write',
    'began':'begin','sold':'sell','built':'build','sent':'send','left':'leave','read':'read','cost':'cost',
    'paid':'pay','had':'have','has':'have','knew':'know','known':'know','named':'name','called':'call','born':'birth',
    'said':'say','died':'die','wore':'wear','drank':'drink','grew':'grow','won':'win','taught':'teach'}
def lemma(s):
    s=IRREG5.get(s,s)
    if s in ('was','are','is','were','been','am'):return 'be'
    if len(s)>4 and s.endswith('ies'):s=s[:-3]+'y'
    return key(s)
@lru_cache(1)
def schema():
    x=json.loads((ROOT/'schema5.json').read_bytes())
    return [{v:k for k,v in x[t].items()} for t in ('tag','dep')]
@dataclass(slots=True)
class Clause:
    site:int
    raw:str
    ms:list
    w:list
    dep:list
    tag:list
    head:list
    children:list
    def chunk(self,i,det=False):
        left=i;right=i
        for k in range(i-1,max(-1,i-7),-1):
            if self.dep[k] in ('compound','amod','nummod','poss','quantmod','nmod','npadvmod') and k<self.head[k]<=i:left=k
            elif det and self.w[k] in ('a','an','the'):left=k;break
            else:break
        return self.raw[self.ms[left].start():self.ms[right].end()]
    def child(self,i,*deps):
        return next((k for k in self.children[i] if self.dep[k] in deps),None)
    def prep(self,i,*preps):
        for k in self.children[i]:
            if self.w[k] in preps:
                n=self.child(k,'pobj','pcomp','dobj')
                if n is not None:return n
    def audit(self):
        return [(i,m[0],self.tag[i],self.dep[i],self.head[i]) for i,m in enumerate(self.ms)]
def parse(rows):
    prepared=[];vocab=vocabulary()
    for site,raw in rows:
        ms,x=encode_text(raw,vocab)
        if 2<=len(ms)<=90:prepared.append((site,raw,ms,x))
    if not prepared or len(prepared)>80 or sum(len(z[2]) for z in prepared)>1200:return []
    tags,deps=schema()
    results=[]
    # Bin by length to bound padding overhead for long stories.
    for lo,hi in [(1,18),(19,42),(43,90)]:
        group=[t for t in prepared if lo<=len(t[2])<=hi]
        if not group:continue
        x=np.zeros((len(group),max(len(z[2]) for z in group),10),np.int64)
        for i,z in enumerate(group):x[i,:len(z[2])]=z[3]
        a,b,c=session('syntax5').run(None,{'text':x})
        dep=b.argmax(2);tag=a.argmax(2);head=c.argmax(2)
        for i,(site,raw,ms,_) in enumerate(group):
            n=len(ms);links=head[i,:n].tolist();kids=[[] for _ in range(n)]
            for j,k in enumerate(links):
                if j!=k and k<n:kids[k].append(j)
            results.append(Clause(site,raw,ms,[m[0].casefold().replace('’',"'") for m in ms],
                [deps.get(k,'') for k in dep[i,:n]],[tags.get(k,'') for k in tag[i,:n]],links,kids))
    return sorted(results,key=lambda c:c.site)
