"""Explicit, bounded hypothetical schedules over the existing effect interpreter.

Only the supplied occurrences are evaluated. This is not a physics scheduler,
an event recognizer, a truth-admission path, or an implicit causal search.
"""
from dataclasses import dataclass, replace
from itertools import groupby

from .programs import (Invocation, Program, Receipt, Schema, Snapshot, branch,
                       preview, validate_snapshot)
from .values import TIME, Quantity


def _time(value, label):
    if not isinstance(value, Quantity) or value.dimension != TIME or value.value < 0:
        raise ValueError(f"{label} must be a nonnegative time quantity")


@dataclass(frozen=True)
class Scheduled:
    at: Quantity
    invocation: Invocation

    def __post_init__(self):
        _time(self.at, "scheduled time")
        if not isinstance(self.invocation, Invocation) or not isinstance(self.invocation.program, Program):
            raise TypeError("scheduled simulation requires an executable invocation")


@dataclass(frozen=True)
class SimulationFrontier:
    kind: str
    at: Quantity
    event_refs: tuple[str, ...]
    reasons: tuple[str, ...] = ()


@dataclass(frozen=True)
class SimulationResult:
    snapshot: Snapshot
    receipts: tuple[Receipt, ...]
    complete: bool
    frontiers: tuple[SimulationFrontier, ...]
    assumptions: tuple[str, ...]


ASSUMPTIONS = (
    "Unassigned state persists between scheduled events; no unlisted interventions or flows.",
    "Only supplied occurrences are simulated; no implicit causal successors are generated.",
    "Equal-time occurrences are simultaneous; causal ordering requires separate explicit calls.",
)


def simulate(snapshot: Snapshot, schema: Schema, schedule: tuple[Scheduled, ...],
             horizon: Quantity, max_batches: int = 8) -> SimulationResult:
    """Evaluate absolute-time occurrences within a duration from the source time.

    ``complete`` means all supplied occurrences were processed. A horizon/budget
    limit or non-enabled batch returns a frontier and the last completed state.
    Receipts include a blocked batch's diagnostic receipt, but its effects and
    tentative time advance are never installed. A zero horizon executes nothing.
    Every returned snapshot is a fresh simulated view, including an empty run.
    """
    validate_snapshot(snapshot, schema)
    _time(horizon, "horizon")
    if type(max_batches) is not int or max_batches < 0:
        raise ValueError("max_batches must be a nonnegative integer")
    items = tuple(schedule)
    if any(not isinstance(item, Scheduled) for item in items):
        raise TypeError("schedule must contain Scheduled records")
    if any(item.at < snapshot.time for item in items):
        raise ValueError("scheduled occurrence precedes the source snapshot")
    refs = [item.invocation.event_ref for item in items]
    if len(refs) != len(set(refs)) or set(refs) & snapshot.applied_events:
        raise ValueError("duplicate event occurrence")
    current = replace(snapshot, mode="simulated")
    receipts = []
    end = snapshot.time + horizon
    batches = groupby(sorted(items, key=lambda item: item.at.value), key=lambda item: item.at)
    for completed, (at, entries) in enumerate(batches):
        calls = tuple(item.invocation for item in entries)
        event_refs = tuple(sorted(call.event_ref for call in calls))
        limit = "horizon" if horizon.value == 0 or at > end else (
            "batch_budget" if completed >= max_batches else None)
        if limit:
            frontier = SimulationFrontier(limit, at, event_refs)
            return SimulationResult(current, tuple(receipts), False, (frontier,), ASSUMPTIONS)
        candidate = replace(current, time=at,
                            microstep=0 if at > current.time else current.microstep)
        receipt = preview(candidate, schema, calls)
        receipts.append(receipt)
        if receipt.status != "enabled":
            frontier = SimulationFrontier(receipt.status, at, event_refs, receipt.reasons)
            return SimulationResult(current, tuple(receipts), False, (frontier,), ASSUMPTIONS)
        current = branch(candidate, receipt)
    return SimulationResult(current, tuple(receipts), True, (), ASSUMPTIONS)
