"""Score the frozen reader with no instruction from labels or rejected answers.

Run as a module. With an older checkout on PYTHONPATH the same file can
also be run by absolute path to obtain the paired baseline.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from cemm_lightsaber.facade import Reader
from cemm_lightsaber.validation import validate
from cemm_lightsaber.engine import units

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
PANEL = HERE / 'composition'
FRESH = '09f7cd098d8c66bd8d8b3b8a18fcef6262ad0f692a02ffa4fed0719093a3bd36'
CONFIRMATION = '7d2adb54fcc31f41bd14f44150668c46b9cd41368d7ebdad2b1df9da751e5ebf'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def cases(path):
    if path.suffix == '.txt':
        for i,line in enumerate(path.read_text().splitlines()):
            field, key = line.split('|')
            if i%5 == 0:
                story_id, passage = field,key
            else:
                yield story_id,passage,field,([] if key == '?' else key.split('/'))
    else:
        for record in json.loads(path.read_text())['stories']:
            for q in record['questions']:
                answers = q['answers'] if 'answers' in q else [q['gold']]
                if 'unknown' in q.get('expected_statuses', ()):
                    answers = []
                yield record['id'], record['story'], q['question'], answers


def normalize(value):
    return ' '.join(str(value).casefold().split())


def assess(reader, passage, question, answers, detail=False):
    text = passage + '\n' + question
    p = reader.ask(text)
    assert text == p.request.question
    assert p.validation == validate(reader.snapshot(), p.request, p.solution, p.binding)
    value = p.best
    status = ('open' if answers else 'withheld') if value is None else (
        'exact' if normalize(value) in {normalize(x) for x in answers} else 'wrong')
    cut = reader.snapshot().analyze(passage)
    depth = max((max(0,len(a.path)-2) for a,_,_,_ in cut.facts), default=0)
    trace = p.validation.reconstruction
    site = trace[2] if trace else None
    steps = getattr(site, 'steps', (site,) if site else ())
    row = dict(status=status, mapped=not p.request.missing, candidate=bool(p.solution.bindings),
               answer=value, estimate=p.estimate, open=p.validation.open_dependencies,
               sources=sorted(p.observation_roots), depth=depth, events=len(steps))
    if detail:
        row.update(revision=p.revision, field=p.request.path, target=p.request.owner,
                   facts=[(a.path,a.start,a.end,r,k,v) for a,r,k,v in cut.facts],
                   links=[(l.address.start,l.address.end,l.candidates) for l in cut.references],
                   steps=[(s.address.start,s.address.end,s.pattern,s.arguments,s.targets)
                          for s in steps],
                   alternatives=[(i,b.value,b.weight,b.missing)
                                 for i,b in enumerate(p.solution.bindings,1)],
                   evidence=[(e.frame.context, e.address.document,e.address.start,e.address.end)
                             for e,_,_ in p.validation.replay_trace],
                   work=p.validation.work)
    return row


def totals(rows):
    counts = Counter(r['status'] for r in rows)
    return dict(n=len(rows), mapped=sum(r['mapped'] for r in rows),
                candidates=sum(r['candidate'] for r in rows),
                answered=counts['exact']+counts['wrong'],
                exact=counts['exact'],wrong=counts['wrong'],open=counts['open'],
                withheld=counts['withheld'],multi_event=sum(r['events']>1 for r in rows),
                nested=sum(r['depth']>1 for r in rows))


def evaluate(confirm=False, *, cold=False):
    protocol = json.loads((PANEL/'protocol.json').read_text())
    for name,expected in protocol['sha256'].items():
        assert digest(BASE/name) == expected
    assert digest(PANEL/'fresh.json') == FRESH
    assert digest(PANEL/'confirmation.json') == CONFIRMATION
    seed, documents = ((),()) if cold else [
        json.loads((BASE/name).read_text())[key] for name,key in
        (spec.split('#') for spec in protocol['training'])]
    r = Reader(seed=seed, observation_noise=protocol['noise'],budget=protocol['budget'])
    for i,document in enumerate(documents):
        r.ingest(document,root=str(i),family=str(i))
    before = r.journal()
    items = {}
    source = PANEL/('confirmation.json' if confirm else 'fresh.json')
    for example in (() if cold else json.loads(source.read_text())):
        expected = [] if example['answer'] is None else [example['answer']]
        items[example['id']] = assess(r,example['story'],example['question'],expected,True)
    if confirm:
        assert before == r.journal()
        return dict(scores=totals(items.values()), items=items, journal_unchanged=True)
    result = dict(fresh=totals(items.values()), items=items, panels={})
    for name in protocol['independent']:
        rows, seen, sources = [], set(), Counter()
        for ident,passage,question,answers in cases(BASE/name):
            row = assess(r,passage,question,answers)
            rows.append(row)
            if ident not in seen:
                exp = r.snapshot().analyze(passage)
                sources.update(units=len(list(units(passage))), aligned=len(exp.facts),
                               event_sites=len({s.address for s,_ in exp.pages
                                                if s.block in r.snapshot().views['effects']}),
                               pending=len(exp.pending), stories=1)
                seen.add(ident)
        result['panels'][name] = dict(scores=totals(rows), source=dict(sources),
                                      status=[r['status'] for r in rows],
                                      active={i:r for i,r in enumerate(rows) if r['mapped']
                                              or r['candidate'] or r['events'] or r['depth']})
    assert before == r.journal()
    result['journal_unchanged'] = True
    return result


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    output = json.dumps(evaluate('--confirm' in sys.argv,cold='--cold' in sys.argv),
                        indent=2,sort_keys=True,allow_nan=False)
    if sys.argv[1:] == ['--verify']:
        from .role_snapshots import expected as snapshot
        previous = json.loads((PANEL/'result.json').read_text())
        current = json.loads(output)
        assert previous['fresh'] == current['fresh'] and previous['items'] == current['items']
        assert snapshot('partial/replay.json') == current
        assert snapshot('partial/cold.json') == json.loads(
            json.dumps(evaluate(cold=True)))
        assert json.loads((PANEL/'confirmation_result.json').read_text()) == json.loads(json.dumps(evaluate(True)))
        print('Verified held-out prose scores and all item outcomes.')
    else:
        print(output)
