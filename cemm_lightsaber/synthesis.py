"""Generate anonymous path equations on the active observation graph.

No question, answer key or inferred edge enters discovery. A row is one
possible cut of an occurrence. Repeated cuts are alternatives, not trials.
"""
from collections import defaultdict, deque
from dataclasses import dataclass, field, replace

from . import boundaries, induction, learning, roles
from .algebra import Force
from .source import natural


@dataclass(frozen=True, slots=True)
class Step:
    row: induction.Relation
    entry: int

    def reverse(self):
        return Step(self.row, 1-self.entry)

    @property
    def symbol(self):
        if isinstance(self.row,roles.Binding):
            # Keep the learned choice of a shared operand, including
            # which side of a reversed traversal supplied it.
            left = self.row.ports[0].start != self.row.address.start
            return self.row.cue,self.entry,int(not left)^self.entry
        return self.row.cue, self.entry


@dataclass(frozen=True, slots=True)
class Path:
    steps: tuple

    def reverse(self):
        return Path(tuple(step.reverse() for step in reversed(self.steps)))

    def endpoint(self, port):
        step = self.steps[-1 if port else 0]
        return step.row, step.entry ^ port

    @property
    def values(self):
        return tuple(r.arguments[i] for r,i in (self.endpoint(0),self.endpoint(1)))

    @property
    def nodes(self):
        return (*(s.row.pair[s.entry] for s in self.steps), self.values[1].casefold())

    @property
    def witnesses(self):
        return tuple(dict.fromkeys(e for s in self.steps for e in s.row.witnesses))

    @property
    def pair(self):
        return tuple(v.casefold() for v in self.values)

    @property
    def signature(self):
        # Path position is a bound role variable. Physical order is a
        # separate guard, including on a backwards traversal.
        order = sorted(range(len(self.steps)), key=lambda i:self.steps[i].row.address.start)
        return tuple(s.symbol for s in self.steps), tuple(order)


@dataclass(frozen=True, slots=True)
class Explanation:
    body: Path
    outcome: induction.Relation
    family: str

    @property
    def witnesses(self):
        return self.body.witnesses + self.outcome.witnesses

    @property
    def partial(self):
        return self.body.pair != self.outcome.pair

    def programs(self):
        # Close the cycle, then solve the same equation for each other
        # edge. Removing one edge leaves both of its ports bound.
        yield self.body.signature, self.outcome.cue, False
        cycle = self.body.steps + (Step(self.outcome,1),)
        for i, step in enumerate(self.body.steps):
            rest = Path(cycle[i+1:] + cycle[:i])
            if step.entry == 0:
                rest = rest.reverse()
            yield rest.signature, step.row.cue, True


@dataclass(frozen=True, slots=True)
class Prediction:
    path: Path
    cue: tuple
    inverse: bool
    examples: tuple
    feedback: tuple
    weights: tuple
    signature: tuple
    bridges: tuple

    @property
    def values(self):
        return self.path.values

    @property
    def support(self):
        return tuple(dict.fromkeys((*self.path.witnesses,*self.bridges,
                    *(e for x in self.examples for e in x.witnesses),
                    *(e for x in self.feedback for e in x.witnesses))))

    @property
    def frozen(self):
        # The ephemeral document hash changes as text is appended. Compare
        # spans and payloads without depending on a not-yet-seen suffix.
        inputs = tuple((e.address.start,e.address.end,e.value) for e in self.support)
        return self.cue,self.inverse,self.signature,self.path.signature,self.values,self.weights,inputs

    @property
    def gaps(self):
        if self.inverse:
            return (('abduction',),)
        if all(e.partial for e in self.examples):
            return (('residual',),)
        if not induction.contrasts([e.outcome for e in self.examples]):
            return (('contrast',),)
        if self.weights[0] <= self.weights[1]:
            return (('independent',),)
        return ()


@dataclass(frozen=True, slots=True)
class Feedback:
    """Keep the sufficient record, not a recursive tree of prior forecasts."""
    nodes: tuple
    family: str
    matched: bool
    witnesses: tuple


