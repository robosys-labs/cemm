"""Exact conjunctions over a projection of native claims.

The key of a search row includes both user variables and hidden assignments
to mentions, senses and interpretation branches. A fact can be visited by
multiple constraints without paying the same uncertainty factor twice.
"""
from __future__ import annotations
from collections import defaultdict
from dataclasses import dataclass
from math import fsum, prod
from .nucleus import Epistemic, QueryPlan, QueryResult

FACT = frozenset((Epistemic.OBSERVED, Epistemic.REPORTED, Epistemic.REMEMBERED,
                  Epistemic.INFERRED))
ACTUAL = frozenset(('actual','completed','ongoing','result','habitual'))


def _variable(term):
    return isinstance(term, str) and term.startswith('?')


def soft_coverage_ok(coverage, *, answer_roles=(), descriptor_token=None):
    """Shared defeasible-surfacing tier over a row's soft coverage.

    A row surfaces its value as a hypothesis iff no term is violated
    and every unknown term is a participant-role label (descriptor
    restrictions with no evidence still block: they identify the
    referent, so unevidenced is unsupported, not degraded).
    Possessor-chain label terms describe provenance of a bound
    referent, not its identity, so they never block.  A violated
    label on the answer role always blocks; on a non-answer role it
    blocks only when no other label term is satisfied, unless the
    violated token is a color/attribute descriptor (per the caller's
    ``descriptor_token`` predicate), which always blocks.
    """
    cov = coverage or ()
    if not cov: return False
    _satisfied_label = False; _violated_nonanswer = False
    _unknown_relation = False
    for _t, _s in cov:
        if (len(_t) == 5 and _t[1] == 'label_role'
                and (_t[3] == 'possessor'
                     or _t[3].startswith('possessor/'))):
            continue
        if _s == 'satisfied' and len(_t) == 5 and _t[1] == 'label_role':
            _satisfied_label = True; continue
        if _s == 'violated':
            if (len(_t) == 5 and _t[1] == 'label_role'
                    and _t[3] not in answer_roles):
                if (descriptor_token is not None
                        and descriptor_token(str(_t[4]))):
                    return False
                _violated_nonanswer = True; continue
            return False
        if _s == 'unknown' and len(_t) == 5 and _t[1] == 'label_role' \
                and _t[3] not in ('actor', 'item', 'to', 'location',
                                  'origin', 'instrument', 'companion'):
            if _t[3] == 'relation':
                # A relation qualifier describes the provenanced
                # spatial port; it blocks only when no other label
                # evidence satisfied (checked after the full scan).
                _unknown_relation = True; continue
            return False
    if _unknown_relation and not _satisfied_label:return False
    return _satisfied_label or not _violated_nonanswer


@dataclass(slots=True)
class _Row:
    bindings: dict
    latent: dict
    factors: dict
    evidence: tuple
    disputed: bool=False

    def merge(self, other):
        if any(k in self.latent and self.latent[k]!=v for k,v in other.latent.items()):
            return None
        weights=self.factors.copy()
        for key,p in other.factors.items():
            weights[key]=min(weights.get(key,1.),p)
        return _Row(self.bindings | other.bindings, self.latent | other.latent,
                    weights,tuple(dict.fromkeys(self.evidence+other.evidence)),
                    self.disputed or other.disputed)


