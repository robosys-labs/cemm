"""Keep missing anchors as obligations. They may never become anonymous holes."""
from dataclasses import replace
from .questions import Compiler
from .logic import _rows
from .situation import unique,key,singular

class Draft(Compiler):
    def __init__(self,view):
        super().__init__(view)
        self.pending={}

    def ids(self,raw):
        choices=super().ids(raw)
        name=key(raw)
        if choices or not name:return choices
        # Repeated arguments share a reference, not independent resolutions.
        return (self.pending.setdefault(name,f'?ref{len(self.pending)}'),)

    def plans(self,question):
        for request in self.compile(question):
            plan=request.plan
            obligations=[]
            for name,var in self.pending.items():
                used=sorted({x for goal in plan.constraints for x in goal if isinstance(x,str)
                             and (x==var or x.startswith(var+'_'))})
                # Absence of candidates for a proper surface means an
                # empty domain (identity).  For a common surface the
                # obligation degrades softly: the variable stays free
                # and the rest of the plan still executes -- incomplete
                # information degrades the smallest dependency only.
                _cands=self.candidates(name)
                from .nested import degradable_surface
                if not _cands and degradable_surface(self,name):
                    continue
                for token in used:obligations.append(('denotes',token,name,*_cands))
            if obligations:
                yield replace(request,plan=replace(plan,constraints=(*obligations,*plan.constraints)))

    def candidates(self,name):
        words=name.split()
        for ident,label in self.v.labels.items():
            if ident not in self.v.k.entities:continue
            parts=key(label).split()
            if not parts:continue
            # Full name or a source-owned first name. A non-initial surname is
            # handled by the ordinary resolver. Never erase a modifier.
            _lex=self.v.language.lexicon if self.v.language else None
            if (parts[:-1]==words[:-1] and self._singular(parts[-1])==self._singular(words[-1])
                or len(parts)>1 and parts[:len(words)]==words
                and _lex and all(_lex.proper_surface(w) for w in label.split())
                and not (self._wtag(words[0],'person_ref','plural_ref','object_ref',
                                     'subject_ref','expletive','demonstrative',
                                     'singular_ref')
                         and not self._wtag(words[0],'first_person','second_person'))):
                yield ident

def describe(v,requests):
    traces=[]
    for req in requests:
        terms=req.plan.constraints
        phase={g[1] for g in terms if g[0]=='phase'}
        signed={g[1][1] for g in terms if g[0]=='not' and g[1][0] in ('event','frame')}
        atoms=[]
        for g in terms:
            rows=list(_rows(v.k,g,phase,signed)) if g[0]!='compute' else None
            n=None if rows is None else len(rows)
            atoms.append(dict(atom=g,rows=n,sources=unique(e.source for row in rows or () for e in row.evidence),
                 labels={x:v.display(x) for x in g if isinstance(x,str) and x in v.labels}))
        holes=[item['atom'] for item in atoms if item['rows']==0]
        matches=v.k.solve(req.plan)
        state=('missing reference' if any(g[0]=='denotes' for g in holes) else
               'empty relation' if holes else 'incompatible join or filter' if not matches else
               'budget exceeded' if any(x.truncated for x in matches) else 'binding')
        traces.append(dict(select=req.plan.select,atoms=atoms,empty=holes,stage=state,
                           joint=len(matches),negative=len(v.k.solve(req.opposite())) if req.opposite() else 0))
    return traces

def diagnose(v,q,decision):
    compiler=Compiler(v)
    native=unique(compiler.compile(q))
    draft=Draft(v)
    delayed=unique(draft.plans(q)) if compiler.unknown and not native else ()
    paths={'native':describe(v,native)}
    if delayed:paths['deferred']=describe(v,delayed)
    return dict(status=decision.status,route=decision.route,missing=decision.missing,
                unbound=sorted(compiler.unknown),paths=paths,blocked=v.blocked,
                predicates=sorted(compiler.operations),reports=len(v.records),
                events=len(v.k.events),states=len(v.k.states),quantities=len(v.k.quantities),
                proposals=len(v.k.partials),proof=decision.proof_hash)
