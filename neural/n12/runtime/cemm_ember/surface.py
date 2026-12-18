"""Surface-form learning with no seed grammar.

Templates are induced only from taught examples: the teacher labels filler
spans (role -> surface words) in example utterances. Across examples for one
predicate, token segments outside filler spans that agree stay literal;
segments that differ become retained wildcard context. There is no built-in
lexicon, stopword list, outcome vocabulary, or scope-word ban — every word the
teacher uses is either literal template material, a labelled filler, or
retained context. Unmatched utterances are kept as owned unresolved surfaces
with any known-entity mentions, never silently dropped.
"""
import re
from dataclasses import dataclass, field

_TOKEN = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")


def tokenize(text):
    return _TOKEN.findall(text.casefold())


@dataclass
class Template:
    pred: str
    # segments: list of ('lit', (tokens...)) | ('slot', role, minw, maxw) | ('ctx', minw, maxw)
    segments: list
    examples: int = 1
    sources: tuple = ()


@dataclass
class ParseResult:
    status: str                     # 'parsed' | 'ambiguous' | 'unknown'
    forms: list = field(default_factory=list)   # [(pred, {role: filler_str})]
    mentions: list = field(default_factory=list)
    text: str = ''


class SurfaceLearner:
    def __init__(self):
        self.templates = []        # list[Template]
        self.unknown = []          # retained raw texts
        self.entity_labels = set()

    # ------------------------------------------------------------- teaching

    def _locate(self, tokens, filler_tokens):
        """All (start, end) spans of filler_tokens in tokens."""
        n = len(filler_tokens)
        return [(i, i + n) for i in range(len(tokens) - n + 1)
                if tokens[i:i + n] == filler_tokens]

    def teach(self, utterance, pred, roles, source):
        """roles: {role_name: filler surface string}. Returns template index."""
        tokens = tokenize(utterance)
        if not tokens:
            raise ValueError('empty utterance')
        filler_spans = {}
        occupied = []
        for role, filler in roles.items():
            ft = tokenize(filler)
            if not ft:
                raise ValueError(f'empty filler for role {role}')
            spans = [(a, b) for a, b in self._locate(tokens, ft)
                     if all(b <= x or a >= y for x, y in occupied)]
            if len(spans) != 1:
                raise ValueError(
                    f'filler {filler!r} for role {role} must occur exactly once '
                    f'in {utterance!r} (found unoccupied spans: {spans})')
            filler_spans[role] = spans[0]
            occupied.append(spans[0])
            self.entity_labels.add(' '.join(ft))
        # Build segmented template for this example.
        segments = []
        pos = 0
        for role, (a, b) in sorted(filler_spans.items(), key=lambda kv: kv[1][0]):
            if a > pos:
                segments.append(('lit', tuple(tokens[pos:a])))
            segments.append(('slot', role, b - a, b - a))
            pos = b
        if pos < len(tokens):
            segments.append(('lit', tuple(tokens[pos:])))
        if not segments or segments[0][0] == 'slot' and len(segments) == 1:
            pass  # all-filler template is legal; matching is unconstrained
        new = Template(pred=pred, segments=segments, examples=1, sources=(source,))
        # Generalise with an existing template of the same shape signature.
        for old in self.templates:
            merged = self._merge(old, new)
            if merged is not None:
                old.segments = merged
                old.examples += 1
                old.sources = old.sources + (source,)
                self._reset_spans(old)
                return self.templates.index(old)
        self.templates.append(new)
        return len(self.templates) - 1

    def _signature(self, segments):
        return tuple(s[1] if s[0] == 'slot' else s[0] for s in segments)

    def _merge(self, old, new):
        """Generalise old by new if slot roles/shapes can align segment-wise."""
        if old.pred != new.pred:
            return None
        if self._signature(old.segments) != self._signature(new.segments):
            return None
        out = []
        for a, b in zip(old.segments, new.segments):
            if a[0] == 'lit' and b[0] == 'lit':
                if a[1] == b[1]:
                    out.append(a)
                else:
                    out.append(('ctx', 1, max(len(a[1]), len(b[1]))))
            elif a[0] == 'ctx' and b[0] == 'lit':
                out.append(('ctx', 0, max(a[2], len(b[1]))))
            elif a[0] == 'lit' and b[0] == 'ctx':
                out.append(('ctx', 0, max(len(a[1]), b[2])))
            elif a[0] == 'ctx' and b[0] == 'ctx':
                out.append(('ctx', 0, max(a[2], b[2])))
            elif a[0] == 'slot' and b[0] == 'slot' and a[1] == b[1]:
                out.append(('slot', a[1], min(a[2], b[2]), max(a[3], b[3])))
            else:
                return None
        return out

    def _reset_spans(self, template):
        # Stored examples were merged; span bounds already widened in _merge.
        pass

    # -------------------------------------------------------------- parsing

    def _match(self, segments, tokens):
        """Yield {role: tokens} bindings matching the whole token sequence."""
        def rec(i, j, acc):
            if i == len(segments):
                if j == len(tokens):
                    yield dict(acc)
                return
            seg = segments[i]
            if seg[0] == 'lit':
                lit = seg[1]
                if tokens[j:j + len(lit)] == list(lit):
                    yield from rec(i + 1, j + len(lit), acc)
            elif seg[0] == 'slot':
                _, role, lo, hi = seg
                for w in range(lo, hi + 1):
                    if j + w <= len(tokens):
                        acc[role] = tuple(tokens[j:j + w])
                        yield from rec(i + 1, j + w, acc)
                        del acc[role]
            else:  # ctx
                _, lo, hi = seg
                for w in range(lo, hi + 1):
                    if j + w <= len(tokens):
                        yield from rec(i + 1, j + w, acc)
        yield from rec(0, 0, {})

    def mentions_in(self, text):
        tokens = tokenize(text)
        found = []
        for label in sorted(self.entity_labels, key=len, reverse=True):
            lt = tokenize(label)
            if lt and self._locate(tokens, lt):
                found.append(label)
        return found

    def parse(self, text):
        tokens = tokenize(text)
        forms = []
        seen = set()
        for t in self.templates:
            for binding in self._match(t.segments, tokens):
                form = (t.pred, {r: ' '.join(v) for r, v in binding.items()})
                key = (form[0], tuple(sorted(form[1].items())))
                if key not in seen:
                    seen.add(key)
                    forms.append(form)
        mentions = self.mentions_in(text)
        if len(forms) == 1:
            return ParseResult('parsed', forms, mentions, text)
        if len(forms) > 1:
            return ParseResult('ambiguous', forms, mentions, text)
        if text not in self.unknown:
            self.unknown.append(text)
        return ParseResult('unknown', [], mentions, text)