def _rows(k, goal, explicit_phase, signed, domains=None):
    if not goal: return
    negative=goal[0]=='not'
    if negative:
        if len(goal)!=2 or not goal[1]:return
        goal=goal[1]
    op,*args=goal
    if negative and op not in ('state','historical_state','boundary_state','qualified',
                               'event','role','frame','frame_role'):return
    if op in ('role','participant','frame_role') and args and args[0] in signed:negative=True
    # Polarity and evidence source are independent. Older snapshots may still
    # encode a negative report with the legacy DENIED epistemic value.
    admitted=(FACT|{Epistemic.DENIED}) if negative else FACT
    episode=k.episode
    t=k.now
    qualified=op=='qualified' and len(args)==4
    if qualified:op='state'
    if not qualified and op=='state' and len(args)==4 or op=='quantity' and len(args)==5:
        stamp=args.pop()
        if stamp is not None:
            try:t=int(stamp)
            except (TypeError,ValueError):return

    def match(values, row, refs=(), choice=None, factor=None, evidence=None):
        if len(args)!=len(values) or getattr(row,'episode',episode)!=episode:return
        events=tuple(getattr(row,'evidence',())) if evidence is None else tuple(evidence)
        world=getattr(row,'interpretation',None)
        factors=k._observation_weights(row)
        latent={('outcome',event):state for event,state in getattr(row,'dependencies',())}
        if world is not None:
            group=k._world_groups.get(world,('world',episode))
            context=k.interpretations.get(world)
            if context is None or context.probability!=1.:
                latent[group]=world
                factors[group]=context.probability if context else 1.
        if getattr(row,'outcome',None) is not None:
            latent['outcome',row.derived_from]=row.outcome
        if choice:
            key,value,weight=choice
            latent[key]=value
            factors[key]=weight
        if factor:
            key,weight=factor
            factors[key]=weight
        env={}
        def visit(i,ev):
            if i==len(values):
                yield _Row(env.copy(),latent.copy(),factors.copy(),tuple(dict.fromkeys(ev)))
                return
            raw=values[i]; term=args[i]
            m=('mention',raw)
            variants=k.binding_options(raw) if i in refs else ()
            if variants and raw in k.mentions:ev=ev+k.mentions[raw].evidence
            for actual,probability in variants or ((raw,1.),):
                if variants and m in latent and latent[m]!=actual:continue
                if _variable(term):
                    if term in env and env[term]!=actual:continue
                elif term not in ('*',None) and actual!=term:continue
                new=_variable(term) and term not in env
                uncertain=bool(variants) and m not in latent and (len(variants)>1 or probability!=1.)
                if new:env[term]=actual
                if uncertain:latent[m]=actual; factors[m]=probability
                yield from visit(i+1,ev)
                if uncertain:del latent[m];del factors[m]
                if new:del env[term]
        yield from visit(0,events)

    def quantity_subjects(row,stamp):
        """Expose a ledger through its identity, container, and live holders."""
        inventory=getattr(k,'inventories',{}).get(row.subject)
        if inventory is None:return (row.subject,)
        values=[row.subject,inventory.container]
        for relation in ('custody','owner'):
            values.extend(value for value,_,_ in k.state(
                relation,row.subject,time=stamp,epistemic=FACT))
        return tuple(dict.fromkeys(values))

    if op=='polarity' and len(args)==2:
        for r in k.frames.values():
            if r.episode!=episode:continue
            if _variable(args[0]) or args[0] in (None,'*') or args[0]==r.identity:
                if _variable(args[1]) or args[1] in (None,'*') or args[1]==r.polarity:
                    yield from match((r.identity,r.polarity),r)
    elif op=='scalar' and len(args)==2:
        for ident,number in getattr(k,'scalars',{}).items():
            if ident in k.entities:
                # The joined event supplies the evidence for the amount.
                yield from match((ident,number),k.entities[ident],evidence=())
    elif op=='enclosed' and len(args)==3:
        # Restrict interior edges to actual containment. A destination can
        # terminate a chain, but cannot license further transitive hops.
        rel,source,goal=args
        graph=defaultdict(list)
        for r in k.states:
            if (r.episode==episode and r.relation==rel and r.epistemic in admitted
                    and r.polarity>0 and r.active(t)):
                graph[r.subject].append(r)
        for origin in ([source] if not _variable(source) else list(graph)):
            visited=set()
            stack=[(origin,frozenset([origin]),_Row({},{},{},()))]
            while stack:
                current,path,acc=stack.pop()
                signature=(current,frozenset(acc.latent.items()))
                if signature in visited:continue
                visited.add(signature)
                for r in graph.get(current,()):
                    if r.value in path:continue
                    inside=r.qualifier in getattr(k,'enclosures',())
                    if not inside and r.qualifier not in getattr(k,'destinations',()):continue
                    for edge in _rows(k,('qualified',rel,current,r.value,r.qualifier),explicit_phase,signed):
                        combined=acc.merge(edge)
                        if combined is None:continue
                        if len(path)>1:
                            for hit in match((rel,origin,r.value),r,(1,2)):
                                result=combined.merge(hit)
                                if result is not None:yield result
                        if inside:stack.append((r.value,path|{r.value},combined))
    elif op=='departed' and len(args)==3:
        # A previous interior location with a witnessed successor is
        # evidence of departure. Mere absence cannot establish departure.
        rel,subject,target=args
        for old in k._state_index.get((rel,subject),()):
            if (old.episode!=episode or old.value!=target or old.end is None or old.end>=t
                    or old.polarity<0 or old.epistemic not in admitted or
                    old.qualifier not in getattr(k,'enclosures',())):continue
            for new in k._state_index[(rel,subject)]:
                if (new.episode!=episode or new.value==target or not new.active(t)
                    or new.start<=old.end or new.polarity<0 or new.epistemic not in admitted):continue
                for hit in match((rel,subject,target),old):
                    for other in match((rel,subject,target),new):
                        outcome=hit.merge(other)
                        if outcome is not None:yield outcome
    elif op=='denotes' and len(args)>=2:
        variable,description,*domain=args
        for ident in domain:
            if ident in k.entities:
                yield from match((ident,description,*domain),k.entities[ident])
    elif op=='state' and (len(args)==3 or qualified):
        rel,sub,value=args[:3]
        pool=(k._state_index.get((rel,sub),()) if not k.bindings and
              all(x not in (None,'*') and not _variable(x) for x in (rel,sub))
              else k.states)
        for r in pool:
            if r.epistemic not in admitted or not r.active(t):continue
            denied=r.polarity<0 or r.epistemic==Epistemic.DENIED
            if negative!=denied:continue
            if rel not in ('*',None,r.relation) and not _variable(rel):continue
            disputed=not negative and k._opposed(r,t)
            if disputed and any(e.channel=='simulation'
                    for denial in k._negative_index[r.key]
                    if denial.value==r.value and denial.episode==episode and denial.active(t)
                    for e in denial.evidence):continue
            # Both sides of an explicit conflict must reach the decision layer.
            # A simulation removal above instead masks that branch's prior fact.
            fact=(r.relation,r.subject,r.value)
            if qualified:fact=(*fact,r.qualifier)
            # Identity rows are already stored symmetrically. Expanding both
            # endpoints through the equivalence closure would manufacture a
            # tautological self-answer (``Who is Simba? -> Simba``).
            refs=() if r.relation=='identity' else (1,2)
            for matched in match(fact,r,refs):
                matched.disputed=disputed
                yield matched
            if not qualified and r.relation=='identity' and r.subject!=r.value:
                for matched in match((r.relation,r.value,r.subject),r):
                    matched.disputed=disputed
                    yield matched
        # Relation schemas are executable knowledge.  A transitive relation
        # must compose at query time while retaining the evidence of every
        # edge; otherwise teaching ``transitive=True`` is inert metadata.
        # Qualified locations are intentionally excluded: containment is a
        # distinct learned relation, whereas ordinary location is not
        # transitive.
        schema=(k.relation_schema(rel) if not qualified and isinstance(rel,str)
                and not _variable(rel) else None)
        if schema and schema.transitive and not negative:
            edges=[r for r in k.states if r.relation==rel and r.episode==episode and
                   r.epistemic in admitted and r.polarity>0 and r.active(t)]
            graph=defaultdict(list)
            for row in edges:graph[row.subject].append(row)
            for start in tuple(graph):
                agenda=[(start,(),())]
                visited={start}
                while agenda:
                    node,path,proof=agenda.pop()
                    for row in graph.get(node,()):
                        if row.value in visited:continue
                        visited.add(row.value)
                        extended=(*path,row); evidence=tuple(dict.fromkeys((*proof,*row.evidence)))
                        if len(extended)>1:
                            for found in match((rel,start,row.value),row,(1,2),evidence=evidence):
                                yield found
                        agenda.append((row.value,extended,evidence))
    elif op=='rank' and len(args)==3:
        # Topological layers preserve explicit order independently of the
        # chronology of the reports. A tie cannot be broken by source order.
        relation,index,_=args
        if not isinstance(index,int):return
        graph=defaultdict(set)
        nodes=set()
        reports=[]
        for event in k.events:
            if event.operator!=relation or event.episode!=episode:continue
            if event.epistemic not in FACT or event.interpretation is not None:return
            a=event.roles.get('actor')
            b=event.roles.get('ahead_of') or event.roles.get('behind')
            if not a or not b or a in k.bindings or b in k.bindings:return
            if 'behind' in event.roles:a,b=b,a
            if index<0:a,b=b,a
            nodes.update((a,b))
            graph[b].add(a)
            reports.append(event)
        seq=[]
        while nodes:
            frontier={i for i in nodes if not graph[i]&nodes}
            if not frontier:return
            seq.append(frontier)
            nodes-=frontier
        offset=index if index>=0 else -1-index
        if offset>=len(seq) or any(len(x)!=1 for x in seq[:offset+1]):return
        value=next(iter(seq[offset]))
        yield from match((relation,index,value),reports[0],evidence=tuple(e for report in reports for e in report.evidence))
    elif op=='content' and len(args)==2:
        for link in getattr(k,'content_links',()):
            parent=link.parent.removeprefix('frame:')
            child=link.child
            left=k._event_index.get(parent);right=k.frames.get(child)
            if left and right and left.epistemic in FACT and right.polarity>0:
                yield from match((parent,child),link,evidence=link.evidence)
    elif op=='content_frame' and len(args)==2:
        # Native content edges are frame-to-frame.  ``content`` above keeps
        # the historical event-id projection for compatibility; recursive
        # semantic reconstruction uses these canonical endpoints directly.
        for link in getattr(k,'content_links',()):
            left=k.frames.get(link.parent);right=k.frames.get(link.child)
            if left and right and left.polarity>0 and right.polarity>0:
                # The edge is a deterministic projection of its endpoint
                # frames, not a third independent observation. Reuse the
                # child's primitive factor and add the parent's only when it
                # differs; otherwise a query mentioning frame, phase, roles
                # and content multiplied the same lexical uncertainty once
                # per graph atom.
                for found in match((link.parent,link.child),right,
                                   evidence=link.evidence):
                    for factor,weight in k._observation_weights(left).items():
                        found.factors[factor]=min(found.factors.get(factor,1.),weight)
                    yield found
    elif op=='content_link' and len(args)==7:
        for link in getattr(k,'content_links',()):
            yield from match((link.parent.removeprefix('frame:'),link.child,
                              link.owner,link.mode,link.factuality,link.world,
                              link.control),link,(2,))
    elif op=='content_predicate' and len(args)==3:
        for link in getattr(k,'content_links',()):
            frame=k.frames.get(link.child)
            if frame:
                value=link.surface or frame.predicate
                yield from match((link.parent.removeprefix('frame:'),link.child,value),
                                 link)
    elif op=='aspect' and len(args)==4:
        for row in getattr(k,'aspects',()):
            yield from match((row.operator.removeprefix('frame:'),row.content,
                              row.phase,row.controller),row,(3,))
    elif op=='stamp' and len(args)==2:
        for r in k.events:
            f=k.frames.get('frame:'+r.identity)
            if r.epistemic in FACT and (not f or f.phase in ACTUAL and f.modality in FACT and f.polarity>0):
                yield from match((r.identity,r.start),r)
    elif op=='quantity_window' and len(args)==6:
        for r in k.quantities:
            if r.episode!=episode or r.start>t:continue
            stop=r.end+1 if r.end is not None else k.now+1
            for subject in quantity_subjects(r,r.start):
                yield from match((subject,r.dimension,r.value,r.unit,r.start,stop),r,(0,))
    elif op in ('event','role','participant','frame','frame_role','phase') and args:
        frames=op in ('frame','frame_role','phase')
        if frames:
            pool=k.frames.values()
        elif args[0] not in (None,'*') and not _variable(args[0]):
            pool=(k._event_index[args[0]],) if args[0] in k._event_index else ()
        elif (op=='event' and len(args)==2 and args[1] not in (None,'*') and not _variable(args[1])
              and not k.lexicon and not k.operator_alternatives):
            opkey=k.predicate_aliases.get(args[1],args[1])
            pool=(r for label,items in k._group_index.items() if k.predicate_aliases.get(label,label)==opkey
                  for r in items)
        else:pool=k.events
        for r in pool:
            if r.episode!=episode: continue
            f=r if frames else k.frames.get('frame:'+r.identity)
            mode=r.modality if frames else r.epistemic
            if op=='phase':
                yield from match((r.identity,r.phase),r)
                continue
            denied=mode==Epistemic.DENIED or bool(f and f.polarity<0)
            if negative!=denied:continue
            if not negative and not (frames and args[0] in explicit_phase):
                if mode not in FACT or f and (f.phase not in ACTUAL or f.modality not in FACT):
                    continue
            if op in ('event','frame'):
                predicate=r.predicate if frames else r.operator
                alternatives=k.operator_meanings(predicate)
                for concept,mass in alternatives:
                    display=concept
                    if len(args)==2 and not _variable(args[1]) and args[1] not in ('*',None):
                        if k.predicate_aliases.get(args[1],args[1])==k.predicate_aliases.get(concept,concept):
                            display=args[1]
                    choice=(('sense',r.identity),concept,mass) if len(alternatives)>1 else None
                    yield from match((r.identity,display),r,choice=choice)
            else:
                for name,who in (r.roles if frames else r.roles.items()):
                    if len(args)==3 and args[1] not in (None,'*',name) and not _variable(args[1]):continue
                    if op=='participant' and who in k.collections:
                        c=k.collections[who]
                        if c.mode=='alternative':continue
                        # A collection is itself the collective participant.
                        # Member-aware queries may additionally address any
                        # member, but that expansion must not erase the group
                        # identity written by the assertion.
                        if not _variable(args[2]) and args[2]==who:
                            yield from match((r.identity,name,who),r,(2,),
                                             evidence=tuple(r.evidence)+tuple(c.evidence))
                        for individual,weight in c.members:
                            yield from match((r.identity,name,individual),r,(2,),factor=(('member',who,individual),weight),
                                             evidence=tuple(r.evidence)+tuple(c.evidence))
                    elif (worlds:=getattr(k,'identity_worlds',{}).get(
                            r.identity.removeprefix('frame:'))) and any(
                            name in dict(assignments) for assignments,_ in worlds):
                        uid=r.identity.removeprefix('frame:')
                        for world,(assignments,weight) in enumerate(worlds):
                            actual=dict(assignments).get(name,who)
                            yield from match((r.identity,name,actual),r,
                                choice=(('identity_world',uid),world,weight))
                    elif domains is not None and name in domains.get(r.identity.removeprefix('frame:'),{}):
                        uid=r.identity.removeprefix('frame:')
                        key=('identity',uid,name)
                        for actual,weight in domains[uid][name]:
                            for partial in match((r.identity,name,actual),r,choice=(key,actual,weight)):
                                # The same referent may be inherited by coordinated
                                # predicates. One latent factor owns that decision.
                                original=key
                                while True:
                                    rel=getattr(k,'role_relations',{}).get((original[1],original[2]))
                                    if not rel or rel[0]=='distinct':break
                                    original=(('identity',original[1],rel[1]) if rel[0]=='same'
                                              else ('identity',rel[1],rel[2])
                                              if rel[0]=='inherits_role'
                                              else ('identity',rel[1],'actor'))
                                    if original in partial.latent:break
                                    partial.latent[original]=actual
                                if original!=key:
                                    partial.factors[original]=partial.factors.pop(key)
                                yield partial
                    else:yield from match((r.identity,name,who),r,(2,))
    elif op=='goal':
        for g in k.goals.values():yield from match((g.identity,g.owner,g.status),g,(1,))
    elif op=='type':
        for identity,row in k.entities.items():
            for kind,p in row.types.items():
                proofs=[ev for entity,label,_,ev in k._types_log if entity==identity and label==kind]
                for ev in proofs or [row.evidence]:
                    yield from match((identity,kind),row,factor=(('type',identity,kind),p),evidence=ev)
    elif op=='identity':
        for mid,options in k.bindings.items():
            for person,p in options:
                yield from match((mid,person),k.mentions.get(mid),
                                 choice=(('mention',mid),person,p))
    elif op=='state_window' and len(args)==5:
        for r in k.states:
            if r.epistemic in FACT and r.polarity>0 and r.episode==episode:
                stop=r.end+1 if r.end is not None else max(k.now,r.start)+1
                yield from match((r.relation,r.subject,r.value,r.start,stop),r,(1,2))
    elif op=='boundary_state' and len(args)==4:
        rel,sub,value,boundary=args
        if boundary not in ('initial','final'):return
        for r in k.states:
            if r.episode!=episode or r.epistemic not in admitted:continue
            denied=r.polarity<0 or r.epistemic==Epistemic.DENIED
            if negative!=denied:continue
            history=[x for x in k.states
                     if x.episode==episode and x.relation==r.relation and
                     x.subject==r.subject and x.epistemic in FACT]
            if not history:continue
            tick=(min(x.start for x in history)
                  if boundary=='initial' else k.now)
            if not r.active(tick):continue
            yield from match((r.relation,r.subject,r.value,boundary),r,(1,2))
    elif op=='historical_state' and len(args)==4:
        for r in k.states:
            if r.epistemic not in admitted:continue
            denied=r.polarity<0 or r.epistemic==Epistemic.DENIED
            if negative!=denied:continue
            yield from match((r.relation,r.subject,r.value,r.start),r,(1,2))
    elif op=='historical_quantity' and len(args)==5:
        for q in k.quantities:
            for subject in quantity_subjects(q,q.start):
                yield from match((subject,q.dimension,q.value,q.unit,q.start),q,(0,))
    elif op=='quantity':
        for q in k.quantities:
            if q.active(t):
                for subject in quantity_subjects(q,t):
                    yield from match((subject,q.dimension,q.value,q.unit),q,(0,))
    elif op=='inventory' and len(args)==4:
        for row in getattr(k,'inventories',{}).values():
            yield from match((row.identity,row.container,row.item_kind,row.batch),row,(0,1))
    elif op=='peer' and len(args)==3:
        for r in k.events:
            group=r.roles.get('cohort',r.roles.get('actor'))
            c=k.collections.get(group)
            if not c or c.mode!='collective' or r.epistemic not in FACT:continue
            for first,p in c.members:
                for second,q in c.members:
                    if first!=second:
                        uid='frame:'+r.identity if args[0] in explicit_phase else r.identity
                        yield from match((uid,first,second),r,(1,2),
                            factor=(('pair',group,first,second),p*q),
                            evidence=tuple(r.evidence)+tuple(c.evidence))
    elif op=='member':
        for c in k.collections.values():
            for who,p in c.members:
                yield from match((c.identity,who),c,(1,),factor=(('member',c.identity,who),p))
    elif op=='perspective_peer' and len(args)==3:
        grouped=defaultdict(list)
        for row in getattr(k,'perspectives',()):
            grouped[row.group].append(row)
        for group,links in grouped.items():
            for left in links:
                for right in links:
                    if left.member==right.member or left.mode!=right.mode:continue
                    proof=tuple(dict.fromkeys((*left.evidence,*right.evidence)))
                    yield from match((group,left.member,right.member),left,(1,2),
                        factor=(('perspective',group,left.member,right.member),
                                left.confidence*right.confidence),evidence=proof)
    elif op=='path' and len(args)==5:
        for row in getattr(k,'paths',()):
            yield from match((row.event.removeprefix('frame:'),row.mover,row.place,
                              row.stage,row.index),row,(1,2))
    elif op=='path_qualifier' and len(args)==6:
        for row in getattr(k,'paths',()):
            if not row.qualifier:continue
            yield from match((row.event.removeprefix('frame:'),row.mover,row.place,
                              row.stage,row.index,row.qualifier),row,(1,2))
    elif op=='ordinal' and len(args)==4:
        for row in getattr(k,'ordinals',()):
            if row.relation!='sequence':continue
            # The constraint already records the resolved sequence member.
            # Re-expanding it through unrelated low-mass identity hypotheses
            # destroys interpretation-world correlation and can turn one rank
            # into two people during source-closure replay.
            yield from match((row.subject,row.index,row.scope,row.role),row)
    elif op=='ordinal_event' and len(args)==5:
        for row in getattr(k,'ordinals',()):
            yield from match((row.event.removeprefix('frame:'),row.role,row.index,
                              row.subject,row.scope),row)
    elif op=='numeric_delta' and len(args)==5:
        for row in k.numeric_transitions:
            yield from match((row.subject,row.dimension,row.amount,row.unit,row.operator),row,(0,))
    elif op=='boundary':
        for b in k.boundaries:yield from match((b.episode,b.kind,b.time),b)
    elif op=='temporal':
        for r in k.temporal:yield from match((r.left,r.relation,r.right),r)
    elif op in ('cause','causal_link'):
        if op=='cause':
            for r in k.events:
                if r.epistemic in FACT:
                    for parent in r.causes:yield from match((parent,r.identity),r)
        for r in k.causes.values():
            if op=='causal_link':yield from match((r.cause,r.effect,r.kind,r.direction),r)
            elif r.direction>0:yield from match((r.cause,r.effect),r)


