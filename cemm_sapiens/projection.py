"""Construct queries over shared episodes. No passage text is searched for answers."""
from __future__ import annotations
from collections import defaultdict
from dataclasses import dataclass, replace
from math import log,exp,fsum

from .inference import Answer,normalize
from .scene import events,unique
from .construction import Part
from .world import freeze


@dataclass(frozen=True)
class Candidate:
    value: str | None
    score: float
    proof: tuple
    program: tuple
    role: str
    kind: str
    event: str=''


class Queries:
    def __init__(self,agent,world,question):
        self.engine=agent._integration[agent.context]
        self.operator_aliases=agent.nucleus.operator_aliases()
        self.l=self.engine.lex
        self.keys=agent.memory.key
        self.w=world
        self.scope=()
        self.truth=agent.memory.truth
        self.r=self.l.roles
        self.correct=self.engine.adjustments
        self.row=()
        self.boundary=None
        self.unbound=set()
        self.frames=[]
        chunks=list(self.l.chunks(question))
        if len(chunks)!=1:
            return
        row=chunks[0]
        self.row=row
        report=next((i for i,t in enumerate(row) if i and t.has('report','say','attribution','speaker')
                     and not any(w.has('goal_link') for w in row[i+1:])
                     and i+1<len(row) and not (t.has('naming','rename','confirm') and row[i+1].has(
                         'drop','definite','indefinite','number'))),None)
        if report:
            speakers=[x for t in row[:report] for x in world.names.get(t.form,())]
            if len(speakers)!=1:
                return
            self.scope=('report',speakers[0])
            rest=row[report+1:]
            row=(row[0],*rest)
        self.rows,self.denied=world.view(self.keys,self.scope)
        self.graph=events(self.rows)
        self.tail=[]
        split=next((i for i,t in enumerate(row) if i and t.has('before','after') and i+1<len(row)),None)
        if split:
            self.tail=row[split+1:]
            side=row[split]
            row=row[:split]
            tail=self.l.parse(self.tail)
            chosen=tail[0] if tail else None
            indices=[v.time for e in self.graph.values() for op,v in e.get('op',())
                     if chosen and self.similarity(op,chosen.head.form)>.7
                     and self.alignment(chosen,e) is not None]
            if not indices:
                self.blocked=True
                return
            self.boundary=min(indices)-1 if side.has('before') else max(indices)
            self.rows,self.denied=world.view(self.keys,self.scope,self.boundary)
            self.graph=events(self.rows)
        self.frames=self.l.parse(row,question=True)

    def similarity(self,left,right):
        """Compare operator concepts after graded lexeme grounding."""
        a=getattr(left,'form',left); b=getattr(right,'form',right)
        a=self.operator_aliases.get(a,a); b=self.operator_aliases.get(b,b)
        return self.l.similarity(a,b)

    def name(self,x):
        if x in self.w.references:
            self.unbound.add(x)
            return None
        return self.w.labels.get(x,x)

    def match(self,p,x):
        w=self.w
        t=p.word
        if x in w.references:
            return 0.
        label=self.name(x)
        if t.has('person_ref','object_ref','plural_ref','location_ref'):
            options=self.engine.choices(w,p,'subject' if t.has('person_ref') else 'object')
            return self.engine.focus.rank(options).get(x,0.)
        if t.has('placeholder','wildcard') and p.mods:
            strength=1.
        else:
            strength=(1. if x in w.names.get(p.name,()) else self.l.matches(p.name,label))
        if not strength:
            return 0.
        for mod in p.mods:
            relation='color' if mod.has('color') else 'number' if mod.has('number') else 'attribute'
            if (self.r[relation],x,mod.form) not in self.rows:
                return 0.
        if p.owner and p.owner.genitive and not any(
                (self.r['owner'],x,y) in self.rows for y in w.names.get(p.owner.form,())):
            return 0.
        return strength

    def candidates_for(self,p):
        return [(x,score) for x in self.w.labels if (score:=self.match(p,x))>0]

    def wrap(self,expr):
        if self.boundary is not None:
            expr=('t',str(self.boundary-self.w.now),expr)
        return ('@',*self.scope,expr) if self.scope else expr

    def proposal(self,value,score,proof,program,role,kind,event=''):
        name=self.name(value)
        if not name:
            return
        # Realize a distinguishing stored property when several identities
        # share the same head noun. This is identity-preserving generation,
        # not an answer-time guess (black bike vs blue bike).
        peers=self.w.names.get(name,())
        if value in self.w.labels and len(peers)>1 and ' ' not in name:
            for relation in (self.r['color'],self.r['attribute']):
                props=[a[2] for a in self.rows if len(a)==3 and a[:2]==(relation,value)]
                if len(props)==1 and not any((relation,other,props[0]) in self.rows
                                             for other in peers if other!=value):
                    name=f'{props[0]} {name}'
                    break
        # A name may have been learned after the referenced event.
        for atom,trace in self.rows.items():
            if (len(atom)==3 and atom[:2]==(self.r['name'],value) and
                    self.w.labels.get(atom[2],atom[2])==name):
                proof=(*proof,*trace.support)
        for weights in self.correct.values():
            score+=weights.get((kind,role),0.)
        yield Candidate(name,score,unique(proof),self.wrap(program),role,kind,event)

    def states(self,q):
        ask=q.request
        head=q.head
        anchors=list(q.roles)
        if q.qualifier:
            anchors.append(('qualifier',Part(self.l.word(q.qualifier))))
        if not anchors:
            return
        # Copular attribute questions invert a stored entity property:
        # "What was blue?" -> color(?entity, blue). The requested object is
        # not an entity named "blue".
        if (head.has('cop') and ask in ('object','person') and len(anchors)==1):
            _,part=anchors[0]
            property_name=('color' if part.word.has('color') else
                           'attribute' if part.word.has('attribute') else None)
            if property_name and property_name in self.r:
                relation=self.r[property_name]
                for atom,trace in self.rows.items():
                    if len(atom)==3 and atom[0]==relation and atom[2]==part.name:
                        program=('?','?v',(relation,'?v',part.name))
                        yield from self.proposal(atom[1],7.,trace.support,program,
                                                 property_name,ask)
                return
        relation=ask
        inverse=False
        static=head.has('cop','stable','direct_state','own_state','owner') or not head.form
        if ask=='truth' and self.state_query(q):
            # Truth and open projection consult the same snapshot.
            if len(anchors)!=2 or q.flags & {'earliest','latest'}:
                return
            if head.has('cop'):
                relation='location'
                roles=('subject','location')
            else:
                relation='owner'
                roles=('subject','target') if head.has('owner') else ('object','subject')
            if any(len(q.values(r))!=1 for r in roles):
                return
            choices=[self.candidates_for(q.values(r)[0]) for r in roles]
            if any(len(xs)!=1 for xs in choices):
                return
            item,other=(xs[0][0] for xs in choices)
            rel=self.r[relation]
            if any(a[:2]==(rel,item) and a[2] in self.w.references for a in self.rows):
                return
            expr=('?=',rel,item,other)
            for value,proof in self.w.query(expr,self.keys,self.scope,self.boundary):
                label=self.truth.get(str(int(value!=('neg' in q.flags))))
                if label:
                    yield from self.proposal(label,7.,proof,expr,relation,ask)
            return
        if head.has('own_state','owner'):
            if ask in ('person','owner'):
                relation='owner'
            elif ask=='object':
                relation='owner'
                inverse=True
        if head.has('cop') and ask in ('object','person') and any(k=='location' for k,p in anchors):
            relation='location'
            inverse=True
        if relation=='kind':
            relation='attribute'
        if relation not in self.r or not static and ask not in ('number','color','owner','name','age'):
            return
        if (static and len(anchors)==2 and len(q.values('subject'))==1
                and len(q.values('location'))==1 and relation in ('color','attribute','age')):
            # Descriptions constrain the same entity at the same time.
            for x,_ in self.candidates_for(q.values('subject')[0]):
                for y,_ in self.candidates_for(q.values('location')[0]):
                    terms=((self.r['location'],x,y),(self.r[relation],x,'?v'))
                    for env,proof in self.w.join(self.rows,terms):
                        yield from self.proposal(env['?v'],7.,proof,('?','?v',*terms),relation,ask)
            return
        if len(anchors)>1 and ask not in ('number','color','owner','name'):
            return
        for role,p in anchors:
            if role=='time' or len(anchors)>1 and role=='subject' and q.qualifier:
                continue
            matches=self.candidates_for(p)
            for x,confidence in matches:
                rel=self.r[relation]
                condition=(rel,'?v',x) if inverse else (rel,x,'?v')
                rows=self.rows
                when=None
                if 'earliest' in q.flags or self.tail and self.boundary is None:
                    ts=sorted({r.time for r in self.w.live(self.scope) if
                               r.positive and r.atom[0]==rel and
                               self.w.materialize(r).atom[2 if inverse else 1]==x})
                    if not ts:
                        continue
                    when=ts[0] if 'earliest' in q.flags else ts[-2] if len(ts)>1 else None
                    if when is None:
                        continue
                    rows=self.w.view(self.keys,self.scope,when)[0]
                for env,proof in self.w.join(rows,(condition,)):
                    v=env['?v']
                    if v==x or v in self.w.references:
                        if v in self.w.references:
                            self.unbound.add(v)
                        continue
                    if relation=='number' and len(anchors)>1:
                        subjects=[u for a,pp in anchors if a=='subject' for u,_ in self.candidates_for(pp)]
                        if subjects and not any((self.r['owner'],x,u) in rows or
                          any((x,entry) in e.get('object',()) and any(s==u for s,_ in e.get('subject',()))
                              for e in self.graph.values() for _,entry in e.get('object',())) for u in subjects):
                            continue
                    program=('?','?v',condition)
                    if when is not None:
                        program=('t',str(when-self.w.now),program)
                    extra=[]
                    for mod in p.mods:
                        extra.extend(s for a,r in rows.items() if len(a)==3 and a[1:]==(x,mod.form) for s in r.support)
                    if inverse and ask=='person' and 'person' not in self.w.traits.get(v,()):
                        continue
                    required=next((word.form for word in self.row[:3]
                                if word.form in self.l.data['categories'] and word.form!=p.name
                                and word.form not in (self.name(x),) and ask=='location'),None)
                    if not required or self.l.matches(required,self.name(v) or ''):
                        yield from self.proposal(v,5+2*confidence+len(p.mods),proof+tuple(extra),program,relation,ask)
                    # Retain nested containment as a second projection.
                    if relation=='location' and (self.r['container'],x,v) in rows:
                        for a,r in rows.items():
                            if a[:2]==(rel,v) and a[2]!=x:
                                chain=('?','?v',(self.r['container'],x,'?m'),(rel,'?m','?v'))
                                if not required or self.l.matches(required,self.name(a[2]) or ''):
                                    yield from self.proposal(a[2],4+confidence+3*bool(required),proof+r.support,chain,relation,ask)
                if (relation=='location' and 'person' not in self.w.traits.get(x,())
                        and not any(a[:2]==(rel,x) for a in rows)):
                    # Carrying an object supports an indirect location hypothesis.
                    for a,b in self.w.join(rows,((self.r['owner'],x,'?holder'),(rel,'?holder','?v'))):
                        program=('?','?v',(self.r['owner'],x,'?holder'),(rel,'?holder','?v'))
                        yield from self.proposal(a['?v'],3.5,b,program,relation,ask)

    def state_query(self,frame):
        if (frame.head.has('cop') and frame.request in ('color','attribute','age')
                and frame.values('location') and frame.values('subject')):
            return True
        if frame.head.has('own_state','owner'):
            return frame.request in ('object','person','owner','truth')
        return (frame.head.has('cop') and bool(frame.values('location'))
                and frame.request in ('object','person','truth'))

    def argument_role(self,frame,role,part,edges):
        """Canonical role for an explicit argument of this question.

        The full parser already exchanges actor and patient on marked
        passives. An agentless passive can still present its patient as
        a grammatical subject. A transfer with a relative question about
        its object can leave a lone recipient in the object position.
        """
        if frame.head.has('give','pass'):
            if ('cop' in frame.flags and role=='subject' and not frame.values('object')
                    and any(self.match(part,x) for x,_ in edges.get('object',()))):
                return 'object'
            if (role=='object' and frame.request=='object' and not frame.values('target')
                    and part.word.has('person','person_ref')):
                return 'target'
        return role

    def permits_path(self,frame,edges):
        """Distinguish an incompatible path from an incomplete one.

        Keep the direction and arguments of transfer and state transitions
        fixed. For non-directional queries, the missing argument can reside
        on a linked event. A partial match remains a hypothesis.
        """
        if self.state_query(frame) or frame.request=='name':
            return False
        state=frame.head.has('cop','own_state','owner') or not frame.head.form
        op=self.l.word(edges['op'][0][0])
        if not frame.head.has('give','pass','receive'):
            for role,p in frame.roles:
                # Distinct explicit identities, or a failed descriptive
                # constraint on the very same participant, are conflicts.
                if p.word.proper and p.name not in self.w.names and not p.word.has(
                        'person_ref','object_ref','plural_ref','location_ref','time'):
                    return False
                if p.mods and any(x in self.w.names.get(p.name,()) for x,_ in edges.get(role,())):
                    if not any(self.match(p,x) for x,_ in edges[role]):
                        return False
                if role not in ('subject','object') or not edges.get(role):
                    continue
                if not self.similarity(frame.head.form,op.form):
                    continue
                values=[x for x,_ in edges[role]]
                if (p.name in self.w.names and all(x not in self.w.references for x in values)
                        and not any(self.match(p,x) for x in values)
                        and any(self.match(p,x) for k,v in edges.items() if k!=role for x,_ in v)):
                    return False
            return True
        inverse={}
        if frame.head.has('receive') and op.has('pass','give'):
            inverse={'origin':'subject','subject':'target'}
        elif frame.head.has('pass','give') and op.has('receive'):
            inverse={'subject':'origin','target':'subject'}
        if not state and not inverse and not self.similarity(frame.head.form,op.form):
            return False
        for role,p in frame.roles:
            key=self.argument_role(frame,role,p,edges)
            key=inverse.get(key,key)
            relaxed=state and key in ('subject','object') and not op.has('cop')
            slots=(k for k in edges if k not in ('op','cause','precedes')) if relaxed else (key,)
            if not any(self.match(p,x) for k in slots for x,_ in edges.get(k,())):
                return False
        return True

    def permits_output(self,frame,op,role):
        """A transfer has two possible human participants. Use the
        direction of the question to constrain the missing one as well."""
        if frame.request!='person':
            return True
        verb=self.l.word(op)
        if frame.head.has('give','pass') and 'cop' not in frame.flags:
            donor=not frame.values('subject')
        elif frame.head.has('receive'):
            donor=bool(frame.values('subject'))
        else:
            return True
        if verb.has('give','pass'):
            return role==('subject' if donor else 'target')
        if verb.has('receive'):
            return role==('origin' if donor else 'subject')
        return True

    def alignment(self,q,edges):
        bound=[]
        missing=[]
        event_word=self.l.word(edges.get('op',(('',None),))[0][0])
        reciprocal={}
        if q.head.has('receive','acquire','take') and event_word.has('give','pass','transfer'):
            reciprocal={'origin':'subject','subject':'target'}
        elif q.head.has('give','pass','transfer') and event_word.has('receive','acquire','take'):
            reciprocal={'subject':'origin','target':'subject'}
        for role,p in q.roles:
            role=self.argument_role(q,role,p,edges)
            role=reciprocal.get(role,role)
            aliases={role}
            if not q.head.has('give','pass','receive') and role in ('location','target'):
                aliases.update(('location','target'))
            if role=='subject' and q.head.has('cop'):
                aliases.add('object')
            if role in ('subject','object'):
                aliases.update(k for k in edges if k.startswith('descriptor_'))
            weights=[]
            for k,facts in edges.items():
                if k in ('op','cause','precedes'):
                    continue
                if k not in aliases:
                    continue
                for x,row in facts:
                    sim=self.match(p,x)
                    if not sim:
                        continue
                    weights.append((sim+.5*(role==k),k,x,row))
            if weights:
                bound.append(max(weights,key=lambda a:a[0]))
            else:
                missing.append((role,p))
        if missing:
            # Modifiers can refer to the same participant via a state learned
            # elsewhere. A missing named actor or unseen object is a hard gap.
            for role,p in missing:
                if p.word.proper or role not in ('attribute','color','object') or not p.word.has('color','attribute'):
                    return
                if not any((relation,x,p.name) in self.rows for _,_,x,_ in bound
                           for relation in (self.r['color'],self.r['attribute'])):
                    return
        return bound

    def role_targets(self,q,edges,bound):
        ask=q.request
        slots=self.l.data['eligibility'].get(ask,[])
        given={k for _,k,_,_ in bound}
        if ask=='person':
            if 'cop' in q.flags and q.head.has('pass','give'):
                return ['target']
            if 'subject' in given:
                return ['target','object','origin','agent','owner']
            return ['subject','target','speaker']
        if ask=='object':
            if 'subject' in given:
                return ['object','attribute','target','instrument','purpose','possessor','location']
            if 'object' in given:
                return ['subject','instrument']
        if ask=='time':
            # Ordering adjuncts retain their relation; returning just the
            # clock entity would turn "before noon" into "noon".
            return ['time','before','after']
        return slots

    def event_rows(self,q):
        for e,edges in self.graph.items():
            ops=edges.get('op',())
            if not ops:
                continue
            op,trace=ops[0]
            if self.boundary is not None and trace.time>self.boundary:
                continue
            sim=self.similarity(q.head.form,op)
            if not sim:
                left,right=q.head.tags,self.l.word(op).tags
                reciprocal=(
                    left&{'receive','acquire','take'} and right&{'give','pass','transfer'} or
                    right&{'receive','acquire','take'} and left&{'give','pass','transfer'})
                if reciprocal:
                    sim=1.
            if not sim and q.head.has('cop') and self.l.word(op).has('cop','stable'):
                sim=.8
            if not sim and q.head.has('own_state') and self.l.word(op).has('own_state'):
                sim=.8
            if not sim and q.head.has('stable') and q.request=='location':
                sim=.45
            if not sim and q.head.tags & self.l.word(op).tags & {'travel','motion'}:
                sim=.82
            if not sim:
                # Activities are often packaged as complements of a light
                # verb: ``spent the weekend camping`` answers ``where camp?``.
                # Match the executable activity entity, not the story text.
                complements=[x for role in ('object','purpose') for x,_ in edges.get(role,())]
                if any(self.similarity(q.head.form,self.w.labels.get(x,x))>.8
                       for x in complements if x not in self.w.references):
                    sim=.82
            if not sim and q.request in ('number','owner','color','time') and not q.head.form:
                sim=.48
            if not sim:
                continue
            if q.request=='location' and q.head.has('cop','stable') and not self.l.word(op).has('stable'):
                continue
            bound=self.alignment(q,edges)
            if bound is None:
                continue
            if not bound and (not q.head.form or q.head.has('cop','own_state')):
                continue
            constraints=(('ι',e,'op',op),*(('ι',e,k,x) for _,k,x,_ in bound))
            proof=trace.support+tuple(s for _,_,_,a in bound for s in a.support)
            excluded={x for _,_,x,_ in bound}
            bonus=0.
            if 'earliest' in q.flags:
                bonus-=2*trace.time
            elif 'latest' in q.flags:
                bonus+=2*trace.time
            score=2*sim+sum(v for v,*_ in bound)+bonus+log(q.strength)
            if q.request=='truth':
                if not bound:
                    continue
                word=self.truth.get(str(int('neg' not in q.flags)))
                if word:
                    yield from self.proposal(word,score,proof,('&',*(('?=',*a) for a in constraints)),
                                             'truth',q.request,e)
                continue
            roles=self.role_targets(q,edges,bound)
            for k in roles:
                if not self.permits_output(q,op,k):
                    continue
                if k in ('subject','object') and any(x==k for _,x,_,_ in bound):
                    continue
                if k=='target' and q.request=='location' and self.l.word(op).has('pass','give'):
                    continue
                for x,row in edges.get(k,()):
                    if x in excluded or x==e:
                        continue
                    value=x
                    if k in ('before','after') and q.request=='time':
                        label=self.name(x)
                        if not label:
                            continue
                        value=f'{k} {label}'
                    if q.request=='object' and k=='object' and x not in self.w.references:
                        contents=[a[1] for a in self.rows
                                  if len(a)==3 and (a[0],a[2])==(self.r['container'],x)]
                        if len(contents)==1:
                            content=self.name(contents[0])
                            vessel=self.name(x)
                            if content and vessel:
                                value=f'{vessel} of {content}'
                    if k=='cause':
                        if x not in self.graph:
                            continue
                        prior=self.graph[x]
                        members=[self.name(y) for role in ('subject','op','object','attribute','location')
                                 for y,_ in prior.get(role,())]
                        if not members or None in members:
                            continue
                        value=' '.join(members)
                    if q.qualifier and q.request not in ('color','owner','number'):
                        label=self.name(value)
                        if not label or not self.l.matches(q.qualifier,label):
                            continue
                    fit=float(k==roles[0])
                    if q.request=='person':
                        if 'person' in self.w.traits.get(x,()):
                            fit+=.8
                        if k=='object' and 'person' not in self.w.traits.get(x,()):
                            continue
                        if k=='subject' and 'aux' not in q.flags:
                            fit+=.9
                    if q.request=='object' and k=='object':
                        fit+=.8
                    if q.request=='location' and k=='location' and q.head.has('cop'):
                        continue
                    expr=('?','?v',*constraints,('ι',e,k,'?v'))
                    yield from self.proposal(value,score+fit,proof+row.support,expr,k,q.request,e)
            # Project a property of the very participant filling a matched
            # event role. The join crosses clauses without matching text.
            if q.request in ('owner','color','number','attribute','kind'):
                rel=self.r.get(q.request)
                for k in ('object','subject','target','location'):
                    for holder,a in edges.get(k,()):
                        if q.qualifier and not self.l.matches(q.qualifier,self.name(holder) or ''):
                            continue
                        if q.request=='owner' and not q.qualifier and not any(
                                holder==x for _,_,x,_ in bound):
                            continue
                        for atom,t in self.rows.items():
                            if atom[:2]==(rel,holder):
                                expr=('?','?v',*constraints,('ι',e,k,'?h'),(rel,'?h','?v'))
                                yield from self.proposal(atom[2],score+1.,proof+a.support+t.support,expr,k,q.request,e)

    def competing(self,frame):
        """A secondary segmentation can be selected by a later question.
        Verify both the predicate and an independent participant first.
        """
        if not frame.head.form or frame.request in ('truth','order','reason'):
            return
        groups=defaultdict(lambda:defaultdict(list))
        for a,t in self.rows.items():
            if a[0]=='χ':
                groups[a[1]][a[2]].append((a[3],t))
        for h,edges in groups.items():
            if not edges.get('op'):
                continue
            op,tr=edges['op'][0]
            if self.similarity(op,frame.head.form)<.8:
                continue
            bound=self.alignment(frame,edges)
            if not bound:
                continue
            omitted={x for _,k,x,_ in bound}
            for k in self.role_targets(frame,edges,bound):
                if not self.permits_output(frame,op,k):
                    continue
                for x,r in edges.get(k,()):
                    if x in omitted:
                        continue
                    expr=('?','?v',('χ',h,'op',op),*(('χ',h,a,b) for _,a,b,_ in bound),
                          ('χ',h,k,'?v'))
                    yield from self.proposal(x,log(float(edges['weight'][0][0])),
                                             tr.support+r.support,expr,k,frame.request,h)

    def beneficiaries(self,frame):
        """Execute copular beneficiary questions over the creating event.

        ``Who was the play for?`` denotes the target/purpose of the event that
        introduced the play; the copula is a linguistic bridge, not a second
        world event.
        """
        if (frame.request!='person' or not frame.head.has('cop') or
                not any(t.role()=='purpose' for t in self.row)):
            return
        anchors=[p for role,p in frame.roles if role in ('subject','object')]
        if len(anchors)!=1:
            return
        anchor=anchors[0]
        for event,edges in self.graph.items():
            held=[(role,x,row) for role in ('object','subject') for x,row in edges.get(role,())
                  if self.match(anchor,x)]
            if not held:
                continue
            op,trace=edges.get('op',((None,None),))[0]
            if op is None:
                continue
            for role in ('target','purpose'):
                for value,row in edges.get(role,()):
                    if 'person' not in self.w.traits.get(value,()):
                        continue
                    expr=('?','?v',('ι',event,'op',op),
                          ('ι',event,held[0][0],held[0][1]),('ι',event,role,'?v'))
                    yield from self.proposal(value,8.,
                        (*trace.support,*held[0][2].support,*row.support),expr,role,frame.request,event)

    def causal_events(self,frame):
        """Join an asserted event to the event recorded as its cause.

        This supports questions whose setting is stated in the causal clause,
        while the requested actor/patient belongs to the resulting event.
        """
        for event,edges in self.graph.items():
            ops=edges.get('op',())
            if not ops or self.similarity(frame.head.form,ops[0][0])<.8:
                continue
            causes=[x for x,_ in edges.get('cause',()) if x in self.graph]
            for cause in causes:
                context=self.graph[cause]
                bound=[]
                for role,part in frame.roles:
                    actual=self.argument_role(frame,role,part,edges)
                    hits=[(actual,x,row) for source in (edges,context)
                          for x,row in source.get(actual,()) if self.match(part,x)]
                    if not hits:
                        break
                    bound.append(hits[0])
                else:
                    excluded={x for _,x,_ in bound}
                    roles=self.role_targets(frame,edges,[(1.,r,x,t) for r,x,t in bound])
                    for role in roles:
                        for value,row in edges.get(role,()):
                            if value in excluded or value in self.w.references:
                                continue
                            if (frame.request=='person' and not
                                    self.w.traits.get(value,frozenset()) & {'person','collective'}):
                                continue
                            op,trace=ops[0]
                            expr=('?','?v',('ι',event,'op',op),('ι',event,'cause',cause),
                                  *(('ι',cause,r,x) for r,x,_ in bound),('ι',event,role,'?v'))
                            proof=(*trace.support,*row.support,
                                   *(s for _,_,t in bound for s in t.support))
                            yield from self.proposal(value,9.,proof,expr,role,frame.request,event)

    def temporal_descriptors(self,frame):
        """Resolve a described time through the event that licenses it.

        ``rainy day`` is grounded by a rain event; its time role supplies the
        calendar identity. The derivational link is proposed by the lexicon
        and the shared episode supplies the proof.
        """
        if frame.request!='time':
            return
        for event,edges in self.graph.items():
            ops=edges.get('op',())
            if not ops or self.similarity(frame.head.form,ops[0][0])<.8:
                continue
            bound=self.alignment(frame,edges)
            if bound is None:
                continue
            explicit={x for _,_,x,_ in bound}
            descriptors=[(role,x,row) for role,items in edges.items()
                         if role in ('location','attribute','descriptor_location')
                         for x,row in items if x not in explicit and x not in self.w.references]
            for role,descriptor,dtrace in descriptors:
                label=self.name(descriptor)
                if not label:
                    continue
                for source,other in self.graph.items():
                    if source==event or not other.get('op') or self.similarity(
                            label,other['op'][0][0])<.8:
                        continue
                    for value,row in other.get('time',()):
                        expr=('?','?v',('ι',event,'op',ops[0][0]),
                              ('ι',event,role,descriptor),
                              ('ι',source,'op',other['op'][0][0]),('ι',source,'time','?v'))
                        proof=(*ops[0][1].support,*dtrace.support,
                               *other['op'][0][1].support,*row.support)
                        yield from self.proposal(value,24.,proof,expr,'time',frame.request,'composed')

    def ordinal_outcomes(self,frame):
        """Execute the common competition consequence: first finisher wins."""
        if frame.request!='person' or not frame.head.has('acquire','take'):
            return
        anchors=[p for _,p in frame.roles]
        competitions=[]
        for event,edges in self.graph.items():
            if any(self.match(p,x) for p in anchors for role in ('object','target','location')
                   for x,_ in edges.get(role,())):
                competitions.append((event,edges))
        if not competitions:
            return
        for event,edges in self.graph.items():
            if not any(x=='first' for x,_ in edges.get('order',())):
                continue
            for value,row in edges.get('subject',()):
                if value in self.w.references or 'person' not in self.w.traits.get(value,()):
                    continue
                op,trace=edges.get('op',((None,None),))[0]
                if op is None:
                    continue
                source,context=competitions[-1]
                expr=('?','?v',('ι',source,'op',context['op'][0][0]),
                      ('ι',event,'order','first'),('ι',event,'subject','?v'))
                proof=(*context['op'][0][1].support,*trace.support,*row.support)
                yield from self.proposal(value,12.,proof,expr,'subject',frame.request,event)

    def nested_relations(self):
        """Join two predicates sharing the entity denoted by a zero relative.

        Example: ``the item the boy washed [was] made of`` joins washed.object
        to made.subject, then projects made.possessor (the material).
        """
        if not self.frames:
            return
        from .composition import _predicate_tokens,_main_predicate
        predicates=_predicate_tokens(self)
        main_item=_main_predicate(self,predicates)
        if main_item is None or len(predicates)<2:
            return
        main_index,main=main_item
        secondary=next((word for index,word in predicates if index!=main_index),None)
        if secondary is None:
            return
        request=self.frames[0].request
        output={'object':('possessor','object','attribute','instrument'),
                'person':('subject','target','agent'),
                'location':('location','target'),
                'time':('time','before','after')}.get(request,())
        if not output:
            return
        anchors=[x for t in self.row for x in self.w.names.get(t.form,())]
        for event,edges in self.graph.items():
            if not edges.get('op') or self.similarity(main.form,edges['op'][0][0])<.8:
                continue
            main_parts={x for role,items in edges.items()
                        if role not in ('op','cause','precedes') for x,_ in items}
            for prior,other in self.graph.items():
                if prior==event or not other.get('op') or self.similarity(
                        secondary.form,other['op'][0][0])<.8:
                    continue
                other_parts={x for role,items in other.items()
                             if role not in ('op','cause','precedes') for x,_ in items}
                shared=main_parts&other_parts
                if not shared or anchors and not any(x in other_parts for x in anchors):
                    continue
                for role in output:
                    for value,row in edges.get(role,()):
                        if value in shared or value in self.w.references:
                            continue
                        if (request=='person' and not
                                self.w.traits.get(value,frozenset()) & {'person','collective'}):
                            continue
                        expr=('?','?v',('ι',prior,'op',other['op'][0][0]),
                              ('ι',event,'op',edges['op'][0][0]),('ι',event,role,'?v'))
                        proof=(*other['op'][0][1].support,*edges['op'][0][1].support,*row.support)
                        yield from self.proposal(value,22.,proof,expr,role,request,'composed')

    def transaction_events(self,frame):
        """Compose payment amount, valuation, and acquired item identity."""
        if (frame.request!='object' or not frame.head.has('acquire','receive') or
                not frame.qualifier):
            return
        subjects=[p for role,p in frame.roles if role=='subject']
        if len(subjects)!=1:
            return
        for event,edges in self.graph.items():
            if not edges.get('op') or not self.l.word(edges['op'][0][0]).has('transfer'):
                continue
            actors=[x for x,_ in edges.get('subject',()) if self.match(subjects[0],x)]
            if len(actors)!=1:
                continue
            actor=actors[0]
            stamp=edges['op'][0][1].time
            amounts=[]
            for prior,other in self.graph.items():
                if prior==event or not other.get('op') or other['op'][0][1].time>=stamp:
                    continue
                if not any(x==actor for x,_ in other.get('subject',())):
                    continue
                for x,row in other.get('object',()):
                    label=self.name(x)
                    if label and (label.isnumeric() or label in self.l.quantities):
                        amounts.append((other['op'][0][1].time,label,prior,row))
            if not amounts:
                continue
            _,amount,amount_event,amount_trace=max(amounts)
            for valued,other in self.graph.items():
                if not other.get('op') or self.l.lemma.get(
                        other['op'][0][0],other['op'][0][0])!='cost':
                    continue
                if not any(self.name(x)==amount for x,_ in other.get('object',())):
                    continue
                for item,row in other.get('subject',()):
                    if item in self.w.references or not self.l.matches(
                            frame.qualifier,self.name(item) or ''):
                        continue
                    expr=('?','?v',('ι',amount_event,'object',amount),
                          ('ι',event,'op',edges['op'][0][0]),
                          ('ι',valued,'op',other['op'][0][0]),('ι',valued,'subject','?v'))
                    proof=(*amount_trace.support,*edges['op'][0][1].support,
                           *other['op'][0][1].support,*row.support)
                    yield from self.proposal(item,24.,proof,expr,'object',frame.request,'composed')

    def affordance_events(self,frame):
        """Execute a grounded object affordance through matching descriptors.

        A key described as ``to the gym`` supplies an opening target. When the
        discourse identifies the found key by a distinguishing tag, the join
        is key -> tag property -> described key -> target.
        """
        if frame.request!='object' or not any(
                self.l.lemma.get(t.form,t.form)=='open' for t in self.row):
            return
        find_words=[t for t in self.row if self.l.lemma.get(t.form,t.form)=='find']
        anchors=[x for t in self.row for x in self.w.names.get(t.form,())
                 if 'person' in self.w.traits.get(x,())]
        found=[]
        for event,edges in self.graph.items():
            if not edges.get('op') or (find_words and not any(
                    self.similarity(t.form,edges['op'][0][0])>.8 for t in find_words)):
                continue
            if anchors and not any(x in anchors for x,_ in edges.get('subject',())):
                continue
            found.extend((event,x,row) for x,row in edges.get('object',()) if x not in self.w.references)
        properties={self.r['color'],self.r['attribute'],self.r['number']}
        def signatures(key):
            result=[]
            for event,edges in self.graph.items():
                if not any(x==key for x,_ in edges.get('subject',())):
                    continue
                for tag,trace in edges.get('object',()):
                    for atom,row in self.rows.items():
                        if len(atom)==3 and atom[0] in properties and atom[1]==tag:
                            result.append((atom[0],atom[2],trace,row))
            return result
        for found_event,key,key_trace in found:
            selected={key}
            selected.update(x for edges in self.graph.values()
                            if any(x==found_event for x,_ in edges.get('precedes',()))
                            for x,_ in edges.get('subject',()) if x not in self.w.references)
            sig=[s for chosen in selected for s in signatures(chosen)]
            for event,edges in self.graph.items():
                targets=edges.get('descriptor_target',())
                if not targets:
                    continue
                described=[x for x,_ in edges.get('subject',()) if x not in self.w.references]
                for other in described:
                    common=[(a,b) for rel,val,a,b in sig
                            if any(rel==r and val==v for r,v,_,_ in signatures(other))]
                    if other not in selected and not common:
                        continue
                    for target,row in targets:
                        if target in self.w.references:
                            continue
                        op,trace=edges['op'][0]
                        expr=('?','?v',('ι',event,'op',op),
                              ('ι',event,'descriptor_target','?v'))
                        proof=(*key_trace.support,*trace.support,*row.support,
                               *(s for a,b in common for t in (a,b) for s in t.support))
                        yield from self.proposal(target,25.,proof,expr,
                                                 'target',frame.request,'composed')

    def results(self):
        for frame in self.frames:
            if self.state_query(frame):
                # Historical events persist for event queries.
                # They have already been folded into the keyed fluent for
                # this time and must not vote against its current value.
                if frame.request=='truth' or 'neg' not in frame.flags:
                    yield from self.states(frame)
                continue
            if frame.request=='truth':
                for event,edges in events(self.denied).items():
                    if not edges.get('op') or not frame.roles:
                        continue
                    op,row=edges['op'][0]
                    if self.similarity(op,frame.head.form)<.75:
                        continue
                    bound=self.alignment(frame,edges)
                    if not bound:
                        continue
                    label=self.truth.get(str(int('neg' in frame.flags)))
                    if label:
                        yield from self.proposal(label,6.,row.support,('?=','ι',event,'op',op),'truth','truth',event)
            if frame.request!='truth' and 'neg' in frame.flags:
                continue
            yield from self.states(frame)
            if self.unbound and frame.head.has('own_state','cop'):
                continue
            yield from self.event_rows(frame)
            yield from self.competing(frame)
            yield from self.beneficiaries(frame)
            yield from self.causal_events(frame)
            yield from self.temporal_descriptors(frame)
            yield from self.ordinal_outcomes(frame)
            yield from self.transaction_events(frame)
            yield from self.affordance_events(frame)
        from .composition import compile_plans
        yield from self.nested_relations()
        for plan in compile_plans(self):
            yield Candidate(plan.answer,plan.score,plan.proof,
                            self.wrap(('?', '?v', *plan.patterns)),
                            plan.role,plan.kind,'composed')
        weights=self.l.data.get('alignment')
        supported_predicate=any(
            self.similarity(frame.head.form,op)>.5
            for frame in self.frames if frame.head.form
            for edges in self.graph.values() for op,_ in edges.get('op',()))
        if weights and not self.unbound and supported_predicate:
            from .associations import paths,score
            for link in paths(self):
                support=score(link,weights)
                if support>0.:
                    yield from self.proposal(link.value,min(2.,support),link.proof,link.expr,
                                             link.role,link.kind,'incomplete')


