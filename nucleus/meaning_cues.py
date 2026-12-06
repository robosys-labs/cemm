"""Retrieve possible semantic roles before choosing an English construction."""
from dataclasses import dataclass

from .inspection import lexical_index


@dataclass
class Cues:
    spans: list
    operators: dict

    def positions(self, meaning):
        return self.operators.get(meaning, ())


def retrieve(world, words, *, record=True):
    observer = getattr(world, 'decoding_observer', None)
    index = observer.index if observer is not None and observer.input_kind == 'text' else lexical_index(world)
    spans, operators = [], {}
    width = max((len(s.split()) for s in index), default=1)
    for start, token in enumerate(words):
        for stop in range(start+1, min(start+width, len(words))+1):
            surface = ' '.join(str(t).lower() for t in words[start:stop])
            choices = index.get(surface)
            if not choices and stop == start+1 and token.isdecimal():
                choices = [{'role':'number', 'value':surface}]
            if not choices:
                continue
            for choice in choices:
                if choice['role'] == 'operator' and isinstance(choice['value'], str):
                    operators.setdefault(choice['value'], []).append((start, stop))
            spans.append({'surface':surface, 'span':[token.start, words[stop-1].end],
                          'candidates':choices})
    if record and observer is not None and not hasattr(observer, 'initial_cues'):
        observer.initial_cues = spans
    return Cues(spans, operators)