@dataclass(frozen=True, slots=True)
class Trial:
    prediction: Prediction
    observation: induction.Relation
    family: str

    @property
    def matched(self):
        return self.prediction.values[1].casefold() == self.observation.pair[1]

    @property
    def witnesses(self):
        return self.prediction.path.witnesses + self.prediction.bridges + self.observation.witnesses


def _grow(rows, adjacent):
    """One lazy breadth-first queue per newly exposed occurrence.

    Expand either free end. Every path is generated only when its final
    input arrives. Growing left before right avoids duplicate derivations.
    """
    queue = deque((Path((Step(r,0),)),True) for r in rows if r.pair[0]!=r.pair[1])
    while queue:
        path,left = queue.popleft()
        if len(path.steps) > 1:
            yield path
        nodes = path.nodes
        used = {s.row.address for s in path.steps}
        for side in ((0,1) if left else (1,)):
            pivot = nodes[-1 if side else 0]
            for step in adjacent.get(pivot,()):
                # Charge rejected unifications too.
                yield None
                if step.row.address in used or step.row.pair[1-step.entry] in nodes:
                    continue
                linked = (path.steps+(step,) if side else (step.reverse(),)+path.steps)
                queue.append((Path(linked),not side))


class _Frontier:
    def __init__(self, noise):
        self.noise = noise
        self.programs = defaultdict(lambda:defaultdict(dict))
        self.history = defaultdict(dict)
        self.pending = {}
        self.trials = []
        self.explained = []
        self.paths = []
        self.residual = []
        self.work = 0
        self.observed = defaultdict(list)
        self.by_order = defaultdict(dict)
        self.aliases = {}

    def _learn(self, x):
        self.explained.append(x)
        for signature, cue, inverse in x.programs():
            self.by_order[signature[1]][signature] = None
            # Re-delivery may change provenance but not assignment count.
            self.programs[signature][cue,inverse].setdefault(x.body.nodes,x)

    def _unify(self, path):
        symbols, order = path.signature
        for sig in self.by_order.get(order,()):
            support = {}
            for actual, expected in zip(symbols,sig[0]):
                if actual == expected:
                    continue
                if actual[2:] != expected[2:]:
                    break
                a,i = actual[:2]
                b,j = expected[:2]
                key = a,b,i^j
                if key not in self.aliases:
                    inventory = {a:self.observed[a],b:self.observed[b]}
                    self.aliases[key] = next((edges for x,y,flip,edges in
                        induction.correspondences(inventory) if (x,y,flip)==key),())
                bridge = self.aliases[key]
                if not bridge or not set(bridge).isdisjoint(path.witnesses):
                    break
                support.update(dict.fromkeys(bridge))
            else:
                yield sig, tuple(support)

    def _predict(self, path, waiting, sig, bridges):
        for (cue, inverse), examples in self.programs[sig].items():
            if not inverse and path.nodes in examples:
                # A redelivered premise cannot test its own conclusion.
                continue
            used = set(path.witnesses)
            basis = tuple(e for e in examples.values() if used.isdisjoint(e.witnesses))
            if not basis:
                continue
            left = path.pair[0]
            if any(r.address.document == path.witnesses[0].address.document
                   and r.pair == path.pair for r in self.observed[cue]):
                continue
            history = self.history[sig,cue,inverse]
            feedback = tuple(t for t in history.values() if used.isdisjoint(t.witnesses))
            observations = [(t.nodes, t.family, t.matched) for t in feedback]
            # The first alignment suggested the equation. Only subsequent
            # frozen predictions supply independent predictive comparisons.
            posterior = learning.predictive(observations, (True,False),self.noise)
            weights = tuple(posterior.mass(('program',),(v,)) for v in (True,False))
            p = Prediction(path,cue,inverse,basis,feedback,weights,sig,bridges)
            self.pending[p] = None
            if not inverse:
                waiting[cue,left].append(p)

    def readings(self):
        # A new measurement can reopen a previously aligned equation.
        # Reuse the ordinary relation consistency check, including
        # counterexamples that arrive in a different exposure.
        for p in self.pending:
            if p.gaps:
                yield p, ()
                continue
            sig = p.signature
            inventory = {sig: [x.body for x in p.examples],
                         p.cue: self.observed[p.cue]}
            if any(not rev for _,_,rev,_ in induction.correspondences(inventory)):
                yield p, ()
            else:
                yield p, tuple(r.witness for r in self.observed[p.cue])

    def _paths(self, rows, adjacent, index):
        for path in _grow(rows,adjacent):
            yield path
            if path is None:
                continue
            # The additional witness must be available before the outcome,
            # and outside the path whose endpoint it is constraining.
            for port in (0,1):
                row,col = path.endpoint(port)
                bound = index.narrow(row,col)
                if bound and set(bound.dependencies).isdisjoint(path.witnesses):
                    steps = list(path.steps)
                    i = -1 if port else 0
                    steps[i] = replace(steps[i],row=bound)
                    alternative = Path(tuple(steps))
                    if len(set(alternative.nodes))==len(alternative.nodes):
                        yield alternative

    def document(self, edges, family, budget):
        index = roles.Index(budget)
        adjacent, joins, waiting = defaultdict(list), defaultdict(dict), defaultdict(list)
        for edge in edges:
            rows = tuple(induction.partitions(edge,budget))
            linked = False
            # Compare before attaching this occurrence or any of its cuts.
            for row in rows:
                for p in waiting.pop((row.cue,row.pair[0]),()):
                    self.pending.pop(p,None)
                    t = Trial(p,row,family)
                    key = p.signature,p.cue,p.inverse
                    identity = p.path.nodes,row.pair
                    if identity not in self.history[key]:
                        self.history[key][identity] = Feedback(
                            p.path.nodes,family,t.matched,t.witnesses)
                        self.trials.append(t)
                # Run backward from the two observed ports into earlier
                # reachable terms. Unconsumed modifiers remain obligations.
                for left in boundaries.domain(row,0):
                    ends = joins.get(left.casefold())
                    if not ends:
                        continue
                    for right in boundaries.domain(row,1):
                        for path in ends.get(right.casefold(),()):
                            yield
                            if not any(s.row.cue == row.cue for s in path.steps):
                                self._learn(Explanation(path,row,family))
                                linked = True
            if not linked:
                self.residual.append(edge.address)
            index.add(edge)
            for path in self._paths(rows, adjacent, index):
                yield
                if path is None:
                    continue
                self.paths.append(path)
                for oriented in (path,path.reverse()):
                    left,right = oriented.pair
                    joins[left].setdefault(right,[]).append(oriented)
                    for sig, bridges in self._unify(oriented):
                        yield
                        self._predict(oriented,waiting,sig,bridges)
            self.aliases.clear()
            for row in rows:
                self.observed[row.cue].append(row)
                if row.pair[0] != row.pair[1]:
                    for port, value in enumerate(row.pair):
                        adjacent[value].append(Step(row,port))

    def search(self, documents, budget):
        for edges, family in documents:
            scopes = defaultdict(list)
            for e in edges:
                a,f = e.address,e.frame
                if f.force == Force() and f.context == 'attestation' and f.branch == 'actual':
                    scopes[a.document,a.revision,a.scope,f.scope,f.world,f.branch].append(e)
            for part in scopes.values():
                yield from self.document(sorted(part,key=lambda e:e.address.start), family, budget)


