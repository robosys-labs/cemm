"""Development diagnostic only. Run as a module in an isolated process.

The supplied side is a partial analyst interpretation. It is never training
data. A scene has no request IDs and a request contains no result spans.
"""
from collections import Counter
from dataclasses import dataclass, replace
from hashlib import sha256
import json
from itertools import groupby
from pathlib import Path
import sys
from unittest.mock import patch

from cemm_lightsaber import facade, induction, transitions, boundaries
from cemm_lightsaber.algebra import Edge, Frame
from cemm_lightsaber.source import Address
from .composition_eval import BASE, PANEL, cases, digest, normalize

HERE = Path(__file__).parent / 'synthesis'
MODES = ('both', 'scene', 'request', 'neither')


@dataclass(frozen=True, slots=True)
class Given(induction.Relation):
    """The normalized predicate and subject are interpretations. Only
    the manually marked value has a known extraction span."""
    marked: int

    @property
    def ports(self):
        return (self.address, self.address)


def scene(text, annotations):
    document = induction.source_id(text)
    for cue, key, port, lo, hi in annotations:
        assert 0 <= lo < hi <= len(text)
        value = text[lo:hi]
        args = (key, value) if port else (value, key)
        a = Address(document, 1, 0, lo, hi, ('annotation',))
        # Field-level coordinates. The cue is not a literal transcription.
        form = tuple(cue.split())
        terms = (args[0], *form, args[1])
        edge = Edge(document, ('annotation','outer','outer'),
                    tuple((x,lo,hi) for x in terms), a, Frame(document,'annotation'))
        yield Given(form, args, tuple(x.casefold() for x in args),
                    (1, len(terms)-1), edge, port)


def bind(s, text, prefix, supplied, proposed):
    """Intervene only at the request boundary. Search all competing rows."""
    cue, key, port = supplied
    exp = s.analyze(prefix)
    options = tuple(induction.Proposal(row, port, row.witnesses)
                    for row in exp.relations if row.cue == tuple(cue.split())
                    and row.pair[1-port] == key)
    match = induction.Interpretation(tuple(cue.split()), key, port, options)
    proposed.add(match.block)
    if options:
        return facade._bind(s, prefix, exp, match)
    return prefix, match.relation, key, (), (), None, exp


def run(reader, story, question, raw, extra, given):
    """Both passes through _question (including validation) see the same cut."""
    text = story + '\n' + question
    scene_view = replace(raw, relations=raw.relations + extra)
    analyze = facade.Reading.analyze
    proposed = set()

    def pinned(s, prefix):
        return scene_view if prefix == story else analyze(s, prefix)

    def watch(fn):
        def record(*a, **kw):
            readings = fn(*a, **kw)
            proposed.update(r.block for r in readings)
            return readings
        return record

    basis = boundaries._basis
    def raw_basis(row, *args):
        # An analyst port is already delimited. Its semantic labels are
        # not tokens from which to extrapolate an unknown span boundary.
        return None if isinstance(row, Given) else basis(row, *args)

    project = boundaries.project
    def with_annotations(*args):
        # A raw span refinement may also reference the supplied scene.
        # Preserve these ephemeral anchors on both independent solve passes.
        sol = project(*args)
        if sol and extra:
            support = {e for b in sol.bindings for e in b.witnesses}
            return replace(sol, inline=sol.inline + tuple(
                r.witness for r in extra if r.witness in support))
        return sol

    with patch.object(facade.Reading, 'analyze', pinned), patch.object(
            boundaries, 'project', with_annotations), patch.object(
            boundaries, '_basis', raw_basis):
        if given:
            with patch.object(facade, '_question',
                              lambda s,t: bind(s,t,story,given,proposed)):
                result = reader.ask(text)
        else:
            with patch.object(induction, 'project', watch(induction.project)), \
                    patch.object(transitions, 'align', watch(transitions.align)), \
                    patch.object(boundaries, 'align', watch(boundaries.align)):
                result = reader.ask(text)
    bindings = result.solution.bindings
    spans = []
    for o in getattr(result.solution.interpretation, 'options', ()):
        if result.best != o.answer or isinstance(o.row, Given) and o.port != o.row.marked:
            continue
        a = o.row.ports[o.port]
        if normalize(story[a.start:a.end]) == normalize(result.best):
            spans.append([a.start, a.end])
    retained = not result.request.missing
    return dict(proposed=len(proposed) or int(retained), retained=retained,
                candidates=[b.value for b in bindings], selected=result.best,
                spans=spans, open=result.validation.open_dependencies,
                estimate=result.estimate)


def score(result, answers):
    gold = set(map(normalize, answers))
    candidates, answer = result['candidates'], result['selected']
    hit = answer is not None and normalize(answer) in gold
    return dict(n=1, proposed=bool(result['proposed']), retained=result['retained'],
                executed=bool(candidates), selected=answer is not None,
                rendered=bool(result['spans']), exact=hit,
                top5=any(normalize(v) in gold for v in candidates[:5]),
                foil_error=not gold and answer is not None)


def evaluate():
    protocol = json.loads((PANEL/'protocol.json').read_text())
    scenes, requests = [json.loads((HERE/f).read_text())
                        for f in ('scenes.json','requests.json')]
    assert set(scenes) == set(requests)
    reader = facade.Reader(seed=())
    before = reader.journal()
    totals = {m: Counter() for m in MODES}
    details, patterns = [], Counter()
    seen = set()
    for name in protocol['independent']:
        assert digest(BASE/name) == protocol['sha256'][name]
        for sid, items in groupby(cases(BASE/name), key=lambda row: row[0]):
            rows = list(items)
            story = rows[0][1]
            uid = sha256(story.encode()).hexdigest()
            assert uid not in seen and len(requests[uid]) == len(rows)
            seen.add(uid)
            exp = reader.snapshot().analyze(story)
            extra = tuple(scene(story, scenes[uid]))
            for i, (_, source, q, answers) in enumerate(rows):
                assert source == story
                outputs = {m:run(reader, story, q, exp,
                                 extra if m in ('both','scene') else (),
                                 requests[uid][i] if m in ('both','request') else None)
                           for m in MODES}
                bits = []
                for mode, out in outputs.items():
                    counts = score(out, answers)
                    totals[mode].update(counts)
                    bits.append(str(int(counts['exact'])))
                if answers:
                    patterns[''.join(bits)] += 1
                details.append([name,sid,uid,i,bool(answers),outputs])
    assert seen == set(scenes) and len(details) == 504 and before == reader.journal()
    assert sum(patterns.values()) == 462
    summary = dict(scores=totals, exact_patterns=patterns, stories=len(seen),
                   frames=sum(map(len,scenes.values())), revision=reader.snapshot().revision,
                   sha256={f:digest(HERE/f) for f in ('requests.json','scenes.json')},
                   details_sha256=sha256(json.dumps(details,sort_keys=True).encode()).hexdigest())
    return summary, details


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    report, rows = evaluate()
    print(json.dumps(report, indent=2))
    if '--verify' in sys.argv:
        assert report == json.loads((HERE.parent/'revision'/'fourway.json').read_text())
    elif len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(json.dumps(rows, separators=(',',':')))
