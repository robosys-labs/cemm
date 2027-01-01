"""Repeat the inspected development probes. No output is fed back to the reader."""
from dataclasses import asdict
from hashlib import sha256
from inspect import getsourcelines
import json
from pathlib import Path

from cemm_lightsaber import engine, facade, learning
from cemm_lightsaber.facade import Reader
from cemm_lightsaber.validation import validate

HERE = Path(__file__).parent


def code(fn):
    lines, start = getsourcelines(fn)
    return dict(module=fn.__module__, first=start, last=start+len(lines)-1,
                sha256=sha256(''.join(lines).encode()).hexdigest())


def describe(reader, text):
    s = reader.snapshot()
    out = reader.ask(text)
    record = out.validation
    assert validate(s, out.request, out.solution, out.binding) == record
    assert reader.snapshot() == s
    exp = s.analyze(out.request.prefix)
    trace = [(i, b.value, b.weight, b.missing) for i,b in enumerate(out.solution.bindings, 1)]
    return dict(text=text, revision=s.revision, answer=out.best, estimate=out.estimate,
                alternatives=trace, roots=sorted(out.observation_roots), missing=record.open_dependencies,
                source_spans=[(e.path,asdict(e.address)) for e,_,_ in record.replay_trace],
                role=out.request.path, key=out.request.owner,
                aligned=[(asdict(a),r,k,v) for a,r,k,v in exp.facts],
                fragments=[dict(address=asdict(f.address), spans=[(asdict(a),kind,t)
                           for a,kind,t in f.spans]) for f,_ in exp.groups])


def experiment():
    data = json.loads((HERE/'additional.json').read_text())
    alternatives = json.loads((HERE/'development'/'parallel.json').read_text())
    r = Reader(seed=data['seed'])
    for i, lesson in enumerate(data['lessons']):
        r.ingest(lesson, root=str(i), family=str(i))
    unassisted = [describe(r,t) for t in data['ordinary']]
    history = r.journal()
    before = r.semantic_snapshot()
    r.ingest(alternatives['lesson'],root='parallel',family='new')
    learned = [describe(r,t) for t in [*data['ordinary'],alternatives['fresh'],alternatives['reverse']]]
    assert learned == [describe(Reader.replay(r.journal()),item['text']) for item in learned]
    r.retract('parallel')
    assert before == r.semantic_snapshot()
    assert [describe(Reader.replay(history),t) for t in data['ordinary']] == unassisted
    restored = [describe(r,t) for t in data['ordinary']]
    assert all(dict(x,revision=y['revision']) == y for x,y in zip(unassisted,restored))
    return dict(uncalibrated=True, original_exposure=unassisted, with_extra_pair=learned,
                after_withdrawal=restored,
                functions={fn.__qualname__:code(fn) for fn in (engine.read,engine.instantiate,
                    learning._parallel,facade.Reading._description,facade.Reading.solve,facade._question)})


if __name__ == '__main__':
    print(json.dumps(experiment(),indent=2,sort_keys=True,allow_nan=False))
