"""An isolated, replayable experiment on one unfamiliar action schema.
Only sensor returns and explicit demonstrations can enter the journal.
Labels of entities are local to one scene. Strings denote entities, bools flags.
"""
from collections import Counter
from dataclasses import dataclass,asdict
from .kernel import Nucleus, Projection, Row, Kind, T
from .dependencies import programs, contaminated

@dataclass(frozen=True)
class Scene:
    verb:str
    ports:dict
    before:tuple            # (field, owner, observed value)
    read:tuple              # (field, owner), in sensor order

    def __post_init__(self):
        object.__setattr__(self,'before',tuple(map(tuple,self.before)))
        object.__setattr__(self,'read',tuple(map(tuple,self.read)))
        if not self.ports or not self.read:raise ValueError('supply inputs and sensors')
        words=[self.verb,*self.ports,*self.ports.values()]
        for p,e,v in self.before:
            words.extend((p,e))
            if type(v)!=bool:words.append(v)
        if any(not isinstance(x,str) or not x for x in words):raise ValueError('invalid name')
        cells={(p,e) for p,e,_ in self.before}
        if len(cells)!=len(self.before) or len(set(self.read))!=len(self.read) or not set(self.read)<=cells:
            raise ValueError('sensors need distinct observed starting values')

    def bind(self,k):
        refs={}
        def ref(s):
            if s not in refs:refs[s]=k.entity(s)
            return refs[s]
        form=k.shape(self.verb,{slot:ref(who) for slot,who in self.ports.items()})
        b={k.address(p,ref(e)):k.v(v) if type(v)==bool else ref(v) for p,e,v in self.before}
        return form,b,tuple(k.address(p,ref(e)) for p,e in self.read),refs

@dataclass(frozen=True)
class Reading:
    values:tuple
    source:str

@dataclass(frozen=True)
class Prediction:
    answers:tuple
    statuses:tuple
    sources:tuple
    issues:tuple
    models:int
    family:str

def simulate(k,rules,form,b,read,trial):
    z=Projection(k,0,k.clock,{},k.world)
    z.rules=rules
    z.write_rows([Row(k.state(a,v)) for a,v in b.items()])
    choices=k.translate_shape(form,rules)
    if len(choices)!=1:return None
    meaning,proof=choices[0]
    z.decompose(trial,meaning,proof)
    z.execute_shape(trial,0,frozenset())
    result=[]
    for addr in read:
        items=z.st.get(addr,())
        if not items or z.truth(items[0].term)[0]!=T:return None
        result.append(k.args(items[0].term)[1])
    return tuple(result)

def pairs(xs):
    sizes=Counter(xs)
    return (len(xs)**2-sum(n*n for n in sizes.values()))//2

def novelty(case,prior):
    # Contrast observable settings. Never consult a sensor to rank an offer.
    def features(c):
        ports=lambda e:tuple(sorted(r for r,w in c.ports.items() if w==e))
        return Counter((p,ports(e),v) for p,e,v in c.before if type(v)==bool)
    x=features(case)
    return min((max((x-y).total(),(y-x).total()) for y in map(features,prior)),default=0)