@dataclass(frozen=True, slots=True)
class Trace:
    revision: int
    paths: tuple
    explanations: tuple
    pending: tuple
    trials: tuple
    residual: tuple
    work: int
    disputed: tuple
    checkpoint: object = field(repr=False)

    @property
    def complete(self):
        return self.checkpoint is None

    def resume(self, work):
        return self.checkpoint.advance(work) if self.checkpoint else self


class _Cursor:
    """Single-use continuation over immutable inputs at the pinned cut."""
    def __init__(self, revision, frontier, iterator):
        self.revision, self.frontier, self.iterator = revision,frontier,iterator

    def advance(self, work):
        natural(work)
        if self.iterator is None:
            raise ValueError('spent checkpoint')
        f, iterator = self.frontier,self.iterator
        self.iterator = None
        checkpoint = None
        for _ in range(work):
            try:
                next(iterator)
            except StopIteration:
                break
            f.work += 1
        else:
            checkpoint = _Cursor(self.revision,f,iterator)
        return Trace(self.revision,tuple(f.paths),tuple(f.explained),tuple(f.pending),
                     tuple(f.trials),tuple(f.residual),f.work,
                     tuple((p,e) for p,e in f.readings() if e),checkpoint)


def preview(s, exp, noise, work=None):
    stored = defaultdict(list)
    for edge in s.views['attestations']:
        stored[edge.owner].append(edge)
    documents = [(stored[root],s.evidence[root].family)
                 for root in sorted(stored,key=lambda x:s.evidence[x].sequence)]
    if exp.attestations:
        documents.append((exp.attestations,exp.attestations[0].owner))
    frontier = _Frontier(noise)
    cursor = _Cursor(s.revision, frontier, frontier.search(documents,s.budget))
    return cursor.advance(s.budget * sum(len(d) for d,_ in documents) if work is None else work)


