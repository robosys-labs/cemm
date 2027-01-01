"""Fixed raw-text development comparison. No reference values enter Reader."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from cemm_lightsaber.facade import Reader
from cemm_lightsaber.validation import validate

HERE = Path(__file__).parent / 'development'
ARMS = ('frozen1','shuffled1','true1','frozen2','shuffled2','true2','ambiguous')
CONTRASTS = ((0,'true1','frozen1'), (0,'true1','shuffled1'), (1,'true2','true1'),
             (1,'true2','frozen2'), (1,'true2','shuffled2'))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def preregister():
    src = HERE/'lessons.json'
    cases = json.loads(src.read_text())
    assert len({c['id'] for c in cases}) == len(cases) == 12
    lengths = {}
    for c in cases:
        for i,(d,shuf) in enumerate(zip(c['documents'],c['shuffled'],strict=True)):
            a = c['annotation']
            j = a['source_units'][i]
            units = d.rstrip('.').split('. ')
            swapped = shuf.rstrip('.').split('. ')
            assert len(d) == len(shuf) and Counter(d.split()) == Counter(shuf.split())
            assert units[:j] == swapped[:j] and units[j] != swapped[j]
            assert a['observed'][i] in units[j].split() and a['observed'][i] not in swapped[j].split()
            assert not set(a['participants']+a['prior']) & set(re.findall(r'\w+',d))
            assert a['key'] not in re.findall(r'\w+',d)
        lengths[c['id']] = [len(d.split()) for d in c['documents'] + [c['ambiguous']]]
    return dict(track='developer-authored, unblinded, no holdout credit',
                baseline='ecdf9d9f64a9e38de021708f9400fe2f62673985',
                inputs=digest(src), scorer=digest(Path(__file__)), word_counts=lengths,
                budget=64, noise=0, prior='uniform', arms=ARMS, comparisons=CONTRASTS,
                minimum_net_wins=2, max_foil_errors=1,
                interventions='Paired outcome swaps with a disjoint object. Seed only for each new run.')


def verify(r, text, result, ann, i, source):
    """Check a fresh replay, the original query, and a single local program application."""
    if result.best is None:
        return False, False, 'omission'
    s = r.snapshot()
    q, b = result.request, result.binding
    path, key = ann['paths'][i], ann['key']
    record = validate(s, q, result.solution, b)
    fresh = Reader.replay(r.journal()).ask(text)
    if (record != result.validation or b is None or result.best != b.value
            or fresh.best != b.value or fresh.observation_roots != {source}
            or fresh.binding != b or q.owner != key or q.path != (path,)
            or record.revision != s.revision or record.open_dependencies or record.opposing_roots
            or record.active_roots != {source} or not record.obligations_with_witnesses
            or not result.solution.inference.agrees(('program',))):
        return False, False, 'incomplete binding'
    exp = s.analyze(q.prefix)
    matches = [(site,page) for site,page in exp.pages if site.block == q.block]
    if len(matches) != 1:
        return False, False, 'unresolved alignment'
    site, page = matches[0]
    if (page.cursor or site.targets != (key,) or site.relation != path
            or site.before != (ann['prior'][i],) or sorted(site.arguments) != sorted(ann['participants'])
            or text[site.address.start:site.address.end] != ann['operation']):
        return False, False, 'invalid operation or operand'
    if len(b.witnesses) != 1 or not s.active(source):
        return False, False, 'disconnected evidence'
    edge = b.witnesses[0]
    origin = s.evidence[source]
    addr = edge.address
    unit = ann['source_units'][i]
    clause = origin.payload[0].rstrip('.').split('. ')[unit]
    if (addr.document != source or origin.channel != 'exposure' or origin.parents
            or addr.path != (str(unit),) or edge.path != q.path
            or not origin.address.contains(addr) or edge.value[0] != site.block
            or origin.payload[0][addr.start:addr.end] != clause
            or ann['targets'][i] not in clause.split()):
        return False, False, 'invalid outcome path'
    frozen, assessed = edge.value[2:]
    if (not all(s.roots(k) == {source} for k in (frozen, assessed))
            or s.evidence[frozen].sequence >= s.evidence[assessed].sequence
            or (frozenset((frozen, assessed)) not in s.supports[edge])):
        return False, False, 'broken origin'
    label = s.evidence[assessed].payload
    if label not in clause.split():
        return False, False, 'unwitnessed value'
    # Execute the selected slot independently. A wrong lesson can have a valid chain.
    joint = result.solution.inference.component_of('program').joint
    (code,), = joint.keys()
    dest, read, slot = code
    outputs = dict(s.evidence[frozen].payload[0])
    if (dest != 0 or code not in outputs or outputs[code] != label or
            (site.before if read else site.arguments)[slot] != result.best):
        return False, False, 'unreproducible effect'
    correct = result.best == ann['answers'][i] and label == ann['observed'][i]
    return True, correct, 'correct' if correct else 'wrong lesson'


def evaluate(c, arm):
    r = Reader(seed=c['seed'], observation_noise=0, budget=64)
    docs = c['shuffled'] if arm.startswith('shuffled') else c['documents']
    if arm == 'ambiguous':
        docs = [docs[0], c['ambiguous']]
    for i, text in enumerate(docs[:1 if arm.endswith('1') else 2]):
        r.ingest(text, root=str(i), family=str(i), learn=not arm.startswith('frozen'))
    items = [(i,c['questions'][i]) for i in range(2)] if arm != 'ambiguous' else [(2,c['questions'][1])]
    if arm == 'true2':
        items.append((3,c['absent']))
    records = {}
    for i, text in items:
        result = r.ask(text)
        val = result.validation
        g, ok, reason = verify(r,text,result,c['annotation'],i,str(i)) if i < 2 else (
            False, False, 'foil')
        records[i] = dict(answer=result.best, grounded=g, correct=ok, reason=reason,
                          path=result.request.path, owner=result.request.owner, revision=result.revision,
                          alternatives=[(b.value,b.weight) for b in result.solution.bindings],
                          sources=sorted(val.active_roots), gaps=val.open_dependencies,
                          spans=[(a.document,a.path,a.start,a.end) for _,a in val.obligations_with_witnesses])
    return records


def run():
    lock = json.loads((HERE/'protocol.json').read_text())
    if json.loads(json.dumps(preregister())) != lock:
        raise RuntimeError("input or scoring revision changed")
    rows = {c['id']:{a:evaluate(c,a) for a in ARMS} for c in json.loads((HERE/'lessons.json').read_text())}
    paired = []
    for i, left, right in CONTRASTS:
        delta = [int(x[left][i]['correct'])-int(x[right][i]['correct']) for x in rows.values()]
        paired.append(dict(probe=i+1, treatment=left, control=right, wins=delta.count(1),
                           ties=delta.count(0), losses=delta.count(-1), net=sum(delta)))
    def counts(arm, i):
        tests = [x[arm][i] for x in rows.values()]
        a = sum(t['answer'] is not None for t in tests)
        g = sum(t['grounded'] for t in tests)
        c = sum(t['correct'] for t in tests)
        return dict(D=len(tests), A=a, G=g, C=c, precision=c/g if g else None)
    foils = [x[a][i] for x in rows.values() for a,i in (('ambiguous',2),('true2',3))]
    return dict(counts={a:[counts(a,i) for i in range(2)] for a in ARMS[:-1]},
                paired=paired, foil_errors=sum(t['answer'] is not None for t in foils),
                foils=len(foils), calibrated=False, items=rows)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError("assertions required")
    print(json.dumps(preregister() if '--freeze' in sys.argv else run(), indent=2))
