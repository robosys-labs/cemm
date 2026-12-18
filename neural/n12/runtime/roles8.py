"""Project decoded alternatives through the same signed query engine as ordinary charts."""
from semantic_math.completion import assess_scope,complete
import grounded5 as g
from dependency5 import lemma
from english8 import events,decode_request


def recover(chart,w,req,v,stats,previous):
    if previous and previous[1]!='negative evidence':return
    req=decode_request(chart,w,req)
    if not req or req[0]!='event':return
    _,slot,args,kind=req
    if slot not in ('actor','patient','place','time','year','count'):return
    pred=args['predicate']
    details=stats['roles8']=dict(slot=slot,required=args,category=kind,attempts=[],outcome='unavailable')
    expected={'role:'+k:v for k,v in args.items()}
    supported=[];blocked=set();unsettled=False
    for c in chart.clauses.values():
        if not any(t.startswith('V') and lemma(c.w[i])==pred for i,t in enumerate(c.tag)):continue
        for z in events(c,pred):
            scope=assess_scope({z.head},z.restrictions)
            trial=dict(site=c.site,head=z.head,scope=scope,ports=z.tokens,shared=z.inherited)
            details['attempts'].append(trial)
            if scope!='clear':
                trial['state']=scope
                if scope=='denied':blocked.add(c.site)
                else:unsettled=True
                continue
            neg=[('reading',f.literal.__class__(f.literal.atom,False)) for f in chart.facts if not f.positive and f.site!=c.site]
            r=complete(z.frame,z.ports,expected,'role:'+slot,neg)
            trial.update(state=r.state,missing=r.missing)
            if r.state=='conflict':unsettled=True
            if r.state!='supported':continue
            if kind and (not getattr(chart,'types',{}).get(kind) or r.value not in chart.types[kind]):
                trial['state']='missing category';continue
            supported.append((z,r))
    if unsettled or blocked or not supported:
        details['outcome']='restricted' if blocked or unsettled else 'incomplete'
        return
    if len({r.value for z,r in supported})>1:
        details['outcome']='competing';return
    # Keep other signed roles intact. Replace only sentence-wide denials of a separately decoded affirmative clause.
    saved=chart.facts
    allowed={(z.frame.site,r.literal) for z,r in supported}
    chart.facts=[f for f in saved if f.positive or (f.site,f.literal) not in allowed]
    try:
        for z,r in supported:
            chart.facts.append(g.Assertion(z.frame.site,r.literal))
            for value,raw in z.surface.items():chart.surface[z.frame.site,value]=raw
        result=g.query(chart,w,req,v)
    finally:chart.facts=saved
    if result and len(result)==3 and any(z.frame.site in result[1] and g.label(result[0])==r.value for z,r in supported):
        details['outcome']='resolved'
        result[2]['completion']=dict(site=supported[0][0].frame.site,roles=supported[0][0].tokens,shared=supported[0][0].inherited)
        return result
    details['outcome']='not unique or unsupported'
