"""CEMM 1.3. Induce participant bindings, state addresses and conditions in one replay.

Contrast records are independent observations of one isolated, grounded trial.
No query answer or projected state is fed into learning. All samples constrain the same effect proposals.
"""
from dataclasses import dataclass
from itertools import combinations, product
from collections import defaultdict

from .induction import mappings, _parts
from .joint import couple
from .challenge import expanded
from .logic import Kind, Row, T, F, U, free, resolve, unify


def inspect_cell(k,trial,phase,addr,value,**kw):
    """An independently withdrawable observation, tied to one trial and stage."""
    if kw.get('t',0)!=0:raise ValueError('trial observations use recorded time')
    if trial.kind!=Kind.OCCURRENCE or phase not in ('before','after'):
        raise ValueError('trial and phase required')
    if k.head(addr)!='address' or free(k.a,addr)|free(k.a,value):
        raise ValueError('ground address/value required')
    return k.claim(k.x('sample_state',trial,k.s(phase),addr,value),ctx=k.knowledge,**kw)


def contrast(k, form, before, after, **kw):
    """Record a controlled trial. A later inspection can add a missing cell on
    this SAME occurrence without creating a duplicate observation. Trial form
    and independent observations are source-owned. Nothing executes here.
    """
    if k.head(form)!='shape' or free(k.a,form):raise ValueError('ground form required')
    if kw.get('t',0)!=0 or not kw.get('sign',True):raise ValueError('positive timeless training evidence required')
    trial=k.a.occur()
    header=k.claim(k.x('contrast',trial,form),ctx=k.knowledge,**kw)
    claims=[inspect_cell(k,trial,phase,a,v,**kw) for phase,cells in (('before',before),('after',after)) for a,v in cells.items()]
    return trial,header,tuple(claims)


def observation_offer(k, form, addr, values, **kw):
    """A source-owned observation affordance, not a claim about the cell's
    value or causal relevance. Values bound this experiment's observation domain."""
    if k.head(form)!='shape' or k.head(addr)!='address' or free(k.a,form)|free(k.a,addr):
        raise ValueError('ground form and address required')
    if kw.get('t',0)!=0:raise ValueError('observation offers use recorded time')
    values=tuple(values)
    if not values or any(v.kind!=Kind.VALUE for v in values):raise ValueError('literal domain required')
    return k.claim(k.x('observation_offer',form,addr,k.x('domain',*values)),ctx=k.knowledge,**kw)


class Snapshot(dict):
    def __init__(self):
        super().__init__()
        self.sources={}


@dataclass(frozen=True)
class EffectFamily:
    effect: object
    guards: tuple
    support: frozenset
    issue: str|None=None


def env_for(k, form, template, correspondences, native=None):
    target,ports=k.unpack(template)
    if native and k.unpack(native)[0]!=target:return None
    interpretations=k.translate_shape(form,correspondences) if form else [(native,None)]
    envs=[]
    for shape,_ in interpretations:
        head,slots=k.unpack(shape)
        if head!=target or not slots.keys()<=ports.keys():continue
        if native and form:
            extra=k.unpack(native)[1]
            if not extra.keys()<=ports.keys() or any(slots[r]!=extra[r] for r in slots.keys()&extra.keys()):continue
            slots.update(extra)
        env={}
        for role,val in slots.items():
            env=unify(k.a,ports[role],val,env)
            if env is None:break
        if env is not None:envs.append(env)
    if len(envs)==1:return envs[0]
    return None


def snapshot_truth(k, guard, env, cells):
    """Evaluate a conjunction of native state tests against a partial snapshot."""
    unknown=False
    for atom in k.args(guard):
        if k.head(atom)!='state':return U
        addr,val=k.args(resolve(k.a,atom,env))
        if free(k.a,addr) or free(k.a,val) or addr not in cells:unknown=True
        elif cells[addr]!=val:return F
    return U if unknown else T


def contaminated(issues):
    return 'conflicting trial cell' in issues or 'conflicting trial form' in issues

