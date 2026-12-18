"""Request cues and observable properties of proposed fillers. No answer keys in the adapter."""
from alignment import qwords,DET,AUX,PREP
from dependency5 import lemma
from neuro_features import TOKEN
from functools import lru_cache
from semantic_math.ports9 import PortModel
from neuro_infer import ROOT
@lru_cache(1)
def defaults():return PortModel.load((ROOT/'ports9.json').read_bytes())
def cues(q):
 w=qwords(q)
 if not w:return ()
 z=[w[0]]
 if len(w)>1:
  z.append(' '.join(w[:2]))
  if len(w)>2:z.append(' '.join(w[:3]))
 return z
def signature(text,node,overlap):
 tokens=TOKEN.findall(text)
 if not tokens:return ('','','','','','')
 t=tokens[0];s=node[0] if node else None
 return (s.role if s else 'unavailable',s.kind if s else 'unavailable',
         'numeric'if t[0].isdigit()else 'article'if t.lower() in DET else 'prep'if t.lower()in PREP else 'capital' if t.istitle() else 'other',
         str(min(8,len(tokens))),str(sum(x[:1].isdigit() for x in tokens)>0),str(bool(overlap)))