def proposals(agent,text):
    for branch in agent._worlds(text):
        q=Queries(agent,branch.world,text)
        best={}
        for c in q.results():
            if c.value not in best or c.score>best[c.value].score:
                best[c.value]=c
        yield q,best,branch.score


def answer_from_world(agent,text,native):
    """Marginalize executable query programs over situation hypotheses.

    There is no answer-channel vote. Every candidate must carry a program and
    proof against one of the worlds produced during story interpretation.
    Structural composition dominates its proper-subset projections before
    probabilities are normalized inside that same world.
    """
    masses=defaultdict(float)
    routes={}
    unresolved=False
    for q,options,weight in proposals(agent,text):
        if getattr(q,'blocked',False):
            return Answer(missing=native.missing)
        if native.status!='unknown':
            options={val:c for val,c in options.items() if c.event!='incomplete'}
        unresolved|=bool(q.unbound)
        if not options:
            continue
        candidates=tuple(options.values())
        if any(x.event=='composed' for x in candidates):
            candidates=tuple(x for x in candidates if x.event=='composed')
        local=normalize([(i,x.score) for i,x in enumerate(candidates)])
        branch_mass=exp(weight)
        for index,mass in local:
            candidate=candidates[index]
            semantic=freeze(candidate.program)
            key=(candidate.value,semantic)
            masses[key]+=branch_mass*mass
            old=routes.get(key)
            if old is None or old.score<candidate.score:
                routes[key]=candidate
    if native.value is not None:
        key=(native.value,freeze(native.program))
        masses[key]+=1.
        routes[key]=Candidate(native.value,0.,native.evidence,
            native.program,'','',native.status)
    if not masses:
        if native.status=='supported' and any(str(s).startswith('~') for s in native.evidence):
            return replace(native,status='provisional')
        if unresolved and native.value is None:
            return replace(native,status='ambiguous')
        return native
    by_value=defaultdict(float)
    for (value,_),mass in masses.items(): by_value[value]+=mass
    total=fsum(by_value.values())
    alternatives=tuple(sorted(((value,mass/total) for value,mass in by_value.items()),
                              key=lambda x:(-x[1],str(x[0]))))
    best,probability=alternatives[0]
    if len(alternatives)>1 and probability<=.5:
        return Answer(None,'ambiguous',(),alternatives,missing=native.missing,
                      truncated=native.truncated)
    selected=[(key,c) for key,c in routes.items() if key[0]==best]
    key,path=max(selected,key=lambda row:masses[row[0]])
    if native.value==best and path.event in ('supported','provisional'):
        status='provisional' if any(str(s).startswith('~') for s in native.evidence) else native.status
        return replace(native,status=status,alternatives=alternatives)
    status=('hypothesis' if path.event=='incomplete' else
            'supported' if path.event=='composed' else 'projected')
    return Answer(best,status,path.proof,alternatives,path.program,
                  native.missing,truncated=native.truncated)