def _join(left,right):
    common=sorted(left[0].bindings.keys() & right[0].bindings.keys())
    index=defaultdict(list)
    for row in right:index[tuple(row.bindings[x] for x in common)].append(row)
    for a in left:
        for b in index.get(tuple(a.bindings[x] for x in common),()):
            row=a.merge(b)
            if row is not None:yield row


def _aggregate(operation, values):
    if operation=='count':return len(set(values))
    if operation=='set':return tuple(dict.fromkeys(values))
    nums=[float(x) for x in values]
    if operation=='sum':return fsum(nums)
    if operation=='average':return fsum(nums)/len(nums)
    if operation=='difference':return nums[0]-fsum(nums[1:])
    if operation=='max':return max(nums)
    if operation=='min':return min(nums)
    raise ValueError('unknown aggregation')


def _soft_rows(kernel,goal,phase,signed):
    out=[]
    for row in _rows(kernel,goal,phase,signed,getattr(kernel,'identity_domains',None)):
        out.append(row)
        if len(out)>=kernel.beam*32:
            break
    return out


def _join_rows(left,right):
    return list(_join(left,right)) if left and right else []


def _frame_label_probe(kernel,evar,port,token,phase,signed,pv='?flp'):
    rules=getattr(kernel,'plural_rules',()) or ()
    def _sing(t):
        for suf,repl,m,excl in rules:
            if len(t)>=m and t.endswith(suf) and not any(t.endswith(x) for x in excl):
                return t[:-len(suf)]+repl
        return t
    probe=_soft_rows(kernel,('frame_role',evar,port,pv),phase,signed)
    want=_sing(str(token).casefold())
    keep=[]
    for row in probe:
        ident=row.bindings.get(pv)
        ent=kernel.entities.get(str(ident)) if ident else None
        if ent is None:continue
        if any(_sing(tok.casefold())==want for alias in ent.aliases for tok in str(alias).split()):
            keep.append(row)
    return keep


