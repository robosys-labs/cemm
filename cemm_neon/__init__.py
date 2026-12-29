"""CEMM-Neon: one addressed meaning substrate, one solver, one learning loop.

The package is intentionally independent of ``cemm_sapiens`` and ``cemm_core``.
Mechanisms propose factors; the solver interprets; the learner updates; the
evidence ledger records.
"""
from .substrate.address import Address
from .substrate.evidence import Evidence, EvidenceLedger
from .substrate.factors import Factor, Potential
from .substrate.graph import Graph
from .substrate.terms import Term, TermKind

__all__ = [
    "Address", "Evidence", "EvidenceLedger", "Factor", "Graph",
    "Potential", "Term", "TermKind",
]
