"""Candidate generation and constraint execution over the current journal view."""
from collections import defaultdict
from dataclasses import dataclass
import numpy as np
from prose import scan, words, cut_features, question_type
from warrants import compile_request
from alignment import domain
from nucleus.competition import Candidate
from nucleus.decoder import logits
from nucleus.validation import binding
from signals import encode
from engine import symbol
from questions import Reply
from frontier import Frontier, quoted

@dataclass(frozen=True,slots=True)
class Endpoint:
    claims:tuple
    start:int
    end:int
    role:str
    clause:int
    rule:str
    relation:str
    anchors:tuple
    route:str
    dependencies:tuple=()

def live(view,scope,since=None,exact=False):
    docs=defaultdict(list)
    for d in view.decisions.values():
        if d.observation is None or d.event['meta']['scope']!=scope:continue
        if not view.in_window(d.event['at'],since,exact):continue
        if d.event['guard'] or not d.event['positive'] or d.event['raw'].rstrip().endswith('?'):continue
        if not view.ledger.holds(d.observation,view.at,view.asof,{},view._cache):continue
        docs[d.event['meta']['doc']].append(d.event)
    return docs

def charts_for(view,scope,since=None,exact=False):
    """Reuse a single immutable-cut tokenization, never across revisions or sources."""
    key=(scope,since,exact)
    cached=getattr(view,'_reading_cut',None)
    if cached is None or cached[0]!=key:
        from frontier import Familiarity
        docs=live(view,scope,since,exact)
        charts={k:words(ev) for k,ev in docs.items()}
        from identities import ReadingGraph
        graphs=vars(view).setdefault('_participant_scopes',{})
        if key not in graphs:graphs[key]=ReadingGraph(view,charts)
        view.reading_graph=graphs[key]
        view._reading_cut=(key,(docs,charts,Familiarity(view,charts)))
    return view._reading_cut[1]

def generate(view,question,scope,audit,since=None,exact=False):
    # Retain the independent span frontier even for a computed response.
    charts_for(view,scope,since,exact)
    view.reading_graph.begin()
    original=_spans(view,question,scope,audit,since,exact)
    from derivation import calculate
    docs,charts,_=charts_for(view,scope,since,exact)
    result=calculate(view,docs,scope,question,charts) if docs else None
    selected=result or original
    if selected and selected.details is not None:
        selected.details['native']=view.reading_graph.summary()
        if view.reading_graph.incomplete:selected.details['incomplete']=True
    if not result:return original
    if original and original.details:
        d=original.details
        result.details['extractive']=d
        result.details.setdefault('hypotheses',[]).extend(d.get('hypotheses',[]))
        for field in ('spans','raw','suspended'):
            if field in d:result.details[field]=d[field]
        result.details['incomplete']|=d.get('incomplete',False)
    return result

