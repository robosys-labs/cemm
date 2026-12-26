"""Open bindings and an explicit residual mass for incomplete interpretations."""
from dataclasses import dataclass
from math import fsum,prod

@dataclass(frozen=True,slots=True)
class Partial:
    bindings:tuple
    matched:tuple
    pending:tuple
    likelihood:float
    sources:tuple
    @property
    def support(self):
        return self.likelihood*len(self.matched)/max(1,len(self.matched)+len(self.pending))

@dataclass(frozen=True,slots=True)
class Option:
    value:object
    weight:float
    support:float
    origin:str
    sources:tuple
    addresses:tuple

@dataclass(frozen=True,slots=True)
class Distribution:
    options:tuple
    residual:float
    @property
    def leader(self):
        if not self.options or not self.options[0].weight:return
        if len(self.options)>1 and self.options[0].weight==self.options[1].weight:return
        return self.options[0]

def distribute(items):
    """Within each correlated channel retain the best witness per value.
    Reserve the ungrounded share for no answer. These scores describe
    support within this reconstruction, not empirically calibrated truth.
    """
    from dataclasses import replace
    unique={}
    for x in items:
        if x.value is None:continue
        k=(type(x.value),str(x.value).casefold())
        if k not in unique or x.support>unique[k].support:unique[k]=x
    scores=sorted(unique.values(),key=lambda x:(-x.support,str(x.value)))
    mass=min(1.,max((x.support for x in scores),default=0.))
    total=fsum(x.support for x in scores)
    return Distribution(tuple(replace(x,weight=(x.support*mass/total if total else 0.))
                              for x in scores),1.-mass)

def join(groups,budget,relations=None):
    """Keep a coherent partial binding even if a later goal has no row.
    Never mix incompatible values of an occurrence or a latent identity.
    Weight shared latent factors once. Retain all omitted goal indices.
    """
    from .logic import _Row
    frontier=[(_Row({},{},{},()),())]
    truncated=False
    for i,group in enumerate(groups):
        if not group:continue
        branches={}
        for left,seen in frontier:
            for right in group:
                if any(k in left.bindings and left.bindings[k]!=v for k,v in right.bindings.items()):continue
                if seen and left.bindings and right.bindings and not (left.bindings.keys()&right.bindings.keys()):continue
                merged=left.merge(right)
                if merged is None:continue
                if relations and any(
                    ('identity',uid,port) in merged.latent and
                    ('identity',uid,'actor') in merged.latent and
                    merged.latent['identity',uid,port]==merged.latent['identity',uid,'actor']
                    for (uid,port),relation in relations.items()
                    if relation and relation[0]=='distinct'):continue
                sig=(tuple(sorted(merged.bindings.items())),tuple(sorted(merged.latent.items(),key=repr)))
                previous=branches.get(sig)
                if previous is None or len(previous[1])<len(seen)+1:branches[sig]=(merged,seen+(i,))
                if len(branches)>budget:truncated=True;break
            if len(branches)>budget:break
        # A skipped constraint is still part of the denominator. Keep
        # alternate earlier bindings when an incompatible row arrives.
        for left,seen in frontier:
            sig=(tuple(sorted(left.bindings.items())),tuple(sorted(left.latent.items(),key=repr)))
            if sig not in branches:branches[sig]=(left,seen)
        if len(branches)>budget:truncated=True
        frontier=sorted(branches.values(),key=lambda x:-(len(x[1])*prod(x[0].factors.values())))[:budget]
    results=[]
    for row,seen in frontier:
        if not seen and len(frontier)>1:continue
        results.append(Partial(tuple(sorted(row.bindings.items())),seen,
            tuple(i for i in range(len(groups)) if i not in seen),
            prod(row.factors.values()),tuple(dict.fromkeys(e.source for e in row.evidence))))
    return tuple(results),truncated

def probe(kernel,plan):
    from .logic import _rows
    from itertools import islice
    terms=plan.constraints
    phase={c[1] for c in terms if len(c)==3 and c[0]=='phase'}
    signed={c[1][1] for c in terms if len(c)==2 and c[0]=='not' and
            len(c[1])==3 and c[1][0] in ('event','frame')}
    budget=max(1,min(plan.max_assignments,kernel.beam))
    groups=[];overflow=False
    for atom in terms:
        if atom[0]=='compute':
            groups.append(());continue
        rows=tuple(islice(_rows(kernel,atom,phase,signed,kernel.identity_domains),budget+1))
        if len(rows)>budget:overflow=True
        groups.append(rows[:budget])
    result,cut=join(groups,budget,getattr(kernel,"role_relations",{}))
    return result,overflow or cut

