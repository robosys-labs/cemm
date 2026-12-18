"""Join only the effects that refer to missing cells in the same trial."""
from collections import defaultdict
from itertools import product
from .logic import free,resolve

def couple(k,observations,factors,sigs,limit,follow):
    def condition(term,env,b,a):
        if k.head(term)=='via':
            tests,term=k.args(term)
            env,_=follow(k,k.args(tests),env,lambda p:(b.get(p),frozenset()))
        if k.head(term)!='when':return
        guard,op=k.args(term)
        if k.head(guard) not in ('and','count_in'):return
        addr,val=k.args(resolve(k.a,op,env))
        if addr not in b or addr not in a or free(k.a,val) or (b[addr]==val==a[addr]):return
        parts=k.args(resolve(k.a,guard,env))
        mask=None
        if k.head(guard)=='count_in':
            mask=k.a.get(parts[0])[1]
            parts=parts[1:]
        clauses=[k.args(x) if k.head(x)=='or' else (x,) for x in parts]
        tests=[k.args(x) for group in clauses for x in group]
        if mask is None:mask=tuple(tuple(k.args(x) for x in group) for group in clauses)
        if any(free(k.a,p) or free(k.a,v) for p,v in tests):return
        return mask,tests,val==a[addr]

    # A local bit names one possible completion. Bits from different trials
    # never describe the same hidden fact, even when the forms look identical.
    restrictions=[]
    groups=[]
    for env,b,a,_,_ in observations:
        tests={}
        domain=defaultdict(set)
        for i,factor in enumerate(factors):
            for j,(term,_,_) in enumerate(factor):
                info=condition(term,env,b,a)
                if not info:continue
                for p,v in info[1]:
                    if p not in b:
                        domain[p].add(v)
                        tests[i,j]=info
        involved={i for i,j in tests}
        if len(involved)<2:continue
        values=[(k.v(True),k.v(False)) if k.challenge and k.challenge not in ('contrast','grow') else (*vs,None) for vs in domain.values()]
        size=1
        for vs in values:
            size*=len(vs)
            if size>limit:raise OverflowError('trial completion budget exceeded')
        table=dict.fromkeys(tests,0)
        for bit,items in enumerate(product(*values)):
            cells={**b,**dict(zip(domain,items))}
            for key,(mask,atoms,fired) in tests.items():
                n=sum(cells[p]==v for p,v in atoms)
                matches=(mask>>n)&1 if type(mask)==int else all(any(cells[p]==v for p,v in g) for g in mask)
                if matches==fired:table[key]|=1<<bit
        restrictions.append(((1<<size)-1,table))
        for group in groups.copy():
            if involved & group:
                involved.update(group)
                groups.remove(group)
        groups.append(involved)
    if not groups:return factors
    linked=set.union(*groups)
    result=[f for i,f in enumerate(factors) if i not in linked]
    for group in groups:
        order=sorted(group,key=lambda i:(len(factors[i]),i))
        fits=[]
        # Keeping one representative for a sibling before this step is unsound.
        def extend(chosen,remaining):
            if len(chosen)==len(order):
                if len(fits)>=limit:raise OverflowError('coupled effect budget exceeded')
                terms,proof,errors=zip(*chosen)
                fits.append((k.x('and',*terms),frozenset().union(*proof),next(filter(bool,errors),None)))
                return
            i=order[len(chosen)]
            for j,option in enumerate(factors[i]):
                left=[old & table.get((i,j),old) for old,(_,table) in zip(remaining,restrictions)]
                if all(left):extend(chosen+[option],left)
        extend([], [mask for mask,_ in restrictions])
        if not fits:
            why=frozenset().union(*(c for i in order for _,c,_ in factors[i]))
            terms=[k.x('unresolved_write',sigs[i][0],k.v(sigs[i][1])) for i in order]
            fits=[(k.x('and',*terms),why,'no common pre-state')]
        result.append(fits)
    return result
