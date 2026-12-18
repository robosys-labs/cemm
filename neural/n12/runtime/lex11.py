"""English morphology for semantic addresses. Retrieval codes never enter identity."""
import json,unicodedata
from pathlib import Path
from functools import lru_cache
from alignment import qwords,DET,AUX,PREP,PRON
@lru_cache(65536)
def identity(s):
 return ' '.join(unicodedata.normalize('NFC',s).casefold().replace('’',"'").split())
@lru_cache(1)
def lexicon():
 x=json.loads((Path(__file__).parent/'weights/morph11.json').read_bytes())
 for v in x.values():v['index']=frozenset(v['index'])
 return x
@lru_cache(60000)
def canonical(raw,tag):
 w=identity(raw)
 if tag.startswith('V') and w in ('am','is','are','was','were','been','being'):return 'be'
 if tag in ('VB','VBP','NN','NNP','NNPS') or not w.isalpha():return w
 if tag=='NNS':table=lexicon()['noun']
 elif tag.startswith('V'):table=lexicon()['verb']
 else:return w
 if w in table['exc']:return table['exc'][w][0]
 for tail,ending in table['rules']:
  if tail and w.endswith(tail):
   candidate=w[:-len(tail)]+ending
   if candidate in table['index']:return candidate
 return w
SKIP=DET|AUX|PREP|PRON|{'who','whose','what','how','why','which','where','when','whom','and','or'}
@lru_cache(30000)
def bare(t):
 # Untagged search aliases only. Uncertain grammatical categories preserve the literal.
 if not t.isalpha():return t
 if t.endswith(('ed','ing')):return canonical(t,'VBD')
 if t.endswith('s')and t not in lexicon()['noun']['index']:return canonical(t,'NNS')
 return t
def terms(s):
 return {t for t in qwords(s)if t not in SKIP and t and t[0].isalnum()}
def addresses(c):
 """One stable noun phrase per syntactic head. Titles belong to the name."""
 cache=getattr(c,'_address11',None)
 if cache is not None:return cache
 result={}
 for i,t in enumerate(c.tag):
  if not t.startswith('NN'):continue
  j=i
  while j>0 and (c.dep[j-1]in ('compound','flat','name')and j<=c.head[j-1]<=i or c.tag[j-1]=='NNP' and c.tag[i]=='NNP'):j-=1
  if j>=2 and c.w[j-1]=='.'and c.tag[j-2]=='NNP' and c.ms[j-2][0][:1].isupper()and len(c.w[j-2])<=4:j-=2
  result[i]=' '.join(c.w[k]for k in range(j,i+1) if c.w[k][0].isalnum())
 return result
