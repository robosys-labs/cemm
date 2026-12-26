"""Language-neutral canonical situation graph.

Terms and propositions are the sole semantic representation.  Working memory,
episodic recall, state views, questions and simulations are indexes or graph
operations; none owns a second version of meaning.
"""
from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import asdict, dataclass, field
from enum import Enum
from math import exp, fsum, log
import copy
import json
import re
import unicodedata
from typing import Iterable, Mapping


EPSILON = 1e-12


class TermKind(str, Enum):
    REFERENT = "referent"
    EVENT = "event"
    CONCEPT = "concept"
    VALUE = "value"
    QUANTITY = "quantity"
    INTERVAL = "interval"
    PLACE = "place"
    CONTEXT = "context"
    COLLECTION = "collection"


class ContextKind(str, Enum):
    ACTUAL = "actual"
    REPORTED = "reported"
    BELIEVED = "believed"
    DESIRED = "desired"
    PREDICTED = "predicted"
    PRETEND = "pretend"
    COUNTERFACTUAL = "counterfactual"


class Epistemic(str, Enum):
    OBSERVED = "observed"
    REPORTED = "reported"
    REMEMBERED = "remembered"
    INFERRED = "inferred"
    PREDICTED = "predicted"
    DENIED = "denied"
    UNRESOLVED = "unresolved"


@dataclass(frozen=True, slots=True)
class EvidenceRecord:
    identity: str
    source: str
    channel: str
    observed_at: int
    reliability: float = 1.0
    detail: tuple = ()
    parents: tuple[str, ...] = ()
    active: bool = True

    def __post_init__(self):
        if not self.identity or not self.source or not self.channel:
            raise ValueError("evidence requires identity, source and channel")
        if not 0.0 <= self.reliability <= 1.0:
            raise ValueError("evidence reliability outside [0, 1]")


@dataclass(slots=True)
class Term:
    identity: str
    kind: TermKind
    labels: dict[str, float] = field(default_factory=dict)
    types: dict[str, float] = field(default_factory=dict)
    evidence: set[str] = field(default_factory=set)
    source_spans: list[tuple[str, int, int, str]] = field(default_factory=list)
    features: dict[str, object] = field(default_factory=dict)

    def label(self) -> str:
        if not self.labels:
            return self.identity
        return max(self.labels.items(), key=lambda row: (row[1], len(row[0])))[0]


@dataclass(frozen=True, slots=True)
class Mention:
    identity: str
    source: str
    start: int
    end: int
    text: str
    head: str
    features: tuple[tuple[str, str], ...]
    candidates: tuple[tuple[str, float], ...]
    evidence: tuple[str, ...]
    episode: str


@dataclass(frozen=True, slots=True)
class Interval:
    identity: str
    start: float | None = None
    end: float | None = None
    granularity: str | None = None
    label: str | None = None
    evidence: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class TemporalConstraint:
    left: str
    relation: str
    right: str
    confidence: float
    evidence: tuple[str, ...]


@dataclass(slots=True)
class Proposition:
    identity: str
    predicate: str
    roles: dict[str, str]
    context: str
    interval: str | None
    polarity: int
    epistemic: Epistemic
    completion: str
    confidence: float
    evidence: set[str]
    episode: str
    surface_span: tuple[str, int, int] | None = None
    parents: tuple[str, ...] = ()

    def signature(self) -> tuple:
        return (
            self.predicate,
            tuple(sorted(self.roles.items())),
            self.context,
            self.interval,
            self.polarity,
            self.epistemic.value,
            self.completion,
        )


@dataclass(slots=True)
class HypothesisSet:
    identity: str
    kind: str
    alternatives: dict[str, float]
    evidence: set[str] = field(default_factory=set)
    constraints: tuple = ()
    committed: str | None = None

    def normalize(self) -> tuple[tuple[str, float], ...]:
        if not self.alternatives:
            return ()
        peak = max(self.alternatives.values())
        masses = {key: exp(value - peak) for key, value in self.alternatives.items()}
        total = fsum(masses.values())
        return tuple(sorted(((key, value / total) for key, value in masses.items()),
                            key=lambda row: (-row[1], row[0])))

    def update(self, likelihoods: Mapping[str, float]) -> None:
        for key in tuple(self.alternatives):
            self.alternatives[key] += log(max(EPSILON, float(likelihoods.get(key, EPSILON))))


