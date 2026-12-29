"""A minimal reader over the Neon substrate.

Statements and questions are built from the same lexical and construction
factors and use the same canonical port names.  Reading writes propositions to
the source-owned world; asking only reads it.

A construction application is an explicit alternative: each viable window is
solved in its own component and alternatives are retained with their relative
mass.  Joint selection across overlapping constructions is later work.  Every
token keeps an atom even when no construction matches, and unresolved concepts
stay explicit.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field, replace
from math import log

from .ground.atom import Atom
from .ground.lattice import GroundingLattice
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
    construction: object
    start: int
    graph: Graph
    cat: dict[int, str]
    con: dict[int, str]
    answer: str | None = None
    support: dict[str, set[str]] = field(default_factory=dict)
    evidence: str = ""


class Reader:
    def __init__(self, language, *, solver: Solver | None = None,
                 lattice: GroundingLattice | None = None):
        self.language = language
        self.world = World()
        self.solver = solver or Solver(limit=8192, keep=24, beam=128)
        self.lattice = lattice or GroundingLattice()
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

    def _window(self, source: str, tokens, construction, start: int,
                question: bool) -> _Window:
        graph = Graph()
        start_offset = tokens[start][0]
        end_offset = tokens[start + len(construction.pattern) - 1][1]
        address = Address(source, 0, start, start_offset, end_offset)
        evidence = graph.append_evidence(
            source, "question" if question else "text", addresses=(address,))
        positions = range(start, start + len(construction.pattern))
        cat = {i: f"?cat:{i}" for i in positions}
        con = {i: f"?con:{i}" for i in positions}
        for i in positions:
            token_start, token_end, form = tokens[i]
            token_address = Address(source, 0, i, token_start, token_end)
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
            graph.add_factor("lexical", Potential((cat[i], con[i]), rows),
                             evidence=(evidence,),
                             dependencies=(token_address,))
        graph.add_factor(
            "construction",
            Potential(tuple(cat[i] for i in positions),
                      ((construction.pattern, 0.0),)),
            evidence=(evidence,), dependencies=(address,))
        window = _Window(construction, start, graph, cat, con, evidence=evidence)
        if not question:
            return window

        wh_position = start + dict(construction.roles)[construction.wh]
        answer = f"?answer:{construction.identity}:{start}"
        window.answer = answer
        variables = []
        if construction.predicate is not None:
            variables.append(con[start + construction.predicate])
        for port, position in construction.roles:
            if port == construction.wh:
                continue
            variables.append(con[start + position])
        variables.append(answer)
        rows = {}
        used = set()
        for prop in self.world.rows():
            if prop.polarity != 1 or prop.mass <= 0:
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
            rows[key] = max(rows.get(key, _NEG_INF), log(prop.mass))
            used.update(prop.evidence)
            window.support.setdefault(answer_value, set()).add(prop.identity)
        if rows:
            graph.add_factor("goal", Potential(tuple(variables),
                                              tuple(rows.items())),
                             evidence=tuple(sorted(used)),
                             dependencies=tuple(p.address
                                                for p in self.world.rows()))
        return window

    def _windows(self, text: str, source: str, *, question: bool):
        tokens = self._tokens(text)
        windows = []
        for construction in self.language.constructions:
            if (construction.wh is not None) != question:
                continue
            size = len(construction.pattern)
            for start in range(len(tokens) - size + 1):
                viable = all(
                    construction.pattern[offset] in
                    self._possible_categories(tokens[start + offset][2])
                    for offset in range(size))
                if viable:
                    windows.append(self._window(source, tokens, construction,
                                                start, question))
        return tokens, tuple(windows)

    def _singleton(self, source: str, tokens, i: int) -> _Window:
        graph = Graph()
        start, end, form = tokens[i]
        address = Address(source, 0, i, start, end)
        evidence = graph.append_evidence(source, "text", addresses=(address,))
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
        cat, con = f"?cat:{i}", f"?con:{i}"
        graph.add_factor("lexical", Potential((cat, con), rows),
                         evidence=(evidence,), dependencies=(address,))
        return _Window(None, i, graph, {i: cat}, {i: con}, evidence=evidence)

    def read(self, text: str, source: str) -> Reading:
        if not isinstance(source, str) or not source:
            raise ValueError("reading requires a source")
        tokens, windows = self._windows(text, source, question=False)
        if not windows:
            windows = tuple(self._singleton(source, tokens, i)
                            for i in range(len(tokens)))
        prior = 1.0 / len(windows) if windows else 0.0
        support: dict[tuple, float] = defaultdict(float)
        addresses: dict[tuple, Address] = {}
        origins: dict[tuple, set[str]] = defaultdict(set)
        responsibilities: dict[int, dict[str, dict]] = defaultdict(
            lambda: {"category": defaultdict(float), "concept": defaultdict(float)})
        best: Solution | None = None
        for window in windows:
            solution = self.solver.solve(window.graph)
            if best is None or solution.status == "supported":
                best = solution
            for model, mass in solution.masses():
                key = None
                if window.construction is not None:
                    predicate = (model.get(window.con[window.start + window.construction.predicate])
                                 if window.construction.predicate is not None else None)
                    roles = tuple((port, model.get(window.con[window.start + position]))
                                  for port, position in window.construction.roles)
                    if predicate is not None and all(v is not None for _, v in roles):
                        key = (predicate, roles)
                if key is not None:
                    support[key] += prior * mass
                    origins[key].add(window.evidence)
                    address = Address(source, 0, window.start,
                                      tokens[window.start][0],
                                      tokens[window.start + len(window.construction.pattern) - 1][1])
                    current = addresses.get(key)
                    if current is None or str(address) < str(current):
                        addresses[key] = address
                for i in window.cat:
                    for value, p in solution.marginal(window.cat[i]):
                        responsibilities[i]["category"][value] += prior * mass * p
                    for value, p in solution.marginal(window.con[i]):
                        responsibilities[i]["concept"][value] += prior * mass * p
        propositions = []
        for key, mass in sorted(support.items(), key=lambda row: (-row[1], repr(row[0]))):
            predicate, roles = key
            identity = f"{source}#{self._fresh('prop')}"
            row = Proposition(identity, predicate, roles, "actual", source,
                              addresses[key], 1, min(1.0, mass),
                              frozenset(origins[key]))
            merged = self.world.add(row)
            propositions.append(replace(row, identity=merged))
        for i, (_start, _end, form) in enumerate(tokens):
            rows = responsibilities.get(i)
            if not rows:
                continue
            total = sum(rows["category"].values())
            if total <= 0:
                continue
            categories = {k: v / total for k, v in rows["category"].items()}
            concepts = {k: v / total for k, v in rows["concept"].items()}
            address = Address(source, 0, i, tokens[i][0], tokens[i][1])
            context = []
            if i:
                context.append(f"-1:{tokens[i - 1][2]}")
            if i + 1 < len(tokens):
                context.append(f"+1:{tokens[i + 1][2]}")
            self.lattice.observe(source, Atom(address, form),
                                 {"category": categories, "concept": concepts},
                                 context=tuple(context))
        reading = Reading(source, tuple(propositions), best)
        self.readings[source] = reading
        return reading

    def ask(self, question: str, source: str | None = None) -> Answer:
        source = source or f"question:{self._fresh('q')}"
        _tokens, windows = self._windows(question, source, question=True)
        merged: dict[str, float] = {}
        support: dict[str, set[str]] = defaultdict(set)
        coverage: list[Coverage] = []
        incomplete = False
        for window in windows:
            solution = self.solver.solve(window.graph)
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
