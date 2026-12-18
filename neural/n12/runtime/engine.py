"""U7. One journal with disposable, source-owned projections."""
from collections import defaultdict
from dataclasses import dataclass, field
from fractions import Fraction
from itertools import groupby
import json
from nucleus.atoms import Arena, Ledger, Use, Kind
from nucleus.codes import C
from inference import Reasoning

INF=10**15

def symbol(text):
    return int.from_bytes(b'\x01'+str(text).encode(),'big')

def clone(x):
    return json.loads(json.dumps(x,allow_nan=False))

def fill(term,roles):
    if isinstance(term,dict):return {k:fill(v,roles) for k,v in term.items()}
    if isinstance(term,(list,tuple)):
        return [fill(t,roles) for t in term]
    return roles.get(term[1:]) if isinstance(term,str) and term.startswith('$') else term

def contract(required,writes,guard=None):
    return dict(required=required,writes=writes,guard=guard)

# Runtime identifiers, never surface strings. Operations describe graph rewrites.
BUILTINS={
 'give':contract(['actor','item','to'],[['$item','owner','$to']],['$item','owner','$actor']),
 'move':contract(['actor','to'],[['$actor','location','$to']]),
 'place':contract(['actor','item','to'],[['$item','location','$to']]),
 'lend':contract(['actor','item','to'],[['$item','custodian','$to']],['$item','owner','$actor']),
 'take':contract(['actor','item'],[['$item','custodian','$actor']]),
 'consume':contract(['actor','item'],[['$item','available','no']],['$item','available','yes']),
 'inform':contract(['actor','item','to'],[['$to','exposure','$item']]),
 'want':contract(['actor','item'],[['$actor','goal','$item']]),
 'drive':contract(['actor','item','to'],[['$actor','location','$to'],['$item','location','$to']],
                  ['$item','driver','$actor']),
}
# No age-based discount for ownership in this experiment. Location is a sample.
DEFAULTS={'location':1,'custodian':None,'driver':None}
REF_AXES={'owner','custodian','driver','resident','inside'}

def validate_guard(g):
    if isinstance(g,dict):
        if len(g)!=1:raise ValueError('guard')
        op,terms=next(iter(g.items()))
        if op not in ('all','any') or not isinstance(terms,list) or not terms:raise ValueError('guard')
        for term in terms:validate_guard(term)
    elif (not isinstance(g,(list,tuple)) or len(g) not in (3,4)
          or not all(type(k)==str and k for k in g[:3])
          or len(g)==4 and type(g[3])!=bool):raise ValueError('invalid signed guard')

def edge(relation,other):
    return '@'+json.dumps([relation,other],separators=(',',':'))

