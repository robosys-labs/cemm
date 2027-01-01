"""One revision-pinned read path for observations, questions and projections."""
from dataclasses import dataclass
from hashlib import sha256

from . import learning, memory, selfmodel
from .algebra import Force, Frame, Request
from .engine import align, observations, read, units
from .graph import Graph
from .situation import LANGUAGE, Program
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

    def score(self, value):
        return sum(b.weight for b in self.solution.bindings if b.value == value)


@dataclass(frozen=True, slots=True)
class Reading:
    base: object
    patterns: tuple
    budget: int

    def __getattr__(self, attr):
        return getattr(self.base, attr)

    def analyze(self, prefix):
        return read(self.base, self.patterns, prefix, Address('overlay', 1, 0, 0,
                    max(1, len(prefix))), self.budget)

    def find(self, prefix, relation, key):
        exp = self.analyze(prefix)
        matches = [(s,p) for s,p in exp.pages if s.relation == relation
                   and key in s.targets and exp.usable(s)]
        return matches[0] if len(matches) == 1 else None

    def solve(self, q):
        if not isinstance(q, Projection):
            return self.base.solve(q)
        if (q.pin is not self.pin or q.revision != self.revision or len(q.path) != 1
                or q.direction != 1 or q.frame != Frame(q.owner, 'projection')):
            raise ValueError("invalid overlay")
        if q.question is not None:
            parsed = _question(self, q.question)
            if parsed != (q.prefix, q.path[0], q.owner, q.missing, q.givens):
                raise ValueError("changed question obligations")
        elif q.givens or q.missing:
            raise ValueError("unexpected diagnostic constraint")
        match = self.find(q.prefix, q.path[0], q.owner)
        if (match[0].block if match else ()) != q.block:
            raise ValueError("changed overlay")
        rows = self.views['effects'].get(q.block, {})
        if not rows or not match or q.missing:
            empty = learning.posterior({}, ())
            return NativeSolution(q, (), empty)
        site, page = match
        target = site.targets.index(q.owner)
        if page.cursor:
            # A completed learned construction can be executed without a new search.
            # Never normalize the unfinished page itself.
            codes = tuple(code for code, _ in next(iter(rows.values()))[1])
            if len(codes) != page.size or len(set(codes)) != page.size:
                raise ValueError("incomplete construction")
            outputs = {c: Program(*c).apply(site)[target] for c in codes}
        else:
            outputs = {p.code: row[target] for p, row in zip(page.programs, page.predictions)}
        if q.givens:
            fixed = q.givens[0][1]
            outputs = {code: value == fixed for code, value in outputs.items()}
        inference = learning.posterior(rows, tuple(outputs))
        scores = learning.project_values(inference, outputs)
        edges = tuple(rows[k][2] for k in sorted(rows))
        bindings = []
        for value, mass in scores.items():
            opposing = tuple(e for _, weights, e in rows.values()
                             if all(w is None for code, w in weights if outputs[code] == value))
            bindings.append(Binding(value, edges, (), opposing, mass))
        bindings.sort(key=lambda b: (-b.weight, repr(b.value)))
        return NativeSolution(q, tuple(bindings), inference, () if scores else edges)


def _result(s, prefix, relation, key, missing=(), givens=(), question=None):
    match = s.find(prefix, relation, key)
    block = match[0].block if match else ()
    path = (name(relation),)
    q = Projection(key, path, Frame(key, 'projection'), givens, s.revision, s.pin,
                   missing, 1, prefix, block, question)
    sol = s.solve(q)
    binding = sol.best_binding()
    view = validate(s, q, sol, binding)
    roots = view.active_roots
    families = frozenset(s.evidence[k].family for k in roots)
    winner = learning._winner({b.value: b.weight for b in sol.bindings})
    identity = sha256(repr((q, sol.bindings)).encode()).hexdigest()
    return Result(s.revision, q, sol, binding, view.competing_bindings, view,
                  identity, roots, families, winner)


def _question(s, text):
    parts = tuple(units(text))
    gap = (('alignment',),)
    if parts and parts[-1][2]:
        start, end, _ = parts[-1]
        prefix = text[:start].rstrip()
        choices = observations(s.patterns, tuple(text[start:end].split()))
        if len(choices) == 1:
            relation, key, operand = choices[0]
            # Preserve a fixed participant in scope instead of converting it to a free slot.
            participants = {v for _, _, _, v in s.analyze(prefix).facts}
            fixed = (((relation,), operand),) if operand in participants else ()
            return prefix, relation, key, (), fixed
        return prefix, 'unresolved', 'overlay', gap, ()
    exp = s.analyze(text)
    matches = [site for site, _ in exp.pages if site.block in s.views['effects'] and exp.usable(site)]
    if len(matches) == 1 and len(matches[0].targets) == 1:
        site = matches[0]
        return text, site.relation, site.targets[0], (), ()
    return text, 'unresolved', 'overlay', gap, ()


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
        return _result(self.snapshot(), prefix, relation, key)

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

    def trials_for(self, root):
        return sum(e.target_root == root and e.score is not None for e in self.learning_events())

    def self_model(self, owner, *, at, context):
        return selfmodel.project(owner, at, context, learning.events(at))
