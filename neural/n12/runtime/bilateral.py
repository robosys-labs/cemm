"""CEMM Neural. Compete over one live reading cut. Never commit a reading to truth."""
from dataclasses import dataclass
import re
from bisect import bisect_right
from engine import symbol
from questions import ask,Reply
from signals import encode
from reading import charts_for
from activation import plan
from alignment import qwords,key,NEG,MODAL,PRON,DET,BE,PREP,AUX,DATES,COUNTS
from nucleus.validation import binding
from role_feedback import Feedback,evidence
from neuro_infer import predict,surface,content
from option_review import rank
from inspection import review,typed_gap,risk
from causal_state import query as causal_query,trace as causal_trace
from joint_review import interpret,assess
from scoring import norm
import numpy as np

@dataclass
class Result:
    reply:Reply
    rank:int
    metrics:dict

def dependencies(d):
    c=(d.get('candidates') or [{}])[0]
    return sorted(set(c.get('support',[]))|{x['site'] for x in c.get('inputs',[]) if 'site' in x})

def needs_relation(task,events):
    if not task or task[0] not in ('actor','item'):return False
    op,goal,rel,obj=task
    # A weak parse of a time, quantity or adjunct is not a typed actor obligation.
    if set(goal)&(DATES|COUNTS) or not obj or rel[1] in PREP|AUX:return False
    # Detect the actual failure mode: type evidence survived, but its event may not have.
    descriptor=False
    keys=set(content(obj))
    for e in events:
        w=qwords(e['raw'])
        terms=set(map(key,w))
        if any(t in BE for t in w) and set(goal)<=terms:
            descriptor=True
        if rel[1] in terms and keys<=terms and not set(w)&(NEG|MODAL) and "n't" not in e['raw']:
            return False
    return descriptor

def single(logits,p):
    a,b=logits[:,:2].T
    n=len(a)
    j=np.arange(n)[:,None]+np.arange(30)
    s=np.where(j<n,a[:,None]+b[j.clip(max=n-1)],-1e4)
    i,k=divmod(int(s.argmax()),30)
    return surface(p,i,i+k)

def time_filter(q):
    return re.search(r'(^according to\b|\byesterday$|\bhours( ago)?$|\bat h?\d+$)',' '.join(qwords(q)))

