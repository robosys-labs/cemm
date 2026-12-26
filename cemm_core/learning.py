"""Prediction, structural discrepancy and schema learning."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable

from .construction import ConstructionMemory
from .model import Epistemic, Proposition, SituationGraph, TermKind, TransitionSchema


@dataclass(frozen=True, slots=True)
class LearningTrace:
    identity: str
    source: str
    stage: str
    prediction: tuple
    observation: tuple
    discrepancy: str
    credited: tuple[str, ...]


class DevelopmentalLearner:
    """One learning loop over graph predictions and observations."""

    FUNCTIONAL = {"located", "owner", "property", "quantity", "name"}

    def __init__(self, graph: SituationGraph, constructions: ConstructionMemory):
        self.graph = graph
        self.constructions = constructions
        self.traces: list[LearningTrace] = []
        self.transition_rules: dict[str, list[tuple[str, str, str, float, str]]] = defaultdict(list)
        self._serial = 0

    def _trace(self, source: str, stage: str, prediction: Iterable,
               observation: Iterable, discrepancy: str,
               credited: Iterable[str]) -> LearningTrace:
        row = LearningTrace(f"lt{self._serial}", str(source), str(stage),
                            tuple(prediction), tuple(observation), str(discrepancy),
                            tuple(credited))
        self._serial += 1
        self.traces.append(row)
        return row

    def teach_synonym(self, form: str, meaning: str, *, source: str,
                      confidence: float = 1.0) -> None:
        evidence = self.graph.add_evidence(source, "teaching", confidence,
                                           ("synonym", form, meaning))
        self.constructions.teach_alias(form, meaning, evidence, confidence)
        self._trace(source, "lexical_sense", (), (form, meaning),
                    "new_mapping", (evidence,))

    def teach_transition(self, predicate: str, effect: str,
                         subject_role: str, value_role: str, *,
                         source: str, confidence: float = 1.0) -> str:
        evidence = self.graph.add_evidence(
            source, "teaching", confidence,
            ("transition", predicate, effect, subject_role, value_role))
        identity = f"schema:{predicate}:{len(self.transition_rules[predicate])}"
        row = (str(effect), str(subject_role), str(value_role), float(confidence), evidence)
        self.transition_rules[str(predicate)].append(row)
        if effect in self.FUNCTIONAL:
            self.graph.functional_predicates.add(str(effect))
        self.graph.schemas[identity] = TransitionSchema(
            identity, str(predicate), (), (),
            ((str(effect), str(subject_role), str(value_role)),),
            float(confidence), (evidence,))
        self._trace(source, "event_schema", (), row[:-1], "new_transition", (evidence,))
        return identity

    def predict_effects(self, proposition: Proposition) -> tuple[tuple[str, str, str, float, str], ...]:
        out = []
        for effect, subject_role, value_role, confidence, evidence in self.transition_rules.get(
                proposition.predicate, ()):
            subject = proposition.roles.get(subject_role)
            value = proposition.roles.get(value_role)
            if subject and value:
                out.append((effect, subject, value,
                            proposition.confidence * confidence, evidence))
        return tuple(out)

    def apply(self, propositions: Iterable[str], *, source: str) -> tuple[str, ...]:
        derived = []
        for identity in propositions:
            proposition = self.graph.propositions.get(identity)
            if proposition is None or proposition.polarity < 0:
                continue
            predicted = self.predict_effects(proposition)
            for effect, subject, value, confidence, schema_evidence in predicted:
                parents = tuple(proposition.evidence) + (schema_evidence,)
                evidence = self.graph.add_evidence(
                    f"{source}/prediction/{identity}/{effect}", "inference", confidence,
                    ("effect", identity, effect, subject, value), parents)
                derived.append(self.graph.add_proposition(
                    effect, {"subject": subject, "value": value},
                    context=proposition.context, interval=proposition.interval,
                    polarity=1, epistemic=Epistemic.INFERRED,
                    confidence=confidence, evidence=(evidence,),
                    episode=proposition.episode, parents=(identity,)))
                self._trace(source, "consequence", (), (effect, subject, value),
                            "predicted_effect", parents)
        return tuple(derived)

    def observe_transition(self, event: str, before: Iterable[tuple[str, str, str]],
                           after: Iterable[tuple[str, str, str]], *, source: str,
                           confidence: float = 0.7) -> tuple[str, ...]:
        """Induce candidate effects from changed functional state.

        Role names are resolved from the event's canonical role map.  Only a
        single changed fluent is promoted immediately; ambiguous changes remain
        as learning traces for later cross-situational consolidation.
        """
        proposition = self.graph.propositions[event]
        inverse = {term: role for role, term in proposition.roles.items()}
        before_set = set(before)
        changes = [row for row in after if row not in before_set]
        promoted = []
        for predicate, subject, value in changes:
            subject_role = inverse.get(subject)
            value_role = inverse.get(value)
            if not subject_role or not value_role:
                continue
            if len(changes) == 1:
                promoted.append(self.teach_transition(
                    proposition.predicate, predicate, subject_role, value_role,
                    source=source, confidence=confidence))
            else:
                self._trace(source, "event_schema", tuple(before), tuple(after),
                            "ambiguous_effect", tuple(proposition.evidence))
        return tuple(promoted)

    def diagnose(self, *, source: str, stages: Iterable[tuple[str, bool, str]]) -> str:
        """Credit the earliest failed stage; later rankers may not mask it."""
        for stage, success, detail in stages:
            if not success:
                self._trace(source, stage, (), (), detail, ())
                return stage
        self._trace(source, "complete", (), (), "none", ())
        return "complete"