class Learner:
    """A typed event log is the durable state. Models are derived on demand."""
    def __init__(self,events=(),*,expand=True,limit=4096):
        if expand not in (True,False,'ordered','contrast','grow'):raise ValueError('unknown rule family')
        self.events=[]
        self.expand=expand
        self.limit=limit
        self.schema=None
        self.active={}
        for entry in events:
            if 'remove' in entry:self.withdraw(entry['remove'],entry['source'])
            elif 'inspect' in entry:self.inspect(entry['inspect'],entry['before'],entry['source'])
            else:self.observe(Scene(**entry['case']),Reading(tuple(entry['values']),entry['source']))

    def check(self,scene):
        sig=scene.verb,tuple(sorted(scene.ports))
        if self.schema and self.schema!=sig:raise ValueError('separate action schema required')
        return sig

    def observe(self,scene,reading):
        sig=self.check(scene)
        if not isinstance(reading,Reading):raise TypeError('an independent observation is required')
        if not isinstance(reading.source,str) or not reading.source.strip():raise ValueError('missing source')
        b={(p,e):v for p,e,v in scene.before}
        if len(reading.values)!=len(scene.read) or any(type(b[a])!=type(v) or v=='' for a,v in zip(scene.read,reading.values)):
            raise ValueError('one typed return per sensor required')
        self.schema=sig
        event=dict(case=asdict(scene),values=tuple(reading.values),source=reading.source)
        self.events.append(event)
        self.active[len(self.events)]=event
        return len(self.events)

    def inspect(self,entry,before,source):
        """A later sensor can supply missing inputs to the very same trial."""
        if not isinstance(source,str) or not source.strip() or entry not in self.active or 'case' not in self.active[entry]:
            raise ValueError('need a source and a live original trial')
        case=Scene(**self.active[entry]['case'])
        before=tuple(map(tuple,before))
        if not before:raise ValueError('no observation')
        owners=set(case.ports.values())|{e for _,e,_ in case.before}
        for name,owner,v in before:
            if not isinstance(name,str) or not name or owner not in owners or type(v)!=bool:
                raise ValueError('expected a Boolean observation on a known participant')
        event=dict(inspect=entry,before=before,source=source)
        self.events.append(event)
        self.active[len(self.events)]=event
        return len(self.events)

    def withdraw(self,entry,source):
        if entry not in self.active or self.active[entry]['source']!=source:raise ValueError('wrong source or inactive record')
        del self.active[entry]
        self.events.append(dict(remove=entry,source=source))

    def fit(self):
        k=Nucleus(challenge=self.expand if isinstance(self.expand,str) else False)
        receipts={}
        owners={};trials={}
        for i,event in self.active.items():
            owner=event['source']
            if owner not in owners:owners[owner]=k.entity(owner)
            if 'inspect' in event:
                if event['inspect'] not in trials:continue
                trial,refs=trials[event['inspect']]
                for axis,person,v in event['before']:
                    cell=k.inspect_cell(trial,'before',k.address(axis,refs[person]),k.v(v),
                                        recorded=i,issuer=owners[owner])
                    receipts[cell]=i
                continue
            case=Scene(**event['case'])
            f,b,read,refs=case.bind(k)
            if not receipts:k.introduce(f)
            a={}
            for addr,v in zip(read,event['values']):
                if type(v)==bool:a[addr]=k.v(v)
                else:
                    if v not in refs:refs[v]=k.entity(v)
                    a[addr]=refs[v]
            trial,head,cells=k.contrast(f,b,a,issuer=owners[owner],recorded=i)
            trials[i]=trial,refs
            receipts.update(dict.fromkeys((head,*cells),i))
        def compile_models():return list(programs(k,k.knowledge_rows(0,k.clock,{}),self.limit))
        models=compile_models()
        if self.expand is True and models and all(any('no guard' in e for e in errors) for _,errors in models):
            k.challenge=True
            models=compile_models()
        return k,models,receipts

    def ask(self,scene,*,asof=None):
        if asof is not None:
            if not 0<=asof<=len(self.events):raise ValueError('unknown journal time')
            return Learner(self.events[:asof],expand=self.expand,limit=self.limit).ask(scene)
        self.check(scene)
        try:return self._ask(scene)
        except OverflowError as e:return Prediction((None,)*len(scene.read),('limit',)*len(scene.read),(),(str(e),),0,'limit')

    def _ask(self,scene):
        k,models,sources=self.fit()
        f,b,read,_=scene.bind(k)
        for addr,val in b.items():k.claim(k.state(addr,val))
        k.record_form(f,1)
        answers=[];statuses=[];support=set();issues=set()
        for addr in read:
            x=k.variable(b[addr].kind)
            r=k.ask([k.state(addr,x)],[x],t=1,limit=self.limit)
            statuses.append(r.status)
            issues.update(r.issues)
            value=None
            if len(r.bindings)==1:
                (v,),proofs=next(iter(r.bindings.items()))
                value=k.a.get(v)[1] if v.kind==Kind.VALUE else k.a.get(v)
                support.update(sources[c] for proof in proofs for c in proof if c in sources)
            answers.append(value)
        return Prediction(tuple(answers),tuple(statuses),tuple(sorted(support)),tuple(sorted(issues)),len(models),
                          k.challenge if isinstance(k.challenge,str) else 'count' if k.challenge else 'conjunction')

    def choose(self,offers,goal=None,*,audit=True):
        """The sensor callback is unavailable to this method. A goal is a fresh scene."""
        if not offers:return None,'no offers'
        k,models,_=self.fit()
        if any(contaminated(issues) for _,issues in models):return None,'conflicting observations'
        probe=k.a.occur()
        def project(case):
            self.check(case)
            f,b,read,_=case.bind(k)
            return [simulate(k,rules,f,b,read,probe) for rules,_ in models]
        target=project(goal) if goal else None
        previous=[Scene(**e['case']) for e in self.active.values() if 'case' in e]
        scores={}
        for name,case in offers.items():
            values=project(case)
            split=0 if None in values else pairs(values)
            cut=0
            if split and target and None not in target:
                cut=pairs(target)+split-pairs(list(zip(target,values)))
            scores[name]=(cut,split,novelty(case,previous))
        best=max(scores,key=scores.get)
        cut,split,_=scores[best]
        if cut:return best,'separate goal answers'
        if split:return best,'separate models'
        if not audit:return None,'no predicted disagreement'
        return best,'seek counterexample' if previous else 'initial observation'

    def design(self,base,allowed,goal,*,edits=2):
        """Generate hypothetical variants in the caller's admitted edit space.
        No external reads. Tied partitions prefer fewer changes by enumeration order."""
        from itertools import combinations,product
        from dataclasses import replace
        state={(p,e):v for p,e,v in base.before}
        if not set(allowed)<=state.keys() or set(allowed)&set(base.read):
            raise ValueError('edit observed input addresses only')
        if any(type(v)!=type(state[key]) for key,vs in allowed.items() for v in vs):
            raise ValueError('edit must preserve cell type')
        options={}
        for n in range(1,min(edits,len(allowed))+1):
            for keys in combinations(allowed,n):
                for vals in product(*(allowed[key] for key in keys)):
                    if any(state[key]==v for key,v in zip(keys,vals)):continue
                    changes=dict(zip(keys,vals))
                    before=[(p,e,changes.get((p,e),v)) for p,e,v in base.before]
                    if len(options)>=self.limit:raise OverflowError('experiment design budget exceeded')
                    options[tuple(changes.items())]=replace(base,before=before)
        key,reason=self.choose(options,goal,audit=False)
        return key,options.get(key),reason

    def explore(self,base,allowed,goal,sensor,budget,*,edits=2):
        if type(budget)!=int or budget<0:raise ValueError('nonnegative integer budget required')
        for _ in range(budget):
            if None not in self.ask(goal).answers:break
            changes,case,why=self.design(base,allowed,goal,edits=edits)
            if not changes:break
            prediction=self.ask(case)
            actual=sensor(case)
            yield self.observe(case,actual),changes,why,prediction,actual
    def run(self,offers,sensor,budget,*,goal=None,audit=True):
        """Only the caller's offered actions are eligible. Stop at the hard budget."""
        if type(budget)!=int or budget<0:raise ValueError('nonnegative integer budget required')
        remaining=dict(offers);trace=[]
        while remaining and len(trace)<budget:
            key,reason=self.choose(remaining,goal,audit=audit)
            if key is None:break
            case=remaining.pop(key)
            prediction=self.ask(case)
            actual=sensor(key,case)
            entry=self.observe(case,actual)
            surprise=any(a is not None and a!=v for a,v in zip(prediction.answers,actual.values))
            trace.append(dict(entry=entry,key=key,reason=reason,before=asdict(prediction),
                              observed=actual.values,surprise=surprise))
        return trace