def _eval_frontier_soft(kernel,term,rows,phase,signed):
    """Evaluate one frame-namespace soft term three-valued on surviving rows.

    'satisfied' joins and narrows rows; 'unknown' (no evidence anywhere for
    the queried predicate/phase/port) and 'violated' (evidence exists but is
    incompatible with every surviving row) both keep rows for ranking, with
    violated ranking below unknown by consumers.
    """
    kind=term[1]
    if kind in ('frame_op','frame_phase'):
        evar,csv=term[2],str(term[3])
        goal_name='frame' if kind=='frame_op' else 'phase'
        probe=[]
        for name in csv.split(','):
            if name:
                probe.extend(_soft_rows(kernel,(goal_name,evar,name),phase,signed))
        if not probe:return rows,'unknown'
        joined=_join_rows(rows,probe)
        if not joined:return rows,'violated'
        return joined,'satisfied'
    if kind=='frame_role':
        evar,port,val=term[2],term[3],term[4]
        group=_soft_rows(kernel,('frame_role',evar,port,val),phase,signed)
        if not group:
            probe=_soft_rows(kernel,('frame_role',evar,port,'?softprobe_cov'),phase,signed)
            status='unknown'
            if probe and _join_rows(rows,probe):status='violated'
            return rows,status
        joined=_join_rows(rows,group)
        if not joined:return rows,'violated'
        return joined,'satisfied'
    if kind=='frame_label':
        evar,port,token=term[2],term[3],term[4]
        probe=_frame_label_probe(kernel,evar,port,token,phase,signed)
        if not probe:
            group=_soft_rows(kernel,('frame_role',evar,port,'?softprobe_cov'),phase,signed)
            status='unknown'
            if group and _join_rows(rows,group):status='violated'
            return rows,status
        joined=_join_rows(rows,probe)
        if not joined:return rows,'violated'
        return joined,'satisfied'
    raise ValueError('not a frontier soft kind: '+str(kind))


