"""Select among feasible observations using the same histories as native replay."""
from collections import Counter,defaultdict
from itertools import product
from math import log2
from cemm.kernel import Projection, Row, T
from cemm.dependencies import _case_rows, programs, signature


def entropy(values):
    n=len(values)
    return -sum((c/n)*log2(c/n) for c in Counter(values).values()) if n else 0.


class Planner:
    """One grounded snapshot per trial. Rebuild after each new observation."""
    def __init__(self,k,asof=None,limit=4096,*,marginal=False):
        self.k=k
        self.asof=k.clock if asof is None else asof
        self.rows=k.knowledge_rows(0,self.asof,{})
        self.models=list(programs(k,self.rows,limit,marginal=marginal))
        self.marginal=marginal
        if not hasattr(k,'_probe'):k._probe=k.a.occur()
        self.trial=k._probe

    def simulate(self,model,form,before):
        k=self.k
        view=Projection(k,0,self.asof,{},k.world)
        view.rules=model[0]
        view.write_rows([Row(k.state(a,v)) for a,v in before.items()])
        choices=k.translate_shape(form,self.rows+list(view.rules))
        if len(choices)!=1:return None
        meaning,sources=choices[0]
        view.decompose(self.trial,meaning,sources)
        view.execute_shape(self.trial,0,frozenset())
        return view

    def predict(self,model,form,before,read):
        view=self.simulate(model,form,before)
        if view is None:return None
        values=[]
        for addr in read:
            cells=view.st.get(addr,())
            if not cells or view.truth(cells[0].term)[0]!=T:return None
            values.append(self.k.args(cells[0].term)[1])
        return tuple(values)

    def choose(self,goal,options):
        """Compare equal-cost probes. Minimize worst remaining goal ambiguity.
        Full-output entropy is the control and only breaks ties for the goal policy.
        Each scenario contains a form, a pre-state and read addresses, never gold.
        """
        if self.marginal:return self.choose_local(goal,options)
        target=[self.predict(m,*goal) for m in self.models]
        if None in target or len(set(target))<2:return {}
        scores=[]
        for key,scenario in options:
            outcomes=[self.predict(m,*scenario) for m in self.models]
            if None in outcomes:continue
            scores.append(score_partition(key,target,outcomes,entropy(outcomes)))
        return choose_policy(scores,target)

    def inspect(self,available,limit=4096):
        """Retrospective counterpart. An external observation interface supplies
        possible missing values on each trial. Enumerate compatible completions
        and score each cell by expected information about the surviving programs.
        """
        if self.marginal:raise ValueError('inspection requires joint histories')
        best=None
        for trial,form,b,a,_ in _case_rows(self.k,self.rows,with_ids=True):
            missing={p:vs for p,vs in available.get(trial,{}).items() if p not in b}
            if not a or not missing:continue
            count=1
            for domain in missing.values():count*=len(domain)
            if count>limit:raise OverflowError('missing context budget exceeded')
            viable=[]
            for model in self.models:
                hits=[]
                for terms in product(*missing.values()):
                    answer=self.predict(model,form,{**b,**dict(zip(missing,terms))},a)
                    if answer==tuple(a.values()):hits.append(terms)
                if not hits:break
                viable.append(hits)
            else:
                for j,addr in enumerate(missing):
                    marginal=Counter()
                    conditional=0.
                    for hits in viable:
                        values=[v[j] for v in hits]
                        conditional+=entropy(values)/len(viable)
                        for value in values:marginal[value]+=1/(len(values)*len(viable))
                    score=-sum(p*log2(p) for p in marginal.values())-conditional
                    if score>1e-12 and (best is None or score>best[0]):best=(score,trial,addr)
        return best


    def writes(self,scenario):
        """Observable assigned addresses and values, partitioned by signature.
        A trial must expose a single assigned cell for each proposed signature."""
        form,before,read=scenario
        out=defaultdict(list)
        k=self.k
        if len({m[2] for m in self.models})!=1 or not self.models[0][2]:return None
        sizes=self.models[0][2]
        if len(self.models)!=max(sizes,default=1):return None
        for i,model in enumerate(self.models):
            z=self.simulate(model,form,before)
            if z is None:return None
            contracts=[r for r in model[0] if k.head(r.term)=='transition']
            if len(contracts)!=1:return None
            effects=k.args(k.args(contracts[0].term)[2])
            for effect,size in zip(effects,sizes):
                if i>=size:continue
                primitive,=z.primitives(effect)
                if k.head(primitive)!='set':return None
                sig=signature(k,k.args(primitive)[0])
                result=[(p,k.args(r.term)[1]) for p,rs in z.st.items() if signature(k,p)==sig
                        for r in rs if r.channel=='projected']
                if len(result)!=1:return None
                out[sig].append(result[0])
        return out

    def choose_local(self,goal,options):
        """One mapping, one transition, independent functional effects only.
        Options expose the actual writes for the requested signatures."""
        head=signature(self.k,goal[2][0])
        targets=self.writes(goal)
        if not targets or len(set(targets[head]))<2:return {}
        scores=[]
        for key,scenario in options:
            outputs=self.writes(scenario)
            if not outputs or head not in outputs:continue
            seen={signature(self.k,p) for p in scenario[2]}
            if head not in seen:continue
            gain=sum(entropy(v) for sig,v in outputs.items() if sig in seen)
            scores.append(score_partition(key,targets[head],outputs[head],gain))
        return choose_policy(scores,targets[head])


