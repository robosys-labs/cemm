"""Learned binary state transition on an addressed two-port occurrence. No language or task vocabulary."""
import json
from cemm import Learner,Scene,Reading
from semantic_math import programs as p, simulation as sim, truth as tr
from semantic_math.values import q
from dataclasses import dataclass,asdict
from fractions import Fraction
T=q(1,'s')
@dataclass(frozen=True)
class Branch:
    identity:str
    prior:bool|None
    source:int
@dataclass(frozen=True)
class Observation:
    value:bool
    site:int
    context:str='local'
    mode:str='attributed'
    sign:bool=True
def scene(kind,key,flag):
    if type(flag)!=bool:raise TypeError('observed binary feature required')
    a='port1:'+key;b='port2:'+key
    return Scene(kind,{'port1':a,'port2':b},[('signal',a,flag),('cell',b,False)],[('cell',b)])
class History:
    """A distinct journal per event schema and experimental regime. Checks are independent observations."""
    def __init__(self,data=None,kind='transition'):
        self.kind,self.log=json.loads(data) if data else (kind,[])
    def dump(self):return json.dumps([self.kind,self.log],sort_keys=True)
    def add(self,mode,owner,x,y):
        if not owner or any(a[1]==owner for a in self.log):raise ValueError('new observation owner required')
        if type(x)!=bool or type(y)!=bool:raise TypeError('binary observed values only')
        self.log.append([mode,owner,x,y])
    def learn(self,*row):self.add('trial',*row)
    def check(self,*row):self.add('check',*row)
    def remove(self,owner):
        if not any(a[1]==owner for a in self.log)or any(a[0]=='withdraw' and a[1]==owner for a in self.log):raise ValueError('inactive observation')
        self.log.append(['withdraw',owner])
    def model(self,asof=None):
        if asof is not None and not 0<=asof<=len(self.log):raise ValueError('invalid cut')
        log=self.log[:asof];removed={r[1]for r in log if r[0]=='withdraw'}
        L=Learner();keys={};checks=[]
        for row in log:
            if row[1] in removed:continue
            mode,k,x,y=row
            if mode=='trial':keys[L.observe(scene(self.kind,k,x),Reading((y,),k))]=k
            else:checks.append((k,x,y))
        def forward(x):
            z=L.ask(scene(self.kind,'query',x))
            return dict(status=z.statuses[0],prediction=z.answers[0] if z.statuses[0]=='supported' else None,
                        models=z.models,issues=list(z.issues),owners=[keys[i] for i in z.sources])
        forecasts={x:forward(x) for x in (True,False)}
        tests=[(k,forecasts[x]['prediction']==y) for k,x,y in checks if forecasts[x]['prediction'] is not None]
        return forecasts,tests
def cell(identity,b):
    return tr.atom('op:state',**{'role:subject':identity,'role:dimension':'cell','role:value':b})
def state(identity,obs,context):
    rows=[tr.Evidence('e:'+str(x.site),tr.Literal(cell(identity,x.value),x.sign),context,tr.Validity(T),T,
          'src:'+str(x.site),'scope:'+context,mode='attributed')for x in obs if x.mode=='attributed' and x.context==context]
    view=tr.project(rows,[],context,T,T,1,exclusive_dimensions=frozenset({'cell'}))
    status=[view.status(cell(identity,x)) for x in (False,True)]
    if not view.complete:return None,'incomplete'
    if 'conflict'in status or view.state_conflicts or status.count('supported')>1:return None,'conflict'
    if status.count('supported')!=1:return None,'unknown'
    return bool(status.index('supported')),'attributed'
def rollout(kind,who,entity,forecast,context):
    # The native learner predicts the transition. The program places its proposed effect on an isolated branch.
    schema=p.Schema({'cell':p.StateSpec(p.BOOL,'target')})
    before=p.Snapshot(context,0,1,q(0,'s'),{entity:frozenset({'target'}),who:frozenset({'participant'})},
                      {(entity,'cell'):p.Cell(False,('before',))},mode='simulated')
    prog=p.Program('apply',kind,tuple(forecast['owners']) or ('provisional',),1,
          {'port2':{'target'},'port1':{'participant'}},{'out':p.BOOL},p.lit(True),
          (p.StateWrite('port2','cell',p.param('out')),))
    call=p.Invocation('trial',prog,{'port1':who,'port2':entity},{'out':forecast['prediction']})
    result=sim.simulate(before,schema,(sim.Scheduled(T,call),),T)
    assert before.state[entity,'cell'].value is False and result.snapshot.mode=='simulated'
    if not result.complete:return None
    return result.snapshot.state[entity,'cell'].value
def resolve(history,branches,observations,*,entity='target',context='local',asof=None):
    """Compare alternative port assignments in the same declared closed trial. Only the caller supplies observations."""
    if len({x.identity for x in branches})!=len(branches):raise ValueError('duplicate participant')
    forecasts,checks=history.model(asof)
    # Forward forecasts do not see the measured endpoint.
    trials=[]
    for h in sorted(branches,key=lambda h:h.identity):
        t=dict(port=h.identity,site=h.source,feature=h.prior,effect=None)
        if h.prior is not None:
            f=forecasts[h.prior];t.update(f)
            if f['prediction']is not None:t['effect']=rollout(history.kind,h.identity,entity,f,context)
        trials.append(t)
    value,condition=state(entity,observations,context)
    reliability=Fraction(1+sum(v for _,v in checks),2+len(checks)) if checks else None
    for t in trials:
        compatible=t['effect']==value if value is not None and t['effect']is not None else None
        t['consistent']=compatible
        t['likelihood']=None if reliability is None or compatible is None else float(reliability if compatible else 1-reliability)
    unique=[x for x in trials if x['consistent']]
    evaluable=all(x['consistent'] is not None for x in trials)
    if evaluable and reliability is not None:
        total=sum(t['likelihood']for t in trials)
        for t in trials:t['relative_weight']=t['likelihood']/total
    best=unique[0]['port'] if evaluable and len(unique)==1 and (reliability is None or reliability>Fraction(1,2)) else None
    return dict(pick=best,mode='hypothesis' if best else 'unresolved',branches=trials,observed=value,status=condition,
        endpoint_sites=[x.site for x in observations if x.mode=='attributed' and x.context==context],
        checks=[k for k,_ in checks],reliability=str(reliability) if checks else None)
