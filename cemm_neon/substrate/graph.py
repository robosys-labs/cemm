"""The one graph: terms, factors and the evidence ledger under one revision.

The graph is the only mutable object in the substrate.  Every mutation bumps a
monotonic revision.  Retracting a source invalidates dependent factors and
terms and returns the affected addresses for local revalidation.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import replace

from .address import Address
from .evidence import EvidenceLedger
from .factors import ACTIVE, RETRACTED, Factor, Potential
from .terms import Term


class Graph:
    def __init__(self):
        self._revision = 0
        self.terms: dict[str, Term] = {}
        self.factors: dict[str, Factor] = {}
        self.ledger = EvidenceLedger()
        self._serials: dict[str, int] = defaultdict(int)

    @property
    def revision(self) -> int:
        return self._revision

    def _bump(self):
        self._revision += 1

    def _id(self, prefix: str) -> str:
        value = self._serials[prefix]
        self._serials[prefix] += 1
        return f"{prefix}{value}"

    def append_evidence(self, source: str, channel: str, **kw) -> str:
        identity = self.ledger.append(source, channel, **kw)
        self._bump()
        return identity

    def add_term(self, term: Term) -> str:
        if not isinstance(term, Term):
            raise ValueError("graph holds Terms")
        if term.identity in self.terms:
            raise ValueError(f"duplicate term {term.identity!r}")
        for evidence in term.evidence:
            if evidence not in self.ledger.records:
                raise ValueError("term cites unknown evidence")
        self.terms[term.identity] = term
        self._bump()
        return term.identity

    def add_factor(self, kind: str, potential: Potential, evidence=(),
                   dependencies=(), identity: str | None = None) -> str:
        if not isinstance(potential, Potential):
            raise ValueError("factor requires a Potential")
        evidence = frozenset(evidence)
        for item in evidence:
            if item not in self.ledger.records:
                raise ValueError("factor cites unknown evidence")
        identity = identity or self._id("f")
        if identity in self.factors:
            raise ValueError(f"duplicate factor {identity!r}")
        factor = Factor(identity, kind, potential, evidence,
                        frozenset(dependencies), ACTIVE)
        self.factors[identity] = factor
        self._bump()
        return identity

    def factor(self, identity: str) -> Factor:
        return self.factors[identity]

    def active_factors(self) -> tuple[Factor, ...]:
        return tuple(f for f in self.factors.values() if f.active(self.ledger))

    def _affected(self, factor: Factor) -> set[Address]:
        addresses = set(factor.dependencies)
        for evidence in factor.evidence:
            addresses.update(self.ledger.get(evidence).addresses)
        return addresses

    def retract_factor(self, identity: str) -> tuple[Address, ...]:
        factor = self.factors.get(identity)
        if factor is None or factor.status != ACTIVE:
            return ()
        addresses = self._affected(factor)
        self.factors[identity] = replace(factor, status=RETRACTED)
        self._bump()
        return tuple(sorted(addresses, key=str))

    def retract_source(self, source: str) -> tuple[Address, ...]:
        removed = self.ledger.retract_source(source)
        if not removed:
            return ()
        affected: set[Address] = set()
        for identity, factor in tuple(self.factors.items()):
            if factor.status == ACTIVE and factor.evidence and any(
                    not self.ledger.active(e) for e in factor.evidence):
                affected.update(self._affected(factor))
                self.factors[identity] = replace(factor, status=RETRACTED)
        for identity, term in tuple(self.terms.items()):
            if term.evidence and any(not self.ledger.active(e)
                                     for e in term.evidence):
                if term.address is not None:
                    affected.add(term.address)
                del self.terms[identity]
        self._bump()
        return tuple(sorted(affected, key=str))