def _case_rows(k,rows,with_ids=False,diagnostics=None):
    cases=[];heads=defaultdict(list);cells=defaultdict(list)
    for r in rows:
        h=k.head(r.term)
        if h=='contrast':
            trial,form=k.args(r.term);heads[trial].append((form,r.sign,r.support))
        elif h=='sample_state':
            trial,phase,addr,val=k.args(r.term)
            cells[trial,phase,addr].append((val,r.sign,r.support))
        elif h=='example' and r.sign:
            (f,s),(h,m),b,a,complete,_=_parts(k,r)
            if not with_ids:cases.append((k.shape(f,s) if f else None,b,a,r.support,complete,
                                          k.shape(h,m) if h else None))
    def unconflicted(items):
        pos={v for v,sign,_ in items if sign}
        if len(pos)!=1 or any(v in pos and not sign for v,sign,_ in items):return None
        value=next(iter(pos));proof=frozenset().union(*(pr for v,sign,pr in items if v==value and sign))
        return value,proof
    for trial,items in heads.items():
        head=unconflicted(items)
        if not head:
            if diagnostics is not None:diagnostics.append('conflicting trial form')
            continue
        form,proof=head;b,a=Snapshot(),Snapshot()
        for (owner,phase,addr),rs in cells.items():
            if owner!=trial:continue
            known=unconflicted(rs)
            if not known:
                if diagnostics is not None:diagnostics.append('conflicting trial cell')
                continue
            val,pr=known
            table=b if phase==k.s('before') else a
            table[addr]=val
            table.sources[addr]=pr
        cases.append((trial,form,b,a,proof) if with_ids else (form,b,a,proof,False,None))
    return cases


def _induce(k,template,eff,observations,write_sigs,proof,width,limit,offered=()):
    """Discover literals by lifting observed context addresses into role space.
    No relevant-property list, true guard or negative-label inventory is supplied.
    """
    evidence=[];literals=set(offered);issue=None
    for env,b,a,src in observations:
        addr,val=k.args(resolve(k.a,eff,env))
        if free(k.a,addr)|free(k.a,val) or addr not in a:continue
        old,after=b.get(addr),a[addr]
        if after==val and (old==val or old is None):continue # no-op cannot identify firing
        if after==val:fired=True
        elif after==old or old is None:fired=False
        else:
            proof=proof|src
            issue='effect residual: neither firing nor retention explains observation'
            break
        evidence.append((env,b,fired));proof=proof|src
        if not fired and not k.challenge:continue
        # Lifting must preserve ambiguity when multiple roles co-refer.
        byvalue=defaultdict(list)
        for var,value in env.items():byvalue[value].append(var)
        for cell,value in b.items():
            axis,*keys=k.args(cell)
            if (axis,len(keys)) in write_sigs or value.kind!=Kind.VALUE:continue
            for args in product(*(byvalue[key] for key in keys)):
                addr=k.address(axis,*args)
                literals.add(k.state(addr,value))
                if k.challenge in ('contrast','grow') and type(k.a.get(value)[1])==bool:
                    literals.add(k.state(addr,k.v(not k.a.get(value)[1])))
    if not issue:
        atoms=sorted(literals,key=lambda r:r.id)
        if k.challenge and k.challenge not in ('contrast','grow'):
            records=[(fired,b,env) for env,b,fired in evidence]
            guards=[]
            for g in expanded(k,records,atoms):
                if len(guards)>=limit:raise OverflowError('expanded guard budget exceeded')
                guards.append(g)
            if guards:return EffectFamily(eff,tuple(guards),proof)
            return EffectFamily(eff,(k.x('unresolved_dependency',template,eff),),proof,'no binary guard fits')
        # Remove any literal known false when an effect changed. Do not remove
        # unobserved literals. Missing observation does not license a positive test.
        atoms=[a for a in atoms if all(snapshot_truth(k,k.x('and',a),env,b)!=F for env,b,y in evidence if y)]
        guards=[];tried=0
        for n in range(len(atoms)+1):
            if n>width and (k.challenge!='grow' or guards):break
            for subset in combinations(atoms,n):
                tried+=1
                if tried>limit:raise OverflowError('guard proposal budget exceeded')
                if len({k.args(a)[0] for a in subset})!=len(subset):continue
                guard=k.x('and',*subset)
                if all(snapshot_truth(k,guard,env,b)!=(F if y else T) for env,b,y in evidence):guards.append(guard)
        if guards:return EffectFamily(eff,tuple(guards),proof)
        issue='unresolved dependency: no guard explains contrasts'
    # A local residual remains unknown, rather than defaulting to an
    # unconditional write or invalidating all other effects. Not a learned law.
    return EffectFamily(eff,(k.x('unresolved_dependency',template,eff),),proof,issue)



