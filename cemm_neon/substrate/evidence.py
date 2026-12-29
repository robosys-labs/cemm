"""Typed, source-owned evidence with transitive retraction.

Every piece of support, contradiction, teaching or observation is an evidence
record.  Records form a DAG through ``parents``; retracting a source retracts
everything derived from it.  Reliability is provenance metadata: it is never
folded into a potential by the ledger itself.
"""
from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field

from .address import Address


def owned_by(owner: str, source: str) -> bool:
    """True when an observation owner belongs to a source family.

    Owners are ``source|address`` (or a bare source); retracting a source
    removes every unit it owns.
    """
    return owner == source or owner.startswith(source + "|")


@dataclass(frozen=True, slots=True)
class Evidence:
    identity: str
    source: str
    channel: str
    reliability: float = 1.0
    parents: tuple[str, ...] = ()
    independence: str = ""
    addresses: frozenset[Address] = field(default_factory=frozenset)
    active: bool = True

    def __post_init__(self):
        for name in ("identity", "source", "channel"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value:
                raise ValueError(f"evidence {name} must be a nonempty string")
        if not isinstance(self.reliability, (int, float)) or isinstance(
                self.reliability, bool) or not 0.0 <= float(self.reliability) <= 1.0:
            raise ValueError("evidence reliability outside [0, 1]")
        if any(not isinstance(x, str) or not x for x in self.parents):
            raise ValueError("evidence parents must be ids")
        if not isinstance(self.independence, str):
            raise ValueError("evidence independence must be a string")
        if any(not isinstance(x, Address) for x in self.addresses):
            raise ValueError("evidence addresses must be Address values")


class EvidenceLedger:
    """Append-only source ledger with transitive retraction."""

    def __init__(self):
        self.records: dict[str, Evidence] = {}
        self.children: dict[str, set[str]] = defaultdict(set)
        self._serial = 0
        self.clock = 0

    def append(self, source: str, channel: str, reliability: float = 1.0,
               parents=(), independence: str | None = None,
               addresses=()) -> str:
        if not isinstance(source, str) or not source:
            raise ValueError("evidence requires a source")
        if not isinstance(channel, str) or not channel:
            raise ValueError("evidence requires a channel")
        parent_ids = tuple(dict.fromkeys(str(x) for x in parents))
        if any(x not in self.records for x in parent_ids):
            raise ValueError("derived evidence has unknown parent")
        if independence is None:
            independence = source
        self.clock += 1
        identity = f"e{self._serial}"
        self._serial += 1
        record = Evidence(identity, source, channel, float(reliability),
                          parent_ids, str(independence),
                          frozenset(addresses), True)
        self.records[identity] = record
        for parent in parent_ids:
            self.children[parent].add(identity)
        return identity

    def get(self, identity: str) -> Evidence:
        return self.records[identity]

    def active(self, identity: str) -> bool:
        record = self.records.get(identity)
        return record is not None and record.active

    def retract_source(self, source: str) -> set[str]:
        """Withdraw a source family and every record derived from it."""
        if not isinstance(source, str) or not source:
            return set()
        seeds = {identity for identity, row in self.records.items()
                 if row.active and (row.source == source
                                    or row.source.startswith(source + "/"))}
        removed = set(seeds)
        queue = deque(seeds)
        while queue:
            parent = queue.popleft()
            for child in self.children.get(parent, ()):
                if child not in removed:
                    removed.add(child)
                    queue.append(child)
        for identity in removed:
            row = self.records[identity]
            self.records[identity] = Evidence(
                row.identity, row.source, row.channel, row.reliability,
                row.parents, row.independence, row.addresses, False)
        return removed

    def __len__(self) -> int:
        return len(self.records)