@dataclass(frozen=True,slots=True)
class Attempt:
    terms:tuple
    paths:tuple
    truncated:bool

@dataclass(frozen=True,slots=True)
class Reading:
    units:tuple
    source_units:tuple
    attempts:tuple
    distribution:Distribution
    coverage:float
    projections:tuple
    contexts:tuple
    conflicts:tuple
    truncated:bool

def material(units):
    return tuple((u['start'],u['end'],u['surface'],tuple(map(tuple,u['links'])),
                  tuple(map(tuple,u['syntax']))) for u in units)

def alignment(units):
    relevant=[u for u in units if not u[-1]]
    return sum(bool(u[-2]) for u in relevant),len(relevant)

def alternatives(view,question,program):
    """Preserve inverse language readings alongside the compiled addresses.
    An unresolved surface is represented by its own shared variable.
    """
    from .nucleus import QueryPlan
    if not view.language:return
    from .grounding import semantic_operator
    for row in view.language.questions(question):
        op=semantic_operator(view,row.operator)
        if not op:continue
        given=dict(row.roles)
        slots={'object':'item','person':'actor','time':'time','location':'location','number':'amount'}
        hole=slots.get(row.requested)
        if hole=='actor' and 'actor' in given:hole='item'
        if hole=='item' and 'item' in given and 'actor' not in given:hole='actor'
        observed={port for c in view.claims if c.op==op
                  for port,_ in c.roles if port in ('actor','item')}
        if hole=='item' and observed=={'actor'}:hole='actor'
        if hole=='actor' and observed=={'item'}:hole='item'
        terms=[('event','?event',op)]
        refs={}
        for role,name in given.items():
            if not isinstance(name,str) or not name or role in ('answer_role','speaker','context','sign','phase'):continue
            ids=tuple(view.resolve(name,True))
            if not ids:
                # A residual mention may have acquired a source-owned
                # identity in the meantime, even without a full parse.
                from .situation import key
                ids=tuple(x for x,_ in view.k.residuals.get(key(name),((),()))[1])
            if len(ids)==1:ident=ids[0]
            else:
                ident=refs.setdefault(name,'?entity'+str(len(refs)))
                terms.append(('denotes',ident,name,*ids))
            terms.append(('role','?event',role,ident))
        if hole and hole not in given:terms.append(('role','?event',hole,'?answer'))
        yield QueryPlan(('?answer',),tuple(terms))

