"""The continuous learning loop over the grounding lattice.

One ledger records every update.  Retraction removes the source's contribution
from the lattice and its transactions from the ledger, returning the affected
addresses for local revalidation.
"""
from __future__ import annotations

from ..ground.atom import Atom
from ..ground.lattice import GroundingLattice
from .transaction import LearningTransaction


class LearningLoop:
    def __init__(self, lattice: GroundingLattice):
        if not isinstance(lattice, GroundingLattice):
            raise ValueError("learning loop needs a grounding lattice")
        self.lattice = lattice
        self.transactions: dict[tuple[str, str], LearningTransaction] = {}

    def observe(self, source: str, atom: Atom, responsibilities,
                context=()) -> LearningTransaction:
        row = self.lattice.observe(source, atom, responsibilities, context)
        self.transactions[(source, str(atom.address))] = row
        return row

    def retract(self, source: str) -> tuple:
        rows = [row for (owner, _), row in self.transactions.items()
                if owner == source]
        for key in [k for k in self.transactions if k[0] == source]:
            del self.transactions[key]
        self.lattice.retract(source)
        addresses = {a for row in rows for a in row.addresses}
        return tuple(sorted(addresses, key=str))
