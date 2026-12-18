"""Competition over one knowledge cut. Ranking is a projection, never a writer."""
from dataclasses import dataclass
from collections import defaultdict
from nucleus.competition import Competition,Candidate
from signals import encode
from fractions import Fraction

@dataclass(frozen=True)
class Inference:
    status:str
    value:object=None
    prior:object=None
    sites:tuple=()
    ranking:object=None
    reason:str=''
    lag:object=None
    origins:int=0
    estimate:object=None

class Reasoning(Competition):
    def proposals(self,question,scope='local',*,budget=4096):
        """Inspect the same live proposal graph used by generate()."""
        from reading import charts_for
        from frontier import Frontier
        from session import prepare
        from warrants import compile_request
        docs,charts,index=charts_for(self,scope)
        frontier=Frontier(self)
        frontier.familiarity=index
        compiled={k:compile_request(self,w,question,scope,frontier) for k,w in charts.items() if w}
        return prepare(self,docs,scope,question,charts,compiled,frontier,budget,True)

    def _surface(self,key):
        return self.entities.get(key,{}).get('label',str(key))

    def _tokens(self,d):
        # A coordinated source must not lend the adjacent clause's sign or actor.
        meta=d.event['meta']
        if d.event['mode']=='reading':return tuple(meta['tokens'])
        text=' '.join(meta.get('words',())) or d.event['raw']
        if not text:text=' '.join([d.event['op']]+[self._surface(v) for v in d.roles.values() if v])
        return encode(text)

    def rank(self,question,candidates,*,sites=None,conditioned=True,observations=None):
        # All provenance comes from this live branch and knowledge cut.
        selected=set(sites) if sites is not None else {i for c in candidates for i in c.sites}
        rows={}
        for i in sorted(selected):
            d=self.decisions[i]
            if 'branch' in d.reasons:raise ValueError('inactive branch')
            rows[i]=self._tokens(d)
        if observations is not None:
            from nucleus.validation import validate_support
            checked=set()
            for c in candidates:
                e=c.binding
                pair=(c.sites,e.claims)
                if pair not in checked:
                    if not validate_support(self,*pair):raise ValueError('invalid support')
                    checked.add(pair)
                row=self.rows[c.sites[0]]
                a=row['meta']['start']
                if not a<=e.start<e.end<=a+len(row['raw']):raise ValueError('invalid endpoint')
        return self.compete(rows,encode(question),candidates,conditioned=conditioned,observations=observations)

    def generate(self,question,scope='local',*,audit=False,since=None,exact=False):
        from reading import generate
        return generate(self,question,scope,audit,since=since,exact=exact)

    def in_window(self,t,since=None,exact=False):
        """Occurrence times are distinct from the lifetime of a consequence."""
        return t==self.at if exact else (since is None or since<t) and t<=self.at

    def choices(self,question,options,scope='local',*,since=None,exact=False):
        """Offered alternatives without typed constraints are suggestions only."""
        sites=[i for i,d in self.decisions.items() if 'branch' not in d.reasons and
               self.in_window(d.event['at'],since,exact) and
               d.event['meta'].get('purpose')!='training' and
               (d.event['mode']=='reading' or (d.phase=='applied' and d.event['positive'] and
                not self._assumed(d))) and d.event['meta'].get('scope','local')==scope]
        return self.rank(question,[Candidate(i,encode(x)) for i,x in enumerate(options)],sites=sites,conditioned=False)

    def select_role(self,question,alternatives,op,slot,**bindings):
        """Intervene on the requested operation before offering any answer."""
        result=self.inquire(question,op,slot,**bindings)
        options=[encode(o) for o in alternatives]
        matches=tuple(i for i,o in enumerate(options) if any(encode(self._surface(k))==o for k in result.value))
        # A unique compatible role has priority over a lexical answer. If
        # several are valid, report the ambiguity without discarding evidence.
        return matches,result

    def rank_bindings(self,d,viable):
        # Rank alternatives without making an identity decision on surface preference.
        # Use only previously applied participant contexts, never guessed targets.
        open_roles=[k for k in d.roles if len({alt.roles[k] for alt in viable})>1]
        variants=[tuple(alt.roles[k] for k in open_roles) for alt in viable]
        refs={x for row in variants for x in row}
        context=[n for n,p in self.decisions.items() if p.phase=='applied'
                 and refs.intersection(p.roles.values()) and p.event['at']<=d.event['at']]
        query=d.event['raw'] or ' '.join(str(x) for x in d.roles.values() if x)
        candidates=[]
        for alt,keys in zip(viable,variants):
            if any(c.key==keys for c in candidates):continue
            words=' '.join(self._surface(k) for k in keys)
            # Empirical role support counts distinct prior source origins.
            roots={self.decisions[i].event['origin'] for i in context
                   if self.decisions[i].event['op']==d.event['op'] and
                   all(self.decisions[i].roles.get(k)==alt.roles[k] for k in open_roles)}
            candidates.append(Candidate(keys,encode(words),(),1+len(roots)))
        return self.rank(query,candidates,sites=context)

    def pending_value(self,subject,axis):
        """Read an open, ranked identity slot without promoting it to a state."""
        for d in reversed(tuple(self.decisions.values())):
            if (d.event['op']!='observe' or d.reasons!=['rival bindings'] or
                not d.event['positive'] or not d.ranking or
                (d.roles.get('subject'),d.roles.get('axis'))!=(subject,axis) or
                d.roles.get('value') is not None):continue
            return d
        return None

    def inquire(self,question,op,slot,*,sign=True,scope='local',since=None,exact=False,**bindings):
        """Retrieve a missing role. Each candidate must belong to one matching occurrence."""
        # A taught synonym must reach the same relation as a native form.
        sought=self._schema({'op':op,'meta':{'scope':scope}})
        matches=[d for d in self.match(**bindings) if d.event['op']==op or
                 (sought and self._schema(d.event)==sought)]
        groups=defaultdict(list)
        denied=[]
        for d in matches:
            e=d.event
            if (e['meta'].get('scope',scope)!=scope or e['meta'].get('purpose')=='training'
                    or not self.in_window(e['at'],since,exact)):continue
            if (e['mode']!='assert' or 'branch' in d.reasons
                    or not d.roles.get(slot) or (e['guard'] and d.phase!='applied')):continue
            if e['positive']!=sign:
                if sign and e['verified'] and not e['guard']:denied.append(d)
                continue
            if d.phase!='applied' and any(x not in ('reported operation','denied occurrence')
                                         and not x.startswith(('unsatisfied ','owner mismatch')) for x in d.reasons):continue
            groups[d.roles[slot]].append(d)
        certain={k:[d for d in ds if d.phase=='applied'] for k,ds in groups.items()
                 if any(d.phase=='applied' for d in ds)}
        pool=certain or groups
        if denied and (not pool or any(d.roles[slot] in pool and any(
                p.event['at']==d.event['at'] and p.roles==d.roles for p in pool[d.roles[slot]]) for d in denied)):
            return Inference('clarify',(),sites=tuple(d.id for d in denied),reason='denied occurrence')
        candidates=[Candidate(k,encode(self._surface(k)),tuple(d.id for d in ds),
                              1+len({d.event['origin'] for d in ds})) for k,ds in pool.items()]
        order=self.rank(question,candidates)
        status='supported' if certain else 'claimed' if pool else 'unknown'
        ids=tuple(sorted({d.id for ds in pool.values() for d in ds}))
        if certain and any(self._assumed(d) for ds in certain.values() for d in ds):status='assumed'
        if self.source and pool:status='attributed'
        return Inference(status,tuple(pool),sites=ids,ranking=order)

    def _assumed(self,d):
        return any(self.rows[n].get('branch') for n in d.deps)

    def change(self,s,a,question='',*,since=None,exact=False,target=None):
        """Whether an entity changed along an axis. Old training pairs never stand in for this episode."""
        if since is not None and since>self.at:raise ValueError('reversed window')
        addr=(s,a)
        def canonical(x):
            if a!='location' or x is None:return x
            scope=self.entities.get(s,{}).get('scope','local')
            refs=[k for k in self.resolve(x,scope) if self.entities[k]['category']=='place']
            if len(refs)==1:return self.entities[refs[0]]['label']
            return x.casefold().title()
        def fits(x):
            return target is None or canonical(x)==canonical(target)
        def eligible(t):
            return self.in_window(t,since,exact)
        # An unqualified question concerns the current narrative. Archived training
        # episodes are outside that narrative.
        observed=[w for w in self.history.get(addr,()) if w.e['meta'].get('purpose')!='training']
        reports=[w for w in self.reports.get(addr,()) if w.e['meta'].get('purpose')!='training']
        def outcome(code,value=None,prior=None,rows=(),**kw):
            return Inference(code,value,prior,tuple(sorted({n for d in rows for n in d.deps})),**kw)
        actions=[]
        for w in observed:
            if w.sign and w.e['op']!='observe' and eligible(w.e['at']) and fits(w.value):
                if a!='location' and w.decision.before.get(addr,(None,None))[1] in (None,w.value):
                    continue
                actions.append((w.value,w.decision))
        # Held clauses never update the ledger. A stated occurrence may still
        # answer an occurrence question when only its destination is missing.
        asserted=[]
        denied=[]
        for d in self.decisions.values():
            e=d.event
            if (e['mode']!='assert' or 'branch' in d.reasons or e['guard'] or not eligible(e['at'])
                or e['meta'].get('purpose')=='training'
                or d.phase=='applied' or e['op']=='observe'):continue
            if any(x not in ('missing to','reported operation','denied occurrence') for x in d.reasons):continue
            spec=self._schema(e)
            if not spec or spec['guard'] is not None:continue
            for subject,axis,term in spec['writes']:
                def resolve(k):return d.roles.get(k[1:]) if k.startswith('$') else k
                if (resolve(subject),resolve(axis))!=addr:continue
                dest=resolve(term)
                if not e['positive']:
                    if dest is None or fits(dest):denied.append((dest,d))
                elif fits(dest):asserted.append((dest,d))
        direct=actions+[(k,d) for k,d in asserted if d.event['verified']]
        if direct:
            dest,d=max(direct,key=lambda x:x[1].event['at'])
            opposition=[r for destination,r in denied if r.event['at']==d.event['at']
                        and (destination is None or canonical(destination)==canonical(dest))]
            if opposition:return outcome('clarify',rows=[d,*opposition],reason='conflicting occurrence')
            code='attributed' if self.source else 'assumed' if self._assumed(d) else 'event'
            return outcome(code,dest,rows=[d],reason='operation')
        denied=[d for dest,d in denied]
        if denied:
            if not asserted and not any(self._assumed(d) for d in denied):
                return outcome('denied',rows=denied,reason='denied occurrence')
            return outcome('clarify',rows=denied+[d for _,d in asserted],reason='conflicting occurrence')
        if asserted:
            dest,d=max(asserted,key=lambda x:x[1].event['at'])
            return outcome('attributed' if self.source else 'clarify',dest,rows=[d],reason='reported operation')
        # One signed frontier per observation time. No cherry-picking from disputes.
        samples=defaultdict(list)
        for w in observed:samples[w.e['at']].append(w)
        points=[]
        for t,ws in sorted(samples.items()):
            pos={canonical(w.value) for w in ws if w.sign}
            neg={canonical(w.value) for w in ws if not w.sign}
            points.append((t,next(iter(pos)) if len(pos)==1 and not pos&neg else None,ws))
        if since is not None:
            preceding=[p for p in points if p[0]<=since and any(w.end>since for w in p[2])]
            points=preceding[-1:]+[p for p in points if p[0]>since]
        recent=self.ask(s,a)
        # Only the latest report frontier may be used for a present hypothesis.
        current=[w for w in recent.reports if w in reports and eligible(w.e['at'])]
        if not points:
            return outcome('clarify' if current else 'unknown',rows=[w.decision for w in current],reason='missing start')
        t0,old,ws=points[-1]
        anchors=[w.decision for w in ws]
        ws=sorted(ws,key=lambda w:not w.sign)
        if old is None:return outcome('clarify',rows=anchors,reason='disputed anchor')
        if not exact and len(points)>1:
            for before,after in reversed(list(zip(points,points[1:]))):
                if (before[1] is not None and after[1] is not None and before[1]!=after[1]
                    and fits(after[1]) and eligible(after[0])):
                    rows=[w.decision for w in before[2]+after[2]]
                    code='attributed' if self.source else 'assumed' if any(self._assumed(d) for d in rows) else 'inferred'
                    return outcome(code,after[1],before[1],rows,reason='different endpoints',lag=after[0]-before[0])
        if exact:return outcome('clarify',prior=old,rows=anchors,reason='instant unspecified')
        current=[w for w in current if w.e['at']>t0]
        if not current:
            return outcome('clarify',prior=old,rows=anchors,reason='missing endpoint',lag=self.at-t0)
        positive={canonical(w.value) for w in current if w.sign}
        evidence=anchors+[w.decision for w in current]
        if len(positive)!=1 or any(not w.sign and canonical(w.value) in positive for w in current):
            return outcome('clarify',prior=old,rows=evidence,reason='conflicting endpoint')
        new=next(iter(positive))
        if old==new or not fits(new):
            return outcome('clarify',new,old,evidence,reason='no distinct matching endpoint')
        # Count source lineages, never repetitions. Both hypotheses reference
        # the very same underlying endpoint records used by ordinary state queries.
        unique={}
        for w in current:
            if w.sign:unique.setdefault(w.e['origin'],w)
        lag=max(w.e['at'] for w in unique.values())-t0
        stays,changes,p=self.estimate(s,a,lag)
        same=p if p is not None else Fraction(1,2)
        candidates=[Candidate(old,encode(self._surface(old)),(ws[0].n,),same),
                    Candidate(new,encode(self._surface(new)),tuple(w.n for w in unique.values()),1-same)]
        # The destination constrains retrieval. It is not additional proof
        # for either endpoint. Score the identity and axis of the request.
        # Bind the missing value separately, so a destination present in
        # the question cannot remove itself as an option in associate().
        order=self.rank(self._surface(s)+' '+a,candidates)
        # No single report or population statistic is a proof. An unverified
        # competing report cannot override an explicitly valid observation.
        favored=order.agreement and order.winner and order.winner.key==new
        guess=bool(favored and len(unique)>1 and recent.value is None and not self.source
                   and not any(self._assumed(d) for d in evidence))
        return outcome('guess' if guess else 'clarify',new,old,evidence,ranking=order,
                       reason='unverified endpoint',lag=lag,origins=len(unique),estimate=p)