def extend(s, exp, tokens, noise, inline, readings):
    """Unify a request with a frozen prediction. No text is added to the graph."""
    if len(tokens)<3:
        return readings
    query = tuple(t.casefold() for t in tokens)
    pool = exp.attestations if inline else s.views['attestations']
    if not pool:
        return readings
    # Check necessary role and cue keys in the existing chart first.
    # Neither index supplies evidence for the induction itself.
    local = exp.relations
    stored = s.views['attestations']
    remote = tuple(r for e in stored for r in induction.partitions(e,s.budget))
    terms = {v for r in (local or remote) for v in r.pair}
    cues = {r.cue for r in (*local,*remote)}
    # A learned shared operand may be internal to an earlier partition.
    if not any(query[1:i] in cues or query[-i:-1] in cues for i in range(2,len(query))):
        return readings
    terms.update(link.value.casefold() for link in roles.links(pool,s.budget))
    if not any((query[1:i] in cues and ' '.join(query[i:]) in terms) or
               (query[-i:-1] in cues and ' '.join(query[:-i]) in terms)
               for i in range(2,len(query))):
        return readings
    trace = preview(s,exp,noise)
    disputed = dict(trace.disputed)
    additions = defaultdict(dict)
    for p in trace.pending:
        if exp.attestations and p.path.witnesses[0].owner != exp.attestations[0].owner:
            continue
        for port in (0,1):
            key = p.values[1-port].casefold()
            fixed = tuple(key.split())
            if port and query[:-1] != fixed+p.cue or not port and query[1:] != p.cue+fixed:
                continue
            row,col = p.path.endpoint(port)
            gaps = p.gaps + (() if trace.complete else (('budget',),))
            for step in p.path.steps:
                for i in (0,1):
                    gaps += tuple(induction._gaps(step.row,i,s.budget))
            if p in disputed:
                gaps += (('disagreement',),)
            proof = tuple(dict.fromkeys(p.support + disputed.get(p,())))
            option = induction.Proposal(row,col,proof,tuple(dict.fromkeys(gaps)))
            additions[p.cue,key,port][option] = None
    if not additions:
        return readings
    # Prefer the most specific matching relation while preserving all
    # competing trajectories on the trace.
    width = max(len(k[0]) for k in additions)
    additions = {k:v for k,v in additions.items() if len(k[0]) == width}
    combined = []
    for r in readings:
        extra = additions.pop((r.cue,r.key,r.port),{})
        new = tuple(o for o in extra if not any(
            o.row == old.row and o.port == old.port and set(o.support) == set(old.support)
            for old in r.options))
        combined.append(replace(r,options=r.options+new))
    return tuple(combined) + tuple(induction.Interpretation(*k,tuple(opts))
                                   for k,opts in additions.items())
