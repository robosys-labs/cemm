"""One revision-pinned read path for observations, questions and projections."""
from dataclasses import dataclass, replace
from hashlib import sha256

from . import boundaries, induction, learning, memory, recurrence, roles, selfmodel, transitions
from .algebra import Force, Frame, Request
from .engine import align, read, units, instantiate, _extensions, _decompose, _spans
from .graph import Graph
from .sequence import Chain, connect, execute
from .situation import LANGUAGE, Program
from .solve import Solver
from .source import Address, name, natural, real
from .validation import Binding, NativeSolution, validate

_CONFIG = 'lightsaber.config'


@dataclass(frozen=True, slots=True)
class Projection(Request):
    prefix: str = ''
    block: tuple = ()
    question: str | None = None


@dataclass(frozen=True, slots=True)
class Result:
    revision: int
    request: Projection
    solution: NativeSolution
    binding: Binding | None
    alternatives: tuple
    validation: object
    id: str
    observation_roots: frozenset
    families: frozenset
    best: object

    @property
    def estimate(self):
        """Best conditional value. Inspect validation for unbound premises."""
        return learning._winner({b.value: b.weight for b in self.solution.bindings})

    def score(self, value):
        return sum(b.weight for b in self.solution.bindings if b.value == value)


@dataclass(frozen=True, slots=True)
class Reading:
    base: object
    patterns: tuple
    budget: int

    def __getattr__(self, attr):
        return getattr(self.base, attr)

    @property
    def noise(self):
        return self.evidence[_CONFIG].payload[1]

    def analyze(self, prefix):
        return read(self.base, self.patterns, prefix, Address('overlay', 1, 0, 0,
                    max(1, len(prefix))), self.budget, project=True,
                    noise=self.evidence[_CONFIG].payload[1])

    def effects(self, exp):
        effects = self.views['effects']
        if exp and exp.local_rows:
            effects = dict(effects)
            for block, entries in exp.local_rows:
                effects[block] = {**effects.get(block, {}), **dict(entries)}
        return effects

    def find(self, prefix, relation, key, exp=None):
        exp = exp or self.analyze(prefix)
        effects = self.effects(exp)
        if len(exp.groups) > 1:
            linked = connect(exp, prefix, relation, key, effects, self.budget)
            if linked is not None:
                return linked
        matches = [(s,p) for s,p in exp.pages if s.relation == relation
                   and key in s.targets and exp.usable(s)]
        if len(matches) > 1 and len({site.address for site,_ in matches}) == 1:
            matches = [(site,page) for site,page in matches if site.block in effects]
        if len(matches) > 1:
            return None
        if matches and matches[0][0].block in effects:
            return *matches[0], ()
        candidates = list(instantiate(exp, prefix, relation, key, effects, self.budget))
        if len(candidates) == 1 and candidates[0] is not None:
            site, missing = candidates[0]
            return site, None, missing
        return (*matches[0], ()) if matches and not candidates else None

    def frames(self, tokens):
        for facts, edges in self._trees(tokens):
            yield facts[0], edges

    def _trees(self, tokens):
        descriptions = self.views['descriptions']
        frames = tuple(dict.fromkeys((*self.patterns, *descriptions)))
        clauses = _extensions(self.views['clauses'], frames, descriptions)
        choices = _decompose(frames, descriptions, tokens, clauses, self.budget)
        for nodes, edges in (choices or {}).items():
            facts = tuple((r, *(' '.join(tokens[i:j]) for i,j in slots))
                          for r,slots,_,_ in nodes)
            yield facts, edges

    def _description(self, q, exp, since=0):
        if not q.question or q.missing:
            return None
        query_edges = exp.query_edges
        attached = {}
        unresolved = set()
        support = {(a,r,k): edges for a,r,k,edges in exp.supports}
        for a,r,k,v in exp.facts:
            if a.start < since or (r,k) != (q.path[0], q.owner):
                continue
            witnesses = support.get((a,r,k), ()) + query_edges
            if not witnesses:
                continue
            unresolved.update(exp.interventions(k, a.end))
            value = v == q.givens[0][1] if q.givens else v
            attached.setdefault(value, {}).update(dict.fromkeys(witnesses))
        if not attached:
            return None
        var = ('operand',)
        inference = Solver().solve({var[0]: tuple(attached)}, (), query=var)
        bindings = tuple(Binding(v, tuple(edges), tuple(sorted(unresolved)),
                                 tuple(e for w in attached if v != w for e in attached[w]),
                                 inference.mass(var,(v,))) for v,edges in attached.items())
        local = tuple(dict.fromkeys(e for b in bindings for e in b.witnesses if e not in self.supports))
        return NativeSolution(q, bindings, inference, reconstruction=(exp.facts, exp.references, None),
                              inline=local)

    def solve(self, q):
        if not isinstance(q, Projection):
            return self.base.solve(q)
        if (q.pin is not self.pin or q.revision != self.revision or len(q.path) != 1
                or q.direction != 1 or q.frame != Frame(q.owner, 'projection')):
            raise ValueError("invalid overlay")
        if q.question is not None:
            *parsed, match, exp = _question(self, q.question)
            if tuple(parsed) != (q.prefix, q.path[0], q.owner, q.missing, q.givens):
                raise ValueError("changed question obligations")
        elif q.givens or q.missing:
            raise ValueError("unexpected diagnostic constraint")
        else:
            exp = self.analyze(q.prefix)
            match = self.find(q.prefix, q.path[0], q.owner, exp)
        if (match[0].block if match else ()) != q.block:
            raise ValueError("changed overlay")
        return self._evaluate(q, match, exp)

    def _evaluate(self, q, match, exp):
        if match and isinstance(match[0], induction.Interpretation):
            event = transitions.project(q,match[0],exp,match[2],self,self.evidence[_CONFIG].payload[1])
            if event is not None:
                return event
            # Measured role bindings already carry competing extents.
            # A prior over unobserved span lengths cannot measure them again.
            if any(isinstance(o.row,roles.Binding) for o in match[0].options):
                return induction.solve(q,match[0],exp,match[2])
            partial = boundaries.project(q, match[0], exp, match[2],
                                         (boundaries.Trial(*t) for t in self.views['boundaries']),
                                         self.evidence[_CONFIG].payload[1])
            if partial is not None:
                return partial
            return induction.solve(q, match[0], exp, match[2])
        chain = match and isinstance(match[0], Chain)
        blocks = tuple(dict.fromkeys(s.block for s in match[0].steps)) if chain else (q.block,)
        effects = self.effects(exp)
        rows = effects.get(blocks[0], {})
        if not rows or not match or q.missing:
            static = self._description(q, exp)
            if static is not None:
                return static
            empty = learning.posterior({}, ())
            return NativeSolution(q, (), empty)
        site, page, gaps = match
        field = [(a, v) for a, r, k, v in exp.facts if (r, k) == (site.relation, q.owner)]
        if any(a.start >= site.address.end for a, _ in field):
            # An independent later observation must not be replaced by a forecast.
            later = self._description(q, exp, site.address.end)
            if later is not None:
                return later
            gaps += (('observation',),)
        if not chain and len({v for a, v in field if a.end <= site.address.start}) > 1:
            gaps += (('state',),)
        if chain:
            inference, query = execute(site, exp, effects, q.owner)
            scores = {}
            if inference.state_for((query,)) == 'exact':
                for (value,), weight in inference.component_of(query).joint.items():
                    if q.givens and value is not None:
                        value = value == q.givens[0][1]
                    scores[value] = scores.get(value, 0.) + weight
        else:
            target = site.targets.index(q.owner) if q.owner in site.targets else 0
            if not page or page.cursor:
                # A completed learned construction can be executed without a new search.
                # Never normalize the unfinished page itself.
                codes = tuple(code for code, _ in next(iter(rows.values()))[1])
                size = len(site.targets) * (len(site.arguments) + len(site.targets))
                if len(codes) != size or len(set(codes)) != size:
                    raise ValueError("incomplete construction")
                outputs = {c: Program(*c).apply(site)[target] for c in codes}
            else:
                outputs = {p.code: row[target] for p, row in zip(page.programs, page.predictions)}
            if q.givens:
                fixed = q.givens[0][1]
                outputs = {code: None if value is None else value == fixed
                           for code, value in outputs.items()}
            inference = learning.posterior(rows, tuple(outputs))
            scores = learning.project_values(inference, outputs)
        # Keep evidence about interpretation separate from outcome factors. It
        # is required for replay but is never another vote for a program.
        witnesses = [effects[block][k][2] for block in blocks for k in sorted(effects[block])]
        witnesses.extend(exp.query_edges)
        for addr, _, key, support in exp.supports:
            if key in site.targets and (addr.end <= site.address.start or site.address.contains(addr)):
                witnesses.extend(support)
        for link in exp.references:
            if any(step.address.contains(link.address) for step in (site.steps if chain else (site,))):
                witnesses.extend(link.support)
        edges = tuple(dict.fromkeys(witnesses))
        if not chain:
            since = exp.since(site.relation, q.owner, site.address.start)
            gaps = tuple(dict.fromkeys(gaps + exp.interventions(q.owner, since, site.address)))
        bindings = []
        for value, mass in scores.items():
            opposing = () if chain else tuple(e for _, weights, e in rows.values()
                             if all(w is None for code, w in weights if outputs[code] == value))
            missing = gaps + ((('prior',),) if value is None else ())
            bindings.append(Binding(value, edges, missing, opposing, mass))
        bindings.sort(key=lambda b: (-b.weight, repr(b.value)))
        local = tuple(e for e in edges if e not in self.supports)
        return NativeSolution(q, tuple(bindings), inference, () if scores else edges,
                              (exp.facts, exp.references, site), local)


