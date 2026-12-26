"""Conditional reference preference, learned from explicit resolutions.

Each cue starts with the same single Beta pseudo-observation, at odds e.
For a resolved mention, compare each cue on the chosen referent against
the alternatives. The mean signed wins and losses give at most one unit
of evidence per cue per source. The posterior log odds act as a linear
weight in a conditional softmax. This factorization approximates cue
independence. Correlated cues can overstate the preference.
"""
from __future__ import annotations

from math import e, exp, fsum, isfinite, log


def _magnitude(value, minimum=-1.):
    if (type(value) not in (int, float) or not minimum <= value <= 1.
            or not isfinite(value)):
        raise ValueError("invalid cue magnitude")
    return float(value)


def _check(options):
    if not isinstance(options, dict):
        raise ValueError("expected a mapping of alternatives")
    for cues in options.values():
        if not isinstance(cues, dict):
            raise ValueError("expected a mapping of cues")
        for name, value in cues.items():
            if not isinstance(name, str) or not name:
                raise ValueError("empty cue name")
            _magnitude(value)


class Focus:
    """Preference over supplied identities, with no lexical or ID priors.

    Absent cues contribute zero. A singleton has conditional mass one,
    which supplies no evidence that the true referent was in the set.
    """

    def __init__(self):
        self._events = {}
        self._totals = {}
        self._weights = {}

    def rank(self, options):
        _check(options)
        if not options:
            return {}
        scores = {
            key: fsum(value * self._weights.get(name, 1.)
                      for name, value in cues.items())
            for key, cues in options.items()
        }
        top = max(scores.values())
        mass = {key: exp(score - top) for key, score in scores.items()}
        total = fsum(mass.values())
        return {key: value / total for key, value in mass.items()}

    def _add(self, event):
        for cue, (win, loss) in event.items():
            a, b = self._totals.get(cue, (e / (1. + e), 1. / (1. + e)))
            a, b = a + win, b + loss
            self._totals[cue] = a, b
            self._weights[cue] = log(a / b)

    def _rebuild(self):
        self._totals.clear()
        self._weights.clear()
        for event in self._events.values():
            self._add(event)

    def learn(self, options, target, source):
        """Replace the feedback for a source. Store only cue statistics."""
        _check(options)
        if not isinstance(source, str) or not source or target not in options:
            raise ValueError("resolution requires a source and a supplied option")
        chosen = options[target]
        rivals = [row for key, row in options.items() if key != target]
        event = {}
        if rivals:
            for name in sorted({k for row in options.values() for k in row}):
                diffs = [chosen.get(name, 0.) - row.get(name, 0.) for row in rivals]
                win = fsum(min(d, 1.) for d in diffs if d > 0.) / len(rivals)
                loss = fsum(min(-d, 1.) for d in diffs if d < 0.) / len(rivals)
                if win or loss:
                    event[name] = win, loss
        if not event:
            return self.retract(source)
        if source in self._events:
            if self._events[source] == event:
                return False
            self._events[source] = event
            self._rebuild()
        else:
            self._events[source] = event
            self._add(event)
        return True

    def retract(self, source):
        if source not in self._events:
            return False
        del self._events[source]
        self._rebuild()
        return True

    def export(self):
        return {"events": [[source, {k: list(v) for k, v in event.items()}]
                           for source, event in self._events.items()]}

    @classmethod
    def load(cls, data):
        model = cls()
        for source, event in data["events"]:
            if (not isinstance(source, str) or not source or source in model._events
                    or not isinstance(event, dict) or not event):
                raise ValueError("invalid focus source")
            row = {}
            for name, (win, loss) in event.items():
                win, loss = _magnitude(win, 0.), _magnitude(loss, 0.)
                if not isinstance(name, str) or not name or not 0. < win + loss <= 1. + 1e-12:
                    raise ValueError("invalid focus observation")
                row[name] = win, loss
            model._events[source] = row
            model._add(row)
        return model