def signature(k,addr):
    axis,*keys=k.args(addr)
    return axis,len(keys)


def routes(k,env,b,blocked,limit):
    """A participant can be an input or the endpoint of a functional relation.
    Keep distinct routes even where their current referents coincide."""
    reached=defaultdict(list)
    frontier=[]
    for var,v in env.items():
        reached[v].append((var,()))
        frontier.append((v,var,(),frozenset((v,))))
    links=defaultdict(list)
    for addr,v in b.items():
        axis,*keys=k.args(addr)
        if len(keys)==1 and v.kind==Kind.ENTITY and signature(k,addr) not in blocked:
            links[keys[0]].append((axis,v))
    budget=0
    for _ in range(k.depth):
        following=[]
        for current,start,path,visited in frontier:
            for axis,v in links[current]:
                if v in visited:continue
                read=k.address(axis,start)
                endpoint=k.a.var(k.knowledge,('via',read),v.kind)
                extension=path+(k.state(read,endpoint),)
                reached[v].append((endpoint,extension))
                following.append((v,endpoint,extension,visited|{v}))
                budget+=1
                if budget>limit:raise OverflowError('path budget exceeded')
        frontier=following
    return reached


def follow(k,links,env,read):
    """Shared pre-state join for induction and native execution."""
    env=dict(env)
    proof=frozenset()
    for pattern in links:
        address,var=k.args(pattern)
        addr=resolve(k.a,address,env)
        if free(k.a,addr):continue
        value,why=read(addr)
        if value is None:continue
        bound=unify(k.a,var,value,env)
        if bound is not None:env=bound;proof|=why
    return env,proof


def cell_proof(cells,key):
    return getattr(cells,'sources',{}).get(key,frozenset())


def candidates(k,sig,cases,sigs,limit):
    proposed={}
    for env,b,a,proof,changed in cases:
        if sig not in changed:continue
        paths=routes(k,env,b,sigs,limit)
        for addr in changed[sig]:
            axis,*keys=k.args(addr)
            options=[]
            for value in (*keys,a[addr]):
                choices=list(paths[value])
                if value.kind==Kind.VALUE:choices.append((value,()))
                options.append(choices)
            for combination in product(*options):
                *terms,out=[v for v,_ in combination]
                links=tuple(dict.fromkeys(p for _,path in combination for p in path))
                op=k.x('set',k.address(axis,*terms),out)
                proposed[links,op]=None
                if len(proposed)>limit:raise OverflowError('structure budget exceeded')
    return proposed


def refine(k,template,sig,cases,sigs,base,offers,limit):
    """Require a witness for each proposal and reject grounded counterexamples.
    An absent link cannot prove or disprove that a particular binding occurred."""
    alternatives=[]
    for links,op in candidates(k,sig,cases,sigs,limit):
        observed=[]
        support=base
        for env,b,a,pr,changed in cases:
            local,why=follow(k,links,env,lambda addr:(b.get(addr),cell_proof(b,addr)))
            addr,val=k.args(resolve(k.a,op,local))
            if sig in changed:
                if len(changed[sig])!=1:break
                other=changed[sig][0]
                bound=unify(k.a,op,k.x('set',other,a[other]),local)
                if bound is None:break
                local=bound
                addr,val=k.args(resolve(k.a,op,local))
            if free(k.a,addr) or free(k.a,val) or addr not in a:continue
            evidence=pr|why|cell_proof(b,addr)|cell_proof(a,addr)
            # Any input that might constrain the guard belongs to this fit.
            for key in b:
                if signature(k,key) not in sigs and b[key].kind==Kind.VALUE:
                    evidence|=cell_proof(b,key)
            observed.append((local,b,a,evidence))
            support|=evidence
        else:
            e=_induce(k,template,op,observed,sigs,support,k.width,limit,offers)
            for guard in e.guards:
                term=k.x('when',guard,op)
                if links:term=k.x('via',k.x('and',*links),term)
                alternatives.append((term,e.support,e.issue))
                if len(alternatives)>limit:raise OverflowError('guard budget exceeded')
    fits=[alt for alt in alternatives if not alt[2]]
    if fits or alternatives:return fits or alternatives
    # Missing explanation. Only the property and key arity are known. Do not
    # write an old entity ID, discard a sibling effect or invent an event.
    axis,n=sig
    rows=frozenset().union(*(pr|cell_proof(a,addr)|cell_proof(b,addr)
                            for _,b,a,pr,changed in cases for addr in changed.get(sig,())))
    return [(k.x('unresolved_write',axis,k.v(n)),base|rows,'unresolved write structure')]