class Reader(Feedback):
    def __init__(self,mode='full',*,bank=None,domain=None,graph=True,connected=True,concepts=None,links=True,interpretations=True,reviews=None,repair_roles=True,reconcile=True,predictive=True,experience=None,counterfactual=None,joint=True):
        super().__init__()
        if mode not in ('full','single'):raise ValueError(mode)
        self.mode=mode
        self.bank=bank
        self.domain=domain
        self.graph=graph
        self.connected=connected
        self.concepts=concepts
        self.links=links
        self.interpretations=interpretations
        self.reviews=reviews
        self.repair_roles=repair_roles
        self.reconcile=reconcile
        self.predictive=predictive
        self.joint=joint if predictive is True and graph else False
        self.experience=experience
        self.counterfactual=counterfactual

    def library(self,path=':memory:'):
        """Open a persistent, document-scoped history for long-form reading."""
        from narrative12 import Library
        return Library(path,self)

    def observe(self,owner,text,scope='local',check=False):
        from episodes9 import Experience
        if self.experience is None:self.experience=Experience()
        return self.experience.observe(owner,text,scope,check)

    def learn_connection(self,m,q,*,at=0,scope='local',source=None):
        """Explicitly teach an actor gradient from a two-record typed event.

        Learn on the event text alone. Both original premises remain necessary
        for lesson use or export. No solver output enters the world journal.
        """
        z=self.read(m,q,at=at,scope=scope,source=source)
        proof=z.metrics.get('meaning',{});sites=z.metrics.get('sites',[])
        parts=proof.get('support',[])
        if len(sites)!=2 or proof.get('rules')!=['rule:typed-event'] or proof.get('reviewed') or len(parts)!=2:
            raise ValueError('Independent type and event evidence required')
        event,cls=parts
        roles=event['roles'];actor=roles.get('role:actor')
        if not actor or actor!=cls['roles'].get('role:subject') or not roles.get('role:patient'):
            raise ValueError('A supported actor and patient are required')
        from dependency5 import lemma
        w=qwords(q);positions=[j for j,t in enumerate(w) if lemma(t)==roles['role:predicate']]
        if len(positions)!=1 or w[0] not in ('what','which'):raise ValueError('Unique event required')
        prompt='Who '+' '.join(w[positions[0]:])+'?'
        temp=Feedback()
        size=temp.teach(m,prompt,z.reply.a,sites=[event['site']],at=at,scope=scope,source=source)
        entry=next(iter(temp.lessons[m].values()))
        entry.sites=tuple(sites)
        self.lessons.setdefault(m,{})[(entry.owner,entry.sites,entry.signature)]=entry
        return size

    def read(self,m,q,choices=None,*,at=0,asof=None,source=None,scope='local'):
        w=qwords(q)
        cut=None
        cut_data={}
        audit=dict(path='disabled')
        if self.graph and w and len(q)<=600:
            from grounded5 import solve,live
            cut=m.view(at,asof,source=source)
            docs=live(cut,scope)
            aliases=self.concepts.aliases(self.domain,scope) if self.concepts is not None and asof is None else {}
            new,audit=solve(cut,w,scope,source,docs,q,choices,self.connected,aliases,self.interpretations,
                self.domain,self.reviews if asof is None else None,repair=self.repair_roles,cut_data=cut_data)
            if self.joint and not choices and len(docs)==1 and not self.lessons.get(m) and self.bank is None and w[0] in ('where','when','who','whom','what','according'):
                from context12 import early,SCOPE
                records=next(iter(docs.values()))
                if (w[0]=='according' or w[0]in ('where','when','who','whom','what') and
                    (SCOPE.search(q) or len(records)<=8 and any(SCOPE.search(e['raw'])for e in records))):
                    from grounded5 import Chart
                    if 'chart' not in cut_data and sum(len(x['raw'])for x in records)<=6500:
                        cut_data['chart']=Chart([(x['id'],x['raw'])for x in records])
                    if 'chart'in cut_data:
                        response=early(q,cut_data['chart'])
                        if response and evidence(cut,response[1]):
                            if response[0] is None:
                                return Result(Reply('Which source confirms the event?',[],'clarify',dict(state='unresolved',meaning=response[2])),
                                    -1,dict(route='unsettled',path='unresolved',sites=[],feedback=0,neural=None,arbitration='context mismatch',review=dict(decision='different context'),projection=response[2]))
                            new=response;audit=dict(path='world12',sites=response[1])
            if self.joint and len(docs)==1 and not self.lessons.get(m) and self.bank is None and not choices:
                from decode11 import state_query,reconstruct
                query=state_query(w)
                if query and 'chart'in cut_data:
                    from context12 import history
                    bound,why,priority=history(cut_data['chart'].clauses,query)
                    if priority and not bound:new=('unresolved','unsettled state')
                    if (not new or priority) and bound and evidence(cut,why):
                        new=(bound.surface,why,dict(kind='history11',rules=['temporal state'],axis=query[1],order=query[2]))
                        audit=dict(path='history11',sites=why,temporal_priority=priority)
            if (self.predictive is True and self.experience and (asof is None or self.experience.pinned) and not new and 'chart' in cut_data
                and len(docs)==1 and not self.lessons.get(m) and self.bank is None):
                proposal=self.experience.explain(cut_data['chart'],q,choices,scope)
                if proposal and evidence(cut,proposal['sites']):
                    sites=proposal['sites']
                    answer=proposal.get('surface')
                    details=dict(state='tentative' if answer else 'unresolved',sites=sites,world=proposal)
                    reply=Reply(answer or 'Which observation distinguishes the candidates?', ['Reading evidence '+str(sites)],'guess' if answer else 'clarify',details)
                    return Result(reply,choices.index(answer) if answer and choices else -1,dict(route='predictive',path='transition',sites=sites,
                        neural=None,feedback=0,arbitration='learned effect',review=dict(decision=proposal['mode']),projection=audit,world9=proposal))
            if len(docs)==1 and w[:2] in (['why','did'],['why','does'],['why','do']) and any(
                    e['raw'].lstrip().lower().startswith('if ') for e in next(iter(docs.values()))):
                from conditional_reading import evaluate
                reason=evaluate(m,w[1:],at,asof,source,scope,explain=True)
                if reason and reason[1]:
                    state,value,ids,trace=reason
                    new=value,ids,dict(kind='implication',rules=['supported antecedent'],inferred=True,**trace)
                    audit=dict(path='implication',request='why')
            if new and len(new)==2:
                if new[1] in ('missing intermediate','missing argument','missing predicate','negative evidence','conflicting evidence','denied observation','competing observations',
                              'no historical comparisons at that lag','missing historical endpoint','unsettled state','missing earlier state','history has competing values','ambiguous historical reference'):
                    return Result(Reply('Which record establishes the requested value?',[],'clarify',dict(state='unresolved',reason=new[1])),
                        -1,dict(route='unsettled',path='unresolved',sites=[],feedback=0,neural=None,arbitration='signed evidence',
                        review=dict(decision=new[1]),projection=audit))
            elif new:
                value,sites,proof=new
                matched=[j for j,t in enumerate(choices or []) if norm(t) and norm(value)==norm(t)]
                rank=matched[0] if len(matched)==1 else -1
                from role_feedback import intent
                sig=intent(q)
                personal=any(t.signature==sig and t.owner[1]==scope and evidence(cut,t.sites) for t in self.lessons.get(m,{}).values())
                portable=self.bank is not None and any((t.domain,t.scope,t.signature)==(self.domain,scope,sig) for t in self.bank.entries.values())
                if (not choices or rank>=0) and not (asof is None and (personal or portable)):
                    # Keep the independent span prediction visible, including disagreements.
                    # No span becomes a premise and no unreviewed prediction is persisted.
                    raw=None;comparison={}
                    if docs:
                        from neuro_features import TOKEN
                        records=sorted(next(iter(docs.values())),key=lambda e:e['meta']['start'])
                        txt=' '.join(e['raw'] for e in records)
                        if self.joint:
                            parts=[];end=records[0]['meta']['start']
                            for rec in records:
                                gap=rec['meta']['start']-end
                                if gap>6500:parts=[];break
                                parts.extend([' '*max(gap,0),rec['raw']]);end=rec['meta']['start']+len(rec['raw'])
                            txt=''.join(parts)
                        if len(txt)<=6500 and 0<len(TOKEN.findall(txt))<=768 and TOKEN.search(q):
                            net=predict(txt,q,pair=self.mode=='full',links=self.links)
                            raw=surface(net,*net.spans[0][:2])
                            if self.joint:
                                from integration10 import compare
                                comparison['n10']=compare(self,net,records,dict(cut_data,historical9=asof is not None),value,sites,scope,'chart proof',choices)
                            audit['span_agrees']=norm(raw)==norm(value)
                            if self.connected and not choices and w[0]=='what':
                                from binding6 import boundary
                                value=boundary(value,raw,proof)
                    reply=Reply(choices[rank] if choices else value,['Evidence '+str(sites)],'guess',
                        dict(state='tentative',meaning=proof,sites=sites))
                    return Result(reply,rank,dict(route='meaning',path=proof['kind'],meaning=proof,sites=sites,
                        feedback=0,neural=raw,proposal_origin=audit['path'],arbitration='native binding',review=dict(decision='bound'),projection=audit,**comparison))
                audit['unmatched']=True
        z=self._guarded(m,q,choices,at,asof,source,scope,w,cut,cut_data)
        z.metrics['projection']=audit
        return z

    def _guarded(self,m,q,choices,at,asof,source,scope,w,cut,cut_data):
        if w and w[0] in ('why','who','where') and not time_filter(q):
            from meaning_bridge import solve
            aliases=self.bank.aliases(self.domain,scope) if self.bank is not None and asof is None else {}
            proof=solve(m,w,at,asof,source,scope,aliases)
            if proof:
                answer,ids,trace=proof
                from story_events import select
                matches=select(answer,choices,trace)
                if not answer:return self.causal_result('Which earlier state supports this event?','clarify',-1,ids,trace)
                if not choices or len(matches)==1:
                    return self.causal_result(choices[matches[0]] if choices else answer,'guess',
                        matches[0] if choices else -1,ids,trace)
                return self.causal_result('Which option matches the supported result?','clarify',-1,ids,
                    dict(trace,state='unmatched alternatives'))
        if not choices and w and (w[0] in ('did','does','do') or 'if' in w) and not time_filter(q):
            from conditional_reading import evaluate
            result=evaluate(m,w,at,asof,source,scope)
            if result:
                state,ans,sites,trace=result
                return self.causal_result(ans or 'Which premise is established?','guess' if ans else 'clarify',-1,sites,trace)
        task=causal_query(w) if w and not time_filter(q) else None
        if task:
            state,answer,ids,trace=causal_trace(m,q,task,at,asof,scope,source)
            strict=task[0] in ('root','final','reachable')
            if answer:
                matches=[i for i,opt in enumerate(choices or ()) if norm(opt)==norm(answer)]
                if not choices or len(matches)==1:
                    rank=matches[0] if matches else -1
                    response=choices[rank] if choices else answer
                    return self.causal_result(response,'guess',rank,ids,trace)
            if strict or state in ('cycle','alternatives','denied','disputed','inactive','depth'):
                prompt='Which causal link is supported by the passage?'
                return self.causal_result(prompt,'clarify',-1,ids,trace or dict(state=state,live=False))
        z=self._ordinary(m,q,choices,at,asof,source,scope,w,cut,cut_data)
        if task:
            z.metrics['causal']=trace or dict(state=state,live=False)
        z.metrics.setdefault('arbitration','native')
        return z

    @staticmethod
    def causal_result(answer,status,rank,sites,trace):
        detail=dict(state='tentative' if status=='guess' else 'unresolved',causal=trace,sites=sites)
        return Result(Reply(answer,['Evidence '+str(sites)],status,detail),rank,dict(
            sites=sites,causal=trace,route='causal',path='causal',feedback=0,neural=None,
            arbitration='directed path',review={'decision':trace['state']}))

    def _ordinary(self,m,q,choices,at,asof,source,scope,w,cut,cut_data):
        # An open reading may be decided without the exhaustive U10 span forest.
        # The short route is limited to unmodified single-document reading journals.
        early=None
        from integration9 import decide
        memo={'cut':cut,'historical9':asof is not None,**cut_data}
        journal=m._log if asof is None else m._log[:asof]
        if (w and w[0] in ('what','where','which','when','how','who','why') and not time_filter(q)
            and not set(w)&(NEG|MODAL|{'or','apart','more','less','earlier','later','first','last'})
            and not plan(w) and (asof is not None or not self.lessons.get(m))
            and journal and all(e.get('mode')=='reading' and e['at']==at and not e.get('guard')
                              and e.get('positive') and e['meta']['doc']==1 for e in journal)):
            v=cut if cut is not None else m.view(at,asof,source=source)
            docs,charts,familiar=charts_for(v,scope)
            if len(docs)==1 and charts.get(1):
                from frontier import Frontier
                from warrants import compile_request
                from session import prepare
                f=Frontier(v);f.familiarity=familiar
                compiled={1:compile_request(v,charts[1],q,scope,f)}
                prepare(v,docs,scope,q,charts,compiled,f)
                proofs,route,required,plural,reason=compiled[1]
                if not (required or proofs or plural or f.notes or f.references or f.incomplete):
                    early=self._read(m,q,choices,at,asof,source,scope,v,memo)
        if early is not None and early.reply.status=='guess' and early.metrics['review']['decision'] in ('span','option'):
            early.metrics['route']='direct'
            return early if self.joint else decide(self,early,memo,q,choices,scope)
        z=self._read(m,q,choices,at,asof,source,scope,None,memo)
        z.metrics['route']='full'
        return z if self.joint else decide(self,z,memo,q,choices,scope)

    def _read(self,m,q,choices,at,asof,source,scope,early,memo):
        native=(ask(m,q,at,scope=scope,source=source,asof=asof,choices=choices,audit=True) if early is None
                else Reply('',[],'unknown',dict(validation={'mode':'open'},state='unresolved')))
        d=native.details or {}
        val=d.get('validation',{}).get('mode','')
        w=qwords(q)
        info=dict(neural=None,feedback=0,sites=dependencies(d),path='native',validation=val,review={'decision':'deferred'},
                  native_raw=d.get('raw',''),native_status=native.status,native_answer=native.a if native.status=='guess' else '')
        z=Result(native,-1,info)
        if (not w or time_filter(q) or native.status not in ('guess','clarify','unknown')
                or choices is not None and (len(choices)<2 or len(set(map(encode,choices)))!=len(choices))):
            return z
        v=early if early is not None else (memo['cut'] if memo.get('cut') is not None else m.view(at,asof,source=source))
        docs,charts,_=charts_for(v,scope)
        if len(docs)>1 and asof is None and self.lessons.get(m):
            docs=self.locate(m,v,docs,q,scope)
        if len(docs)!=1:return z
        doc,events=next(iter(docs.items()))
        ev=sorted(events,key=lambda e:e['meta']['start'])
        sites=[e['id'] for e in ev]
        if not evidence(v,sites):return z
        memo['cut9']=(d,ev,v)
        task=plan(w)
        interpretation=interpret(task,w,ev,needs_relation(task,ev))
        info['interpretation']=interpretation
        typed=[]
        if task and interpretation['condition']=='present' and task[0]=='actor':
            typed=[e['id'] for e in ev if typed_gap(task,[e])]
            if len(typed)!=1:typed=[]
            if typed and native.status=='guess' and set(content(native.a))<=set(content(v.decisions[typed[0]].event['raw'])):
                info['sites']=sorted(set(info['sites']+typed))
        missing=interpretation['condition'] in ('missing','uncertain','negative','competing')
        if missing:
            info.update(path='missing relation' if interpretation['condition']=='missing' else 'unresolved relation',
                        hypothesis=native.a if native.status=='guess' else None,sites=[])
            z.reply=Reply('Which evidence establishes the requested relation?',[],'clarify',dict(state='unresolved',interpretation=interpretation))
        starts=[e['meta']['start'] for e in ev]
        # Preserve coordinates across excluded segments without recovering any excluded text.
        if starts[-1]+len(ev[-1]['raw'])-starts[0]>6500:return z
        parts=[]
        for k,e in enumerate(ev):
            if k:
                gap=starts[k]-starts[k-1]-len(ev[k-1]['raw'])
                if gap<0:return z
                if gap:parts.append('\n'+' '*(gap-1))
            parts.append(e['raw'])
        text=''.join(parts)
        if not text.strip() or len(text)>6500 or len(q)>600:return z
        from neuro_features import TOKEN
        if len(TOKEN.findall(text))>768 or not TOKEN.search(q):return z
        p=memo.get('p')
        if p is None or p.text!=text:
            p=memo['p']=predict(text,q,pair=self.mode=='full',links=self.links)
        owner=(ev[0]['source'],scope,doc)
        delta,teachers=self.adjust(m,v,p,owner) if asof is None else ({},[])
        if self.bank is not None and asof is None and not choices and not delta and not self.lessons.get(m):
            delta,info['portable']=self.bank.propose(p,self.domain,scope)
        info.update(neural=surface(p,*p.spans[0][:2]),feedback=len(teachers),teacher_sites=teachers,
                    single=single(p.primary,p))
        def site(i):return sites[bisect_right(starts,starts[0]+p.ms[i].start())-1]
        info['link_peak']=[site(int(p.bridge.argmax())),round(float(p.bridge.max()),4)]
        u,h,_=p.spans[0]
        info.update(anchor=site(u),range=[starts[0]+p.ms[u].start(),starts[0]+p.ms[h].end()],
                    end_site=site(h),role=p.roles[u],sentence=site(int(p.support.argmax())))
        if delta:
            scores={(i,j):float(p.logits[i,0]+p.logits[j,1]) for i,j in delta}
            slots=list(delta)
            leader=max(slots,key=lambda pair:scores[pair]+delta[pair])
            info['slot_only']=surface(p,*max(slots,key=scores.get))
            info.update(learned_proposal=surface(p,*leader),correction=round(delta[leader],5))
            info.update(agreement_after_lesson=native.status=='guess' and encode(native.a)==encode(info['learned_proposal']))
        extra=list(typed)
        if choices:
            if 'ranking' not in memo:memo['ranking']=rank(p,choices,trace=True)
            probs,u10,overlap,audit=memo['ranking']
            z.rank=int(probs.argmax())
            if self.joint:
                from integration10 import compare,protect
                info['review']=review(d,native,p,ev,site,starts[0],q,missing,choices,0,probs[z.rank])
                turn=info['n10']=compare(self,p,ev,memo,info['native_answer'],info['sites'],scope,protect(d,info,missing,delta),choices,probs)
                turn['prior']=z.rank
                if turn['decision']['action']=='rank' and turn['decision']['index']!=z.rank:
                    z.rank=turn['decision']['index']
                    weights=np.array(turn['weights'])
                    probs=np.exp(weights-weights.max());probs/=probs.sum()
                    from semantic_math.competition10 import evidence_sites
                    extra+=evidence_sites(turn['branches'][2+z.rank])
            info.update(confidence=round(float(probs[z.rank]),5),prior=u10,overlap=overlap)
            if val=='constrained' and native.status=='guess' and native.a in choices:
                info['precheck']=z.rank
                z.rank=choices.index(native.a)
            mapped=set(audit['path'][z.rank])
            audit['selected_records']=sorted({site(i) for i,row in enumerate(p.x) if row[8] in audit['connected'][z.rank]})
            mapped.update(audit['connected'][z.rank])
            extra=sorted(set(extra)|{site(k) for k,x in enumerate(p.x) if x[8] in mapped})
            info.update(option_evidence=extra,ranking=audit)
            # Surface coverage of every proposed component. A lexical hit cannot verify an event.
            parts={}
            for t in sorted(set(content(choices[z.rank]))):
                mentions=[i for i,mch in enumerate(p.ms) if key(mch[0].casefold())==t]
                k=max(mentions,key=lambda k:float(p.support[k]+p.start[k]+p.end[k]),default=None)
                parts[t]=[site(k),starts[0]+p.ms[k].start(),starts[0]+p.ms[k].end()] if k is not None else None
            info['components']=parts
            extra+= [part[0] for part in parts.values() if part]
        margin=probs[z.rank]-np.partition(probs,-2)[-2] if choices else 0
        info['review']=review(d,native,p,ev,site,starts[0],q,missing,choices,margin,probs[z.rank] if choices else 0)
        decision=info['review']['decision']
        accept=decision in ('option','span')
        info['arbitration']='learned' if delta else 'native gate'
        suggested=None
        decision10=None
        if self.joint and not choices:
            from integration10 import compare,protect
            turn=info['n10']=compare(self,p,ev,memo,info['native_answer'],info['sites'],scope,protect(d,info,missing,delta))
            decision10=turn['decision']['action']
            if decision10=='frame' and not missing and not delta:
                candidate=turn['frame11'];sources=candidate['sites']
                claims=evidence(v,sources);value=candidate['value']
                first=turn['base']+candidate['start'];last=turn['base']+candidate['end'];record=candidate['record']
                if claims and content(value) and len(v.resolve(value,scope))<=1 and not self.lessons.get(m):
                    field=symbol(candidate['slot'])
                    filler=v.reading_graph.filler(record,first,last) or v.a.value(encode(value))
                    frame,term=binding(v,claims,field,symbol(candidate['operators'][0]),tuple(map(symbol,content(q))),encode(q),
                                       (record,first,last,field),filler)
                    info.update(path='frame11',sites=sources,arbitration='complete occurrence',review=dict(decision='bound'))
                    z.reply=Reply(value,['Reading evidence '+str(sources)],'guess',
                       dict(state='tentative',path='frame11',sites=sources,site=record,start=first,end=last,
                       request=frame.id,expr=term.id,scope=scope,anchor=value))
                    return z
            if decision10=='native' and native.status=='guess' and turn['disagree']:
                info['arbitration']='joint native'
                return z
        if missing:return z
        if choices and not accept and decision in ('weak support','close options') and margin>=.035 and probs[z.rank]>=.36 and extra and info['review'].get('local_terms',0):
            accept=True
            info['arbitration']='reviewed choice'
        if not choices and not delta and val not in ('constrained',) and not d.get('operation'):
            pred=assess(p,d,info['native_answer'],starts[0])
            info['estimates']=[round(float(t),4) for t in pred]
            info['arbitration']='agree' if norm(info['neural'])==norm(info['native_answer']) else 'review'
            best=int(pred.argmax())
            if best==5 and native.status=='guess' and pred[5]>pred[0]+.20 and decision10!='neural':
                info['arbitration']='native preferred'
                return z
            if 0<best<5 and pred[best]>pred[0]+.20:
                i,j,_=p.spans[best]
                # Exploratory safeguard. Another span must have independent structured support.
                option=norm(surface(p,i,j))
                independent=any(option and norm(c.get('text') or '')==option and not c.get('assumption')
                    and site(i) in (c.get('support') or ()) and evidence(v,c['support'])
                    for c in d.get('candidates',[]) if isinstance(c,dict))
                info['alternative_review']={'span':[int(i),int(j)],'supported':independent}
                if independent and site(i)==site(j)==site(u) and p.x[i][7]==1:
                    suggested=(i,j)
                    info['arbitration']='joint alternative'
            if decision10!='neural' and early is None and decision=='weak proposal' and pred.max()<.055 and not info['native_answer'] and not info['review'].get('local_terms'):
                info['arbitration']='low support'
                z.reply=Reply('Which passage supports that answer?',[],'clarify',dict(state='unresolved'))
                return z
            if decision in ('weak proposal','weak support') and pred[0]>.45 and pred[0]>pred[5]+.2 and site(u)==site(h) and info['review'].get('local_terms'):
                accept=True
            if not suggested and accept and pred[0]>.65 and info['review']['confidence']>.48:
                info['arbitration']='neural preferred' if native.status=='guess' else 'neural'
        if early is not None and (not accept or (not choices and info['review']['confidence']<.52)):return z
        selected8=False
        if self.reconcile and not choices and early is None and not delta and 'estimates' in info and decision!='span':
            from reconcile8 import inspect_candidate
            focus_event=v.decisions[site(u)].event
            if 'chart' not in memo and decision not in ('reference','dependency','missing premise','structured','boundary','deferred'):
                from grounded5 import Chart
                memo['chart']=Chart([(site(u),focus_event['raw'])])
            audit8=inspect_candidate(memo.get('chart'),info,p,d,w,focus_event['meta']['start'],accept)
            if audit8:
                info['resolution8']=audit8
                if audit8['action']=='withhold':
                    info.update(arbitration='restricted reading',sites=[],path='unresolved')
                    z.reply=Reply('Which occurrence supports the requested claim?',[],'clarify',dict(state='unresolved',restriction=audit8['reach']))
                    return z
                if audit8['action']=='select':
                    selected8=True;accept=True;suggested=None
                    info['arbitration']='scoped review'
        if decision10=='neural' and not suggested and not selected8 and not accept:
            from semantic_math.competition10 import evidence_sites
            accept=True;selected8=True
            extra+=evidence_sites(turn['branches'][0])
            info['arbitration']='joint neural'
        if decision10=='alternative' and accept and not selected8 and not suggested:
            from semantic_math.competition10 import evidence_sites
            proposal=turn['branches'][-1]
            if content(proposal['text']) and len(v.resolve(proposal['text'],scope))<=1:
                suggested=tuple(turn['decision']['span'])
                extra+=evidence_sites(proposal)
                info['arbitration']='joint alternative'
        if (missing or val=='constrained' or val=='withheld' and not accept or d.get('disputes')
            or d.get('state') in ('contradicted','disputed','pending') or d.get('operation')):
            return z
        if not selected8 and decision in ('reference','dependency','protected','no anchor','conditional evidence','negative evidence'):return z
        if choices and not accept and 'competition' not in d:return z
        if not choices and (not d or not val) and not accept:return z
        if choices:
            if not accept:return z
            answer=choices[z.rank]
            trial=d.get('reading') or {}
            if trial.get('validation',{}).get('mode')=='filtered' and probs[z.rank]<.50:
                if not any(encode(answer)==encode(c['text']) for c in trial.get('candidates',[])):return z
            terms=set(content(answer))
            # Require some grounding in the passage. A plausible choice may remain forced-only.
            matches=[i for i,mch in enumerate(p.ms) if key(mch[0].casefold()) in terms]
            if not matches and probs[z.rank]<.5:return z
            i=max(matches,key=lambda k:float(p.support[k]+p.start[k]+p.end[k]),default=u)
            j=i
            chosen='choice'
        else:
            candidates={(i,j):s for i,j,s in p.spans}
            if delta:candidates=scores
            allowed=set(map(tuple,d.get('spans',())))
            def combined(ij):
                a,b=ij
                pair=starts[0]+p.ms[a].start(),starts[0]+p.ms[b].end()
                return candidates[ij]+delta.get(ij,0)+.35*(pair in allowed)
            top=sorted(candidates,key=combined,reverse=True)
            if val=='filtered' and not accept:
                top=[(i,j) for i,j in top if (starts[0]+p.ms[i].start(),starts[0]+p.ms[j].end()) in allowed]
                if not top:return z
            i,j=suggested if suggested in top else top[0]
            if selected8:i,j=u,h
            answer=surface(p,i,j)
            info.update(adapted=answer,adjustment=round(delta.get((i,j),0),5))
            chosen='span'
            if not encode(answer) or site(i)!=site(j) and (not accept or (i,j)!=(u,h)):return z
            if p.x[i][7]!=1 and not accept and not set(w)&(NEG|MODAL):return z
            if val=='filtered' and native.status!='guess' and not accept:return z
            if native.status=='clarify' and d.get('state')=='unresolved' and not accept:return z
            if len(v.resolve(answer,scope))>1:return z
        # Join the filler to a separate supporting sentence when the model selected one.
        # These are evidence addresses, not assertions of entailment.
        best=int(p.support.argmax())
        if not choices and answer.casefold() in ('he','she') and w[0]=='who':
            from frontier import resolve_mention,surface as name
            from itertools import groupby
            ws=charts[doc]
            token=next((t for t in ws if t.start==starts[0]+p.ms[i].start()),None)
            if not token:return z
            prior=[list(g) for k,g in groupby(ws,key=lambda t:t.site) if k<token.site]
            options,selected,receipts=resolve_mention(v,prior,token)
            info['antecedents']=[(s[0].site,s[0].start,s[-1].end) for s in options]
            if not selected and len(options)>1:
                z.reply=Reply('Who does '+answer+' refer to?',[],'clarify',dict(state='unresolved',alternatives=info['antecedents']))
                info.update(path='unresolved reference',sites=[])
                return z
            if not selected and not options:return z
            target=selected or options[0]
            extra=[token.site]
            info['receipts']=list(receipts)
            answer=name(v,target)
            lookup={t.start()+starts[0]:k for k,t in enumerate(p.ms)}
            ends={t.end()+starts[0]:k for k,t in enumerate(p.ms)}
            i=lookup.get(target[0].start);j=ends.get(target[-1].end)
            if i is None or j is None:return z
            chosen='antecedent'
        support=sorted(set([site(i),site(j),site(best),*(t for t in teachers if t in sites),*extra]))
        claims=evidence(v,support)
        if not claims:return z
        a=starts[0]+p.ms[i].start()
        b=starts[0]+p.ms[j].end()
        filler=(v.reading_graph.filler(site(i),a,b) if site(i)==site(j) else None) or v.a.value(encode(surface(p,i,j)))
        role=symbol({1:'actor',2:'predicate',3:'object',6:'reference'}.get(p.roles[i],'mention'))
        rel=symbol(task[2][1]) if task and task[0] in ('actor','item') else symbol('reading')
        frame,term=binding(v,claims,role,rel,tuple(map(symbol,content(q))),encode(q),
                           (site(i),a,b,role),filler)
        info.update(path=chosen,sites=support)
        detail=dict(state='tentative',path=chosen,sites=support,site=site(i),start=a,end=b,
                    request=frame.id,expr=term.id,anchor=surface(p,i,j),source=owner[0],
                    document=doc,scope=scope,alternative=native.a,teacher_sites=teachers)
        z.reply=Reply(answer,['Reading evidence '+str(support)],'guess',detail)
        return z