def coverage_by_value(kernel,soft_terms,row):
    """Exact three-valued soft coverage for one specific surviving result row.

    frame_op/frame_phase are probed with the variable event var and joined
    against the row, so a known-but-different operator/phase on this row's
    frame is 'violated' (never flattened to 'unknown' by concrete probing).
    frame_role/frame_label substitute the row's concrete frame id.
    """
    b=dict(row.bindings)
    single=_Row(dict(b),{},{},tuple(getattr(row,'evidence',()) or ()))
    out=[]
    for term in soft_terms:
        if term[1] in ('frame_op','frame_phase'):
            bound=tuple(term)
        else:
            bound=tuple(b[x] if (i>=2 and isinstance(x,str) and x.startswith('?')
                                 and x in b) else x
                        for i,x in enumerate(term))
        eff_phase={t[2] for t in soft_terms if len(t)>2 and isinstance(t[2],str)}
        eff_phase.update(v for v in b.values() if isinstance(v,str))
        eff_phase.update(k for k in b if isinstance(k,str))
        _,status=_eval_frontier_soft(kernel,bound,[single],eff_phase,set())
        out.append((term,status))
    return tuple(out)


def obligations_covered(coverage,required_terms):
    """True iff required_terms is non-empty and every required term is satisfied."""
    req=tuple(required_terms)
    if not req:return False
    cov={t:s for t,s in (coverage or ())}
    return all(cov.get(t)=='satisfied' for t in req)


