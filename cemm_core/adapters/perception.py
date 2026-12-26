"""Perception-to-situation adapter using the canonical proposition API."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping

from ..model import Epistemic, SituationGraph, TermKind


@dataclass(frozen=True, slots=True)
class Observation:
    predicate: str
    roles: Mapping[str, str]
    at: float | None = None
    track_types: Mapping[str, tuple[str, ...]] | None = None
    confidence: float = 1.0


class PerceptionAdapter:
    def __init__(self, graph: SituationGraph):
        self.graph = graph
        self.tracks: dict[str, str] = {}

    def track(self, external_id: str, *, label: str | None = None,
              types: Iterable[str] = (), evidence: Iterable[str] = ()) -> str:
        key = str(external_id)
        if key not in self.tracks:
            self.tracks[key] = self.graph.new_term(
                TermKind.REFERENT, label or key, types, evidence,
                features={"external_track": key})
        elif label:
            self.graph.alias(self.tracks[key], label, 1.0, evidence)
        return self.tracks[key]

    def ingest(self, observations: Iterable[Observation], *, source: str) -> tuple[str, ...]:
        proposition_ids = []
        for index, observation in enumerate(observations):
            evidence = self.graph.add_evidence(
                f"{source}/{index}", "perception", observation.confidence,
                (observation.predicate, tuple(sorted(observation.roles.items()))))
            role_terms = {}
            for role, external in observation.roles.items():
                types = (observation.track_types or {}).get(external, ())
                role_terms[str(role)] = self.track(external, label=external,
                                                    types=types, evidence=(evidence,))
            interval = None
            if observation.at is not None:
                interval = self.graph.add_interval(observation.at, observation.at,
                                                   evidence=(evidence,))
            proposition_ids.append(self.graph.add_proposition(
                observation.predicate, role_terms, interval=interval,
                epistemic=Epistemic.OBSERVED, confidence=observation.confidence,
                evidence=(evidence,)))
            self.graph.tick()
        return tuple(proposition_ids)

