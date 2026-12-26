"""One source-labelled journal for prediction, correction and consolidation.

The individual memories remain specialised, but every update passes through
this journal so persistence, retraction and error attribution share one trace.
The journal stores symbols and compact summaries, never mutable World objects.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict


def _freeze(value):
    if isinstance(value,(list,tuple)):
        return tuple(_freeze(x) for x in value)
    if isinstance(value,dict):
        return tuple(sorted((k,_freeze(v)) for k,v in value.items()))
    return value


@dataclass(frozen=True, slots=True)
class LearningEvent:
    source: str
    channel: str
    component: str
    prediction: tuple = ()
    observation: tuple = ()
    discrepancy: str = ''
    evidence: tuple = ()


class LearningJournal:
    def __init__(self):
        self._events: dict[str, LearningEvent] = {}

    @property
    def events(self):
        return tuple(self._events.values())

    def record(self, event: LearningEvent):
        if not isinstance(event, LearningEvent) or not event.source:
            raise ValueError('source-labelled learning event required')
        changed=self._events.get(event.source)!=event
        self._events[event.source]=event
        return changed

    def retract(self, source):
        return self._events.pop(source,None) is not None

    def export(self):
        return {'revision':1,'events':[asdict(e) for e in self._events.values()]}

    @classmethod
    def load(cls, payload):
        if payload.get('revision')!=1:
            raise ValueError('incompatible learning journal')
        model=cls()
        for row in payload.get('events',()):
            row=dict(row)
            for key in ('prediction','observation','evidence'):
                row[key]=_freeze(row.get(key,()))
            event=LearningEvent(**row)
            if event.source in model._events:
                raise ValueError('duplicate learning source')
            model.record(event)
        return model