class Machine:
    def __init__(self, policies=None):
        self._log=[]
        self.policies={**DEFAULTS,**(policies or {})}
        if any(x is not None and (type(x)!=int or x<=0) for x in self.policies.values()):
            raise ValueError('horizon')
    @property
    def clock(self):return len(self._log)
    def record(self,n):
        if not 1<=n<=self.clock:raise IndexError(n)
        return clone(self._log[n-1])
    def _add(self,kind,source='self',**data):
        if not isinstance(source,str) or not source:raise ValueError('issuer')
        self._log.append(clone(dict(id=self.clock+1,kind=kind,source=source,**data)))
        return self.clock
    def dump(self):
        return json.dumps([2,self.policies,self._log],sort_keys=True,ensure_ascii=False)

    def skills(self,asof=None):
        """Reconstruct the active learning view, preserving local evidence coordinates."""
        from cemm_next import Synthesis
        cut=self.clock if asof is None else asof
        if type(cut)!=int or not 0<=cut<=self.clock:raise ValueError('cut')
        rows=[e for e in self._active(cut) if e['kind']=='lesson']
        result=Synthesis([clone(e['lesson']) for e in rows])
        result.source_ids=tuple(e['id'] for e in rows)
        return result

    def learn(self,method,*args,**kwargs):
        """Only explicit teaching requests can add lessons. Queries use skills()."""
        if method not in ('learn_bit_operator','learn_stream_task','teach_episode',
                          'teach_trace','teach_surface','classify','teach_unit','record'):
            raise ValueError('unknown learning operation')
        if method=='record':
            row=args[0] if args else kwargs.get('event')
            if not isinstance(row,dict) or row.get('kind') not in ('counterparty','counterparty_label'):
                raise ValueError('unknown application evidence')
        view=self.skills()
        start=len(view.events)
        getattr(view,method)(*args,**kwargs)
        new=clone(view.events[start:])
        if len(new)!=1 or not new[0].get('source'):raise ValueError('one owned lesson required')
        return self._add('lesson',new[0]['source'],lesson=new[0])
    @classmethod
    def load(cls,text):
        version,policies,log=json.loads(text)
        if version!=2 or any(e['id']!=i for i,e in enumerate(log,1)):raise ValueError('journal')
        m=cls(policies)
        m._log=log
        return m
    def entity(self,key,label,category='object',scope='local',aliases=()):
        if not key or any(x.get('key')==key for x in self._log):raise ValueError('entity id')
        return self._add('entity',key=key,label=label,category=category,scope=scope,aliases=aliases)
    def _active(self,cut):
        rows=self._log[:cut]
        revoked={x['target'] for x in rows if x['kind']=='withdraw'}
        return [r for r in rows if r['id'] not in revoked and r['kind']!='withdraw']
    def withdraw(self,n,source="self"):
        old=self.record(n)
        if source!=old['source']:raise PermissionError(n)
        if old['kind'] in ('entity','withdraw') or any(e.get('target')==n and e['kind']=='withdraw' for e in self._log):
            raise ValueError('not active or identity anchor')
        return self._add('withdraw',old['source'],target=n)
    def propose(self,op,roles,*,at,until=None,source='self',verified=None,origin=None,
                guard=None,branch=None,options=(),mode='assert',positive=True,raw='',meta=None):
        if type(at)!=int or abs(at)>=INF or (until is not None and
                (type(until)!=int or not at<until<INF)):raise ValueError('time')
        if guard is not None:validate_guard(guard)
        if not all(type(x)==str or x is None for x in roles.values()):raise ValueError('role values')
        if verified is None:verified=source=='self'
        if options:
            if len(options)>128 or any(set(r)!=set(roles) or any(x is not None and r[k]!=x for k,x in roles.items()) for r in options):
                raise ValueError('incompatible alternatives')
        if type(verified)!=bool or type(positive)!=bool:raise TypeError('evidence')
        if branch is not None and not isinstance(branch,dict):raise TypeError('branch')
        return self._add('event',source,op=op,roles=roles,at=at,until=until,verified=verified,
                         origin=origin or source,guard=guard,branch=branch or {},mode=mode,
                         positive=positive,raw=raw,meta=meta or {},options=options)
    def retain(self,text,at=0,source='document',scope='local'):
        from signals import encode
        from prose import split
        doc=self.clock+1
        return [self.propose('unit',{},at=at,source=source,verified=False,mode='reading',raw=raw,
                             meta=dict(scope=scope,tokens=encode(raw),start=start,doc=doc))
                for start,raw in split(text)]

    def correct(self,n,text,*,source):
        """Replace one complete prose document without reassigning old span IDs."""
        e=self.record(n)
        if e['source']!=source:raise PermissionError(n)
        if e.get('mode')!='reading':raise ValueError('prose only')
        doc=e['meta']['doc']
        active=[r for r in self._active(self.clock) if r.get('mode')=='reading'
                and r['meta']['doc']==doc]
        if len(active)!=1 or active[0]['id']!=n or doc!=n:
            raise ValueError('A correction requires a single-record document.')
        from prose import split
        if len(list(split(text)))!=1:raise ValueError('One replacement sentence required.')
        trial=Machine.load(self.dump())
        trial.withdraw(n,source)
        new,=trial.retain(text,e['at'],source,e['meta']['scope'])
        trial._log[-1]['meta']['supersedes']=n
        self._log=trial._log
        return new

    def fact(self,subject,axis,value,**kw):
        return self.propose('observe',dict(subject=subject,axis=axis,value=value),**kw)
    def relate(self,subject,relation,other,**kw):
        # A set-valued relation is a family of signed membership cells.
        return self.fact(subject,edge(relation,other),'yes',**kw)
    def give(self,actor,item,to,**kw):
        return self.propose('give',dict(actor=actor,item=item,to=to),**kw)
    def teach(self,op,required,writes,guard=None,scope='local'):
        if guard is not None:validate_guard(guard)
        if not all(isinstance(row,(list,tuple)) and len(row)==3 and all(type(x)==str for x in row) for row in writes):
            raise ValueError('invalid effect')
        def check(x):
            if isinstance(x,dict):
                for child in x.values():check(child)
            elif isinstance(x,(tuple,list)):
                for child in x:check(child)
            elif isinstance(x,str) and x.startswith('$') and x[1:] not in required:raise ValueError('free port')
        check([guard,writes])
        if op in BUILTINS or op=='observe' or not writes:raise ValueError('reserved or empty')
        return self._add('contract',op=op,scope=scope,spec=contract(required,writes,guard))
    def complete(self,n,**roles):
        e=self.record(n)
        if e['kind']!='event' or any(e['roles'].get(k) is not None for k in roles):
            raise ValueError('only missing roles')
        return self._add('binding',event=n,roles=roles)
    def episode(self,axis,age,same,origin,*,through):
        if type(same)!=bool or age<=0:raise ValueError('label')
        return self._add('episode',axis=axis,age=age,same=same,origin=origin,through=through)
    def view(self,at,asof=None,*,branch=None,source=None):
        if asof is None:asof=self.clock
        if type(asof)!=int or not 0<=asof<=self.clock or type(at)!=int or abs(at)>=INF:raise ValueError('cut')
        return View(self,at,asof,dict(branch or {}),source)

