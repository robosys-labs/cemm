"""Locally trained, reversible reading proposals. All offsets are relative to input text."""
from pathlib import Path
from functools import lru_cache
from types import SimpleNamespace
import numpy as np
import json,math
from neuro_features import encode_text,lex
from alignment import key,DET,AUX,PRON,PREP,NEG,qwords
from nucleus.competition import Candidate,Competition
from signals import encode,units

ROOT=Path(__file__).resolve().parent/'weights'
@lru_cache(maxsize=2)
def model(name='grounder'):
    import torch
    from safetensors.torch import load_file
    from neuro_net import Grounder
    torch.set_num_threads(1)
    vocab=json.loads((ROOT/'vocab.json').read_text())
    net=Grounder(len(vocab)+2)
    net.load_state_dict(load_file(ROOT/(name+'.safetensors')))
    return net.eval(),vocab

def soft(x):
    a=np.exp(x-x.max())
    return a/a.sum()

@lru_cache(maxsize=4)
def session(name):
    import onnxruntime as ort
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=1
    opts.inter_op_num_threads=1
    opts.add_session_config_entry('session.intra_op.allow_spinning','0')
    return ort.InferenceSession(str(ROOT/(name+'.onnx')),sess_options=opts,providers=['CPUExecutionProvider'])
@lru_cache(maxsize=1)
def vocabulary():return json.loads((ROOT/'vocab.json').read_text())

def predict(text,q,pair=False,links=True):
    vocab=vocabulary()
    ms,x=encode_text(text,vocab)
    _,y=encode_text(q,vocab)
    if not x or not y:raise ValueError('Missing passage or question')
    args={'passage':np.array([x],np.int64),'question':np.array([y],np.int64)}
    if not links:
        # Disable the student's extra cross-record edges. Preserve runtime source addresses.
        args['passage'][:,:,8]=1
    logits,roles,bridge=session('connected').run(None,args)
    primary=logits[0]
    if pair:
        other,aux=session('student7').run(None,args)
        logits=.75*logits+.25*other
        roles=.75*roles+.25*aux
    a,b,c=logits[0].T
    i=np.arange(len(x))[:,None]
    j=i+np.arange(min(30,len(x)))
    scores=np.where(j<len(x),a[:,None]+b[j.clip(max=len(x)-1)],-1e4)
    top=np.argpartition(-scores.ravel(),min(23,scores.size-1))[:24]
    top=top[np.argsort(-scores.ravel()[top])]
    spans=[(int(u),int(v+u),float(scores[u,v])) for u,v in zip(*np.unravel_index(top,scores.shape)) if v+u<len(ms)]
    return SimpleNamespace(text=text,q=q,ms=ms,x=x,spans=spans,start=soft(a),end=soft(b),backend='onnx',logits=logits[0],primary=primary,
        bridge=1/(1+np.exp(-bridge[0].clip(-40,40))),links=links,secondary=other[0] if pair else primary,
        support=1/(1+np.exp(-c.clip(-40,40))),roles=roles[0].argmax(-1).tolist())

def surface(p,i,j):
    return p.text[p.ms[i].start():p.ms[j].end()]

SKIP=AUX|DET|PRON|PREP|{'who','what','why','which','how','where','whose','and','or'}
def content(s):
    return [key(t) for t in qwords(s) if t not in SKIP and t[0].isalnum()]

def choice_features(p,options):
    """Same shared scorer for each answer. No option index or question id."""
    group=Competition().compete(dict(enumerate(units(p.text),1)),encode(p.q),
            tuple(Candidate(i,encode(o)) for i,o in enumerate(options)),conditioned=False)
    toks=[key(lex(w[0])) for w in p.ms]
    question=set(content(p.q))
    by={}
    for i,r in enumerate(p.x):by.setdefault(r[8],[]).append(i)
    sentences=[(ix,{toks[k] for k in ix},float(p.support[ix].mean())) for ix in by.values()]
    hypotheses=[(set(content(surface(p,i,j))),math.exp(min(0,s-p.spans[0][2]))) for i,j,s in p.spans]
    neg=bool(set(qwords(p.q))&(NEG|{'except','least'})) or "n't" in p.q
    rows=[]
    for j,opt in enumerate(options):
        terms=content(opt) or list(map(key,qwords(opt)))
        a=set(terms)
        hits=[i for i,t in enumerate(toks) if t in a]
        norm=max(1,len(a))
        ov=[len(x&a)*2/max(1,len(x)+len(a))*s for x,s in hypotheses]
        cov=[len(a&v)/norm for _,v,_ in sentences]
        joint=[len(question&v)/max(1,len(question)) for _,v,_ in sentences]
        other=[k for k,t in enumerate(toks) if t in question-a]
        near=max((1/(1+abs(i-k)/5) for i in hits for k in other),default=0)
        m=[float(sum(p.start[hits])),float(sum(p.end[hits])),float(max(p.support[hits],default=0)),
           ov[0],max(ov),sum(ov)/len(ov),max(cov),max(c*z for c,(_,_,z) in zip(cov,sentences)),
           max(c*t for c,t in zip(cov,joint)),near,len(set(toks)&a)/norm,
           float(opt.casefold() in p.text.casefold()),len(a&question)/norm,math.log(1+len(terms)),
           float(any(p.roles[i]==1 for i in hits)),float(any(p.x[i][7]==2 for i in hits))]
        rows.append([*group.links[j].vector,group.scores[j],group.margin[j],*m,
             *[math.sqrt(max(0,s)) for s in m[:5]],*[s*neg for s in [*m[:2],m[7],m[8],m[10],group.scores[j]]]])
    return np.array(rows,np.float32)

@lru_cache(maxsize=1)
def head():
    with np.load(ROOT/'choices.npz',allow_pickle=False) as data:return dict(data)

def rank(p,options):
    raw=choice_features(p,options)
    h=head()
    x=((raw-raw.mean(0))/h['scale']).clip(-5,5)
    scores=x@h['linear']+(np.tanh(x@h['hidden']+h['bias'])@h['out'])
    return soft(scores),int(raw[:,8].argmax()),int(raw[:,14].argmax())