def _spans(view,question,scope,audit,since=None,exact=False):
    forms=[x.casefold() for a,b,x in scan(question)]
    if forms and forms[0] in ("what's","who's","where's","when's","how's","why's"):
        forms[:1]=[forms[0][:-2],'is']
        question=' '.join(forms)
    docs,charts,familiarity=charts_for(view,scope,since,exact)
    if not docs:return
    qt=question_type(forms) or (8 if "___" in question else 0)
    if not qt:
        if forms[:1] in (['did'],['has'],['does'],['is'],['was']):
            return Reply('Which event, object or time do you mean?',[], 'clarify')
        return
    candidates=[]
    scores=[]
    reasons=[]
    raw=(-float('inf'),'',None,None)
    total=0
    strict=False
    listing=False
    routes=set()
    frontier=Frontier(view)
    suspended=[]
    paths={}
    linked=set()
    receipts={}
    activation=None
    inspected=0
    from session import prepare
    frontier.familiarity=familiarity
    compiled={k:compile_request(view,w,question,scope,frontier) for k,w in charts.items() if w}
    session=prepare(view,docs,scope,question,charts,compiled,frontier)
    for doc,events in docs.items():
        w=charts[doc]
        if not w:continue
        proofs,route,mandatory,plural,reason=compiled[doc]
        # Constraints enumerate admissible roles BEFORE logits are consulted.
        # Missing authority for one document cannot be supplied by a different one.
        strict|=mandatory
        listing|=plural
        if mandatory:routes.add(route)
        table=defaultdict(list)
        active={e['id'] for e in events}
        for z in proofs:
            if not (0<=z.l<=z.r<len(w) and z.sites and z.sites[0]==w[z.l].site==w[z.r].site
                    and set(z.sites)<=active):continue
            if (w[z.l].site,w[z.l].start,w[z.r].end) in frontier.opposed:continue
            if quoted(view,w[z.l:z.r+1]):
                frontier.retain(w[z.l:z.r+1],'scoped',z.role,z.sites)
                continue
            if len(view.resolve(' '.join(p.raw for p in w[z.l:z.r+1]),scope))>1:
                frontier.retain(w[z.l:z.r+1],'unresolved',z.role,z.sites)
                continue
            if z not in table[z.l,z.r]:table[z.l,z.r].append(z)
        l,r,x,_,roles,contact=cut_features(w,question,table)
        if not len(l):continue
        if mandatory:
            permitted=np.array([(i,j) in table for i,j in zip(l,r)],bool)
            label=''
            anchors=()
        elif not np.any(contact):
            permitted=np.zeros(len(l),bool)
            label,anchors,reason='',(),'no shared content'
        else:
            mask=domain(w,question,l,r,contact)
            permitted,label,anchors,reason=mask.mask,mask.label,mask.anchors,mask.reason
        reasons.append(reason)
        total+=len(l)
        # During audit retain the unconstrained leader. It never overrides an exclusion.
        if audit:
            all_scores=logits(x)
            k=int(np.argmax(all_scores))
            if all_scores[k]>raw[0]:
                word=w[l[k]]
                event=view.rows[word.site]
                a,b=word.start,w[r[k]].end
                off=event['meta']['start']
                raw=(float(all_scores[k]),event['raw'][a-off:b-off],a,b)
        ids=np.flatnonzero(permitted)
        if not len(ids) and mandatory and np.any(contact):
            # An unlicensed interval is evidence for a pending question only.
            # Retain actual positions without presenting a missing link as fact.
            raw_scores=all_scores if audit else logits(x)
            for k in np.argsort(-raw_scores,kind='stable')[:6]:
                first,last=w[l[k]],w[r[k]]
                event=view.rows[first.site]
                a=event['meta']['start']
                suspended.append(dict(text=event['raw'][first.start-a:last.end-a],state='unresolved',
                    span=(first.site,first.start,last.end),source=event['source'],doc=doc,
                    guard=reason,scope=scope,logit=float(raw_scores[k])))
        if not len(ids):continue
        idx_scores=all_scores[ids] if audit else logits(x[ids])
        if not mandatory:
            from nucleus.decoder import refine
            idx_scores=refine(x[ids],idx_scores)
            from continuity import Context
            if any(a['raw'].endswith('\n') or (a['id']+1==b['id'] and
                   a['meta']['start']+len(a['raw'])<b['meta']['start']) for a,b in zip(events,events[1:])):
                ctx=Context(events,w)
                ranked_subset=np.argsort(-idx_scores,kind='stable')[:80]
                from activation import Recall
                from session import Session
                if activation is None:activation=Session(view,docs,scope,charts)
                memory=Recall(activation,ctx,question)
                idx_scores,connections=ctx.refine(question,l[ids],r[ids],x[ids],idx_scores,memory)
                for (i,j),basis in memory.cache.items():
                    if basis:receipts[doc,w[i].start,w[j].end]=basis
                inspected+=memory.checked
                frontier.incomplete|=activation.incomplete
                paths.update(connections)
                if connections:
                    linked.update((w[l[ids[j]]].site,w[l[ids[j]]].start,w[r[ids[j]]].end)
                                  for j in ranked_subset)
                frontier.incomplete|=ctx.incomplete
        for k,score in zip(ids,idx_scores):
            i,j=l[k],r[k]
            first,last=w[i],w[j]
            for z in (table.get((i,j)) or [None]):
                path=paths.get(first.site,[]) if (first.site,first.start,last.end) in linked else []
                sites=z.sites if z else path[0]['support'] if path else (first.site,)
                extra=z.dependencies if z else ()
                basis=receipts.get((doc,first.start,last.end))
                if basis and not z:
                    # A compatible link supplies question context, with both exact addresses.
                    from session import Path
                    from composition import Port
                    p=Port(('mention',first.site),'candidate',i,j,first.site)
                    support=tuple(basis['support'])
                    if path and len(support)==1 and path[0]['remote']:
                        left=path[0]['spans'][0]
                        if any(t['site']==left[0] and t['start']<=left[1] and left[2]<=t['end']
                               for t in basis['inputs']):
                            support=tuple(path[0]['support'])
                            basis['link']=path[0]
                            basis['guard']+=' under a possible shared reference'
                            basis['support']=list(support)
                    _,claim=activation.split(Path(p,support,basis['relation'],basis['guard']))
                    sites=claim.sites
                    extra=claim.dependencies
                role=z.role if z else label or ('','agent','complement','relation','time')[roles[i]]
                endpoint=Endpoint(tuple(view.decisions[h].observation for h in sites),first.start,last.end,role,
                     first.clause,z.rule if z else label or 'open',z.relation if z else reason,
                     tuple(z.anchors) if z else anchors,route if z else 'filtered' if label else 'joint',
                     extra)
                candidates.append(Candidate((doc,first.start,last.end,sites,endpoint.rule,endpoint.role,endpoint.relation,endpoint.anchors,endpoint.dependencies),(),sites,binding=endpoint))
                scores.append(float(score))
    if strict:
        ids=[i for i,c in enumerate(candidates) if c.binding.route in routes]
        candidates=[candidates[i] for i in ids]
        scores=[scores[i] for i in ids]
    reason=' · '.join(dict.fromkeys(reasons))
    mode=('withheld' if not candidates else 'constrained' if strict else 'filtered' if
          any(c.binding.route=='filtered' for c in candidates) else 'open')
    meta=dict(mode=mode,proposed=total,eligible=len(candidates),blocked=max(0,total-len(candidates)),reason=reason)
    details=dict(validation=meta,candidates=[],count=len(candidates),route='no binding',rule=next(iter(sorted(routes)),'none'))
    details.update(frontier.describe())
    if suspended:
        pending_scores=np.array([p['logit'] for p in suspended])
        mass=np.exp(pending_scores-pending_scores.max())
        for p,x in zip(suspended,mass):p['weight']=float(x/(mass.sum()+1))
        details['suspended_unknown']=float(1/(mass.sum()+1))
    details['suspended']=suspended
    details['paths']=[p for group in paths.values() for p in group]
    if session:details['session']=session
    if activation is not None:
        details['acquisition']=dict(activated=len(receipts),inspected=inspected,
                                    source_edges=sum(map(len,activation.index.values())))
    details['answer_state']='unresolved'
    if audit:details.update(spans=[],raw=raw[1],raw_start=raw[2],raw_end=raw[3])
    trace=[f'Active at h{view.at} through #{view.asof} · {len(docs)} document(s)',
           f'{total} proposed · {len(candidates)} eligible · {reason}']
    if not candidates:
        missing=[n for n in frontier.notes if n['role']=='dependency']
        if details['state']=='disputed':text='The reports disagree. Which occurrence do you mean?'
        elif len(missing)==1:
            n=missing[0]
            name=n['text'].removesuffix("'s").removesuffix("’s")
            text=('Who' if forms[0]=='who' else 'What')+' is the '+n['operator']+' of '+name+'?'
        elif frontier.references:
            names=list(dict.fromkeys(x['text'] for x in frontier.references))
            text=f"Does “{frontier.references[0]['surface']}” mean "+' or '.join(names)+'?'
        elif details['state']=='contradicted':text='The report denies that match. Which occurrence do you mean?'
        elif any(n.get('assumption')=='speaker' for n in frontier.notes):text='Who is the speaker?'
        elif details['state']=='scoped':text='Was this an actual event or a reported possibility?'
        elif 'causal' in routes:text='Which evidence connects the cause to this event?'
        elif 'join' in routes:text='Which record connects these references?'
        elif strict:text='Which asserted occurrence do you mean?'
        else:text='I cannot locate a compatible argument.'
        return Reply(text,trace,'clarify' if strict else 'unknown',details)
    def surface(c):
        p=c.binding
        e=view.decisions[c.sites[0]].event
        a=e['meta']['start']
        return e['raw'][p.start-a:p.end-a]
    order=view.rank(question,candidates,observations=scores)
    # Reserve one prior unit for an unobserved interpretation. Repeated overlapping
    # spans from one record are not independent evidence of an exhaustive search.
    unknown=1/(1+len({c.sites for c in candidates}))
    details.update(unknown_weight=unknown,state='tentative')
    ranked=sorted(range(len(scores)),key=scores.__getitem__,reverse=True)
    top=candidates[ranked[0]]
    answer=surface(top)
    rivals=range(len(candidates)) if strict else order.top
    conflict=any(surface(candidates[i]).casefold()!=answer.casefold() for i in rivals)
    compose=(listing and len({c.key[0] for c in candidates})==1 and conflict and
             all(c.binding.role=='subject' for c in candidates))
    if compose:
        items=list(dict.fromkeys(surface(c) for c in candidates))
        answer=', '.join(items[:-1])+' and '+items[-1]
        conflict=False
    def render(k):
        c=candidates[k]
        ep=c.binding
        e=view.rows[c.sites[0]]
        options=view.resolve(surface(c),scope)
        entity=options[0] if len(options)==1 else None
        proposal=view.reading_graph.filler(c.sites[0],ep.start,ep.end)
        filler=view.ids[entity] if entity is not None else proposal or view.a.value(encode(surface(c)))
        support=c.sites+ep.dependencies
        basis=receipts.get((e['meta']['doc'],ep.start,ep.end))
        if basis and not set(basis['support'])<=set(support):basis=None
        claims=ep.claims+tuple(view.decisions[n].observation for n in ep.dependencies)
        frame,term=binding(view,claims,symbol(ep.role),symbol(ep.relation),
            tuple(map(symbol,ep.anchors)),encode(question),(ep.clause,ep.start,ep.end,symbol(ep.role)),filler)
        return dict(text=surface(c),role=ep.role,start=ep.start,end=ep.end,site=c.sites[0],acquired=basis,
                    path=([basis['link']] if basis and 'link' in basis else
                          paths.get(c.sites[0],[])[:1] if not basis and len(c.sites)>1 and ep.route in ('joint','filtered') else []),
                assumption=(basis['guard'] if basis else ep.relation if ep.rule in ('restricted explanation','relative date','group pointer','session','topic continuity')
                                else 'unverified '+ep.role if ep.route in ('joint','filtered') else None),
                    score=order.scores[k],weight=(1-unknown)*order.scores[k],source=e['source'],
                    clarifications=[n for s in support for n in frontier.confirmed.get(s,())],
                    clause=ep.clause,claim=ep.claims[0].id,expr=term.id,
                    request=frame.id,support=list(support),entity=entity,rule=ep.rule,relation=ep.relation,
                    dependencies=list(ep.dependencies),anchors=ep.anchors,support_text=[view.rows[i]['raw'] for i in support])
    # Compact tail retains exact occurrence addresses and pool weights.
    cap=len(ranked) if compose or strict else 8
    records=[render(k) for k in ranked[:cap]]
    if records[0].get('acquired'):
        top_binding=records[0]['acquired']
        details['acquisition'].update(selected=top_binding['guard'],relation=top_binding['relation'])
        details['learned']=top_binding['guard']=='conditional role analogy'
    if not strict:
        for rec in records:
            details['hypotheses'].append(dict(text=rec['text'],state='unresolved',
                role=rec['role'],assumption=rec['assumption'],support=rec['support'],
                span=(rec['site'],rec['start'],rec['end']),source=rec['source'],scope=scope,
                doc=view.rows[rec['site']]['meta']['doc'],weight=rec['weight']))
    details['remaining_weight']=sum(order.scores[k] for k in ranked[cap:])*(1-unknown)
    details['remaining']=[(candidates[k].key,order.scores[k]*(1-unknown)) for k in ranked[cap:]]
    ep=top.binding
    trace.extend([f'{ep.rule} · {ep.role} · {ep.relation} · records {top.sites+ep.dependencies}',
                  'Reading only. No world transition.'])
    details.update(candidates=records,route='composition' if compose else ep.route,rule=ep.rule)
    if compose:details['parts']=[(c.binding.start,c.binding.end) for c in candidates]
    if audit:details['spans']=[(candidates[i].binding.start,candidates[i].binding.end) for i in ranked]
    if conflict or (ep.rule=='session' and frontier.incomplete):
        details['state']='unresolved'
        return Reply('Which occurrence do you mean?',trace,'clarify',details)
    # Resolve identity independently of the degree of event reconstruction.
    if len(docs)>1 and forms[0]=='who' and ep.rule in ('participant','local role','open'):
        missing=familiarity.participant(charts[top.key[0]],top.sites[0],ep.start,ep.end)
        if missing:
            token,(options,chosen,receipts)=missing
            if not chosen:
                frontier.refer(token,options,[token],'actor')
                info=frontier.describe()
                for field in ('reference_groups','references','reference_unknown'):
                    details[field]=info[field]
                details['state']='unresolved'
                names=list(dict.fromkeys(n['text'] for n in info['references'] if n['mention'][0]==token.site))
                return Reply('Does “'+token.raw+'” mean '+' or '.join(names)+'?',trace,'clarify',details)
            from frontier import surface as name_of
            from nucleus.validation import validate_support
            anchor=chosen[0].site
            claim=view.decisions[anchor].observation
            if not validate_support(view,(anchor,),(claim,)):raise ValueError('inactive name')
            answer=name_of(view,chosen)
            candidate=records[0]
            # Keep the original span, expression, and conditional ranking intact.
            candidate['resolved_identity']=dict(text=answer,span=(anchor,chosen[0].start,chosen[-1].end))
            candidate['clarifications']=list(receipts)
            candidate['assumption']='provisional participant with explicit identity reply'
            if anchor not in candidate['support']:
                candidate['support'].append(anchor)
                candidate['support_text'].append(view.rows[anchor]['raw'])
                candidate['dependencies'].append(anchor)
    details['answer_state']='tentative'
    return Reply(answer,trace,'guess',details)