def execute(kernel,plan,partial=False):
    """All joins operate on a single episode. Incompatible readings never coalesce.

    With ``partial=True``, the plan's soft terms are evaluated
    three-valued after the hard join: no matching rows = 'unknown'
    (penalty only, bindings untouched), rows incompatible with the
    surviving bindings = 'violated' (contradiction, rows kept for
    ranking), compatible rows = 'satisfied' (join applied).  Every
    result carries the per-term coverage record.  Hard terms are
    never relaxed in either mode."""
    if isinstance(plan,dict):
        plan=QueryPlan(tuple(plan.get('select',())),tuple(tuple(x) for x in plan.get('constraints',())),
                       plan.get('aggregation'),plan.get('answer_shape','scalar'),plan.get('max_assignments',65536),
                       tuple(tuple(x) for x in plan.get('soft',())))
    if not isinstance(plan,QueryPlan) or not plan.constraints:return ()
    if not isinstance(plan.max_assignments,int) or plan.max_assignments<1:return ()
    if plan.aggregation and (not isinstance(plan.aggregation,(tuple,list)) or
            plan.aggregation[0] not in ('occurrences','count','set','sum','average','difference','min','max')):return ()
    names=set()
    for goal in plan.constraints:
        if not isinstance(goal,(tuple,list)) or not goal:return ()
        if goal[0]=='not':
            if len(goal)!=2 or not isinstance(goal[1],(tuple,list)) or not goal[1]:return ()
            goal=goal[1]
        if any(isinstance(x,(tuple,list,dict,set)) for x in goal):return ()
        for token in goal[1:]:
            if _variable(token):
                if len(token)==1:return ()
                names.add(token)
    for _term in getattr(plan,'soft',()):
        if (not isinstance(_term,(tuple,list))
                or _term[0]!='soft'
                or (_term[1] in ('role','state','label_role',
                                 'frame_role','frame_label') and len(_term)!=5)
                or (_term[1] in ('op','scalar','frame_op','frame_phase') and len(_term)!=4)
                or _term[1] not in ('role','state','label_role','op','scalar',
                                    'frame_role','frame_label','frame_op','frame_phase')
                or any(isinstance(x,(tuple,list,dict,set)) for x in _term)):
            return ()
    if partial:
        for _term in getattr(plan,'soft',()):
            for _tok in _term[1:]:
                if _variable(_tok) and len(_tok)>1:names.add(_tok)
    if any(_variable(x) and x not in names for x in plan.select):return ()
    incomplete=(QueryResult(None,'incomplete',0.,truncated=True),)
    def materialize(iterator):
        # Certain facts never consume the ambiguity budget.
        rows=[];uncertain=0
        for row in iterator:
            if row.latent:
                uncertain+=1
                if uncertain>plan.max_assignments:return None
            rows.append(row)
        return rows
    phase={c[1] for c in plan.constraints if len(c)==3 and c[0]=='phase'}
    signed={c[1][1] for c in plan.constraints if len(c)==2 and c[0]=='not' and
            len(c[1])==3 and c[1][0] in ('event','frame')}
    parts=[]
    equations=[]
    for constraint in plan.constraints:
        if constraint[0]=='compute':
            if len(constraint)!=5 or constraint[1] not in ('plus','minus','distance','greater','lower','le','ge','equal','unequal'):return ()
            equations.append(constraint)
            continue
        # Retrieval and consequence execution must consume the same
        # occurrence-local identity marginals.  Falling back to the mention's
        # coarse global prior here silently discarded discourse evidence and
        # made a reconstructed subject revert from 2:1 to 1:1 at query time.
        group=materialize(_rows(kernel,constraint,phase,signed,
                                getattr(kernel,'identity_domains',None)))
        if group is None:return incomplete
        if not group:return ()
        parts.append(group)
    # Order is selected by cardinality, then connectivity, never by answer probability.
    if not parts:return ()
    parts.sort(key=len)
    rows=parts.pop(0)
    while parts:
        keys=rows[0].bindings.keys()
        i=next((n for n,p in enumerate(parts) if keys & p[0].bindings.keys()),0)
        rows=materialize(_join(rows,parts.pop(i)))
        if rows is None:return incomplete
        if not rows:return ()
    soft_coverage=()
    if partial and getattr(plan,'soft',()):
        _cov=[]
        for _soft_index,_term in enumerate(plan.soft):
            if _term[1] in ('frame_op','frame_phase','frame_role','frame_label'):
                _res,_status=_eval_frontier_soft(kernel,_term,rows,phase,signed)
                _cov.append((_term,_status))
                if _status=='satisfied':
                    rows=_res
                    if not rows:return ()
                continue
            if _term[1] in ('op','scalar'):
                # Structural/scalar demotion: ('soft','op',evar,ops_csv)
                # accepts any declared-equivalent operator present in
                # the claims; ('soft','scalar',evar,amount) checks the
                # bound event's amount against the scalar ledger.
                if _term[1]=='op':
                    _probe=[]
                    for _opname in str(_term[3]).split(','):
                        if not _opname:continue
                        _g=materialize(_rows(kernel,('event',_term[2],_opname),
                                             phase,signed,
                                             getattr(kernel,'identity_domains',None)))
                        if _g is None:return incomplete
                        _probe.extend(_g)
                else:
                    _probe=[] if True else []
                    _g=materialize(_rows(kernel,('role',_term[2],'amount','?softprobe'),
                                         phase,signed,
                                         getattr(kernel,'identity_domains',None)))
                    if _g is None:return incomplete
                    try:_want=float(_term[3])
                    except (TypeError,ValueError):_want=None
                    _probe=[_r for _r in _g
                            if kernel.scalars.get(str(_r.bindings.get('?softprobe'))) == _want] \
                        if _want is not None else []
                    if not _probe and _g:
                        _cov.append((_term,'violated'));continue
                if not _probe:
                    _cov.append((_term,'unknown'));continue
                _joined=materialize(_join(rows,_probe))
                if _joined is None:return incomplete
                if not _joined:
                    _cov.append((_term,'violated'));continue
                rows=_joined
                _cov.append((_term,'satisfied'))
                continue
            if _term[1]=='label_role':
                # Referential evidence by entity label: the role's
                # filler must bear the token among its aliases.
                # No filler rows = unknown; fillers exist but none
                # bears the token = violated; a compatible bearer
                # joins as satisfied.
                _evar,_role,_token=_term[2],_term[3],str(_term[4])
                _pv=f'?softprobe{_soft_index}'
                _rules=getattr(kernel,'plural_rules',()) or ()
                def _sing(_t):
                    for _suf,_repl,_min,_excl in _rules:
                        if len(_t)>=_min and _t.endswith(_suf) \
                                and not any(_t.endswith(x) for x in _excl):
                            return _t[:-len(_suf)]+_repl
                    return _t
                def _label_matches(_row):
                    _ident=_row.bindings.get(_pv)
                    _cands=[_ident] if _ident else []
                    # A role filler's nominal may realize the
                    # description through its possessor chain
                    # (``harmlessness of protests toward ...
                    # policy`` asks of the protests; features ridiculed
                    # of a party ask of that party): possessor and
                    # descriptor-possessor fillers on the same event
                    # carry that label evidence for the owned role.
                    _ev_id=str(_row.bindings.get(_evar,'')).removeprefix('frame:')
                    _ev=(kernel._event_index.get(_ev_id)
                         if _ev_id and hasattr(kernel,'_event_index') else None)
                    if _ev is not None:
                        for _rn,_rv in _ev.roles.items():
                            if (_rn=='possessor'
                                    or _rn==_role+'/owner'
                                    or _rn=='descriptor_possessor'
                                    or _rn.startswith('descriptor_possessor/')):
                                _cands.append(_rv)
                    for _cand in _cands:
                        _ent=kernel.entities.get(str(_cand)) if _cand else None
                        if _ent is None:continue
                        if any(_sing(_tok.casefold())==_sing(_token.casefold())
                               for _alias in _ent.aliases
                               for _tok in str(_alias).split()):
                            return True
                    return False
                _probe_roles=(_role,)
                _probe=[]
                for _pr in _probe_roles:
                    _g=materialize(_rows(
                        kernel,('role',_evar,_pr,_pv),phase,signed,
                        getattr(kernel,'identity_domains',None)))
                    if _g is None:return incomplete
                    _probe.extend(_g)
                if not _probe:
                    _cov.append((_term,'unknown'));continue
                _matched=[_r for _r in _probe if _label_matches(_r)]
                if not _matched:
                    _cov.append((_term,'violated'));continue
                _joined=materialize(_join(rows,_matched))
                if _joined is None:return incomplete
                if not _joined:
                    _cov.append((_term,'violated'));continue
                rows=_joined
                _cov.append((_term,'satisfied'))
                continue
            _goal=tuple(_term[1:])
            _group=materialize(_rows(kernel,_goal,phase,signed,
                                     getattr(kernel,'identity_domains',None)))
            if _group is None:return incomplete
            if not _group:
                # Distinguish contradicted from unknown: evidence for
                # the same subject/event with a *different* value is a
                # contradiction; no evidence at all is merely unknown.
                _probe_goal=((_goal[0],_goal[1],_goal[2],'?softprobe')
                             if _goal[0]=='state' else
                             (_goal[0],_goal[1],_goal[2],'?softprobe'))
                _probe=materialize(_rows(kernel,_probe_goal,phase,signed,
                                         getattr(kernel,'identity_domains',None)))
                _status='unknown'
                if _probe:
                    _joined_probe=materialize(_join(rows,_probe))
                    if _joined_probe:
                        _status='violated'
                _cov.append((_term,_status));continue
            _joined=materialize(_join(rows,_group))
            if _joined is None:return incomplete
            if not _joined:
                _cov.append((_term,'violated'));continue
            rows=_joined
            _cov.append((_term,'satisfied'))
        soft_coverage=tuple(_cov)
    # Scalar expressions are evaluated only over complete assignments.
    # Every operand keeps the proof of its source join.
    while equations:
        ready=next((g for g in equations if all(not _variable(x) or x in rows[0].bindings for x in g[2:4])),None)
        if ready is None:return ()
        equations.remove(ready)
        _,op,lhs,rhs,output=ready
        accepted=[]
        for row in rows:
            env=row.bindings
            a,b=env.get(lhs,lhs),env.get(rhs,rhs)
            if op in ('equal','unequal'):
                result=(a==b)==(op=='equal')
            else:
                if not all(type(x) in (float,int) for x in (a,b)):continue
                if op=='plus':result=a+b
                if op=='minus':result=a-b
                if op=='distance':result=abs(a-b)
                if op=='greater':result=a>b
                if op=='lower':result=a<b
                if op=='le':result=a<=b
                if op=='ge':result=a>=b
            if _variable(output) and output not in env:env[output]=result
            elif env.get(output,output)!=result:continue
            accepted.append(row)
        rows=accepted
        if not rows:return ()
    if any(_variable(x) and x not in rows[0].bindings for x in plan.select):return ()
    grouped=defaultdict(list)
    if plan.aggregation:
        op,*fields=plan.aggregation
        key=fields[0] if fields else plan.select[0] if plan.select else None
        if key not in rows[0].bindings:return ()
        # Aggregate each consistent assignment independently. Never count a union
        # of mutually exclusive worlds as a single factual quantity.
        alternatives=defaultdict(set)
        for r in rows:
            for k,v in r.latent.items():alternatives[k].add(v)
        if prod(len(v) for v in alternatives.values())>plan.max_assignments:return incomplete
        def partitions(current, pending):
            if not pending:yield current;return
            k,*rest=pending
            for v in sorted(alternatives[k],key=str):
                part=[r for r in current if r.latent.get(k,v)==v]
                if part:yield from partitions(part,rest)
        for bucket in partitions(rows,[k for k,v in alternatives.items() if len(v)>1]):
            worlds={};factors={};proof=[];seen=set();values=[]
            for r in bucket:
                marker=tuple(sorted(r.bindings.items()))
                if marker not in seen:
                    values.append(r.bindings[key]);seen.add(marker)
                worlds.update(r.latent)
                for factor,weight in r.factors.items():
                    factors[factor]=min(factors.get(factor,1.),weight)
                proof.extend(r.evidence)
            if op=='occurrences':
                from .cardinality import frequency
                val=frequency(values,kernel._event_index,getattr(kernel,'scalars',{}))
                if val is None:return ()
                grouped[val].append(_Row({},worlds,factors,tuple(dict.fromkeys(proof)),
                                          any(r.disputed for r in bucket)))
                continue
            try:val=_aggregate(op,values)
            except (TypeError,ValueError,OverflowError):return ()
            grouped[val].append(_Row({},worlds,factors,tuple(dict.fromkeys(proof)),
                                     any(r.disputed for r in bucket)))
    else:
        for row in rows:
            values=tuple(row.bindings.get(x,x) for x in plan.select)
            val=values[0] if len(values)==1 else values
            grouped[val].append(row)
    def conditional_factors(row):
        """Identity choices named by the query are conditions, not answers.

        A discourse mention can retain several live referents.  When a query
        explicitly restricts an event role to one of them (``the rabbit`` in
        ``what did they believe the rabbit wanted?``), the probability of
        that referent is part of the query condition.  It must not be counted
        again as missing answer mass.  Other uncertainty -- the construction,
        predicate, open answer role, and unmentioned identities -- remains in
        the result probability.
        """
        # In a polar question every constant is part of the proposition being
        # tested.  Conditioning is appropriate only when another port is
        # genuinely being selected.
        if '?answer' not in plan.select:return set()
        excluded=set()
        for goal in plan.constraints:
            if (goal[0] not in ('role','participant','frame_role') or
                    len(goal)!=4 or _variable(goal[3])):
                continue
            event=row.bindings.get(goal[1],goal[1])
            if _variable(event):continue
            uid=str(event).removeprefix('frame:')
            excluded.add(('identity',uid,goal[2]))
        return excluded

    def row_mass(row):
        excluded=conditional_factors(row)
        return prod(weight for factor,weight in row.factors.items()
                    if factor not in excluded)

    out=[]
    for value,group in grouped.items():
        masses={}
        for r in group:
            interpretation=frozenset(r.latent.items())
            masses[interpretation]=max(masses.get(interpretation,0.),row_mass(r))
        mass=fsum(masses.values())
        proofs=tuple(dict.fromkeys(tuple(sorted(r.evidence,key=lambda e:(e.source,e.channel,repr(e.detail))))
                                   for r in group))
        chosen=max(group,key=row_mass)
        status='disputed' if all(r.disputed for r in group) else 'supported'
        out.append((mass,value,tuple(sorted(chosen.bindings.items())),proofs,status))
    total=fsum(x[0] for x in out)
    if not total:return ()
    # A named participant conditions a *joint* identity world, but the
    # relative masses of compatible joint assignments must survive (the
    # actor can identify the world while its object is still uncertain).
    joint_condition=(any(any(isinstance(key,tuple) and
                             key[:1]==('identity_world',)
                             for key in row.latent) for row in rows) and
                     any(goal[0] in ('role','participant','frame_role') and
                         len(goal)==4 and not _variable(goal[3])
                         for goal in plan.constraints))
    denominator=total if joint_condition else max(1.,total)
    return tuple(QueryResult(value,status,mass/denominator,env,
                            tuple(dict.fromkeys(e for p in proofs for e in p)),proofs,
                            coverage=soft_coverage)
                 for mass,value,env,proofs,status in sorted(out,key=lambda x:-x[0]))