def interpret(view,question,plans,warrant,complete=None):
    from dataclasses import replace
    from .accounting import query
    from .proposals import span_evidence
    from .decision import Decision
    from .dependencies import qualify
    from .situation import key
    complete=complete or {}
    # Store the entire source and question inventory independently of whether
    # any construction could previously issue an executable request.
    programs={p.constraints:p for p in plans}
    for p in alternatives(view,question,programs):programs.setdefault(p.constraints,p)
    k=view.k
    book=query(view,question,Decision("open",program=tuple(programs)))
    units=material(book['units'])
    linked,n=alignment(units)
    question_terms={view._lemma(key(x[2])) for x in units if not x[-1] and key(x[2])}
    books=k.accounts
    local={};overlap={};scores={}
    for rid,entry in books.items():
        source=material(entry['units'])
        local[rid]=alignment(source)
        overlap[rid]=len(question_terms&view.source_vocabulary[rid])/max(1,len(question_terms))
    attempts=[];items=[];coverages=[];completion={}
    addressed=set();conflicts=[];compatible=set();negative=set()
    by_op={}
    for claim in view.claims:by_op.setdefault(claim.op,[]).append(claim)
    for terms,p in programs.items():
        paths,truncated=k.partial_bindings(p)
        addressed.update(t[2] for t in terms if len(t)==3 and t[0]=='event')
        attempts.append(Attempt(terms,paths,truncated))
        # A bound port with a disjoint, known domain is opposed. An absent
        # port is open. Keep both readings available to subsequent revisions.
        for goal in terms:
            if len(goal)!=3 or goal[:2]!=('event','?event'):continue
            for c in by_op.get(goal[2],()):
                ports=k.identity_domains.get(c.uid,{})
                incompatible=tuple((t[2],t[3]) for t in terms if len(t)==4 and
                    t[0] in ('participant','role') and t[1]=='?event' and
                    not str(t[3]).startswith('?') and t[3] not in (None,'*') and
                    ports.get(t[2]) and t[3] not in dict(ports[t[2]]) and
                    t[3] not in dict(ports.get(t[2]+'/extent',())))
                unreal=c.sign<0 or c.context or c.tense=='future' or c.phase not in (
                    'actual','completed','result','ongoing','habitual')
                if unreal or incompatible:
                    negative.add(c.uid)
                    conflicts.append((len(attempts)-1,c.uid,c.phase,c.sign,incompatible))
                else:compatible.add(c.uid)
        # A solution cannot borrow material coverage from another parse.
        active=tuple(u for u in units if not u[-1])
        for path in paths:
            fields=dict(path.bindings)
            uid=fields.get('?event','')
            rid=uid.removeprefix('frame:').partition('.')[0] if isinstance(uid,str) else ''
            idx=len(attempts)-1
            def material_weight(unit):
                word=view.language.lexicon.word(key(unit[2])) if view.language else None
                # Learned relational/quantitative/ordering cues distinguish
                # otherwise identical propositions (from/to/through, first/
                # second, how-many).  Omitting one is a larger semantic loss
                # than leaving an ordinary nominal partly unresolved.
                return (3 if word and (word.role() or word.has(
                            'ordinal','quantity','quantifier','together')) else 1)
            total_surface=sum(material_weight(u) for u in active)
            linked_here=sum(material_weight(u) for u in active
                            if any(len(addr)>=3 and addr[1]==idx and
                                   addr[2] in path.matched for addr in u[-2]))
            # Parse completion is surface accounting, not truth.  A fully
            # understood false polar question must retain full parse mass;
            # semantic opposition is decided by executable positive/negative
            # plans below.  Likewise, identity likelihood already occurs in
            # QueryResult and must not be multiplied a second time here.
            # ``path.matched`` still records partial executability in Reading,
            # while omitted material continuously lowers admission mass.
            surface=linked_here/max(1,total_surface)
            completion[terms]=max(completion.get(terms,0.),surface,
                                  complete.get(terms,0.))
            hit,total=local.get(rid,(0,0))
            fraction=(linked_here+len(path.matched)+hit)/max(1,n+len(terms)+total)
            if not path.matched:continue
            coverages.append(max(fraction,complete.get(terms,0.)))
            # The cue predicting an answer cannot be the answer slot itself.
            cues=[i for i,t in enumerate(terms) if '?answer' not in t]
            grounded=sum(i in path.matched for i in cues)
            factor=grounded/len(cues) if cues else 1.
            weight=path.likelihood*fraction*factor
            if rid:scores[rid]=max(scores.get(rid,0.),weight)
            if '?answer' not in fields or p.aggregation:continue
            value=fields['?answer']
            event=k._event_index.get(uid)
            port=next((t[2] for t in terms if len(t)==4 and t[0] in ('role','participant') and t[-1]=='?answer'),None)
            label=view.display(value)
            if event and port:label=qualify(view,event,port,label)
            if isinstance(label,str) and label.isdigit() and port=='amount':label=int(label)
            if label is None:continue
            items.append(Option(label,0.,weight,'binding',path.sources,(idx,uid,tuple(path.matched))))
    coverage=max(coverages,default=linked/max(1,n))
    # Only now request the subset carrying executable warrants. Its
    # incompleteness cannot erase earlier bindings or their alternatives.
    decision=warrant(completion)
    opposed=bool(negative) and not compatible
    if negative:
        items=[replace(x,support=0.) if opposed or x.addresses[1] in negative-compatible else x for x in items]
    # A complete source-backed solution is evidence in the same competition.
    # The proof is kept independently so incomplete evidence cannot acquire it.
    if decision.value is not None:
        norm=max(1,n+sum(map(len,decision.program)))
        grounded=1.-(n-linked)/norm
        weight=max((v for x,v in decision.probabilities if x==decision.value),default=1.)
        uncertainty=max((x.support for x in items if x.origin=='binding' and x.value==decision.value),default=None)
        if uncertainty is not None and any(x.support>0 and x.value!=decision.value for x in items):
            weight=min(weight,uncertainty)
        items=execution_support(items,decision.value,weight*grounded,
                                [len(attempt.terms) for attempt in attempts])
        items.append(Option(decision.value,0.,min(1.,weight)*grounded,'execution',decision.evidence,()))
        if decision.status=='supported':
            # The estimate must never contradict a proof-carrying
            # answer: a uniquely executed solution leads the
            # distribution outright (competitors keep their support
            # as residual alternatives, they just cannot outrank it).
            peak=max((x.support for x in items),default=0.)
            if items[-1].support<=peak:
                items[-1]=replace(items[-1],support=peak+1e-9)
        coverage=max(coverage,grounded)
    # Defeasible coverage accounting: soft terms that are not all
    # satisfied lower Reading coverage below the fully-grounded
    # rival, so partial comprehension stays visible as partial.
    # Iterate the original plans (programs is keyed by hard
    # constraints, under which a soft plan and its legacy twin merge).
    for _p in dict.fromkeys((*plans,*programs.values())):
        if getattr(_p,'soft',()):
            _rows=view.k.solve_partial(_p)
            if _rows and _rows[0].coverage:
                _sat=sum(1 for _t,_s in _rows[0].coverage if _s=='satisfied')
                coverage=min(coverage,_sat/len(_rows[0].coverage))
    # Competing source spans use the full live context. Relative learned
    # likelihood is moderated by overlap and witnessed semantic obligations.
    # Surface proposals explore the portion not already accounted for by
    # jointly grounded bindings. A strong span is not an independent vote
    # for an entity already proposed from the same words.
    alternatives_by_value={}
    for option in items:
        if option.support:
            label=str(option.value).casefold()
            alternatives_by_value[label]=max(alternatives_by_value.get(label,0.),option.support)
    remaining=1.-min(1.,fsum(alternatives_by_value.values()))
    relevant=[c for op in addressed for c in by_op.get(op,())]
    unrealized=bool(relevant) and not any(c.sign>0 and not c.context and c.tense!='future'
               and c.phase in ('actual','completed','result','ongoing','habitual') for c in relevant)
    spans,cut=span_evidence(view,question)
    projected=[]
    for value,src,(rid,start,end),likelihood in spans:
        hit,total=local.get(rid,(0,0))
        common=overlap.get(rid,0.)
        semantic=scores.get(rid,0.)
        grounding=(hit+linked)/max(1,total+n)
        weight=likelihood*max(common,semantic)*(1+grounding)/2
        # Scope disagreement is preserved explicitly as counterevidence.
        contexts=view.open_scope.get(rid,())
        weight*=remaining
        if opposed or unrealized or contexts and all(x!='actual' for x in contexts):weight=0.
        projected.append((value,rid,start,end,likelihood,weight))
        items.append(Option(value,0.,weight,'span',(src,),((rid,start,end),)))
    distribution=distribute(items)
    reading=Reading(units,tuple(local.items()),tuple(attempts),distribution,
                   min(1.,coverage),tuple(projected),tuple(view.open_scope.items()),tuple(conflicts),
                   cut or any(a.truncated for a in attempts))
    return replace(decision,reasoning=reading)

