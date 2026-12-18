"""Bind forecast-tested hypotheses into the live N8 evidence cut. Default path has no training side effects."""
from bisect import bisect_right
import numpy as np
from predictive9 import make,infer,default,parse,render,project_port,bound
from semantic_math.validation9 import validate
from role_feedback import evidence
from nucleus.validation import binding
from questions import Reply
from scoring import norm
from engine import symbol
from signals import encode
from neuro_infer import content
def decide(reader,z,memo,q,choices,scope):
    if not reader.predictive or not reader.graph or 'p'not in memo or 'cut9'not in memo:return z
    info=z.metrics;d,ev,v=memo['cut9']
    if info.get('feedback') or info.get('portable') or not info.get('range') or d.get('operation')or d.get('disputes')or d.get('references')or d.get('reference_groups')or d.get('alternatives'):return z
    if d.get('state') in ('contradicted','disputed','pending','scoped')or info.get('validation')=='constrained':return z
    if info.get('review',{}).get('decision')in ('reference','dependency','protected','structured','missing premise','deferred','boundary','no question'):return z
    if not choices and info['path']!='span':return z
    if choices and ('ranking'not in memo or z.rank<0 or len(choices)!=4):return z
    p=memo['p'];kind='opt'if choices else 'sq'
    # Avoid recomputing high-margin agreements. Keep exact native proofs and taught readings intact.
    if choices:
        probs=memo['ranking'][0]
        if int(np.argmax(probs))!=z.rank or max(probs)>.84:return z
    else:
        probs=None
        if norm(z.reply.a)!=norm(info['neural'])or info.get('anchor')!=info.get('end_site'):return z
        if len(p.spans)<2 or p.spans[0][2]-p.spans[1][2]>5:return z
    chart=memo.get('chart');base=ev[0]['meta']['start']
    offsets={t['id']:t['meta']['start']-base for t in ev}
    if chart is None or len(chart.clauses)<2 and len(ev)>1:
        clauses={c.site:c for c in parse([(e['id'],e['raw'])for e in ev])}
    else:clauses=chart.clauses
    if not clauses:return z
    doc=render(clauses,offsets)
    bank=reader.experience.model if reader.experience is not None and scope=='local' and (not memo.get('historical9') or reader.experience.pinned) else default()
    batch=make(p,choices,probs,doc,bank)
    if not batch or len(batch.items)<2:return z
    start=z.rank if choices else 0
    if not choices and norm(batch.items[start][3])!=norm(info['neural']):return z
    address=list(offsets);starts=list(offsets.values())
    def locate(t):return address[bisect_right(starts,t)-1]
    def decision(scores):
        winner=int(scores.argmax());margin=float(scores[winner]-scores[start])
        alt=batch.audit[winner]
        site=alt['site']
        action='retain';signed='untested';uses=[];anchor=None
        if winner!=start and margin>.10 and site and alt['scope']=='clear' and alt['branch'].get('kind') and alt['identity']:
            i,j=batch.ranges[winner];a,b=p.ms[i].start(),p.ms[j].end()
            t=batch.items[winner][3]
            signed,uses=validate(alt['predicate'],alt['role'],alt['identity'],
                ((r.site,r.literal,r.positive)for r in chart.facts) if chart is not None else ())
            reach=alt['branch']
            uses=sorted(set(uses+[site]+[reach[k]for k in ('previous_site','future_site')if k in reach]))
            if (signed not in ('denied','conflict','incomplete') and site==locate(a)==locate(b-1)
                and evidence(v,uses) and (alt['local']or alt['predicate_fit']or alt['role_fit'])
                and (choices or len(v.resolve(t,scope))<=1)):
                if choices:action='rank'
                if info['path']in ('choice','span') and z.reply.status=='guess' and (not choices or z.reply.a==choices[start]):
                    if (not choices and p.text[a:b]==t and content(t))or (choices and batch.items[winner][-1]>0):
                        action='bind';anchor=(site,base+a,base+b)
        return dict(start=start,winner=winner,margin=round(margin,6),action=action,validation=signed,sites=uses,anchor=anchor,
                    value=batch.items[winner][3] if action=='bind'else z.reply.a,
                    rank=winner if choices and action in ('bind','rank')else z.rank)
    full=infer(batch,kind,False if reader.predictive=='masked' else reader.predictive)
    verdict=decision(full)
    diag=dict(result=verdict,operator=batch.verbs,requested=batch.roles,base=batch.audit[start],proposed=batch.audit[verdict['winner']],
              candidates=len(batch.items),linked=sum('future'in a['branch']or 'previous'in a['branch']for a in batch.audit))
    if reader.counterfactual is not None:
        diag['masked']=decision(infer(batch,kind,False))
        diag['noTemporal']=decision(infer(batch,kind,'noTemporal'))
        diag['noRequest']=decision(infer(batch,kind,'noRequest'))
        saved=batch.dynamic
        batch.dynamic=np.asarray([project_port(bound(doc,p.ms,i,j)if i is not None else None,doc,reader.counterfactual,batch.query,txt,choices)[0]for i,j,_,txt,*_ in batch.items],'f')
        diag['quarter']=decision(infer(batch,kind))
        batch.dynamic=saved
    info['n9']=diag
    if verdict['action']=='retain':return z
    z.rank=verdict['rank']
    if verdict['action']=='rank':return z
    site,a,b=verdict['anchor'];sites=verdict['sites'];claims=evidence(v,sites)
    who=diag['proposed'];value=verdict['value']
    filler=v.reading_graph.filler(site,a,b) or v.a.value(encode(p.text[a-base:b-base]))
    field=symbol(who['role']);rel=symbol(who['predicate'])
    frame,term=binding(v,claims,field,rel,tuple(map(symbol,content(q))),encode(q),(site,a,b,field),filler)
    old=z.reply.a
    info.update(path='predicted option' if choices else 'predicted span',sites=sites,arbitration='predictive binding',adapted=value)
    z.reply=Reply(value,['Reading evidence '+str(sites)],'guess',dict(state='tentative',path=info['path'],sites=sites,site=site,start=a,end=b,
      request=frame.id,expr=term.id,scope=scope,anchor=p.text[a-base:b-base],alternative=old,forecast=who['branch'],validation=verdict['validation']))
    return z
