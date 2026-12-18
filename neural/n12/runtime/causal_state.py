"""Read-only, document-local causal interpretations backed by the native ledger."""
from dataclasses import dataclass
from itertools import groupby
from collections import defaultdict
from alignment import DET,PRON,MODAL,AUX,NEG,key,qwords
from causality import _intent,_safe,_edges
from nucleus.atoms import Kind,Use
from engine import symbol
from role_feedback import evidence
from reading import charts_for
from frontier import surface

def signature(tokens):
    return tuple(key(w) for w in tokens if w not in DET|AUX)

def query(w):
    if not w or set(w)&(NEG|MODAL):return
    for pattern,mode in [('root cause of','root'),('original cause of','root'),('initial cause of','root'),
            ('ultimately caused','root'),('final effect of','final'),('ultimate effect of','final'),
            ('final consequence of','final'),('eventual result of','final')]:
        pat=pattern.split()
        for i in range(min(5,len(w))):
            if w[i:i+len(pat)]==pat:return mode,signature(w[i+len(pat):]),None
    if w[0] in ('did','does') and 'cause' in w[2:-1]:
        k=w.index('cause')
        return 'reachable',signature(w[1:k]),signature(w[k+1:])
    normal=_intent(w)
    if normal and normal[0]!='purpose':return normal[0],signature(normal[1]),None

@dataclass
class Edge:
    start:tuple
    end:tuple
    cause:str
    effect:str
    sites:tuple
    claim:object
    expr:object
    marker:str
    spans:tuple

class Graph:
    def __init__(self,v,scope,ws):
        self.v=v
        # Same immutable arena, separate context from the world ledger's state propositions.
        self.context=v.a.new(Kind.CONTEXT)
        self.incoming=defaultdict(list);self.outgoing=defaultdict(list)
        self.edges=[];self.unsafe=set()
        prev=[]
        for (site,_),g in groupby(ws,key=lambda w:(w.site,w.clause)):
            row=list(g)
            if prev and site-prev[0].site not in (0,1):prev=[]
            words=[t.form for t in row]
            neg=False
            if not _safe(v,row,scope):
                # Only explicit sentential negation of the connector supplies a negative edge.
                neg=any(words[i]=='not' and words[i+1] in ('cause','caused') for i in range(len(row)-1))
                if not neg or not _safe(v,[t for t in row if t.form!='not'],scope):
                    if set(words)&{'cause','causes','caused','because','therefore','led'}:
                        self.unsafe.update(signature(words))
                    prev=[];continue
                row=[t for t in row if t.form!='not']
            if neg and 'cause' in words:
                j=next(i for i,t in enumerate(row) if t.form=='cause')
                links=[(row[:j-1] if j and row[j-1].form in AUX else row[:j],row[j+1:],'cause',['not','cause'])]
            else:links=_edges(row,prev)
            for src,dst,kind,marker in links:
                if kind!='cause' or not src or not dst:continue
                a,b=([t.form for t in part] for part in (src,dst))
                if set(a+b)&(PRON|{'someone','somebody','this','that','or'}):continue
                x,y=signature(a),signature(b)
                if not x or not y:continue
                sites=tuple(sorted({t.site for t in src+dst}))
                obs=evidence(v,sites)
                if not obs:continue
                arena=v.a
                expr=arena.expr(arena.symbol(symbol('reading:reported-cause')),
                     arena.value(tuple(map(symbol,x))),arena.value(tuple(map(symbol,y))))
                anchor=arena.get(obs[0])
                claim=v.ledger.claim(expr,self.context,anchor.issuer,anchor.evidence,not neg,
                       valid=(v.at,v.at+1),recorded=max(sites),derived=True)
                v.ledger.proof(claim,*(Use(c) for c in obs))
                edge=Edge(x,y,surface(v,src),surface(v,dst),sites,claim,expr,' '.join(marker),
                    tuple((s[0].site,s[0].start,s[-1].end) for s in (src,dst)))
                self.edges.append(edge)
                self.incoming[y].append(edge);self.outgoing[x].append(edge)
            prev=row if not neg else []

    def walk(self,mode,origin,goal):
        v=self.v
        backward=mode in ('root','cause','reason')
        adj=self.incoming if backward else self.outgoing
        seen=set();node=origin;path=[]
        # A unique chain is a possible explanation, never a necessity claim.
        while True:
            if node in seen:return 'cycle',None,path
            seen.add(node)
            if len(path)>12:return 'depth',None,path
            if goal is not None and node==goal and path:break
            candidates=adj.get(node,())
            if not candidates:break
            if any(v.ledger.truth(e.expr,self.context,v.at,v.asof,{})==(True,True) for e in candidates):
                return 'disputed',None,path+list(candidates)
            positive={e.expr:e for e in candidates if v.a.get(e.claim).sign and v.ledger.holds(e.claim,v.at,v.asof,{})}
            if not positive:return 'denied',None,path+list(candidates)
            if len(positive)!=1:return 'alternatives',None,path+list(positive.values())
            edge=next(iter(positive.values()))
            path.append(edge)
            node=edge.start if backward else edge.end
            if mode in ('reason','effect','cause'):break
        if not path or goal is not None and node!=goal:return 'missing',None,path
        if mode in ('root','final') and (len(path)<2 or set(node)&self.unsafe):return 'incomplete',None,path
        # Preserve the entire route. Never mark an indirect chain as a direct causal fact.
        trail=path[::-1] if backward else path
        arena=v.a
        route=arena.expr(arena.symbol(symbol('reading:causal-path')),*(e.expr for e in trail))
        first=arena.get(trail[0].claim)
        proof=v.ledger.claim(route,self.context,first.issuer,first.evidence,
               valid=(v.at,v.at+1),recorded=max(max(e.sites) for e in path),derived=True)
        v.ledger.proof(proof,*(Use(e.claim) for e in trail))
        if not v.ledger.holds(proof,v.at,v.asof,{}):return 'inactive',None,trail
        ans='Yes' if mode=='reachable' else path[-1].cause if backward else path[-1].effect
        return 'supported reading',ans,trail

def trace(m,q,task,at,asof,scope,source):
    v=m.view(at,asof,source=source)
    docs,charts,_=charts_for(v,scope)
    mode,origin,goal=task
    if len(docs)!=1 or not origin:return 'separate sources',None,[],{}
    doc=next(iter(docs))
    g=Graph(v,scope,charts[doc])
    state,answer,path=g.walk(mode,origin,goal)
    ids=sorted({i for e in path for i in e.sites})
    if state=='supported reading' and not evidence(v,ids):state,answer='inactive',None
    return state,answer,ids,dict(mode=mode,state=state,live=bool(answer),doc=doc,
        links=[dict(cause=e.cause,effect=e.effect,marker=e.marker,spans=e.spans,sites=e.sites,
                    sign=v.a.get(e.claim).sign) for e in path],edges=len(g.edges))
