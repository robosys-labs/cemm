"""Stable application API over one situation graph."""
from __future__ import annotations

from dataclasses import dataclass, replace
from hashlib import sha256
import json
import re
from itertools import combinations
from typing import Iterable

from .adapters.perception import Observation, PerceptionAdapter
from .adapters.text_en import EnglishAdapter
from .construction import ConstructionMemory
from .learning import DevelopmentalLearner
from .model import ContextKind, Epistemic, QueryGoal, QueryResult, SituationGraph, TermKind
from .relational import RelationalReasoner


@dataclass(frozen=True, slots=True)
class Answer:
    value: object
    status: str
    probability: float
    evidence: tuple[str, ...]
    proposition: str | None = None
    alternatives: tuple[tuple[object, float], ...] = ()
    missing: tuple[str, ...] = ()
    commitment: str = ""
    query: QueryGoal | None = None


class Sapiens:
    """Developmental situation-model agent.

    ``ask`` and ``choose`` both execute the same query.  ``choose`` first
    commits the open distribution and can only map supplied forms onto it.
    """

    def __init__(self, *, developmental_prior: bool = True):
        self.graph = SituationGraph()
        self.constructions = ConstructionMemory()
        self.language = EnglishAdapter(self.graph, self.constructions)
        self.perception = PerceptionAdapter(self.graph)
        self.learning = DevelopmentalLearner(self.graph, self.constructions)
        self.relational = RelationalReasoner(self.graph)
        self._turn = 0
        if developmental_prior:
            self._teach_developmental_prior()

    def _teach_developmental_prior(self) -> None:
        # This is explicit learned world knowledge, not nucleus control logic.
        for predicate, effect, subject, value in (
            ("move", "located", "actor", "destination"),
            ("go", "located", "actor", "destination"),
            ("travel", "located", "actor", "destination"),
            ("arrive", "located", "actor", "destination"),
            ("put", "located", "theme", "location"),
            ("place", "located", "theme", "location"),
            ("give", "owner", "theme", "recipient"),
            ("send", "located", "theme", "destination"),
            ("stay", "use", "actor", "location"),
            ("open", "property", "theme", "event"),
            ("close", "property", "theme", "event"),
        ):
            self.learning.teach_transition(predicate, effect, subject, value,
                                            source="development/common-events", confidence=0.9)
        for left, right in (("won", "win"), ("opened", "open"), ("moved", "move"),
                            ("gave", "give"), ("located", "be"),
                            ("award", "give"), ("pick", "add"),
                            ("think", "state"), ("reside", "live")):
            self.learning.teach_synonym(left, right, source="development/morphology", confidence=0.95)

    def begin_episode(self) -> str:
        self.graph.end_episode()
        return self.graph.begin_episode()

    def read(self, text: str, *, source: str | None = None) -> "Sapiens":
        source = source or f"language/{self._turn}"
        self._turn += 1
        identities = self.language.ingest(text, source=source)
        self.learning.apply(identities, source=source)
        return self

    def observe(self, observations: Iterable[Observation], *, source: str | None = None) -> "Sapiens":
        source = source or f"perception/{self._turn}"
        self._turn += 1
        identities = self.perception.ingest(observations, source=source)
        self.learning.apply(identities, source=source)
        return self

    def teach_synonym(self, form: str, meaning: str, *, source: str | None = None) -> "Sapiens":
        self.learning.teach_synonym(self.language.lemma(form), self.language.lemma(meaning),
                                    source=source or f"teaching/{self._turn}")
        self._turn += 1
        return self

    def teach_transition(self, predicate: str, effect: str,
                         subject_role: str, value_role: str, *,
                         source: str | None = None) -> "Sapiens":
        self.learning.teach_transition(predicate, effect, subject_role, value_role,
                                       source=source or f"teaching/{self._turn}")
        self._turn += 1
        return self

    def teach_concept(self, label: str, *, source: str | None = None, **knowledge) -> str:
        value = self.relational.teach_concept(
            label, source=source or f"teaching/{self._turn}", **knowledge)
        self._turn += 1
        return value

    def teach_association(self, cue: str, concept: str, *,
                          source: str | None = None,
                          confidence: float = 1.0) -> "Sapiens":
        """Teach reusable conceptual knowledge without binding an answer.

        For example, experience can teach ``snowman`` ↔ ``Christmas``;
        later an unseen title containing *snowman* can satisfy a theme query.
        """
        origin = source or f"teaching/{self._turn}"
        evidence = self.graph.add_evidence(
            origin, "teaching", confidence, ("association", cue, concept))
        cue_term = self.graph.resolve_or_create(
            cue, TermKind.CONCEPT, ("concept",), (evidence,))
        concept_term = self.graph.resolve_or_create(
            concept, TermKind.CONCEPT, ("concept",), (evidence,))
        self.graph.add_proposition(
            "associated", {"subject": cue_term, "concept": concept_term},
            epistemic=Epistemic.REMEMBERED, confidence=confidence,
            evidence=(evidence,))
        self._turn += 1
        return self

    def retract(self, source: str) -> set[str]:
        return self.graph.retract(source)

    @staticmethod
    def _normal(value: object) -> str:
        return " ".join(re.findall(r"[a-z0-9]+", str(value).casefold()))

    def _realize(self, value: object, answer_type: str | None) -> object:
        if value is None or isinstance(value, (bool, int, float)):
            return value
        if isinstance(value, tuple):
            return tuple(self._realize(x, answer_type) for x in value)
        term = self.graph.terms.get(str(value))
        if term is None:
            return value
        # Prefer the most informative supported surface span.  This preserves
        # multiword names and temporal phrases.
        spans = [row for row in term.source_spans
                 if any(self.graph.ledger.records.get(e) and self.graph.ledger.active(e)
                        for e in term.evidence)]
        if spans:
            labels = [row[3] for row in spans if row[3]]
            if labels:
                realized = max(labels, key=lambda text: (len(text.split()), len(text)))
                if answer_type == "time":
                    realized = re.sub(r"^(?:the|a|an)\s+", "", realized,
                                      flags=re.IGNORECASE)
                return realized
        return term.label()

    def _execute(self, goal: QueryGoal) -> tuple[QueryResult, ...]:
        if goal.predicate == "@alias":
            expected = dict(goal.constraints).get("subject", "")
            candidates = []
            for identity, term in self.graph.terms.items():
                match = self.graph.term_matches(identity, expected)
                if match <= 0.0:
                    continue
                for label, confidence in term.labels.items():
                    if self._normal(label) == self._normal(expected):
                        continue
                    display = next((span[3] for span in reversed(term.source_spans)
                                    if self._normal(span[3]) == self._normal(label)), label)
                    candidates.append(QueryResult(display, "supported", match * confidence,
                                                  None, tuple(term.evidence)))
            if candidates:
                total = sum(row.probability for row in candidates)
                return tuple(replace(row, probability=row.probability / total)
                             for row in sorted(candidates, key=lambda x: -x.probability))
            return (QueryResult(None, "unknown", 0.0, None, ()),)
        rows = self.graph.query(goal, self.language.predicate_equivalent)
        # Lexical composition over explicitly learned associations.  The
        # teaching supplies only cue↔concept knowledge; candidates still have
        # to be independently present in the current situation graph.
        if goal.predicate == "associated" and goal.requested_role == "subject":
            concept = dict(goal.constraints).get("concept")
            cues = []
            for proposition in self.graph.active_propositions():
                if proposition.predicate != "associated":
                    continue
                concept_term = proposition.roles.get("concept")
                cue_term = proposition.roles.get("subject")
                if (concept and concept_term and cue_term and
                        self.graph.term_matches(concept_term, concept) > 0.0):
                    cues.append((cue_term, proposition))
            composed = []
            for cue_term, proposition in cues:
                cue_words = set(self.graph.terms[cue_term].label().split())
                for identity, term in self.graph.terms.items():
                    if identity in {cue_term, proposition.roles.get("concept")} or not term.source_spans:
                        continue
                    label_words = set(term.label().split())
                    if cue_words and cue_words <= label_words:
                        composed.append(QueryResult(
                            identity, "supported", proposition.confidence,
                            proposition.identity, tuple(proposition.evidence)))
            if composed:
                total = sum(x.probability for x in composed)
                rows = tuple(replace(x, probability=x.probability / total)
                             for x in composed)
        # Coordinated referents ask for a shared relation, not a fictitious
        # referent whose label happens to contain "and".  Execute each conjunct
        # against the same proposition pattern and intersect answer identities.
        if not (rows and rows[0].value is not None):
            conjunction = next(((role, value) for role, value in goal.constraints
                                if not value.startswith("?") and
                                len(re.split(r"\s+(?:and|&)\s+", value,
                                             flags=re.IGNORECASE)) > 1), None)
            if conjunction:
                role, combined = conjunction
                parts = tuple(x.strip() for x in re.split(
                    r"\s+(?:and|&)\s+", combined, flags=re.IGNORECASE) if x.strip())
                answer_rows = []
                for part in parts:
                    subgoal = replace(goal, constraints=tuple(
                        (key, part if key == role and value == combined else value)
                        for key, value in goal.constraints))
                    answer_rows.append(self.graph.query(
                        subgoal, self.language.predicate_equivalent))
                supported = [tuple(x for x in result if x.value is not None)
                             for result in answer_rows]
                if supported and all(supported):
                    common = set(x.value for x in supported[0])
                    for result in supported[1:]:
                        common &= {x.value for x in result}
                    if common:
                        merged = []
                        for value in common:
                            proofs = [x for result in supported for x in result
                                      if x.value == value]
                            merged.append(QueryResult(
                                value, "supported", min(x.probability for x in proofs),
                                proofs[0].proposition,
                                tuple(dict.fromkeys(e for x in proofs for e in x.evidence))))
                        total = sum(x.probability for x in merged)
                        rows = tuple(replace(x, probability=x.probability / total)
                                     for x in sorted(merged,
                                                     key=lambda item: -item.probability))
        # Role equivalence is learned/typed, not implemented in the graph.
        if rows and rows[0].value is not None:
            return rows
        fallbacks = []
        if goal.requested_role == "destination":
            fallbacks = ["location", "theme", "source"]
        elif goal.requested_role == "location":
            fallbacks = ["destination", "value"]
        elif goal.requested_role == "cause":
            fallbacks = ["reason", "source"]
        elif goal.requested_role == "actor":
            fallbacks = ["subject", "agent", "owner"]
        elif goal.requested_role == "theme":
            fallbacks = ["value", "patient", "object", "location"]
        for role in fallbacks:
            alternative = replace(goal, requested_role=role,
                                  constraints=tuple((role if key == goal.requested_role else key, value)
                                                    for key, value in goal.constraints))
            candidate = self.graph.query(alternative, self.language.predicate_equivalent)
            if candidate and candidate[0].value is not None:
                return candidate
        # Executable partial meaning: when a proposition has the requested
        # predicate and answer role but lacks a secondary modifier, preserve a
        # provisional result rather than collapsing to unknown. Actor/subject
        # constraints are relaxed last, and no new fact is manufactured.
        fixed = [(key, value) for key, value in goal.constraints
                 if not value.startswith("?")]
        removable = sorted(fixed, key=lambda row: row[0] in {"actor", "subject", "theme"})
        role_variants = tuple(dict.fromkeys((goal.requested_role, *fallbacks)))
        for size in range(1, min(2, len(removable)) + 1):
            for role in role_variants:
                if role is None:
                    continue
                base = replace(goal, requested_role=role,
                               constraints=tuple((role if key == goal.requested_role else key, value)
                                                 for key, value in goal.constraints))
                for dropped in combinations(removable, size):
                    drop = set(dropped)
                    relaxed = replace(base, constraints=tuple(
                        row for row in base.constraints if row not in drop and
                        not any(row[1] == value and key in drop
                                for key, value in dropped)))
                    candidate = self.graph.query(relaxed, self.language.predicate_equivalent)
                    if candidate and candidate[0].value is not None:
                        missing = tuple(key for key, _ in dropped)
                        return tuple(replace(row, status="provisional",
                                             missing=tuple(dict.fromkeys((*row.missing, *missing))))
                                     for row in candidate)
        return rows

    def alternatives(self, question: str) -> tuple[Answer, ...]:
        goal = self.language.parse_question(question)
        results = self._execute(goal)
        realized = []
        for row in results:
            value = self._realize(row.value, goal.answer_type)
            realized.append(Answer(value, row.status, row.probability, row.evidence,
                                   row.proposition, missing=row.missing, query=goal))
        return tuple(realized)

    def ask(self, question: str) -> Answer:
        goal = self.language.parse_question(question)
        results = self._execute(goal)
        supported = [row for row in results if row.value is not None]
        payload = [(row.value, row.probability, row.proposition) for row in results]
        commitment = sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()
        if not supported:
            row = results[0] if results else QueryResult(None, "unknown", 0.0, None, ())
            return Answer(None, row.status, row.probability, row.evidence,
                          row.proposition, (), row.missing, commitment, goal)
        top = supported[0]
        value = self._realize(top.value, goal.answer_type)
        alternatives = tuple((self._realize(row.value, goal.answer_type), row.probability)
                             for row in supported)
        return Answer(value, top.status, top.probability, top.evidence,
                      top.proposition, alternatives, top.missing, commitment, goal)

    def choose(self, question: str, options: Iterable[str]) -> Answer:
        open_answer = self.ask(question)
        options = tuple(options)
        if len(options) < 2 or len(set(options)) != len(options):
            raise ValueError("distinct options required")
        if open_answer.value is None:
            return replace(open_answer, status="unknown-before-options")
        target = self._normal(open_answer.value)
        scored = []
        for option in options:
            words = set(self._normal(option).split())
            wanted = set(target.split())
            score = len(words & wanted) / max(1, len(words | wanted))
            if self._normal(option) == target:
                score = 1.0
            scored.append((option, score))
        scored.sort(key=lambda row: -row[1])
        if not scored or scored[0][1] <= 0.0 or (len(scored) > 1 and scored[0][1] == scored[1][1]):
            return replace(open_answer, value=None, status="unmapped-choice",
                           alternatives=tuple(scored))
        return replace(open_answer, value=scored[0][0],
                       alternatives=tuple(scored), status="supported-choice")

    def simulate(self, statements: str) -> "Sapiens":
        clone = Sapiens.__new__(Sapiens)
        clone.graph, context = self.graph.fork_context(ContextKind.COUNTERFACTUAL)
        clone.constructions = self.constructions
        clone.language = EnglishAdapter(clone.graph, clone.constructions)
        clone.language.recent = list(self.language.recent)
        clone.perception = PerceptionAdapter(clone.graph)
        clone.perception.tracks = dict(self.perception.tracks)
        clone.learning = DevelopmentalLearner(clone.graph, clone.constructions)
        clone.learning.transition_rules = self.learning.transition_rules.copy()
        clone.relational = RelationalReasoner(clone.graph)
        clone._turn = self._turn
        identities = clone.language.ingest(statements, source=f"simulation/{self._turn}",
                                           context=context)
        clone.learning.apply(identities, source=f"simulation/{self._turn}")
        return clone

    def analogy(self, source: str, target: str):
        return self.relational.analogy(source, target)

    def interpret_metaphor(self, source: str, target: str):
        return self.relational.metaphor(source, target)

    def solve_riddle(self, text: str):
        return self.relational.solve_riddle(text)

