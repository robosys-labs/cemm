"""Reproduce the two development probes and check the entire saved trace."""
from dataclasses import asdict
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import sys

from cemm_lightsaber import engine, facade, learning, memory
from cemm_lightsaber.facade import Reader
from cemm_lightsaber.situation import Program
from cemm_lightsaber.validation import validate
from .diagnostics import code

HERE = Path(__file__).parent
FOLDER = HERE / 'development'


def outcome(reader, text, *, detail=False):
    cut = reader.snapshot()
    result = reader.ask(text)
    assert result.validation == validate(cut, result.request, result.solution, result.binding)
    assert result.request.question == text and reader.snapshot() == cut
    view = result.validation
    report = dict(revision=cut.revision, answer=result.best, estimate=result.estimate,
                  roots=sorted(view.active_roots), missing=view.open_dependencies,
                  ranked=[(i, b.value, b.weight, b.missing)
                          for i,b in enumerate(result.solution.bindings, 1)])
    if detail:
        facts, links, site = view.reconstruction
        joint = result.solution.inference.component_of('program').joint
        assert site.targets == (result.request.owner,)
        assert not view.open_dependencies and view.active_roots == {'0','1'}
        programs = []
        for (coords,), weight in joint.items():
            op = Program(*coords)
            value, = op.apply(site)
            programs.append(dict(program=asdict(op), output=value, weight=weight))
        report.update(
            text=text, relation=result.request.path, key=result.request.owner,
            facts=[(asdict(a),r,k,v) for a,r,k,v in facts],
            links=[dict(address=asdict(link.address), surface=link.surface,
                        candidates=link.candidates, antecedent=asdict(link.antecedent))
                   for link in links],
            event=asdict(site), programs=programs,
            witnesses=[dict(kind=e.frame.context, address=asdict(e.address), path=e.path,
                            roots=sorted(roots), inputs=sorted(map(sorted,rows)))
                       for e,rows,roots in view.replay_trace])
    return report


def exchange_roles(seed, texts, examples):
    """Interventions on inspected people. No additional independent test cases."""
    labels = tuple(examples[k] for k in ('prior_answer','first_answer','owner_answer'))
    expected = labels[1:]
    count = 0
    for order in permutations(examples['documents']):
        for noise in (0., .1):
            reader = Reader(seed=seed, observation_noise=noise)
            for i, doc in enumerate(order):
                reader.ingest(doc, root=str(i), family=str(i))
            for assignment in permutations(labels):
                # Simultaneous translation through temporary identifiers preserves punctuation.
                rename = dict(zip(labels, assignment))
                for text, value in zip(texts, expected, strict=True):
                    probe = text
                    for i, term in enumerate(labels):
                        probe = probe.replace(term, f'{{{i}}}')
                    p = reader.ask(probe.format(*assignment))
                    assert p.best == rename[value] and p.observation_roots == {'0','1'}
                    count += 1
    return count


def experiment():
    files = (HERE/'additional.json', FOLDER/'discourse.json', FOLDER/'discourse_controls.json')
    original, examples, controls = (json.loads(path.read_text()) for path in files)
    a,b = original['ordinary']
    left,right = examples['documents']

    def train(docs, learn=True):
        r = Reader(seed=original['seed'])
        for i,t in enumerate(docs):
            r.ingest(t, root=str(i), family=str(i), learn=learn)
        return r

    def pair(reader, detail=False):
        return [outcome(reader,t,detail=detail) for t in (a,b)]

    before = {}
    for label, docs, enabled in (
            ('old_documents',original['lessons'],True), ('seed',(),True),
            ('left_only',(left,),True), ('right_only',(right,),True),
            ('frozen',(left,right),False),
            ('remove_embedding',(controls['embedding_absent'],right),True),
            ('remove_reference',(controls['reference_absent'],right),True),
            ('remove_outcome',(left,controls['unseen_effect']),True)):
        before[label] = pair(train(docs, enabled))
    for label in ('old_documents','seed','left_only','right_only','frozen'):
        assert all(p['answer'] is None for p in before[label])
    assert before['remove_embedding'][0]['answer'] is None
    assert before['remove_reference'][0]['answer'] is None
    assert before['remove_outcome'][1]['answer'] is None

    r = train((left,right))
    journal = r.journal()
    records = pair(r, True)
    assert [p['answer'] for p in records] == [examples['first_answer'],examples['owner_answer']]
    assert pair(Reader.replay(journal), True) == records
    assert r.journal() == journal
    checks = {k:outcome(r,examples[k]) for k in
              ('prior','other_frame','swap','reverse','fixed','other_owner','unseen',
               'ambiguous','overlap','other_target','between','double','unknown_later')}
    checks.update((k,outcome(r,controls[k])) for k in ('prior_conflict','later'))
    assert r.journal() == journal
    r.correct('1',right.rsplit('. ',1)[0]+'. '+examples['changed'],new_root='corrected')
    changed = outcome(r,b,detail=False)
    assert changed['answer'] == examples['first_answer']
    assert outcome(Reader.replay(r.journal()),b) == changed
    r.retract('corrected')
    withdrawn = pair(r)
    assert r.semantic_snapshot() == train((left,)).semantic_snapshot()
    assert pair(Reader.replay(journal), True) == records
    return dict(sha256={path.name:sha256(path.read_bytes()).hexdigest() for path in files},
                calibrated=False, noise=.1, baseline=before, learned=records, controls=checks,
                role_exchanges=exchange_roles(original['seed'], (a,b), examples),
                corrected=changed, withdrawn=withdrawn,
                functions={f.__qualname__:code(f) for f in (
                    learning._parallel, memory.references, engine._references, engine._decompose,
                    engine.read, engine.instantiate, engine.Exposure.interventions,
                    facade.Reading._description, facade.Reading._evaluate, validate)})


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions must be enabled')
    payload = json.dumps(experiment(), indent=2, sort_keys=True, allow_nan=False)
    if sys.argv[1:] == ['--verify']:
        if json.loads((FOLDER/'discourse_trace.json').read_text()) != json.loads(payload):
            raise AssertionError('Diverged from discourse trace')
        print('Verified both probes, reconstruction, controls, correction and replay.')
    else:
        print(payload)
