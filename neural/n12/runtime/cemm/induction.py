"""Teaching claims and candidate form-to-role alignments for a shared predicate."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import product
from .atoms import Constraint
from .logic import Kind, Row, free


@dataclass(frozen=True, slots=True)
class LocalRole:
    """Anonymous structural coordinate, not a filler or an externally named concept."""
    head: object
    kind: Kind
    ordinal: int


def teach(k,form=None,meaning=None,before=None,after=None,*,complete=False,total=False,**kw):
    """One source-owned co-observation. Missing cells convey no negative evidence."""
    def snapshot(cells):
        return k.x('and',*(k.state(a,v) for a,v in (cells or {}).items()))
    if total and form is None:raise ValueError('need a form for input coverage')
    if form is None and meaning is None:raise ValueError('need a form or meaning')
    if kw.get('t',0)!=0 or not kw.get('sign',True):
        raise ValueError('teaching examples here are positive, timeless model evidence')
    missing=k.x('absent')
    term=k.x('example',form or missing,meaning or missing,snapshot(before),snapshot(after),k.v(complete),k.v(total))
    if free(k.a,term):raise ValueError('observations must be ground')
    return k.claim(term,ctx=k.knowledge,**kw)


@dataclass(frozen=True,slots=True)
class PrivateForm:
    name:object

def introduce(k,form,**kw):
    """Register an observed full input shape. No named meaning, law or effects."""
    if k.head(form)!='shape' or free(k.a,form):raise ValueError('ground form required')
    if kw.get('t',0)!=0 or not kw.get('sign',True):raise ValueError('positive schema required')
    return k.claim(k.x('schema',form),ctx=k.knowledge,**kw)

def _parts(k,row):
    f,g,b,a,c,t=k.args(row.term)
    def frame(x):return k.unpack(x) if k.head(x)!='absent' else (None,{})
    def cells(x):
        values=defaultdict(set)
        for v in k.args(x):
            addr,val=k.args(v)
            values[addr].add(val)
        return {a:next(iter(vs)) for a,vs in values.items() if len(vs)==1}
    before,after=cells(b),cells(a)
    intact=len(before)==len(k.args(b)) and len(after)==len(k.args(a))
    return frame(f),frame(g),before,after,c==k.v(True) and intact,t==k.v(True)


def mappings(k,rows,limit,joint=True,clarifications=()):
    """Refit from live evidence on every replay. Rule supports are conservative."""
    examples=[r for r in rows if r.sign and k.head(r.term)=='example']
    data=[(_parts(k,r),r.support) for r in examples]
    # A form needs at least one predicate anchor. An unanchored form cannot borrow
    # another operation's identity from a similar observed change.
    names=defaultdict(set)
    for (((f,_),(g,_),_,_,_,_),_) in data:
        if f and g:names[f].add(g)
    for r in rows:
        if r.sign and k.head(r.term)=='schema':
            f,s=k.unpack(k.args(r.term)[0])
            if not names[f]:names[f].add(k.s(PrivateForm(f)))
            data.append((((f,s),(None,{}),{},{},False,True),r.support))
    groups=defaultdict(list)
    errors=[]
    for (((f,s),(g,m),b,a,c,t),pr) in data:
        if f and len(names[f])!=1:
            errors.append('ambiguous or unanchored form')
            continue
        head=g if g else next(iter(names[f]))
        groups[head].append((f,s,m,b,a,c,t,pr))
    # Only explicit ground observations constrain a replay. No selected answer
    # or previously projected state is fed into its own evidence.
    for (f,s),m,pr in clarifications:
        if len(names[f])!=1:continue
        head=next(iter(names[f]))
        labels={p for entry in groups[head] if entry[0]==f for p in entry[1]}
        if s.keys()<=labels:
            groups[head].append((f,s,m,{},{},False,False,pr))
    families=[]
    count=1
    for h,group in groups.items():
        if not any(s[-2] for s in group):
            errors.append('open participant inventory')
            continue
        fits=[]
        for fit in _fit(k,h,group,limit,joint):
            fits.append(fit)
            if len(fits)*count>limit:raise OverflowError('too many model combinations')
        if not fits:
            errors.append('no consistent model')
            continue
        count*=len(fits)
        if count>limit:raise OverflowError('too many model combinations')
        families.append(fits)
    for combination in product(*families):
        yield tuple(r for rules in combination for r in rules),tuple(errors)


def _fit(k,h,samples,limit,joint):
    # Map one source port consistently across occurrences.
    # Each must refer to the same native role across all its appearances.
    roles={}
    columns=defaultdict(dict)
    observed=defaultdict(dict)
    forms=defaultdict(set)
    proof=frozenset().union(*(s[-1] for s in samples))
    rosters=[]
    total_forms={f for f,*_,total,pr in samples if total}
    for i,(f,s,m,b,a,complete,total,_) in enumerate(samples):
        if total:
            rosters.append(Counter(v.kind for v in s.values()))
        for r,v in m.items():
            if roles.setdefault(r,v.kind)!=v.kind:return
            observed[r][i]=v
        if f:forms[f].update(s)
        for label,v in s.items():columns[('in',f,label)][i]=v
    # A total form has one input per functional role. Its values can co-refer.
    # Do not identify the number of observed role names with the number of roles.
    inventory=rosters[0]
    named=Counter(roles.values())
    if any(rs!=inventory for rs in rosters) or named-inventory:return
    if any(len(forms[f])!=sum(inventory.values()) for f in total_forms):return
    anonymous=set()
    for kind,count in (inventory-named).items():
        for j in range(count):
            slot=k.s(LocalRole(h,kind,j))
            roles[slot]=kind
            anonymous.add(slot)

    # A single equality constraint across observations for each role. Colocation
    # at one episode can be aliased, so equal fillers never force equal roles.
    constraints={}
    for col,values in columns.items():
        domain=tuple(r for r,t in roles.items() if all(v.kind==t and observed[r].get(i,v)==v
                                                      for i,v in values.items()))
        if not domain:return
        constraints[col]=Constraint('alignment',(col,domain),tuple(proof))
    occupancy=defaultdict(dict)
    choice={}
    def options(c):
        col,domain=c.ports
        for role in domain:
            if col[0]=='in' and col[1] in total_forms and any(
                    role==r and c[:2]==col[:2] for c,r in choice.items()):continue
            cells=occupancy[role]
            if all(cells.get(i,v)==v for i,v in columns[col].items()):
                yield role,cells
    def search():
        if len(choice)==len(columns):
            yield dict(choice)
            return
        shortest=None
        for col,c in constraints.items():
            if col in choice:continue
            available=list(options(c))
            if not available:return
            if shortest is None or len(available)<len(shortest):
                selected,shortest=col,available
        # Anonymous role permutations carry no meaning. Give the next unused
        # one a canonical name only at first use, independently for each sort.
        seen=set()
        for role,cells in shortest:
            if role in anonymous and role not in choice.values():
                if roles[role] in seen:continue
                seen.add(roles[role])
            new=columns[selected].keys()-cells.keys()
            cells.update(columns[selected])
            choice[selected]=role
            yield from search()
            del choice[selected]
            for i in new:del cells[i]

    # Compile to the same native shape and transition terms as hand-taught rules.
    variables={r:k.a.var(k.knowledge,(h,r),t) for r,t in roles.items()}
    native=k.shape(h,variables)
    for n,assignment in enumerate(search(),1):
        if n>limit:raise OverflowError('too many role assignments')
        rules=[]
        for f,labels in forms.items():
            slots={p:assignment['in',f,p] for p in sorted(labels,key=lambda z:z.id)}
            source=k.shape(f,{p:variables[r] for p,r in slots.items()})
            dest=k.shape(h,{r:variables[r] for r in slots.values()})
            rules.append(k.x('corresponds',source,dest))
        yield tuple(Row(q,True,proof,'induced') for q in [*rules,native])
