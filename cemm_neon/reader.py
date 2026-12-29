"""A minimal reader over the Neon substrate.

Statements and questions are built from the same lexical and construction
factors and use the same canonical port names.  Reading writes propositions to
the source-owned world; asking only reads it.

Reading solves one joint graph for the whole text: every construction
application is an optional factor gated by its own selection variable, so
overlapping windows are compared rather than forced together.  A question is a
set of alternative question readings, each solved in its own component; only
fully covering readings can support an answer.  Every token keeps an atom even
when no construction matches, and unresolved concepts stay explicit.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field, replace
from math import log

from .ground.atom import Atom
from .ground.lattice import GroundingLattice
from .identity import IdentityMemory
from .language import Construction
from .solve.solution import Coverage, Solution
from .solve.solver import Solver
from .substrate.address import Address
from .substrate.factors import Potential
from .substrate.graph import Graph
from .world import Proposition, World

_TOKEN = re.compile(r"[^\W_]+", re.UNICODE)
_NEG_INF = float("-inf")


@dataclass(frozen=True, slots=True)
class Reading:
    source: str
    propositions: tuple[Proposition, ...]
    solution: Solution | None


@dataclass(frozen=True, slots=True)
class Answer:
    value: str | None
    status: str
    alternatives: tuple[tuple[str, float], ...] = ()
    supporting: tuple[str, ...] = ()
    coverage: tuple[Coverage, ...] = ()


@dataclass(slots=True)
class _Window:
    construction: Construction
    start: int
    evidence: str
    use: str | None = None
    answer: str | None = None
    support: dict[str, set[str]] = field(default_factory=dict)


class Reader:
    def __init__(self, language, *, solver: Solver | None = None,
                 lattice: GroundingLattice | None = None):
        self.language = language
        self.world = World()
        self.solver = solver or Solver(limit=16384, keep=32, beam=256)
        self.lattice = lattice or GroundingLattice()
        self.identity = IdentityMemory()
        self._serials: dict[str, int] = defaultdict(int)
        self.readings: dict[str, Reading] = {}

    def _fresh(self, prefix: str) -> str:
        value = self._serials[prefix]
        self._serials[prefix] = value + 1
        return f"{prefix}{value}"

    @staticmethod
    def _tokens(text: str):
        return tuple((m.start(), m.end(), m.group())
                     for m in _TOKEN.finditer(text))

    def _possible_categories(self, form: str) -> tuple[str, ...]:
        entries = self.language.entries_for(form)
        if entries:
            return tuple(sorted({entry.category for entry in entries}))
        return self.language.categories

    def _lexical(self, graph: Graph, source: str, tokens, i: int,
                 evidence: str) -> tuple[str, str]:
        start, end, form = tokens[i]
        cat, con = f"?cat:{i}", f"?con:{i}"
        address = Address(source, 0, i, start, end)
        entries = self.language.entries_for(form)
        if entries:
            total = sum(entry.weight for entry in entries)
            rows = tuple(((entry.category, entry.concept),
                          log(entry.weight / total)) for entry in entries)
        else:
            fresh = f"?unknown:{form}:{i}"
            share = -log(len(self.language.categories))
            rows = tuple(((category, fresh), share)
                         for category in self.language.categories)
        graph.add_factor("lexical", Potential((cat, con), rows),
                         evidence=(evidence,), dependencies=(address,))
        return cat, con

    def _reference(self, graph: Graph, source: str, tokens, i: int,
                   evidence: str, refs: dict[int, str], *,
                   question: bool) -> str | None:
        """Link one occurrence to a provisional individual handle.

        A repeated name continues the one working object by default.  A
        pronoun prefers the discourse focus but keeps every focused alternative.
        Questions never introduce individuals.
        """
        if i in refs:
            return refs[i]
        entries = self.language.entries_for(tokens[i][2])
        referential = tuple(entry for entry in entries if entry.reference)
        if not referential:
            return None
        variable = f"?ref:{i}"
        rows: dict[tuple[str, str], float] = {}
        for entry in referential:
            if entry.reference == "name":
                candidates = self.identity.candidates(tokens[i][2])
                for handle in candidates:
                    key = (entry.concept, handle)
                    rows[key] = max(rows.get(key, _NEG_INF), 0.0)
                if not question:
                    if not candidates:
                        key = (entry.concept, f"i:{tokens[i][2]}")
                        rows[key] = max(rows.get(key, _NEG_INF), 0.0)
                    elif len(candidates) > 1:
                        key = (entry.concept, f"?i:{source}:{i}")
                        rows[key] = max(rows.get(key, _NEG_INF), -2.0)
            else:
                for rank, handle in enumerate(self.identity.focus()):
                    key = (entry.concept, handle)
                    rows[key] = max(rows.get(key, _NEG_INF), -0.5 * rank)
        if not rows:
            return None
        address = Address(source, 0, i, tokens[i][0], tokens[i][1])
        graph.add_factor("reference", Potential((f"?con:{i}", variable),
                                                tuple(rows.items())),
                         evidence=(evidence,), dependencies=(address,))
        refs[i] = variable
        return variable

    def _statement(self, text: str, source: str):
        tokens = self._tokens(text)
        graph = Graph()
        document = Address(source, 0, 0, 0, len(text))
        evidence = graph.append_evidence(source, "text", addresses=(document,))
        cat, con = {}, {}
        for i in range(len(tokens)):
            cat[i], con[i] = self._lexical(graph, source, tokens, i, evidence)
        windows = []
        refs: dict[int, str] = {}
        for construction in self.language.constructions:
            if construction.wh is not None:
                continue
            size = len(construction.pattern)
            for start in range(len(tokens) - size + 1):
                if not all(construction.pattern[offset] in
                           self._possible_categories(tokens[start + offset][2])
                           for offset in range(size)):
                    continue
                address = Address(source, 0, start, tokens[start][0],
                                  tokens[start + size - 1][1])
                use = f"?use:{construction.identity}:{start}"
                graph.add_factor("choice",
                                 Potential((use,), (((0,), 0.0), ((1,), 0.0))),
                                 evidence=(evidence,), dependencies=(address,))
                pattern = construction.pattern
                positions = range(start, start + size)

                def constraint(values, pattern=pattern):
                    return (0.0 if values[0] == 0
                            else (0.0 if tuple(values[1:]) == pattern
                                  else _NEG_INF))

                graph.add_factor(
                    "construction",
                    Potential((use, *[cat[i] for i in positions]),
                              function=constraint,
                              domains=((0, 1), *(() for _ in positions))),
                    evidence=(evidence,), dependencies=(address,))
                for _port, position in construction.roles:
                    self._reference(graph, source, tokens, start + position,
                                    evidence, refs, question=False)
                windows.append(_Window(construction, start, evidence, use=use))
        return tokens, graph, tuple(windows), cat, con, refs

    def _question_windows(self, text: str, source: str):
        tokens = self._tokens(text)
        out = []
        for construction in self.language.constructions:
            if construction.wh is None:
                continue
            size = len(construction.pattern)
            for start in range(len(tokens) - size + 1):
                if not all(construction.pattern[offset] in
                           self._possible_categories(tokens[start + offset][2])
                           for offset in range(size)):
                    continue
                graph = Graph()
                address = Address(source, 0, start, tokens[start][0],
                                  tokens[start + size - 1][1])
                evidence = graph.append_evidence(source, "question",
                                                 addresses=(address,))
                cat, con = {}, {}
                for i in range(start, start + size):
                    cat[i], con[i] = self._lexical(graph, source, tokens, i,
                                                  evidence)
                positions = range(start, start + size)
                graph.add_factor(
                    "construction",
                    Potential(tuple(cat[i] for i in positions),
                              ((construction.pattern, 0.0),)),
                    evidence=(evidence,), dependencies=(address,))
                refs: dict[int, str] = {}
                for port, position in construction.roles:
                    if port == construction.wh:
                        continue
                    self._reference(graph, source, tokens, start + position,
                                    evidence, refs, question=True)
                answer = f"?answer:{construction.identity}:{start}"
                variables = []
                if construction.predicate is not None:
                    variables.append(con[start + construction.predicate])
                for port, position in construction.roles:
                    if port == construction.wh:
                        continue
                    index = start + position
                    variables.append(refs.get(index, con[index]))
                variables.append(answer)
                match = {}
                support: dict[str, set[str]] = defaultdict(set)
                used = set()
                for prop in self.world.rows():
                    if (prop.polarity != construction.polarity
                            or prop.context != construction.context
                            or prop.mass <= 0):
                        continue
                    values = []
                    if construction.predicate is not None:
                        values.append(prop.predicate)
                    complete = True
                    for port, _ in construction.roles:
                        if port == construction.wh:
                            continue
                        value = prop.role(port)
                        if value is None:
                            complete = False
                            break
                        values.append(value)
                    if not complete:
                        continue
                    answer_value = prop.role(construction.wh)
                    if answer_value is None:
                        continue
                    values.append(answer_value)
                    key = tuple(values)
                    match[key] = max(match.get(key, _NEG_INF), log(prop.mass))
                    used.update(prop.evidence)
                    support[answer_value].add(prop.identity)
                if match:
                    domains = [() for _ in variables]
                    domains[variables.index(answer)] = tuple(
                        sorted({key[-1] for key in match}, key=repr))
                    graph.add_factor(
                        "goal",
                        Potential(tuple(variables),
                                  function=lambda values, match=match:
                                  match.get(tuple(values), _NEG_INF),
                                  domains=tuple(domains)),
                        evidence=tuple(sorted(used)),
                        dependencies=tuple(p.address
                                           for p in self.world.rows()))
                out.append((graph, _Window(construction, start, evidence,
                                           answer=answer,
                                           support=dict(support))))
        return tokens, tuple(out)

    def read(self, text: str, source: str) -> Reading:
        if not isinstance(source, str) or not source:
            raise ValueError("reading requires a source")
        tokens, graph, windows, cat, con, refs = self._statement(text, source)
        self.identity.decay()
        solution = self.solver.solve(graph)
        support: dict[tuple, float] = defaultdict(float)
        addresses: dict[tuple, Address] = {}
        origins: dict[tuple, set[str]] = defaultdict(set)
        fresh_labels: dict[str, str] = {}
        fresh_addresses: dict[str, Address] = {}
        for model, mass in solution.masses():
            seen = set()
            for window in windows:
                if model.get(window.use) != 1:
                    continue
                construction = window.construction
                predicate = (model.get(con[window.start + construction.predicate])
                             if construction.predicate is not None else None)
                roles = []
                for port, position in construction.roles:
                    index = window.start + position
                    value = (model.get(refs[index]) if index in refs
                             else model.get(con[index]))
                    roles.append((port, value))
                    if (isinstance(value, str)
                            and value not in self.identity.individuals):
                        fresh_labels[value] = tokens[index][2]
                        fresh_addresses[value] = Address(
                            source, 0, index, tokens[index][0], tokens[index][1])
                roles = tuple(roles)
                if predicate is None or any(v is None for _, v in roles):
                    continue
                key = (predicate, roles, construction.context,
                       construction.polarity)
                if key in seen:
                    continue
                seen.add(key)
                support[key] += mass
                origins[key].add(window.evidence)
                address = Address(source, 0, window.start,
                                  tokens[window.start][0],
                                  tokens[window.start + len(construction.pattern) - 1][1])
                current = addresses.get(key)
                if current is None or str(address) < str(current):
                    addresses[key] = address
        propositions = []
        for key, mass in sorted(support.items(),
                                key=lambda row: (-row[1], repr(row[0]))):
            predicate, roles, context, polarity = key
            identity = f"{source}#{self._fresh('prop')}"
            row = Proposition(identity, predicate, roles, context, source,
                              addresses[key], polarity, min(1.0, mass),
                              frozenset(origins[key]))
            merged = self.world.add(row)
            propositions.append(replace(row, identity=merged))
        for prop in propositions:
            for _port, handle in prop.roles:
                if handle in fresh_labels:
                    self.identity.ensure(handle, fresh_labels[handle],
                                         fresh_addresses[handle], prop.mass)
                self.identity.activate(handle, prop.mass)
        for i, (start, end, form) in enumerate(tokens):
            categories = dict(solution.marginal(cat[i]))
            concepts = dict(solution.marginal(con[i]))
            responsibilities = {}
            if categories:
                responsibilities["category"] = categories
            if concepts:
                responsibilities["concept"] = concepts
            if not responsibilities:
                continue
            context = []
            if i:
                context.append(f"-1:{tokens[i - 1][2]}")
            if i + 1 < len(tokens):
                context.append(f"+1:{tokens[i + 1][2]}")
            self.lattice.observe(source, Atom(Address(source, 0, i, start, end),
                                              form), responsibilities,
                                 context=tuple(context))
        reading = Reading(source, tuple(propositions), solution)
        self.readings[source] = reading
        return reading

    def ask(self, question: str, source: str | None = None) -> Answer:
        source = source or f"question:{self._fresh('q')}"
        _tokens, windows = self._question_windows(question, source)
        merged: dict[str, float] = {}
        support: dict[str, set[str]] = defaultdict(set)
        coverage: list[Coverage] = []
        incomplete = False
        for graph, window in windows:
            solution = self.solver.solve(graph)
            coverage.extend(solution.coverage)
            incomplete = incomplete or not solution.complete
            for value, mass in solution.marginal(window.answer):
                merged[value] = max(merged.get(value, 0.0), mass)
            for value, identities in window.support.items():
                support[value].update(identities)
        rows = tuple(sorted(merged.items(), key=lambda row: (-row[1], row[0])))
        if not rows:
            return Answer(None, "unknown", (), (), tuple(coverage))
        top = rows[0][1]
        leaders = [value for value, mass in rows if abs(mass - top) <= 1e-12]
        value = leaders[0] if len(leaders) == 1 else None
        if incomplete:
            status = "incomplete"
        elif len(leaders) > 1:
            status = "ambiguous"
        elif top >= 1.0 - 1e-9:
            status = "supported"
        else:
            status = "hypothesis"
        supporting = tuple(sorted(support.get(value, ()))) if value else ()
        if status == "supported" and not supporting:
            status = "hypothesis"
        return Answer(value, status, rows, supporting, tuple(coverage))

    def retract(self, source: str) -> tuple[str, ...]:
        removed = self.world.retract(source)
        self.readings.pop(source, None)
        self.lattice.retract(source)
        return removed

    def display(self, value) -> str:
        """Preferred label for a native handle (identity is preserved)."""
        return self.identity.label(value) if value is not None else ""