@dataclass(frozen=True, slots=True)
class QueryGoal:
    predicate: str | None
    constraints: tuple[tuple[str, str], ...]
    select: tuple[str, ...]
    requested_role: str | None = None
    context_kinds: tuple[ContextKind, ...] = (ContextKind.ACTUAL, ContextKind.REPORTED)
    polarity: int | None = 1
    aggregation: str | None = None
    answer_type: str | None = None
    source_span: tuple[str, int, int] | None = None
    # Negative query evidence is not a positive role constraint.  Keeping it
    # explicit prevents phrases such as ``other ... aside from X`` from being
    # flattened into the event and lets the executor reject X only after it
    # has independently reconstructed candidates.
    exclude: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class QueryResult:
    value: object
    status: str
    probability: float
    proposition: str | None
    evidence: tuple[str, ...]
    bindings: tuple[tuple[str, str], ...] = ()
    missing: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Episode:
    identity: str
    context: str
    propositions: tuple[str, ...]
    mentions: tuple[str, ...]
    started_at: int
    ended_at: int | None = None


@dataclass(frozen=True, slots=True)
class TransitionSchema:
    identity: str
    predicate: str
    role_types: tuple[tuple[str, tuple[str, ...]], ...]
    preconditions: tuple[tuple[str, str, str], ...]
    effects: tuple[tuple[str, str, str], ...]
    confidence: float
    evidence: tuple[str, ...]


class EvidenceLedger:
    """Append-only source ledger with transitive retraction."""

    def __init__(self):
        self.records: dict[str, EvidenceRecord] = {}
        self.children: dict[str, set[str]] = defaultdict(set)
        self._serial = 0
        self.clock = 0

    def append(self, source: str, channel: str, reliability: float = 1.0,
               detail: Iterable = (), parents: Iterable[str] = ()) -> str:
        self.clock += 1
        identity = f"v{self._serial}"
        self._serial += 1
        parent_ids = tuple(dict.fromkeys(str(x) for x in parents))
        if any(x not in self.records for x in parent_ids):
            raise ValueError("derived evidence has unknown parent")
        row = EvidenceRecord(identity, str(source), str(channel), self.clock,
                             float(reliability), tuple(detail), parent_ids, True)
        self.records[identity] = row
        for parent in parent_ids:
            self.children[parent].add(identity)
        return identity

    def active(self, identity: str) -> bool:
        return identity in self.records and self.records[identity].active

    def retract_source(self, source: str) -> set[str]:
        seeds = {identity for identity, row in self.records.items()
                 if row.active and (row.source == source or row.source.startswith(source + "/"))}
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
            self.records[identity] = EvidenceRecord(
                row.identity, row.source, row.channel, row.observed_at,
                row.reliability, row.detail, row.parents, False)
        return removed