def score_partition(key,target,outcomes,gain):
    groups=defaultdict(set)
    for obs,ans in zip(outcomes,target):groups[obs].add(ans)
    widths=[len(groups[v]) for v in outcomes]
    return key,max(widths),sum(widths),gain,widths.count(1)


def choose_policy(scores,target):
    if not scores:return {}
    result={'entropy':max(scores,key=lambda s:s[3])[0]}
    best=min(scores,key=lambda s:(s[1],s[2],-s[3]))
    if best[2]<len(set(target))*len(target):result['goal']=best[0]
    finish=min(scores,key=lambda s:(-s[4],s[1],s[2],-s[3]))
    if finish[4]:result['finish']=finish[0]
    return result


def cell_partition(planner,goal,options):
    """One addressed question. Offers expose assigned (address, value) pairs.
    An assignment elsewhere gives no answer about this cell under open coverage.
    """
    if not planner.marginal:raise ValueError('requires independent factors')
    addr,=goal[2]
    sig=signature(planner.k,addr)
    effects=planner.writes(goal)
    if not effects or sig not in effects:raise ValueError('unsupported query')
    answers=tuple(v if a==addr else None for a,v in effects[sig])
    readings={}
    for key,scenario in options:
        if sig not in {signature(planner.k,a) for a in scenario[2]}:continue
        table=planner.writes(scenario)
        if table and sig in table and len(table[sig])==len(answers):
            readings[key]=tuple(table[sig])
    return answers,readings


def plan_cell(answers,readings,budget=2):
    """Optimal small adaptive tree under uniform hypothesis mass. No outcome input.
    Maximize resolved mass, then minimize total inspections. Keys identify offers.
    Return (covered mass, inspection mass, next key, branches by observation).
    """
    from functools import lru_cache
    if budget not in (1,2):raise ValueError('one or two observation lookahead')
    @lru_cache(None)
    def solve(ids,left):
        values={answers[i] for i in ids}
        if len(values)==1 and None not in values:return len(ids),0,None,{}
        best=(0,0,None,{})
        if left:
            for key,table in readings.items():
                groups=defaultdict(list)
                for i in ids:groups[table[i]].append(i)
                if len(groups)<2:continue
                branches={v:solve(tuple(js),left-1) for v,js in groups.items()}
                hits=sum(node[0] for node in branches.values())
                cost=len(ids)+sum(node[1] for node in branches.values())
                if (hits,-cost)>(best[0],-best[1]):best=hits,cost,key,branches
        return best
    return solve(tuple(range(len(answers))),budget)
