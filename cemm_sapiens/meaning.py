"""Language-neutral obligations. All restrictions refer to one occurrence."""
from dataclasses import dataclass
from .nucleus import QueryPlan

@dataclass(frozen=True, slots=True)
class Proposition:
    predicate: str
    ports: tuple
    event: str = '?event'
    context: str = ''
    restrictions: tuple = ()

    def name(self):
        return self.context+'::'+self.predicate if self.context else self.predicate

    def lower(self):
        return (*self.restrictions, ('event',self.event,self.name()),
                *(('role',self.event,k,v) for k,v in self.ports))

    def covered(self,terms):
        # Inspect the graph independently of the order or lowering method.
        def _norm(g):
            if len(g)>1 and isinstance(g[1],str) \
                    and g[1].startswith('frame:'):
                kind={'frame':'event','frame_role':'role'}.get(g[0],g[0])
                return (kind,g[1][6:],*g[2:])
            return g
        _terms={_norm(g) for g in terms}
        edges = {(g[2],g[3]) for g in _terms if len(g)==4 and
                 g[0] in ('role','participant') and g[1]==self.event}
        return (('event',self.event,self.name()) in _terms and
                all(port in edges for port in self.ports) and
                all(_norm(g) in _terms for g in self.restrictions))

    def plan(self,output,*extra):
        return QueryPlan((output,),self.lower()+extra)

def scoped(context,relation):
    return context+'::'+relation if context else relation

def window(relation,subject,target,direction,marker):
    """Join the active interval to the boundary, including the anchor witness."""
    if direction not in ('before','after'):raise ValueError(direction)
    return (*marker,('state_window',relation,subject,target,'?start','?stop'),
            ('compute','lower' if direction=='before' else 'le','?start','?boundary',True),
            ('compute','ge' if direction=='before' else 'greater','?stop','?boundary',True))

def invalidated(stores,hidden):
    """Forget observations with any missing supporting occurrence."""
    changed=False
    for store in stores:
        for name,row in list(store.items()):
            rows=row if isinstance(row,list) else [row]
            if any(hidden.intersection(r.get('records',())) for r in rows):
                del store[name]
                changed=True
    return changed

def observations(view,language,*,continuous=False):
    """Compute evidence for effects from the active document, across turn boundaries."""
    records={r.key:r for r in view.records}
    reports={c.uid:c for c in view.claims if not c.context and
             c.phase in ('actual','completed','result') and c.origin=='text'}
    transitions={}
    for uid,rel,sub,val,t,sign,sources in view.transitions:
        c=reports.get(uid)
        # A learned prediction cannot serve as an independent demonstration.
        if c is None or '::' in rel or (not continuous and language.effects(c.op)):continue
        transitions.setdefault(t,[]).append((uid,rel,sub,val,sign,c))
    output={}
    for c in reports.values():
        if c.sign<0:continue
        roles=dict(c.roles)
        inverse={v:k for k,v in c.roles if list(roles.values()).count(v)==1}
        known=language.lexicon.word(c.op).known or c.op in language.lexicon.lemma
        effects=set()
        dependencies={c.uid.split('.')[0]}
        confidence=c.confidence
        for t in range(c.time if known else c.time+1,c.time+3):
            for uid,rel,sub,val,sign,witness in transitions.get(t,()):
                if t==c.time and uid!=c.uid:continue
                if (c.interpretation and witness.interpretation and
                        c.interpretation!=witness.interpretation):continue
                if sub not in inverse or val not in inverse:continue
                effects.add((('not:' if sign<0 else '')+rel,inverse[sub],inverse[val]))
                dependencies.add(uid.split('.')[0])
                confidence=min(confidence,witness.confidence)
        if not effects:continue
        output[c.uid]=[dict(operator=c.op,roles=sorted(roles),effects=sorted(effects),
                known=known,record=c.uid,records=sorted(dependencies),
                sources=sorted({records[k].source for k in dependencies}),
                binding=sorted((k,str(view.display(v))) for k,v in c.roles),
                probability=confidence,residual=max(0.,1.-confidence),
                interpretation=c.interpretation)]
    return output

def links(clauses,marker,fronted,sides=None):
    """Bind each side of a causal boundary within a single interpretation.

    Match the nearest governing predicate to the left and the first predicate
    to the right. Failure to ground either side leaves the edge absent.
    """
    if marker is None:return
    def compatible(a,b):
        # An unscoped matrix clause belongs to every still-live subordinate
        # interpretation. Distinct named worlds remain mutually exclusive.
        return (not a.interpretation or not b.interpretation or
                a.interpretation==b.interpretation)
    pairs=[]
    if sides is None:
        pairs=[(a,b) for i,a in enumerate(clauses) for b in clauses[i+1:]
               if compatible(a,b)]
    else:
        left,right=sides
        if not left or not right:return
        before_ops=(left if fronted else left[-1:])
        after_ops=right
        first=[c for c in clauses if c.op in before_ops]
        second=[c for c in clauses if c.op in after_ops]
        if set(before_ops)==set(after_ops):
            pairs=[(a,b) for i,a in enumerate(first) for b in first[i+1:]
                   if compatible(a,b)]
        else:
            pairs=[(a,b) for a in first for b in second if compatible(a,b)]
    seen=set()
    for a,b in pairs:
        # Lexical ambiguity can make one occurrence's predicate appear in
        # both surface-side operator sets (for example a colour that also has
        # a verb sense).  Causation is irreflexive: never turn that overlap
        # into a self-edge or let it abort reconstruction of the valid pair.
        if a.uid==b.uid:continue
        pair=(a.uid,b.uid)
        if pair in seen:continue
        seen.add(pair)
        if all(c.sign>0 and not c.context and c.phase in
               ('actual','completed','ongoing','result') for c in (a,b)):
            yield (a,b) if fronted else (b,a)

def predicate_span(words,start):
    """An embedded predication cannot cross a coordinator or a new clause."""
    end=next((i for i in range(start,len(words))
              if words[i].has('conj','together','clause_link','comma')),len(words))
    return range(start,end)
