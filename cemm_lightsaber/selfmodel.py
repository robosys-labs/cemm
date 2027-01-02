"""Read-only estimates for predeclared, independently scored forecasts."""
from collections import defaultdict
from dataclasses import dataclass
from math import fsum


@dataclass(frozen=True, slots=True)
class Competence:
    trials: int
    families: int
    alpha: float
    beta: float
    omissions: int

    @property
    def mean(self):
        return self.alpha / (self.alpha + self.beta) if self.trials else None


def estimate(trials):
    groups = defaultdict(dict)
    missing = 0
    for root, family, score in trials:
        if score is None:
            missing += 1
        else:
            groups[family][root] = score
    success = fsum(sum(g.values()) / len(g) for g in groups.values())
    return Competence(sum(map(len, groups.values())), len(groups), 1. + success,
                      1. + len(groups) - success, missing)


@dataclass(frozen=True, slots=True)
class SelfModel:
    revision: int
    owner: str
    path: tuple
    unknowns: tuple
    rivals: tuple
    trials: tuple
    past_errors: tuple
    observation_needed: tuple

    def competence(self, path):
        return estimate(self.trials if self.path == path else ())


def project(owner, at, context, events):
    q = context.request
    if owner != q.owner or q.pin is not at.pin or context.revision != at.revision:
        raise ValueError("unrelated context")
    matched = tuple(e for e in events if e.block == q.block)
    trials = tuple((e.observation_id, e.target_family, e.score) for e in matched)
    unknowns = (q.path,) if context.best is None else ()
    return SelfModel(at.revision, owner, q.path, unknowns, context.alternatives, trials,
                     tuple(e.target_root for e in matched if e.score is False),
                     (owner, q.path, tuple(b.value for b in context.solution.bindings))
                     if unknowns else ())
