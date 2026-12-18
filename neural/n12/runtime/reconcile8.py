"""Compare tentative proposals after checking the applicability of the original restriction."""
from semantic_math.completion import assess_scope,reconsider,may_restrict
from english8 import review_scope,reading_features,reporting,question_form,event_addresses
from calibration8 import likelihood
from neuro_infer import content
from scoring import norm

def inspect_candidate(chart,info,p,d,w,offset,accepted):
    if not chart:return
    code=info['review']['decision']
    if code in ('reference','dependency','missing premise','structured','boundary','deferred'):return
    if code=='span' or info['end_site']!=info['anchor']:return
    if d.get('operation') or d.get('alternatives') or d.get('reference_groups') or d.get('references'):return
    if any(x.get('role')=='dependency' for x in d.get('hypotheses',[])):return
    c=chart.clauses.get(info['anchor'])
    if not c:return
    start,end=info['range']
    data=review_scope(c,start-offset,end-offset,w)
    if not data:return
    addresses,marks,requested,indices=data
    reach=assess_scope(addresses,marks,requested)
    raw=info['neural'];native=info['native_answer']
    state=d.get('state')
    local,nominal=reading_features(c,indices,w)
    confidence,alternative=likelihood(info)
    contested=bool(d.get('disputes')) or state in ('contradicted','disputed','pending')
    if state=='scoped' and reporting(c):contested=True
    if state=='scoped' and not nominal:contested=True
    # A failed parse is evidence about the reader, not about the polarity of an event.
    if not norm(raw) or not content(raw) or len(indices)>30:return
    aligned=bool(nominal or local>=2 or info['role'] in (1,3))
    anchored=bool(local or set(content(p.q))&set(content(p.text)) and confidence>=.45)
    if code=='no question' and not question_form(p.q,w):return
    if code=='no anchor' and not local:
        anchored=confidence>=.72 and info['single']==raw and info['sentence']==c.site and len(chart.clauses)>=3
    if code in ('protected','no anchor','weak support','no question') and len(chart.clauses)<2 and not local:anchored=False
    if code=='protected' and state!='scoped':contested=True
    if code=='protected' and not local:anchored=False
    threshold=max(.30 if not native else .16,alternative+.06)
    if code in ('no anchor','protected'):threshold=max(.55,threshold)
    result=reconsider(reach,live=bool(indices and c.raw[ start-offset:end-offset ]==raw),
        settled=info['validation']=='constrained',contested=contested,aligned=aligned,
        likelihood=confidence,prior=threshold,anchored=anchored,combined=False)
    trace=dict(original=code,site=c.site,focus=sorted(addresses),qualification=sorted(requested),
        restrictions=[dict(state=r.state,addresses=sorted(r.addresses) if r.addresses is not None else None) for r in marks],
        reach=reach,local=local,nominal=nominal,estimates=[confidence,alternative],threshold=round(threshold,5),result=result)
    if result=='eligible' and not accepted:trace['action']='select'
    elif result in ('denied','hypothetical') and not contested and not accepted and native:
        targets,alternative_events=event_addresses(c,w,(d.get('candidates') or [{}])[0],offset)
        trace.update(request_events=sorted(targets),native_events=sorted(alternative_events))
        trace['action']='withhold' if may_restrict(marks,targets,alternative_events,requested) else 'unchanged'
    else:trace['action']='unchanged'
    return trace