def _result(s, prefix, relation, key, missing, givens, match, exp, question=None):
    # Reuse the local analysis exactly once. Validation separately parses the
    # original request from its pinned snapshot through Reading.solve.
    block = match[0].block if match else ()
    path = (name(relation),)
    q = Projection(key, path, Frame(key, 'projection'), givens, s.revision, s.pin,
                   missing, 1, prefix, block, question)
    sol = s._evaluate(q, match, exp)
    binding = sol.best_binding()
    view = validate(s, q, sol, binding)
    roots = view.active_roots
    families = frozenset(s.evidence[k].family if k in s.evidence else k for k in roots)
    winner = None if view.open_dependencies else learning._winner(
        {b.value: b.weight for b in sol.bindings})
    identity = sha256(repr((q, sol.bindings)).encode()).hexdigest()
    return Result(s.revision, q, sol, binding, view.competing_bindings, view,
                  identity, roots, families, winner)


def _bind(s, prefix, exp, proposed):
    """Materialize just this field in the existing situation and chain solver."""
    key, relation = proposed.key, proposed.relation
    slot = 1-proposed.port
    facts, supports = [], []
    for row in exp.relations:
        if row.cue == proposed.cue:
            k = row.arguments[slot]
            facts.append((row.address,relation,k,row.arguments[1-slot]))
            supports.append((row.address,relation,k,row.witnesses))
    keys = {k for _,_,k,_ in facts if k.casefold()==key}
    if len(keys) == 1:
        key, = keys
    exp = replace(exp,facts=exp.facts+tuple(facts),supports=exp.supports+tuple(supports))
    local = {}
    sites = [site for site,_ in exp.pages if site.relation == relation and key in site.targets]
    templates = dict.fromkeys(site.block for site,_ in exp.pages if site.relation == relation)
    bound = [item[0] for item in instantiate(exp,prefix,relation,key,templates,s.budget)
             if item and not item[1]]
    for site in sorted(sites+bound,key=lambda s:s.address.start):
        if site.block not in local:
            local[site.block] = tuple(learning.inline_contrast(exp,site,s.evidence[_CONFIG].payload[1],s))
    exp = replace(exp,local_rows=tuple((b,t) for b,t in local.items() if t))
    match = None if any(o.missing for o in proposed.options) else s.find(prefix,relation,key,exp)
    if match and (isinstance(match[0],Chain) or match[0].block in s.effects(exp)):
        support = dict.fromkeys(e for o in proposed.options for e in o.support)
        steps = match[0].steps if isinstance(match[0],Chain) else (match[0],)
        sites = [site for site,_ in exp.pages if site.block in local and local[site.block]
                 and site.address.end <= steps[0].address.start] + list(steps)
        targets = {k for site in sites for k in site.targets}
        support.update(dict.fromkeys(source for a,_,k,edges in supports if k in targets
                                     and a.end <= steps[-1].address.end for source in edges))
        support.update(dict.fromkeys(e for e in exp.attestations if any(
            site.address.start <= e.address.start and e.address.end <= site.address.end
            for site in sites)))
        support.update(dict.fromkeys(e for m in exp.indirect if m.relation == relation
                                     and m.address.end <= steps[0].address.start
                                     and m.key in targets for e in m.witnesses))
        exp = replace(exp,query_edges=tuple(support))
    else:
        # A later unexplained co-mention can be an operation on the same
        # binding even if its other participants have never been observed.
        touched = bool(sites or bound)
        for option in proposed.options:
            row = option.row
            for fragment,_ in exp.groups:
                a = fragment.address
                if a.start >= row.address.end and row.witness in exp.attestations:
                    words = tuple(prefix[a.start:a.end].split())
                    if (any(o.row.address.start==a.start and o.row.address.end==a.end
                            and o.row.arguments==row.arguments and o.row.cue==row.cue
                            for o in proposed.options)):
                        continue
                    if all(any(_spans(words,x)) for x in row.arguments) and not any(
                            addr.start == a.start for addr,_,_,_ in facts):
                        touched = True
        gaps = (('interference',),) if touched else ()
        match = proposed,None,gaps
    if any((r,k) == (relation,key) for _,r,k in exp.incomplete_fields):
        match = match[0],match[1],match[2]+(('budget',),)
    return prefix,relation,key,(),(),match,exp


