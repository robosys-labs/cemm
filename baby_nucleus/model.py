"""The terms shared by perception, memory, rehearsal and goal-directed recall."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Mention:
    label: str
    readings: tuple[str, ...] = ("entity",)
    identity: str | None = None
    kind: str | None = None

    def __post_init__(self):
        if not self.label or not self.readings or len(set(self.readings)) != len(self.readings):
            raise ValueError("A mention needs a label and distinct possible readings")


@dataclass(frozen=True)
class Frame:
    predicate: str
    roles: tuple[tuple[str, Mention], ...]
    scope: str = "asserted"

    def __post_init__(self):
        names = [role for role, value in self.roles if isinstance(value, Mention)]
        if not self.predicate or not self.scope or len(set(names)) != len(self.roles):
            raise ValueError("A frame needs a predicate and distinct named participants")

    def get(self, role):
        return dict(self.roles).get(role)


@dataclass(frozen=True)
class Observation:
    alternatives: tuple[Frame, ...]

    def __post_init__(self):
        if not self.alternatives:
            raise ValueError("An observation needs at least one interpretation")


@dataclass(frozen=True)
class Definition:
    word: str
    target: str


@dataclass(frozen=True)
class Advice:
    kind: str
    state: str
    action: str


@dataclass(frozen=True)
class Naming:
    word: str


@dataclass(frozen=True)
class Clarification:
    label: str
    reading: str


@dataclass(frozen=True)
class Selection:
    observation: int
    role: str
    label: str
    reading: str


@dataclass(frozen=True)
class Unparsed:
    text: str


@dataclass(frozen=True)
class Goal:
    predicate: str
    roles: tuple[tuple[str, str | Mention], ...] = ()
    project: str | None = None
    scope: str = "asserted"

    def __post_init__(self):
        if not self.predicate or len(dict(self.roles)) != len(self.roles):
            raise ValueError("A goal needs a predicate and distinct constraints")


@dataclass(frozen=True)
class Entry:
    id: int
    source: str
    text: str
    speaker: str
    addressee: str
    pieces: tuple
    depends: tuple[int, ...] = ()
    names: tuple[tuple[str, int], ...] = ()


@dataclass(frozen=True)
class Reading:
    frame: Frame
    evidence: tuple[int, ...]
    open_terms: tuple[str, ...] = ()


@dataclass(frozen=True)
class Answer:
    status: str
    values: tuple[str, ...] = ()
    evidence: tuple[int, ...] = ()
    missing: tuple[str, ...] = ()
    interpretations: tuple[Reading, ...] = ()


@dataclass(frozen=True)
class Learning:
    answer: Answer
    sought: tuple[str, ...]
    admitted: tuple[int, ...]
    remaining: int
    exhausted: bool


@dataclass(frozen=True)
class Effect:
    action: str
    before: str
    after: str
    participants: tuple[str, ...]
    evidence: tuple[int, ...]
