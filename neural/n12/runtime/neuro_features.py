"""Source-located tokens and weak grammatical targets from the CEMM projection."""
import re,math,zlib
from functools import lru_cache
from alignment import key,marked,NEG,MODAL,PRON,BE,AUX,PREP
from prose import tag
TOKEN=re.compile(r"\d+(?:[.,:]\d+)*|[^\W\d_]+(?:['’][^\W\d_]+)?|[^\w\s]|_",re.UNICODE)
def lex(t):return t.casefold().replace('’',"'")
def code(t,n):return 1+zlib.crc32(t.encode())%n
@lru_cache(50000)
def static(raw):
    t=lex(raw);s=key(t) if t[0].isalnum() else t
    part=tag(t)
    punct=not raw[0].isalnum()
    shape=1 if raw.islower() else 2 if raw.istitle() else 3 if raw.isupper() else 4 if raw[0].isdigit() else 5 if punct else 6
    return t,code(s,30000),code(t[-3:],2048),code(t[:3],2048),shape,part,marked(t) or t in BE|AUX
def encode_text(text,vocab=None):
    vocab={} if vocab is None else vocab
    ms=list(TOKEN.finditer(text)); rows=[]
    scope=1;verb=False;site=1
    for i,m in enumerate(ms):
        raw=m[0]
        t,s,suf,pre,shape,part,pred=static(raw)
        if i and '\n' in text[ms[i-1].end():m.start()]:site+=1;scope=1;verb=False
        if t in NEG or t.endswith("n't"):scope=2
        if t in MODAL or t in ('if','perhaps','allegedly'):scope=3
        if t in ('but','yet','although',';'):scope=1;verb=False
        role=5 if shape==5 else 2 if pred else 4 if t in PREP else 6 if t in PRON else 3 if verb else 1
        if pred:verb=True
        # Sparse names share a trainable unknown vector. The stem code is used only for comparison.
        rows.append((vocab.get(t,1),s,suf,pre,shape,part,role,scope,site,1+min(12,int(math.log2(1+len(raw))))))
        if t in ('.','?','!'):scope=1;verb=False;site+=1
    return ms,rows
