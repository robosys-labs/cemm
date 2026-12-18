from collections import deque
from dataclasses import dataclass
from .codes import C
from .logic import Row,Ref,Kind,T,free

# A partial action may preserve a role's field on the evidence of independent
# before/after observations. Never retain an unseen field or another owner.
def invariants(k,observations,written):
    seen={}
    if not k.stability or len(observations)<2:return ()
    for n,(env,b,a,pr,_) in enumerate(observations):
        if len(set(env.values()))!=len(env):return ()
        current={}
        for var,obj in env.items():
            for addr,v in b.items():
                axis,*keys=k.args(addr)
                if keys!=[obj] or (axis,1) in written or v!=a.get(addr) or v.kind!=Kind.VALUE:continue
                if type(k.a.get(v)[1])!=bool:continue
                tag=k.address(axis,var)
                proof=pr
                for snap in (b,a):
                    if type(snap)!=dict:proof|=snap.sources[addr]
                current[tag]=v,proof
        if n==0:seen={p:(set(),frozenset()) for p in current}
        for tag in tuple(seen):
            if tag not in current:del seen[tag]
            else:
                values,proof=seen[tag]
                value,w=current[tag]
                values.add(value)
                seen[tag]=values,proof|w
        if not seen:break
    return tuple((k.x(C.RETAINED,p),pr) for p,(vs,pr) in seen.items() if len(vs)==2)

@dataclass(frozen=True,slots=True)
class Plan:
    status:C
    steps:tuple
    support:frozenset
    explored:int
    provisional:bool

def plan(self,forms,initial,goals,*,limit=4096,asof=None):
    from .kernel import Projection
    forms=tuple(dict.fromkeys(forms))
    goals=tuple(goals)
    if not goals or type(limit)!=int or limit<1:raise ValueError(C.E162)
    for refs,h in ((forms,C.SHAPE),(initial,C.ADDRESS),(goals,C.STATE)):
        if any(type(x)!=Ref or x.space!=self.a.space or x.kind!=Kind.EXPR or self.head(x)!=h or free(self.a,x) for x in refs):
            raise TypeError(C.E021)
    if any(type(x)!=Ref or x.space!=self.a.space or free(self.a,x) for x in initial.values()):raise TypeError(C.E001)
    now=self.clock if asof is None else asof
    models=[]
    count=0
    def stop(status):return Plan(status,(),frozenset(),count,self.stability)
    try:
        for w in self.worlds(0,now,self.knowledge):
            rows=self.knowledge_rows(0,now,w)
            for rules,errors in self.model_programs(rows,limit):
                if len(models)>=limit:return stop(C.LIMIT)
                if errors:return stop(C.OPEN)
                models.append((w,rules))
    except OverflowError:return stop(C.LIMIT)
    if not models:return stop(C.OPEN)
    # An action order must satisfy every compatible model. Each history
    # keeps one interpretation for the whole sequence, even on repeated use.
    if self._plan_occurrence is None:self._plan_occurrence=self.a.occur()
    probe=self._plan_occurrence
    initial=tuple(Row(self.state(p,v)) for p,v in initial.items())
    def signature(states):
        return tuple(frozenset((r.term,r.sign) for r in s) for s in states)
    start=(initial,)*len(models)
    queue=deque([(start,(),frozenset())])
    seen={signature(start)}
    cache={}
    while queue:
        states,path,proof=queue.popleft()
        if all(all(any(r.term==g and r.sign for r in s) for g in goals) for s in states):
            return Plan(C.SUPPORTED,path,proof,count,self.stability)
        previous=signature(states)
        for f in forms:
            successors=[]
            used=proof
            for j,((w,rules),state) in enumerate(zip(models,states)):
                if count>=limit:return stop(C.LIMIT)
                count+=1
                z=Projection(self,0,now,w,self.world)
                z.rules=rules
                z.write_rows(state)
                if (j,f) not in cache:cache[j,f]=self.translate_shape(f,z.rules_at(0))
                options=cache[j,f]
                if len(options)!=1:break
                meaning,support=options[0]
                z.decompose(probe,meaning,support)
                z.execute_shape(probe,0,frozenset())
                if any(i!=C.E152 or not self.stability for i in z.issues) or any(z.rel.values()):break
                result=tuple(row for group in z.st.values() for row in group)
                if any(z.truth(r.term)[0]!=T for r in result):break
                successors.append(result)
                used=used.union(support,*(r.support for r in result))
            else:
                key=signature(successors)
                if all(a<=b for a,b in zip(key,previous)):continue
                if key not in seen:
                    seen.add(key)
                    queue.append((successors,path+(f,),used))
    return stop(C.OPEN)