def family(k,template,forms,cases,rows,limit):
    observations=[]
    signatures={}
    coverage=[]
    for f,b,a,pr,complete,native in cases:
        env=env_for(k,f,template.term,forms,native)
        if env is None:continue
        changed=defaultdict(list)
        for addr,value in a.items():
            if addr in b and b[addr]!=value:
                sig=signature(k,addr)
                changed[sig].append(addr)
                signatures[sig]=None
        if complete:coverage.append(set(changed))
        observations.append((env,b,a,pr,changed))
    issues=[]
    if any(keys!=signatures.keys() for keys in coverage):
        issues.append('write coverage contradicted')
    closed=bool(coverage) and not issues
    measured=any(k.head(k.a.get(r).proposition)=='schema' for r in template.support)
    channel='induced' if closed else ('instrumented' if measured else 'partial')
    offered=set()
    support=template.support
    for r in rows:
        if not r.sign or k.head(r.term)!='observation_offer':continue
        f,cell,domain=k.args(r.term)
        env=env_for(k,f,template.term,forms,native)
        if env is None or signature(k,cell) in signatures:continue
        axis,*keys=k.args(cell)
        for args in product(*[[x for x,v in env.items() if v==key] for key in keys]):
            for val in k.args(domain):offered.add(k.state(k.address(axis,*args),val))
            support|=r.support
    factors=[refine(k,template.term,sig,observations,signatures,support,offered,limit)
             for sig in signatures]
    if k.shared_state and len(factors)>1:
        factors=couple(k,observations,factors,list(signatures),limit,follow)
    return template.term,support,channel,factors,issues


def programs(k,rows,limit=4096,joint=True,clarifications=(),*,marginal=False,focus=None):
    """One compiler for initial demonstrations, later observations and revision."""
    if not joint:raise ValueError('R15 uses one joint alignment compiler')
    diagnostics=[]
    cases=_case_rows(k,rows,diagnostics=diagnostics)
    models=[]
    count=0
    for base,issues in mappings(k,rows,limit,joint,clarifications):
        forms=tuple(r for r in base if k.head(r.term)=='corresponds')
        parts=[family(k,r,forms,cases,rows,limit) for r in base if k.head(r.term)=='shape']
        local=list(issues)+diagnostics
        for *_,problems in parts:local.extend(problems)
        axes=[factor for _,_,_,factors,_ in parts for factor in factors]
        # For a single operation, unqueried disjoint effects cannot feed a
        # selected effect. Keep a representative only within each alignment.
        if focus is not None:
            def relevant(factor):
                term=factor[0][0]
                while k.head(term) in ('via','when'):term=k.args(term)[1]
                if k.head(term)!='set' or len({p[2] for p in factor})!=1:return factor
                return factor if signature(k,k.args(term)[0]) in focus else factor[:1]
            axes=[relevant(factor) for factor in axes]
        sizes=tuple(map(len,axes))
        # For ONE operation with disjoint signatures and pre-state tests,
        # cover every factor separately. Never expose these as joint histories.
        if marginal:
            if any(k.head(f[0][0])=='and' for f in axes):raise ValueError('linked effects require joint planning')
            choices=(tuple(alt[i%len(alt)] for alt in axes) for i in range(max(sizes,default=1)))
        else:choices=product(*axes)
        for chosen in choices:
            count+=1
            if count>limit:raise OverflowError('joint model budget exceeded')
            bundle=list(forms)
            problems=local+[err for _,_,err in chosen if err]
            offset=0
            for template,pr,channel,factors,_ in parts:
                picks=chosen[offset:offset+len(factors)]
                offset+=len(factors)
                terms=tuple(term for term,_,_ in picks)
                contract=k.x('transition',template,k.x('and'),k.x('and',*terms))
                bundle.append(Row(contract,True,pr,channel,tuple((term,why) for term,why,_ in picks)))
            models.append((tuple(bundle),tuple(problems),sizes) if marginal else (tuple(bundle),tuple(problems)))
    # Reject inconsistent alignments only when a joint explanation survives.
    good=[m for m in models if not m[1]]
    yield from good or models
