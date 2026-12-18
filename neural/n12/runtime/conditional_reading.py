"""A bounded, signed forward evaluation of explicit single-antecedent if/then rules."""
from collections import defaultdict
from itertools import groupby
from alignment import NEG,MODAL,PRON,denied
from causal_state import signature
from engine import symbol
from nucleus.atoms import Kind,Use
from reading import charts_for
from role_feedback import evidence
from frontier import surface

def evaluate(m,w,at,asof,source,scope,explain=False):
    assumed='if' in w and w[:2] in (['what','happens'],['what','ultimately'],['what','would'])
    if not assumed and (not w or w[0] not in ('does','did','do')):return
    v=m.view(at,asof,source=source)
    docs,charts,_=charts_for(v,scope)
    if len(docs)!=1:return
    doc,ws=next(iter(charts.items()))
    rules=[];facts=[];names={};antecedents={}
    target=signature(w[w.index('if')+1:] if assumed else w[1:])
    if not target or denied(w):return
    for site,g in groupby(ws,key=lambda z:z.site):
        row=list(g);ts=[z.form for z in row]
        raw=v.decisions[site].event['raw']
        if not row or any(c in raw for c in ['"','“','”',';']) or not evidence(v,[site]):continue
        if set(ts)&(PRON|{'or','and','unless','allegedly','might','maybe','perhaps','reported','claimed','said','could','would'}):continue
        if ts[0]=='if':
            cut=next((i for i,t in enumerate(row) if ',' in t.gap or t.form=='then'),None)
            if not cut or denied(ts) or len(ts)<5:continue
            start=cut+int(ts[cut]=='then')
            a,b=signature(ts[1:cut]),signature([x for x in ts[start:] if x!='will'])
            if not a or not b or len(b)>14:continue
            rules.append((a,b,site))
            antecedents[site]=surface(v,row[1:cut])
            names[b]=surface(v,row[start:])
        elif not set(ts)&MODAL:
            if denied(ts) and 'not' not in ts:continue
            facts.append((signature([t for t in ts if t!='not']),not denied(ts),site))
    if not rules or (not assumed and target not in {b for a,b,i in rules}):return
    from semantic_math.truth import atom,Literal,Rule,Evidence,Validity,project
    from semantic_math.programs import Ref
    from semantic_math.values import q
    t=q(0,'s')
    def cell(k):
        return atom('op:state',**{'role:subject':Ref('phrase:'+repr(k)),
            'role:dimension':Ref('state:asserted'),'role:value':True})
    mode='hypothetical' if assumed else 'attributed'
    src='source:'+ev_source(docs[doc])
    seeds=[(target,True,0)] if assumed else facts
    inputs=[Evidence('e:'+str(i),Literal(cell(k),sign),'ctx:passage',Validity(t),t,src,'placement:reading',mode=mode)
            for k,sign,i in seeds]
    laws=[Rule('r:'+str(i),(Literal(cell(a)),),Literal(cell(b)),1,'def:'+str(i)) for a,b,i in rules]
    result=project(inputs,laws,'ctx:passage',t,t,1)
    receipts=defaultdict(list)
    for proof in result.proofs:receipts[proof.conclusion].append(proof)
    def support(literal,seen):
        if literal in seen or result.status(literal.atom)=='conflict':return
        for proof in receipts[literal]:
            ids={int(r[2:]) for r in proof.source_evidence if r.startswith('e:') and r!='e:0'}
            if proof.rule_ref:ids.add(int(proof.rule_ref[2:]))
            for prem in proof.premises:
                more=support(prem,seen|{literal})
                if more is None:break
                ids.update(more)
            else:return ids
    outcome=target;ans=None;state='unresolved'
    if assumed:
        candidates={b for a,b,i in rules if b!=target and result.status(cell(b))=='supported'}
        if 'ultimately' in w:candidates-={a for a,b,i in rules}
        else:candidates&={b for a,b,i in rules if a==target}
        if len(candidates)==1:
            outcome=next(iter(candidates));ans=names[outcome];state='hypothetical'
    else:
        state=result.status(cell(target))
        if state=='supported':ans='Yes'
        if state=='denied':ans='No'
    path=support(Literal(cell(outcome),state!='denied'),set())
    ids=sorted(path or ())
    if explain:
        # Require a unique supported directed explanation, with no independent
        # assertion of the target and no path back from target to antecedent.
        eligible=[(a,i) for a,b,i in rules if b==target and result.status(cell(a))=='supported']
        if len(eligible)!=1 or any(k==target for k,_,_ in facts) or state!='supported':return
        a,site=eligible[0]
        path=support(Literal(cell(a)),{Literal(cell(target))})
        if not path:return
        ids=sorted(path|{site});ans=antecedents[site]
    if ans and (not result.complete or not evidence(v,ids)):ans=None;state='incomplete or disputed'
    return state,ans,ids,dict(mode=mode,live=bool(ans),state=state,proofs=len(result.proofs),
        transitions=[dict(before=list(a),after=list(b),site=i) for a,b,i in rules if i in ids])

def ev_source(events):return events[0]['source']