class SituationGraph:
    """Canonical graph and all of its indexes.

    Indexes never contain independent semantic values; they contain IDs into
    ``terms`` and ``propositions`` only.
    """

    def __init__(self):
        self.ledger = EvidenceLedger()
        self.terms: dict[str, Term] = {}
        self.mentions: dict[str, Mention] = {}
        self.intervals: dict[str, Interval] = {}
        self.temporal: list[TemporalConstraint] = []
        self.propositions: dict[str, Proposition] = {}
        self.hypotheses: dict[str, HypothesisSet] = {}
        self.episodes: dict[str, Episode] = {}
        self.schemas: dict[str, TransitionSchema] = {}
        self.functional_predicates: set[str] = set()
        self.contexts: dict[str, ContextKind] = {"ctx:actual": ContextKind.ACTUAL}
        self.context_parents: dict[str, str | None] = {"ctx:actual": None}
        self.activation: dict[str, float] = {}
        self._label_index: dict[str, set[str]] = defaultdict(set)
        self._predicate_index: dict[str, set[str]] = defaultdict(set)
        self._role_index: dict[tuple[str, str], set[str]] = defaultdict(set)
        self._episode_props: dict[str, list[str]] = defaultdict(list)
        self._episode_mentions: dict[str, list[str]] = defaultdict(list)
        self._serials: dict[str, int] = defaultdict(int)
        self._clock = 0
        self.current_episode = self.begin_episode()

    def _id(self, prefix: str) -> str:
        value = self._serials[prefix]
        self._serials[prefix] += 1
        return f"{prefix}{value}"

    @property
    def clock(self) -> int:
        return self._clock

    def tick(self) -> int:
        self._clock += 1
        for key in tuple(self.activation):
            self.activation[key] *= 0.92
            if self.activation[key] < 0.01:
                del self.activation[key]
        return self._clock

    def begin_episode(self, context: str = "ctx:actual") -> str:
        if context not in self.contexts:
            raise ValueError("unknown context")
        identity = self._id("ep")
        self.episodes[identity] = Episode(identity, context, (), (), self._clock)
        self.current_episode = identity
        return identity

    def end_episode(self, identity: str | None = None) -> Episode:
        identity = identity or self.current_episode
        old = self.episodes[identity]
        row = Episode(identity, old.context,
                      tuple(self._episode_props.get(identity, ())),
                      tuple(self._episode_mentions.get(identity, ())),
                      old.started_at, self._clock)
        self.episodes[identity] = row
        return row

    def add_context(self, kind: ContextKind, parent: str = "ctx:actual") -> str:
        if parent not in self.contexts:
            raise ValueError("unknown parent context")
        identity = self._id("ctx")
        self.contexts[identity] = ContextKind(kind)
        self.context_parents[identity] = parent
        return identity

    def add_evidence(self, source: str, channel: str, reliability: float = 1.0,
                     detail: Iterable = (), parents: Iterable[str] = ()) -> str:
        return self.ledger.append(source, channel, reliability, detail, parents)

    @staticmethod
    def _norm(value: str) -> str:
        folded = unicodedata.normalize("NFKD", str(value).casefold())
        folded = "".join(char for char in folded if not unicodedata.combining(char))
        return " ".join(folded.split())

    def new_term(self, kind: TermKind, label: str | None = None,
                 types: Iterable[str] = (), evidence: Iterable[str] = (),
                 span: tuple[str, int, int, str] | None = None,
                 features: Mapping[str, object] | None = None) -> str:
        prefix = {
            TermKind.REFERENT: "r", TermKind.EVENT: "e", TermKind.CONCEPT: "c",
            TermKind.VALUE: "x", TermKind.QUANTITY: "q", TermKind.INTERVAL: "t",
            TermKind.PLACE: "p", TermKind.CONTEXT: "k", TermKind.COLLECTION: "g",
        }[TermKind(kind)]
        identity = self._id(prefix)
        term = Term(identity, TermKind(kind), evidence=set(evidence),
                    features=dict(features or {}))
        self.terms[identity] = term
        if label:
            self.alias(identity, label, 1.0, evidence)
        for value in types:
            term.types[self._norm(value)] = 1.0
        if span:
            term.source_spans.append(span)
        self.activation[identity] = 1.0
        return identity

    def alias(self, term: str, label: str, confidence: float = 1.0,
              evidence: Iterable[str] = ()) -> None:
        if term not in self.terms or not label or not 0.0 < confidence <= 1.0:
            raise ValueError("invalid alias")
        key = self._norm(label)
        row = self.terms[term]
        row.labels[key] = max(confidence, row.labels.get(key, 0.0))
        row.evidence.update(evidence)
        self._label_index[key].add(term)

    def find_terms(self, label: str, kinds: Iterable[TermKind] | None = None) -> tuple[str, ...]:
        wanted = {TermKind(x) for x in kinds} if kinds else None
        rows = [x for x in self._label_index.get(self._norm(label), ())
                if wanted is None or self.terms[x].kind in wanted]
        return tuple(sorted(rows, key=lambda x: (-self.activation.get(x, 0.0), x)))

    def resolve_or_create(self, label: str, kind: TermKind = TermKind.REFERENT,
                          types: Iterable[str] = (), evidence: Iterable[str] = (),
                          span: tuple[str, int, int, str] | None = None,
                          fresh: bool = False) -> str:
        candidates = self.find_terms(label, (kind,))
        if candidates and not fresh:
            identity = candidates[0]
            self.activation[identity] = 1.0
            if span:
                self.terms[identity].source_spans.append(span)
            return identity
        return self.new_term(kind, label, types, evidence, span)

    def add_mention(self, source: str, start: int, end: int, text: str,
                    head: str, candidates: Mapping[str, float],
                    evidence: Iterable[str], features: Mapping[str, str] | None = None,
                    episode: str | None = None) -> str:
        episode = episode or self.current_episode
        identity = self._id("m")
        positive = {key: max(EPSILON, float(value)) for key, value in candidates.items()
                    if key in self.terms and value > 0.0}
        if not positive:
            raise ValueError("mention needs referent candidates")
        total = fsum(positive.values())
        bindings = tuple(sorted(((key, value / total) for key, value in positive.items()),
                                key=lambda row: (-row[1], row[0])))
        mention = Mention(identity, source, int(start), int(end), str(text), str(head),
                          tuple(sorted((str(k), str(v)) for k, v in (features or {}).items())),
                          bindings, tuple(evidence), episode)
        self.mentions[identity] = mention
        self._episode_mentions[episode].append(identity)
        if len(bindings) > 1:
            self.hypotheses[identity] = HypothesisSet(
                identity, "reference", {key: log(value) for key, value in bindings},
                set(evidence))
        for term, probability in bindings:
            self.activation[term] = max(self.activation.get(term, 0.0), probability)
        return identity

    def mention_candidates(self, mention: str) -> tuple[tuple[str, float], ...]:
        if mention in self.hypotheses:
            return self.hypotheses[mention].normalize()
        return self.mentions[mention].candidates

    def add_interval(self, start: float | None = None, end: float | None = None,
                     granularity: str | None = None, label: str | None = None,
                     evidence: Iterable[str] = ()) -> str:
        identity = self._id("i")
        self.intervals[identity] = Interval(identity, start, end, granularity, label,
                                            tuple(evidence))
        return identity

    def add_temporal(self, left: str, relation: str, right: str,
                     confidence: float, evidence: Iterable[str]) -> None:
        if left not in self.intervals or right not in self.intervals:
            raise ValueError("temporal constraint needs intervals")
        self.temporal.append(TemporalConstraint(left, str(relation), right,
                                                float(confidence), tuple(evidence)))

    def add_proposition(self, predicate: str, roles: Mapping[str, str], *,
                        context: str = "ctx:actual", interval: str | None = None,
                        polarity: int = 1,
                        epistemic: Epistemic = Epistemic.OBSERVED,
                        completion: str = "actual", confidence: float = 1.0,
                        evidence: Iterable[str] = (), episode: str | None = None,
                        surface_span: tuple[str, int, int] | None = None,
                        parents: Iterable[str] = ()) -> str:
        if not predicate or context not in self.contexts or polarity not in (-1, 1):
            raise ValueError("invalid proposition")
        if interval is not None and interval not in self.intervals:
            raise ValueError("unknown interval")
        if not roles or any(value not in self.terms for value in roles.values()):
            raise ValueError("proposition roles must reference terms")
        if not 0.0 < confidence <= 1.0:
            raise ValueError("invalid proposition confidence")
        episode = episode or self.current_episode
        identity = self._id("s")
        row = Proposition(identity, self._norm(predicate), dict(roles), context, interval,
                          polarity, Epistemic(epistemic), str(completion), float(confidence),
                          set(evidence), episode, surface_span, tuple(parents))
        self.propositions[identity] = row
        self._predicate_index[row.predicate].add(identity)
        for role, term in row.roles.items():
            self._role_index[role, term].add(identity)
            self.activation[term] = 1.0
        self._episode_props[episode].append(identity)
        return identity

    def active_propositions(self, *, context_kinds: Iterable[ContextKind] | None = None,
                            episode: str | None = None) -> tuple[Proposition, ...]:
        kinds = {ContextKind(x) for x in context_kinds} if context_kinds else None
        rows = []
        for row in self.propositions.values():
            if episode is not None and row.episode != episode:
                continue
            if kinds is not None and self.contexts[row.context] not in kinds:
                continue
            if not any(self.ledger.active(x) for x in row.evidence):
                continue
            rows.append(row)
        return tuple(rows)

    def term_matches(self, term: str, expected: str) -> float:
        if expected == term:
            return 1.0
        row = self.terms.get(term)
        if row is None:
            return 0.0
        key = self._norm(expected)
        if key in row.labels:
            return row.labels[key]
        if key in row.types:
            return 0.85 * row.types[key]
        wanted = set(key.split())
        best = 0.0
        for label, confidence in row.labels.items():
            words = set(label.split())
            overlap = len(wanted & words) / max(1, len(wanted | words))
            best = max(best, confidence * overlap)
        return best

    def query(self, goal: QueryGoal, predicate_equivalent=None) -> tuple[QueryResult, ...]:
        predicate_equivalent = predicate_equivalent or (lambda a, b: a == b)
        candidates = []
        missing = set()
        active_rows = list(self.active_propositions(context_kinds=goal.context_kinds))
        if goal.predicate in self.functional_predicates:
            latest = {}
            for row in active_rows:
                if row.predicate != goal.predicate:
                    continue
                subject = row.roles.get("subject")
                stamp = max((self.ledger.records[x].observed_at for x in row.evidence
                             if x in self.ledger.records), default=0)
                if subject is not None and stamp >= latest.get(subject, (-1, None))[0]:
                    latest[subject] = (stamp, row.identity)
            live_ids = {identity for _, identity in latest.values()}
            active_rows = [row for row in active_rows
                           if row.predicate != goal.predicate or row.identity in live_ids]
        for row in active_rows:
            if goal.predicate and not predicate_equivalent(row.predicate, goal.predicate):
                continue
            if goal.polarity is not None and row.polarity != goal.polarity:
                continue
            bindings: dict[str, str] = {}
            probability = row.confidence
            probability *= 1.0 + 0.0001 * max(
                (self.ledger.records[x].observed_at for x in row.evidence
                 if x in self.ledger.records), default=0)
            valid = True
            for role, expected in goal.constraints:
                actual = row.roles.get(role)
                if actual is None:
                    if not expected.startswith("?"):
                        cross = [(other_role, other, self.term_matches(other, expected))
                                 for other_role, other in row.roles.items()
                                 if other_role != "event" and
                                 self.term_matches(other, expected) > 0.0]
                        if len(cross) == 1:
                            probability *= 0.55 * cross[0][2]
                            missing.add(role)
                            continue
                    missing.add(role)
                    valid = False
                    break
                if expected.startswith("?"):
                    previous = bindings.setdefault(expected, actual)
                    if previous != actual:
                        valid = False
                        break
                else:
                    match = self.term_matches(actual, expected)
                    if match <= 0.0:
                        cross = [(other_role, other, self.term_matches(other, expected))
                                 for other_role, other in row.roles.items()
                                 if other_role not in {"event", role} and
                                 self.term_matches(other, expected) > 0.0]
                        if len(cross) == 1:
                            probability *= 0.55 * cross[0][2]
                            missing.add(role)
                            continue
                        valid = False
                        break
                    probability *= match
            if not valid:
                continue
            if goal.requested_role:
                answer = row.roles.get(goal.requested_role)
                if answer is None:
                    missing.add(goal.requested_role)
                    continue
                if any(self.term_matches(answer, excluded) >= 0.5
                       for excluded in goal.exclude):
                    continue
                bindings[goal.select[0] if goal.select else "?answer"] = answer
            elif goal.select:
                answer_values = tuple(bindings.get(name) for name in goal.select)
                if any(value is None for value in answer_values):
                    continue
                answer = answer_values[0] if len(answer_values) == 1 else answer_values
            else:
                answer = True
            candidates.append((answer, probability, row))

        if goal.aggregation == "count":
            values = {answer for answer, _, _ in candidates}
            proof = tuple(dict.fromkeys(e for _, _, row in candidates for e in row.evidence))
            return (QueryResult(len(values), "supported", 1.0 if candidates else 0.0,
                                candidates[0][2].identity if candidates else None, proof),)

        grouped: dict[object, list] = defaultdict(lambda: [0.0, [], [], None])
        for answer, probability, row in candidates:
            bucket = grouped[answer]
            bucket[0] += probability
            bucket[1].extend(row.evidence)
            bucket[2].extend((key, value) for key, value in row.roles.items())
            bucket[3] = row.identity
        total = fsum(bucket[0] for bucket in grouped.values())
        if not total:
            return (QueryResult(None, "unresolved" if missing else "unknown", 0.0,
                                None, (), missing=tuple(sorted(missing))),)
        return tuple(QueryResult(answer, "supported", bucket[0] / total, bucket[3],
                                 tuple(dict.fromkeys(bucket[1])),
                                 tuple(dict.fromkeys(bucket[2])))
                     for answer, bucket in sorted(grouped.items(),
                                                  key=lambda item: -item[1][0]))

    def state(self, predicate: str, subject: str, *,
              contexts: Iterable[ContextKind] = (ContextKind.ACTUAL, ContextKind.REPORTED)) -> tuple[Proposition, ...]:
        rows = [row for row in self.active_propositions(context_kinds=contexts)
                if row.predicate == self._norm(predicate)
                and self.term_matches(row.roles.get("subject", ""), subject) > 0.0]
        return tuple(sorted(rows, key=lambda row: row.identity))

    def retract(self, source: str) -> set[str]:
        removed = self.ledger.retract_source(source)
        affected = {identity for identity, row in self.propositions.items()
                    if row.evidence & removed and not any(self.ledger.active(x) for x in row.evidence)}
        for identity in affected:
            row = self.propositions[identity]
            self._predicate_index[row.predicate].discard(identity)
            for role, term in row.roles.items():
                self._role_index[role, term].discard(identity)
        return affected

    def fork_context(self, kind: ContextKind = ContextKind.COUNTERFACTUAL,
                     parent: str = "ctx:actual") -> tuple["SituationGraph", str]:
        clone = copy.deepcopy(self)
        context = clone.add_context(kind, parent)
        clone.begin_episode(context)
        return clone, context

    def export(self) -> dict:
        def term_row(row: Term) -> dict:
            value = asdict(row)
            value["kind"] = row.kind.value
            value["evidence"] = sorted(row.evidence)
            return value
        def prop_row(row: Proposition) -> dict:
            value = asdict(row)
            value["epistemic"] = row.epistemic.value
            value["evidence"] = sorted(row.evidence)
            return value
        return {
            "version": 1,
            "clock": self._clock,
            "ledger": [asdict(row) for row in self.ledger.records.values()],
            "terms": [term_row(row) for row in self.terms.values()],
            "mentions": [asdict(row) for row in self.mentions.values()],
            "intervals": [asdict(row) for row in self.intervals.values()],
            "temporal": [asdict(row) for row in self.temporal],
            "propositions": [prop_row(row) for row in self.propositions.values()],
            "hypotheses": [{**asdict(row), "evidence": sorted(row.evidence)}
                           for row in self.hypotheses.values()],
            "contexts": {key: value.value for key, value in self.contexts.items()},
            "context_parents": self.context_parents,
            "episodes": [asdict(row) for row in self.episodes.values()],
            "functional_predicates": sorted(self.functional_predicates),
        }

    def dumps(self) -> str:
        return json.dumps(self.export(), sort_keys=True, separators=(",", ":"))

    @classmethod
    def load(cls, data: Mapping) -> "SituationGraph":
        if int(data.get("version", 0)) != 1:
            raise ValueError("unsupported situation graph version")
        graph = cls.__new__(cls)
        graph.ledger = EvidenceLedger()
        graph.ledger.records = {}
        graph.ledger.children = defaultdict(set)
        for raw in data.get("ledger", ()):
            row = EvidenceRecord(
                raw["identity"], raw["source"], raw["channel"],
                int(raw["observed_at"]), float(raw.get("reliability", 1.0)),
                tuple(raw.get("detail", ())), tuple(raw.get("parents", ())),
                bool(raw.get("active", True)))
            graph.ledger.records[row.identity] = row
            for parent in row.parents:
                graph.ledger.children[parent].add(row.identity)
        graph.ledger._serial = max((int(x[1:]) + 1 for x in graph.ledger.records
                                    if x.startswith("v") and x[1:].isdigit()), default=0)
        graph.ledger.clock = max((x.observed_at for x in graph.ledger.records.values()), default=0)

        graph.terms = {}
        for raw in data.get("terms", ()):
            row = Term(raw["identity"], TermKind(raw["kind"]),
                       dict(raw.get("labels", {})), dict(raw.get("types", {})),
                       set(raw.get("evidence", ())),
                       [tuple(x) for x in raw.get("source_spans", ())],
                       dict(raw.get("features", {})))
            graph.terms[row.identity] = row
        graph.mentions = {}
        for raw in data.get("mentions", ()):
            row = Mention(raw["identity"], raw["source"], int(raw["start"]),
                          int(raw["end"]), raw["text"], raw["head"],
                          tuple(tuple(x) for x in raw.get("features", ())),
                          tuple((x, float(p)) for x, p in raw.get("candidates", ())),
                          tuple(raw.get("evidence", ())), raw["episode"])
            graph.mentions[row.identity] = row
        graph.intervals = {}
        for raw in data.get("intervals", ()):
            row = Interval(raw["identity"], raw.get("start"), raw.get("end"),
                           raw.get("granularity"), raw.get("label"),
                           tuple(raw.get("evidence", ())))
            graph.intervals[row.identity] = row
        graph.temporal = [TemporalConstraint(
            raw["left"], raw["relation"], raw["right"], float(raw["confidence"]),
            tuple(raw.get("evidence", ()))) for raw in data.get("temporal", ())]
        graph.propositions = {}
        for raw in data.get("propositions", ()):
            row = Proposition(
                raw["identity"], raw["predicate"], dict(raw["roles"]),
                raw["context"], raw.get("interval"), int(raw["polarity"]),
                Epistemic(raw["epistemic"]), raw["completion"],
                float(raw["confidence"]), set(raw.get("evidence", ())),
                raw["episode"], tuple(raw["surface_span"]) if raw.get("surface_span") else None,
                tuple(raw.get("parents", ())))
            graph.propositions[row.identity] = row
        graph.hypotheses = {}
        for raw in data.get("hypotheses", ()):
            row = HypothesisSet(raw["identity"], raw["kind"],
                                {key: float(value) for key, value in raw.get("alternatives", {}).items()},
                                set(raw.get("evidence", ())),
                                tuple(raw.get("constraints", ())), raw.get("committed"))
            graph.hypotheses[row.identity] = row
        graph.episodes = {}
        for raw in data.get("episodes", ()):
            row = Episode(raw["identity"], raw["context"],
                          tuple(raw.get("propositions", ())),
                          tuple(raw.get("mentions", ())), int(raw["started_at"]),
                          raw.get("ended_at"))
            graph.episodes[row.identity] = row
        graph.schemas = {}
        graph.contexts = {key: ContextKind(value)
                          for key, value in data.get("contexts", {}).items()}
        graph.context_parents = dict(data.get("context_parents", {}))
        graph.functional_predicates = set(data.get("functional_predicates", ()))
        graph.activation = {}
        graph._label_index = defaultdict(set)
        graph._predicate_index = defaultdict(set)
        graph._role_index = defaultdict(set)
        graph._episode_props = defaultdict(list)
        graph._episode_mentions = defaultdict(list)
        for identity, term in graph.terms.items():
            for label in term.labels:
                graph._label_index[label].add(identity)
        for identity, proposition in graph.propositions.items():
            if any(graph.ledger.active(x) for x in proposition.evidence):
                graph._predicate_index[proposition.predicate].add(identity)
                for role, term in proposition.roles.items():
                    graph._role_index[role, term].add(identity)
            graph._episode_props[proposition.episode].append(identity)
        for identity, mention in graph.mentions.items():
            graph._episode_mentions[mention.episode].append(identity)
        graph._serials = defaultdict(int)
        for identity in (*graph.terms, *graph.mentions, *graph.intervals,
                         *graph.propositions, *graph.episodes, *graph.contexts):
            match = re.fullmatch(r"([a-z]+)(\d+)", identity)
            if match:
                graph._serials[match.group(1)] = max(
                    graph._serials[match.group(1)], int(match.group(2)) + 1)
        graph._clock = int(data.get("clock", 0))
        if graph.episodes:
            graph.current_episode = next(reversed(graph.episodes))
        else:
            graph.current_episode = graph.begin_episode()
        return graph

    @classmethod
    def loads(cls, payload: str) -> "SituationGraph":
        return cls.load(json.loads(payload))