def carry(view):
    """Address material even when no complete assertion exists.
    Shared lexical evidence creates candidate links, never an identity merge.
    The active projection rebuilds the links on correction or source removal.
    """
    from collections import defaultdict
    from .situation import key
    grouped=defaultdict(list)
    for rid,book in view.k.accounts.items():
        for u in book['units']:
            if u['syntax']:continue
            name=key(u['surface'])
            if not name:continue
            grouped[name].append((rid,u['start'],u['end'],bool(u.get('gap'))))
    memory={}
    for name,spans in grouped.items():
        if not any(x[-1] for x in spans):continue
        candidates=tuple(view.resolve(name,False))
        memory[name]=(tuple(spans),tuple((x,1./len(candidates)) for x in candidates))
    return memory

def execution_support(options,result,reliability,units):
    """Condition candidate support on the answer projection, once.
    A partial row may satisfy all role joins while still missing an ordinal,
    state cut or voice transformation. A witnessed final projection adds
    one result obligation. Competing bindings retain their earlier support
    on the obligations they already explain.
    """
    from dataclasses import replace
    if result is None:return options
    strength=min(1.,max(0.,reliability))
    revised=[]
    for claim in options:
        if str(claim.value).casefold()==str(result).casefold():
            revised.append(claim)
            continue
        n=units[claim.addresses[0]]
        revised.append(replace(claim,support=claim.support*n/(n+strength) if n else 0.))
    return revised