def _question(s, text):
    parts = tuple(units(text))
    gap = (('alignment',),)
    if parts and parts[-1][2]:
        start, end, _ = parts[-1]
        # An explicit probe line can itself contain internal stops.
        line = max(text.rfind('\n',0,start), text.rfind('\r',0,start))
        if line >= 0:
            start = line + 1
        prefix = text[:start].rstrip()
        choices = tuple(s._trees(tuple(text[start:end].split())))
        if len(choices) == 1:
            ((relation, key, operand), *constraints), edges = choices[0]
            # Preserve a fixed participant in scope instead of converting it to a free slot.
            exp = s.analyze(prefix)
            keys = {k for _,_,k,_ in exp.facts if k.casefold() == key.casefold()}
            if len(keys) == 1:
                key, = keys
            # A nested question contributes requirements, never new facts.
            for r,k,v in constraints:
                observed = {x for _,field,target,x in exp.facts if (field,target) == (r,k)}
                if observed != {v} or (r,k) in exp.blocked:
                    return prefix, relation, key, (('constraint',r,k),), (), None, exp
                edges += tuple(e for _,field,target,source in exp.supports
                               if (field,target) == (r,k) for e in source)
            exp = replace(exp, query_edges=tuple(dict.fromkeys(edges)))
            participants = {v for _,_,_,v in exp.facts}
            match = s.find(prefix, relation, key, exp)
            if match:
                participants.update(match[0].arguments)
            fixed = (((relation,), operand),) if operand in participants else ()
            return prefix, relation, key, (), fixed, match, exp
        if not choices:
            exp = s.analyze(prefix)
            readings = induction.project(exp.relations, s.views['attestations'],
                                         tuple(text[start:end].split()), s.budget, bool(prefix))
            from . import synthesis
            readings = synthesis.extend(s, exp, text[start:end].split(),
                                        s.evidence[_CONFIG].payload[1], bool(prefix), readings)
            if not readings:
                readings = transitions.align(exp,s,text[start:end].split(),s.evidence[_CONFIG].payload[1])
            if not readings and len(text[start:end].split()) >= 3:
                readings = boundaries.align(exp,(boundaries.Trial(*t) for t in s.views['boundaries']),
                                            text[start:end].split(),s.evidence[_CONFIG].payload[1])
            readings = roles.extend(s,exp,text[start:end].split(),bool(prefix),readings)
            if len(readings) == 1:
                return _bind(s,prefix,exp,readings[0])
        return prefix, 'unresolved', 'overlay', gap, (), None, None
    exp = s.analyze(text)
    if len(exp.groups) > 1:
        fields = {block[1] for block in s.views['effects']}
        ports = dict.fromkeys((r,k) for _,r,k,_ in exp.facts if r in fields)
        chains = [(r,k,match) for r,k in ports
                  if (match := connect(exp, text, r, k, s.views['effects'], s.budget))]
        if len(chains) == 1:
            r,k,match = chains[0]
            return text, r, k, (), (), match, exp
        if chains:
            return text, 'unresolved', 'overlay', gap, (), None, exp
    matches = [(site, page) for site, page in exp.pages
               if site.block in s.views['effects'] and exp.usable(site)]
    if len(matches) == 1 and len(matches[0][0].targets) == 1:
        site, page = matches[0]
        return text, site.relation, site.targets[0], (), (), (site, page, ()), exp
    return text, 'unresolved', 'overlay', gap, (), None, exp


