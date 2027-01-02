"""Position-only competitors with no access to a second mention.

Reuse the frozen reader's selection when the local rule cannot decide.
Include every eligible side, whether or not shared-role inference used it.
"""
from collections import Counter
import json
import sys

from cemm_lightsaber.engine import units
from cemm_lightsaber.facade import Reader
from ..composition_eval import BASE, HERE, PANEL, cases, digest, normalize

METHODS = ('first', 'last', 'whole')


def sides(exp, question):
    parts = tuple(units(question))
    if not parts or not parts[-1][2]:
        return
    words = question[:parts[-1][1]].split()
    if len(words)<3:
        return
    for clause in exp.attestations:
        seq = tuple(t for t,_,_ in clause.value)
        for port in (0,1):
            fixed = words[:-1] if port else words[1:]
            for i in range(len(seq)-len(fixed)+1):
                j = i+len(fixed)
                if normalize(' '.join(seq[i:j])) != normalize(' '.join(fixed)):
                    continue
                side = seq[j:] if port else seq[:i]
                if side:
                    yield dict(first=side[0],last=side[-1],whole=' '.join(side))


def audit():
    config = json.loads((PANEL/'protocol.json').read_text())
    archive = json.loads((HERE/'correspondence/audit.json').read_text())
    counts = {m:Counter() for m in METHODS}
    affected = []
    for name in config['independent']:
        assert digest(BASE/name)==config['sha256'][name]
        for i,(sid,story,q,answers) in enumerate(cases(BASE/name)):
            record = archive[name]['assignments'][i]
            assert record[0]==sid
            prior = record[5]
            reader = Reader(seed=(),budget=config['budget'],observation_noise=config['noise'])
            choices = list(sides(reader.snapshot().analyze(story),q))
            predictions = {}
            for m in METHODS:
                options = {x[m] for x in choices}
                predictions[m] = next(iter(options)) if len(options)==1 else prior
            gold = set(map(normalize,answers))
            for m,v in predictions.items():
                hit = v is not None and normalize(v) in gold
                counts[m].update(questions=1,eligible=bool(choices),answered=v is not None,
                                 exact=hit,wrong=v is not None and not hit,
                                 foil_error=not gold and v is not None)
            if choices:
                affected.append([name,i,sid,prior,predictions])
    assert all(c['questions']==504 for c in counts.values())
    return dict(counts=counts,opportunities=affected)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    result = audit()
    if '--verify' in sys.argv:
        assert result==json.loads((HERE/'roles/positions.json').read_text())
        print('Verified 504 questions under all three local controls.')
    else:
        print(json.dumps(result,indent=2,sort_keys=True))
