"""Bounded relevance propagation over existing native meanings, not inference.

A path supplies its own owned positive descriptions. Native type edges carry
activation upwards; role addresses and prior native frame uses retrieve
candidate operations. No new seed, lexical correspondence, assertion or
world effect. A relevance score never certifies an interpretation.
"""
from .model import Atom, Form, Ref, atom, encode
from .grounding import constraints
from .relational import kind_evidence
from .transitions import role_types
from .hypotheses import marked_native_roles
from .situations import descriptive_components
from .evidence_context import PathTypes

GENERIC={'entity','reference','meaning','quantity'}

class NativeActivation:
    def __init__(self, world, roots, *, rounds=4, decay=.65, budget=512):
        self.world=world;self.roots=tuple(roots);self.rounds=rounds;self.decay=decay
        self.budget=budget;self.work=0;self.exhausted=False;self.cache={}
        self.graph=world.kind_edges();self.typing={};self.uses=[];opposed=set()
        for i,root in self.roots:
            for n in descriptive_components(root,links=True):
                if isinstance(n,Form) and n.op=='not':opposed.add(n.args[0])
                if not isinstance(n,Atom):continue
                r=dict(n.roles)
                if n.predicate=='isa' and all(isinstance(r.get(k),Ref) and r[k].sort=='kind' for k in ('subject','kind')):
                    trace=f'hypothetical:activation-type:{i}:{len(self.typing)}'
                    self.typing[trace]=(i,n,root)
                    self.graph.setdefault(r['subject'],[]).append((r['kind'],trace))
                elif n.predicate in world.seed['frames']:
                    self.uses.append((i,n,root))
        self.uses=[(i,n,root) for i,n,root in self.uses if n not in opposed]
        # Contradicted path-local type descriptions cannot prime a role.
        # The disputed source tree stays in its original interpretation.
        disputed={t for t,(_,n,_) in self.typing.items() if n in opposed}
        if disputed:
            self.graph={k:[(p,t) for p,t in edges if t not in disputed] for k,edges in self.graph.items()}
            self.typing={t:v for t,v in self.typing.items() if t not in disputed}
        self.view=PathTypes(world,self.graph,())
        self.graph=self.view.graph

    def spend(self):
        if self.work>=self.budget:self.exhausted=True;return False
        self.work+=1;return True

    def spread(self, ref):
        """Sparse, bounded walks. Keep a node's best attenuated path, so a
        taxonomy diamond/cycle cannot manufacture activation by duplication."""
        if ref in self.cache:return self.cache[ref]
        scores={ref:1.};front={ref:1.}
        for _ in range(self.rounds):
            nxt={}
            for child,a in front.items():
                for parent,_ in self.graph.get(child,()):
                    if not self.spend():return scores
                    v=a*self.decay
                    if v>scores.get(parent,0):scores[parent]=v;nxt[parent]=v
            if not nxt:break
            front=nxt
        self.cache[ref]=scores;return scores

    def candidates(self, fragment, *, owners=(), unit=0, limit=8, focus=()):
        if not isinstance(fragment,Atom) or fragment.predicate!='unresolved_action':return []
        roles=dict(fragment.roles);surface=roles.pop('surface',None);original=roles.get('subject')
        if not isinstance(surface,str) or not isinstance(original,Ref) or original.sort!='kind':return []
        marked=isinstance(roles.get('attachment'),Atom)
        # Unmarked addresses must be retained semantic roles, not a guessed
        # conversion of a token span into a native participant.
        if not marked and not set(roles) in ({'subject'},{'subject','object'}):return []
        rows=[]
        for owner in dict.fromkeys((original,*owners)):
            if not isinstance(owner,Ref) or owner.sort!='kind':continue
            for frame,spec in sorted(self.world.seed['frames'].items()):
                if not self.spend():return self._rank(rows,limit)
                if spec.get('stative') and not marked or not spec.get('forms'):continue
                for mapped in marked_native_roles(spec,{**roles,'subject':owner},patterns=True):
                    if not self.spend():return self._rank(rows,limit)
                    meaning=atom(frame,**mapped)
                    if not constraints(self.view,meaning):continue
                    fit={};traces={};score=0.;sources=set();specific=[];usage=[];basis=set()
                    for role,value in mapped.items():
                        expected=role_types(spec)[role];fit[role]=self.view.compatibility(value,expected)
                        if not isinstance(value,Ref) or value.sort!='kind' or expected in GENERIC or expected.startswith(('sort:','quantity:')):continue
                        state,proof=kind_evidence(self.view,value,expected,self.view.step)
                        if state is not True:continue
                        path=self.spread(value);strength=path.get(Ref(expected,'kind'),0.)
                        if strength:
                            score+=strength;specific.append(role);traces[role]=list(proof)
                            # Capture path-owned type sources, not role expectations.
                            for t in proof:
                                if t in self.typing:
                                    i,n,root=self.typing[t];sources.add(i);basis.add((i,root))
                    for i,n,root in self.uses:
                        if i>=unit or n.predicate!=frame:continue
                        prev=dict(n.roles)
                        shared=[r for r,v in mapped.items() if r in prev and v==prev[r]]
                        # Require an exact role-owned identity from earlier
                        # prose. Topic proximity alone cannot choose a verb.
                        if shared:
                            score+=len(shared)/len(mapped);sources.add(i);usage.append(i);basis.add((i,root))
                    # An unknown unmarked action with only generic role fit
                    # is unconstrained. Do not flood the frontier with verbs.
                    if not marked and not specific and not usage:continue
                    # Source-owned matrix focus is stronger than mere
                    # taxonomic depth; it ranks, never eliminates, owners.
                    type_and_usage=score;focus_score=1. if owner in focus else 0.
                    score+=focus_score
                    rows.append({'meaning':meaning,'surface':surface,'owner':owner,'original_owner':original,
                                 'role_compatibility':fit,'type_traces':traces,'marker':dict(roles['attachment'].roles).get('marker') if marked else None,
                                 'activation_score':round(score,6),'type_and_usage_score':round(type_and_usage,6),'focus_score':focus_score,'activation_units':sorted(sources),'specific_roles':specific,'prior_use_units':sorted(set(usage)),'activation_basis':[{'unit':i,'meaning':encode(n)} for i,n in sorted(basis,key=lambda p:(p[0],repr(p[1])))]})
        return self._rank(rows,limit)

    def _rank(self,rows,limit):
        rows.sort(key=lambda x:(-x['activation_score'],repr(x['meaning'])))
        if len(rows)>limit:self.exhausted=True
        return rows[:limit]