@dataclass
class Decision:
    event:dict
    roles:dict
    phase:str='held'
    reasons:list=field(default_factory=list)
    deps:set=field(default_factory=set)
    inputs:list=field(default_factory=list)
    writes:list=field(default_factory=list)
    ranking:object=None
    alternatives:list=field(default_factory=list)
    before:dict=field(default_factory=dict)
    witnesses:list=field(default_factory=list)
    observation:object=None
    guard_state:str='supported'
    requirements:list=field(default_factory=list)
    interpretations:list=field(default_factory=list)
    opposing:list=field(default_factory=list)
    @property
    def id(self):return self.event['id']

@dataclass
class Evidence:
    decision:Decision
    ref:object
    value:str
    sign:bool
    end:int
    @property
    def e(self):return self.decision.event
    @property
    def n(self):return self.decision.id

@dataclass(frozen=True)
class Answer:
    status:str
    value:object=None
    evidence:tuple=()
    reports:tuple=()
    last:tuple=()
    @property
    def proof(self):
        return tuple(sorted({n for w in self.evidence for n in w.decision.deps}))
    @property
    def candidates(self):return tuple(sorted({w.value for w in self.evidence if w.sign}))

class View(Reasoning):
    def __init__(self,m,at,asof,branch,source):
        self.at,self.asof,self.branch,self.source=at,asof,branch,source
        self.policies=dict(m.policies)
        active=m._active(asof)
        self.rows={r['id']:r for r in clone(active)}
        self.entities={}
        self.contracts=defaultdict(list)
        self.bindings=defaultdict(list)
        self.episodes=defaultdict(list)
        self.a=Arena()
        self.ledger=Ledger(self.a)
        self.ctx=self.a.new(Kind.CONTEXT)
        self.ids={}
        self.decisions={}
        self.history=defaultdict(list)
        self.reports=defaultdict(list)
        self._cache={}
        events=[]
        for r in self.rows.values():
            kind=r['kind']
            if kind=='entity':
                self.entities[r['key']]=r
                self.ids[r['key']]=self.a.new(Kind.ENTITY,symbol(r['key']))
            elif kind=='contract':self.contracts[r['scope'],r['op']].append(r)
            elif kind=='binding':self.bindings[r['event']].append(r)
            elif kind=='episode' and r['through']<=at:self.episodes[r['axis'],r['age']].append(r)
            elif kind=='event' and r['at']<=at and (source is None or source==r['source']):
                events.append(r)
        events.sort(key=lambda e:(e['at'],e['id']))
        for t,group in groupby(events,key=lambda e:e['at']):
            self._step(t,list(group))
        # Allocate mention hypotheses on replay, before question processing.
        # Each lexical scope is indexed independently. Never touch self.ids.
        scopes=dict.fromkeys(d.event['meta']['scope'] for d in self.decisions.values()
                             if d.observation is not None)
        if scopes:
            from reading import charts_for
            for scope in scopes:charts_for(self,scope)

    def resolve(self,label,scope='local'):
        return tuple(k for k,r in self.entities.items() if scope==r['scope'] and
                     label.casefold() in {s.casefold() for s in (r['label'],*r['aliases'])})

    def comparisons(self,subject,axis,age):
        """Endpoint comparisons, excluding inferred states and open episodes.
        Use non-overlapping origin pairs. Identical endpoints do not prove
        continuous presence. The caller controls the origin identifiers.
        """
        if age<=0:return []
        rows=defaultdict(list)
        for w in self.history.get((subject,axis),()):
            e=w.e
            if (e['verified'] and e['op']=='observe' and not e['branch'] and e['guard'] is None
                and e['at']<self.at):rows[e['at']].append(w)
        def clean(t):
            ws=rows.get(t,())
            if not ws or not all(w.sign for w in ws) or len({w.value for w in ws})!=1:return None
            return ws[0].value,{w.e['origin'] for w in ws},tuple(w.n for w in ws)
        used=set()
        result=[]
        for t in sorted(rows):
            a,b=clean(t),clean(t+age)
            if not a or not b or (a[1]|b[1]) & used:continue
            if a[1]&b[1]:continue
            used.update(a[1]|b[1])
            result.append((a[0]==b[0],a[2]+b[2]))
        return result

    def estimate(self,subject,axis,age):
        pairs=self.comparisons(subject,axis,age)
        if not pairs:return self.retention(axis,age)
        yes=sum(x for x,ids in pairs)
        return yes,len(pairs)-yes,Fraction(yes+1,len(pairs)+2)

    def retention(self,axis,age):
        # Conditional on a labelled revisit at this exact lag. No extrapolation.
        rows=defaultdict(set)
        for r in self.episodes[axis,age]:rows[r['origin']].add(r['same'])
        yes=sum(v=={True} for v in rows.values())
        no=sum(v=={False} for v in rows.values())
        return (yes,no,Fraction(yes+1,yes+no+2) if yes+no else None)

    def _step(self,t,group):
        # Observations first. All operations read the same immutable pre-state.
        ops=[]
        for e in group:
            d=Decision(e,dict(e['roles']),deps={e['id']})
            self.decisions[d.id]=d
            if any(self.branch.get(k)!=v or k not in self.branch for k,v in e['branch'].items()):
                d.reasons.append('branch')
            if e['mode']!='assert':d.reasons.append(e['mode'])
            if e['mode']=='reading' and 'branch' not in d.reasons and e['raw'] and 'doc' in e['meta']:
                # The evidence establishes that an utterance occurred. No proposition in it
                # becomes a world fact. The very same ledger checks time and recording cut.
                ev=self.a.new(Kind.EVIDENCE,d.id)
                expression=self.a.expr(self.a.symbol(C.RETAINED),self.a.occur(ev),
                    self.a.symbol(symbol(e['meta']['scope'])),self.a.value(tuple(e['meta']['tokens'])))
                d.observation=self.ledger.claim(expression,self.ctx,self.a.symbol(symbol(e['source'])),
                    ev,valid=(t,INF if e['until'] is None else e['until']),recorded=d.id)
            fills=defaultdict(set)
            for b in self.bindings[d.id]:
                d.deps.add(b['id'])
                for k,v in b['roles'].items():fills[k].add(v)
            for k,vals in fills.items():
                if len(vals)>1:d.reasons.append('ambiguous '+k)
                else:d.roles[k]=next(iter(vals))
            if e['op']=='observe' and e['guard'] is None and not e.get('options'):
                self._prepare(d,t)
                if not d.reasons:self._commit(d,t)
            else:ops.append(d)
        ready=[]
        for d in ops:
            if d.event.get('options') and not d.reasons:
                viable=[]
                possible=[]
                exclusions=set()
                for roles in d.event['options']:
                    if any(x is not None and roles[k]!=x for k,x in d.roles.items() if k in roles):
                        continue
                    alt=Decision(d.event,{**d.roles,**roles},deps=set(d.deps))
                    self._prepare(alt,t)
                    d.alternatives.append((roles,tuple(alt.reasons)))
                    d.interpretations.append(alt)
                    if alt.guard_state=='contradicted':
                        exclusions.update(alt.deps)
                    else:possible.append(alt)
                    if not alt.reasons:viable.append(alt)
                if possible:
                    d.ranking=self.rank_bindings(d,possible)
                if len(viable)==len(possible)==1:
                    chosen=viable[0]
                    chosen.deps.update(exclusions)
                    for alt in d.interpretations:
                        if alt.guard_state=='contradicted':
                            chosen.inputs.extend(alt.opposing)
                    chosen.alternatives=d.alternatives
                    chosen.interpretations=[a for a in d.interpretations if a is not chosen]
                    chosen.ranking=d.ranking
                    d=self.decisions[d.id]=chosen
                else:
                    d.guard_state=('disputed' if any(a.guard_state=='disputed' for a in possible)
                                   else 'unresolved' if possible else 'contradicted')
                    d.reasons.append('rival bindings' if len(possible)>1 else 'no executable binding')
            else:self._prepare(d,t)
            if not d.reasons:ready.append(d)
        by_address=defaultdict(list)
        for d in ready:
            if d.event['verified'] or self.source is not None:
                for s,a,v in d.writes:by_address[s,a].append((d.id,v,d.event['positive']))
        collisions={i for proposed in by_address.values() if len({(v,b) for i,v,b in proposed})>1
                    for i,v,b in proposed}
        for d in ready:
            if d.id in collisions:d.reasons.append('simultaneous write')
            else:self._commit(d,t)

    def _schema(self,e):
        if e['op'] in BUILTINS:return BUILTINS[e['op']]
        lessons=self.contracts.get((e['meta'].get('scope','local'),e['op']),())
        if lessons and all(b['spec']==lessons[0]['spec'] for b in lessons):return lessons[0]['spec']
        return None

    def _prepare(self,d,t):
        e=d.event
        name=e['op']
        spec=BUILTINS.get(name)
        if name=='observe':
            spec=contract(['subject','axis','value'],[['$subject','$axis','$value']])
        else:
            if not e['positive']:d.reasons.append('denied occurrence')
            if not e['verified'] and self.source is None:d.reasons.append('reported operation')
        if spec is None:
            lessons=self.contracts[e['meta'].get('scope','local'),name]
            if not lessons:d.reasons.append('unlearned operation');return
            if any(b['spec']!=lessons[0]['spec'] for b in lessons):d.reasons.append('conflicting contracts');return
            d.deps.update(b['id'] for b in lessons)
            spec=lessons[0]['spec']
        for k in spec['required']:
            if d.roles.get(k) in (None,''):d.reasons.append('missing '+k)
        if set(d.roles)-set(spec['required']):d.reasons.append('extra role')
        if d.reasons:return
        if name!='observe':
            for role in ('actor','item'):
                if role in d.roles and d.roles[role] not in self.ids:d.reasons.append('unbound '+role)
        if name in BUILTINS:
            if name in ('give','lend','inform') and d.roles['to'] not in self.ids:d.reasons.append('unbound target')
            if name in ('give','lend') and d.roles['actor']==d.roles['to']:d.reasons.append('self transfer')
        d.writes=fill(spec['writes'],d.roles)
        if any(len(w)!=3 or any(type(x)!=str or not x for x in w) for w in d.writes):
            d.reasons.append('open effect');return
        if len({(s,a) for s,a,v in d.writes})!=len(d.writes):d.reasons.append('duplicate target')
        for s,a,v in d.writes:
            if s not in self.ids:d.reasons.append('unbound subject')
            if a.startswith('@'):
                try:
                    r,o=json.loads(a[1:])
                    if not r or o not in self.ids:raise ValueError
                except (ValueError,TypeError):d.reasons.append('unbound relation')
            if a in ('owner','custodian') and s==v:d.reasons.append('reflexive assignment')
            if a in REF_AXES and v not in self.ids:d.reasons.append('unbound value')
        if d.reasons:return
        for condition in (fill(spec['guard'],d.roles),fill(e['guard'],d.roles)):
            if condition is None:continue
            state,used=self._test(condition,t)
            d.requirements.append((condition,state,tuple(w.n for w in used)))
            d.guard_state=self._combine('all',[d.guard_state,state])
            if state!='supported':d.reasons.append('unsatisfied '+json.dumps(condition))
            for w in used:
                d.deps.update(w.decision.deps)
                if state=='supported':d.inputs.append(w)
                if state=='contradicted':d.opposing.append(w)
        if name!='observe':
            for s,a,v in d.writes:
                prev=self._read(s,a,t)
                d.before[s,a]=(prev.status,prev.value)
            # All proposed effects, including learned senses, pass the same invariants.
            for s,a,v in d.writes:
                if a not in ('owner','custodian','location'):continue
                availability=self._read(s,'available',t)
                if availability.status=='disputed' or availability.value=='no' or any(
                        not x.sign and x.value=='yes' for x in availability.evidence):
                    d.reasons.append('availability')
                if a=='owner' and d.roles.get('actor') is not None:
                    prior=self._read(s,a,t)
                    if prior.value!=d.roles['actor'] or prior.value==v:d.reasons.append('owner mismatch')
                    elif not any(w in d.inputs for w in prior.evidence):
                        d.inputs.extend(prior.evidence)
                        d.deps.update(prior.proof)

    @staticmethod
    def _combine(op,states):
        decisive='supported' if op=='any' else 'contradicted'
        if decisive in states:return decisive
        if 'disputed' in states:return 'disputed'
        if 'unresolved' in states:return 'unresolved'
        return 'contradicted' if op=='any' else 'supported'

    def _test(self,g,t):
        if isinstance(g,dict):
            if len(g)!=1:raise ValueError('guard')
            op,children=next(iter(g.items()))
            if op not in ('all','any') or not children:raise ValueError('guard')
            results=[self._test(x,t) for x in children]
            state=self._combine(op,[s for s,_ in results])
            if (op,state) in (('any','supported'),('all','contradicted')):
                return next(x for x in results if x[0]==state)
            return state,[w for _,used in results for w in used]
        if not isinstance(g,list) or len(g) not in (3,4):raise ValueError('atom')
        s,a,v=g[:3]
        if None in (s,a,v):return 'unresolved',[]
        neg=len(g)==4 and g[3] is False
        ans=self._read(s,a,t)
        if ans.status=='disputed':return 'disputed',ans.evidence
        selected=[x for x in ans.evidence if x.value==v and x.sign!=neg]
        if selected and (neg or ans.value==v):return 'supported',selected
        against=[x for x in ans.evidence if x.value==v and x.sign==neg]
        # Only a known exclusive owner rules out a different proposed owner.
        if not neg and a=='owner' and ans.value is not None and ans.value!=v:
            against.extend(x for x in ans.evidence if x.sign)
        if against:return 'contradicted',against
        return 'unresolved',[]

    def _commit(self,d,t):
        e=d.event
        report=not e['verified'] and self.source is None
        d.phase='reported' if report else 'applied'
        issuer=self.a.symbol(symbol(e['source']))
        ev=self.a.new(Kind.EVIDENCE,d.id)
        for s,a,v in d.writes:
            duration=self.policies.get(a)
            end=e['until'] if e['until'] is not None else (INF if duration is None else t+duration)
            term=self.a.expr(self.a.symbol(C.STATE),self.ids[s],self.a.symbol(symbol(a)),
                             self.ids[v] if a in REF_AXES else self.a.value(symbol(v)))
            ref=self.ledger.claim(term,self.ctx,issuer,ev,e['positive'],(t,end),max(d.deps),derived=bool(d.inputs))
            if d.inputs:self.ledger.proof(ref,*(Use(w.ref,at=t) for w in d.inputs))
            if not self.ledger.holds(ref,t,self.asof,{},self._cache):raise AssertionError('lost transition proof')
            w=Evidence(d,ref,v,e['positive'],end)
            d.witnesses.append(w)
            (self.reports if report else self.history)[s,a].append(w)

    def _read(self,s,a,t):
        addr=(s,a)
        history=self.history.get(addr,())
        reports=self.reports.get(addr,())
        def frontier(rows):
            # Later positive states supersede earlier values. A targeted
            # denial terminates only its matching value, even after expiry.
            out=[]
            denied=set()
            stamp=lambda w:(w.e['at'],int(w.e['op']!='observe'))
            for _,bucket in groupby(reversed(rows),stamp):
                batch=list(bucket)
                out.extend(w for w in batch if w.value not in denied)
                if any(w.sign for w in batch):break
                denied.update(w.value for w in batch)
            return out
        latest=frontier(history)
        active=tuple(w for w in latest if self.ledger.holds(w.ref,t,self.asof,{},self._cache))
        issuers=defaultdict(list)
        for w in reports:issuers[w.e['source']].append(w)
        recent=tuple(w for rows in issuers.values() for w in frontier(rows) if w.e['at']<=t<w.end)
        if active:
            pos={w.value for w in active if w.sign}
            neg={w.value for w in active if not w.sign}
            value=None
            if len(pos)>1 or pos&neg:status='disputed'
            elif not pos:status='denied'
            else:
                value=next(iter(pos))
                status='supported' if any(x.sign and (x.e['at']==t or x.e['until'] is not None)
                                          for x in active) else 'projected'
                if self.branch and any(self.rows[n].get('branch') for x in active for n in x.decision.deps):
                    status='assumed'
            if self.source is not None and value is not None and any(not w.e['verified'] for w in active):
                status='attributed'
            return Answer(status,value,active,recent,tuple(latest))
        if recent:
            roots=defaultdict(set)
            for x in recent:roots[x.value,x.sign].add(x.e['origin'])
            pos={v for v,b in roots if b}
            neg={v for v,b in roots if not b}
            status='disputed' if len(pos)>1 or pos&neg else 'corroborated' if any(len(x)>1 for x in roots.values()) else 'claimed'
            return Answer(status,None,(),recent,tuple(latest))
        return Answer('stale' if latest or reports else 'unknown',last=tuple(latest or reports[-1:]))

    def ask(self,subject,axis):
        return self._read(subject,axis,self.at)

    def truth(self,s,a,v):
        x=self.ask(s,a)
        return tuple(any(w.value==v and w.sign==b for w in x.evidence) for b in (True,False))

    def state(self,key):
        return {a:self.ask(k,a) for k,a in sorted(set(self.history)|set(self.reports)) if k==key}

    def timeline(self,s,a):
        return [dict(at=w.e['at'],recorded=w.n,source=w.e['source'],value=w.value,
                     positive=w.sign,verified=w.e['verified'],deps=sorted(w.decision.deps))
                for w in sorted(self.history.get((s,a),[])+self.reports.get((s,a),[]),
                                key=lambda w:(w.e['at'],w.n))]

    def find(self,axis,value):
        return sorted(s for s,a in self.history if a==axis and self.ask(s,a).value==value and value is not None)

    def match(self,op=None,*,phase=None,**roles):
        return [d for d in self.decisions.values() if (op is None or d.event['op']==op)
                and (phase is None or d.phase==phase) and all(k in d.roles and d.roles[k]==v for k,v in roles.items())]

    def links(self,relation,subject=None,other=None):
        result=[]
        for s,a in self.history:
            if subject is not None and subject!=s:continue
            if not a.startswith('@'):continue
            r,o=json.loads(a[1:])
            if r!=relation or (other is not None and other!=o):continue
            ans=self.ask(s,a)
            if ans.value=='yes':result.append((s,o,ans.proof))
        return result

    def inverse(self,subject,axis,value):
        """Bind a requested effect back to a specific transition and same-site ports."""
        results=[]
        for x in self.history.get((subject,axis),()):
            if x.value!=value or not x.sign:continue
            d=x.decision
            e=d.event
            if e['op']=='observe':
                template=[['$subject','$axis','$value']]
            elif e['op'] in BUILTINS:template=BUILTINS[e['op']]['writes']
            else:template=self.contracts[e['meta'].get('scope','local'),e['op']][0]['spec']['writes']
            for pattern in template:
                env={}
                for k,v in zip(pattern,(subject,axis,value)):
                    if k.startswith('$'):
                        if env.setdefault(k[1:],v)!=v:break
                    elif k!=v:break
                else:
                    if any(d.roles.get(k)!=v for k,v in env.items()):continue
                    if fill(template,d.roles)!=d.writes:continue
                    if not self.ledger.holds(x.ref,e['at'],self.asof,{},self._cache):continue
                    results.append(dict(id=d.id,at=e['at'],op=e['op'],recovered=env,
                                        roles=d.roles.copy(),requires=sorted(d.deps),prior=d.before.get((subject,axis))))
        return results

    def causes(self,s,a,v):
        return [w.decision for w in self.history.get((s,a),()) if w.value==v and w.sign]

    def join(self,*patterns):
        # Same view and branch for every atom. Variables bind in either position.
        rows=[({},set())]
        for pat in patterns:
            if len(pat)!=3:raise ValueError('triple')
            out=[]
            for s,a in self.history:
                ans=self.ask(s,a)
                if ans.value is None:continue
                for env,deps in rows:
                    z=dict(env)
                    for k,v in zip(pat,(s,a,ans.value)):
                        if (z.setdefault(k,v) if k.startswith('?') else k)!=v:break
                    else:out.append((z,deps.union(ans.proof)))
            rows=out
        return rows