class Reader:
    def __init__(self, *, seed, observation_noise=.1, budget=64, path=None):
        if not 0 <= real(observation_noise) <= 1 or not natural(budget):
            raise ValueError("invalid observation model")
        examples = tuple((t, tuple(frame)) for t, frame in seed)
        graph = Graph(path)
        config = (examples, observation_noise, budget, repr(LANGUAGE))
        with graph.transaction() as tx:
            tx.observe(root=_CONFIG, path=(_CONFIG,), family=_CONFIG,
                       address=Address(_CONFIG, 1, 0, 0, 1), channel='seed', payload=config)
        self._attach(graph)

    def _attach(self, graph):
        seed, self._noise, self._budget, registry = graph.snapshot().evidence[_CONFIG].payload
        if registry != repr(LANGUAGE):
            raise ValueError("incompatible language")
        self._patterns = align(seed)
        graph.register('effects', memory.project)
        graph.register('descriptions', memory.descriptions)
        graph.register('clauses', memory.clauses)
        graph.register('references', memory.references)
        graph.register('attestations', induction.index)
        graph.register('fragments', lambda s: induction.index(s,'fragment'))
        graph.register('report_templates', lambda s,b=self._budget: memory.report_templates(s,b))
        graph.register('role_equations', lambda s,b=self._budget: memory.role_equations(s,b))
        graph.register('role_bindings', lambda s,b=self._budget: memory.role_bindings(s,b))
        graph.register('boundaries', lambda s,noise=self._noise: boundaries.index(s,noise))
        self._graph = graph

    def snapshot(self):
        return Reading(self._graph.snapshot(), self._patterns, self._budget)

    def journal(self):
        return self._graph.journal()

    @classmethod
    def replay(cls, journal):
        reader = cls.__new__(cls)
        reader._attach(Graph.replay(journal))
        return reader

    def semantic_snapshot(self):
        s = self.snapshot()
        inputs = tuple(sorted((k, e.family, e.payload, e.observed_at)
                              for k, e in s.evidence.items() if s.active(k) and not e.parents))
        return inputs, s.supports, s.views, s.missing, s.queue

    def ingest(self, text, *, root, family, time=None, force=Force(), learn=True):
        learning.observe(self._graph, self._patterns, text, root, family, time, force,
                         self._noise, self._budget, learn=learn)

    def correct(self, root, text, *, new_root):
        old = self.snapshot().evidence[root]
        if old.channel not in ('exposure', 'frozen'):
            raise ValueError("invalid correction target")
        learning.observe(self._graph, self._patterns, text, new_root, old.family, old.observed_at,
                         Force(*old.payload[1:6]), self._noise, self._budget, correction=root,
                         learn=old.channel == 'exposure')

    def retract(self, root):
        if root == _CONFIG:
            raise ValueError("seed revision is fixed")
        self._graph.withdraw((root,))

    def forecast(self, prefix, relation, key, hide_teaching_episodes=True):
        # The transferred factor index is the only path, even in diagnostic mode.
        s = self.snapshot()
        exp = s.analyze(prefix)
        return _result(s, prefix, relation, key, (), (), s.find(prefix, relation, key, exp), exp)

    def ask(self, text):
        s = self.snapshot()
        return _result(s, *_question(s, text), question=text)

    def interpret(self, text):
        return self.ask(text)

    def pending(self):
        return tuple(dict.fromkeys(edge.address.document for edge in learning.jobs(self.snapshot())))

    def resume(self, root=None):
        """Advance one saved page, oldest first unless a source is selected."""
        return learning.resume(self._graph, self._noise, root)

    def learning_events(self):
        return tuple(learning.events(self.snapshot()))

    def boundary_events(self):
        return tuple(boundaries.Trial(*t) for t in self.snapshot().views['boundaries'])

    def transition_events(self):
        return transitions.index(self.snapshot(),self._noise).events

    def state_changes(self):
        return transitions.index(self.snapshot(),self._noise).changes

    def _transitions(self,prefix):
        s = self.snapshot()
        stored = transitions.index(s,self._noise)
        exp = s.analyze(prefix)
        return transitions.observe(exp.attestations,s.budget,self._noise,stored),stored

    def transition_forecasts(self,prefix):
        return self._transitions(prefix)[0].pending

    def role_preview(self, prefix):
        s = self.snapshot()
        return roles.chart(s,s.analyze(prefix))

    def meaning_preview(self, prefix, *, work=None):
        from . import synthesis
        s = self.snapshot()
        return synthesis.preview(s,s.analyze(prefix),self._noise,work)

    def event_forecasts(self,prefix):
        return self.event_preview(prefix).pending

    def event_preview(self,prefix):
        s = self.snapshot()
        return recurrence.preview(s,s.analyze(prefix),self._noise)

    def event_transfers(self):
        return tuple(recurrence.index(self.snapshot(),self._noise))

    def next_states(self,prefix):
        trace,stored = self._transitions(prefix)
        return tuple(transitions.successors(trace,stored,self._noise))

    def trials_for(self, root):
        return sum(e.target_root == root and e.score is not None for e in self.learning_events())

    def self_model(self, owner, *, at, context):
        return selfmodel.project(owner, at, context, learning.events(at))
