"""A bounded alternative to fixed conjunctions and disjunctions.
Try an unknown subset of binary tests. Learn which counts of matches permit firing.
"""
from itertools import combinations,product

def compatible(n,observed):
    """observed contains (tuple of 0/1/None, changed). No inferred outcome is input."""
    if n>6:raise OverflowError('at most six binary context cells per expanded effect')
    seen=set()
    for size in range(n+1):
        for indexes in combinations(range(n),size):
            # Reversing every sign and all counts leaves the function invariant.
            for flip in range(1<<max(0,size-1)):
                def interval(row):
                    lo=hi=0
                    for j,i in enumerate(indexes):
                        if row[i] is None:hi+=1
                        elif row[i]^(flip>>j&1):lo+=1;hi+=1
                    return ((2<<(hi-lo))-1)<<lo
                constraints={(interval(row),bool(y)) for row,y in observed}
                for allowed in range(1<<(size+1)):
                    if not all(bits&(allowed if y else ~allowed) for bits,y in constraints):continue
                    if size and allowed in (0,(2<<size)-1):continue
                    key=tuple((allowed>>((j^flip).bit_count()))&1 for j in range(1<<size))
                    if (indexes,key) in seen:continue
                    seen.add((indexes,key))
                    yield indexes,flip,allowed

def expanded(k,evidence,tests):
    from .logic import resolve
    addresses=list(dict.fromkeys(k.args(atom)[0] for atom in tests))
    obs=[]
    for fired,cells,env in evidence:
        vs=[cells.get(resolve(k.a,addr,env)) for addr in addresses]
        if any(v is not None and v not in (k.v(True),k.v(False)) for v in vs):
            raise ValueError('binary contexts required for count expansion')
        obs.append((tuple(None if v is None else int(v==k.v(True)) for v in vs),fired))
    if k.challenge=='ordered':
        yield from ordered(k,addresses,obs)
        return
    for axes,flip,allowed in compatible(len(addresses),obs):
        args=[k.state(addresses[a],k.v(not bool((flip>>j)&1))) for j,a in enumerate(axes)]
        yield k.x('count_in',k.v(allowed),*args)

def ordered(k,addresses,obs):
    """All monotone Boolean functions of deviations from one observed success.
    An antichain of minimal failures compiles to AND of ORs over existing atoms."""
    n=len(addresses)
    if n>4:raise OverflowError('ordered experiment limited to four binary inputs')
    seed=next((x for x,y in obs if y and None not in x),None)
    if seed is None:return
    atoms=[k.state(a,k.v(bool(v))) for a,v in zip(addresses,seed)]
    required=forbidden=0
    for x,y in obs:
        bits=sum(1<<j for j,a in enumerate(x) if a!=seed[j] and (a is not None or not y))
        if y:required|=1<<bits
        else:forbidden|=1<<bits
    def generate(start,cut,clauses):
        if not forbidden&~cut:
            yield k.x('and',*(k.x('or',*(a for j,a in enumerate(atoms) if m>>j&1)) for m in clauses))
        for mask in range(start,1<<n):
            if cut>>mask&1:continue
            blocked=cut|sum(1<<v for v in range(1<<n) if mask&v==mask)
            if not required&blocked:yield from generate(mask+1,blocked,clauses+[mask])
    yield from generate(1,0,[])
