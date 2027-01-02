"""Budget intervention. Give each document its share before any can borrow.

No alteration of input order or frontier expansion. All records are
diagnostic. An interrupted earlier frontier cannot establish completeness.
"""
from collections import Counter
import json

from cemm_lightsaber import facade, induction, synthesis
from .reachability import BASE, PANEL, cases, digest, groupby


def replay():
    protocol = json.loads((PANEL/'protocol.json').read_text())
    counts = {n:[Counter(),Counter()] for n in (1,2)}
    r = facade.Reader(seed=())
    s = r.snapshot()
    for name in protocol['independent']:
        assert digest(BASE/name)==protocol['sha256'][name]
        previous = []
        for sid, items in groupby(cases(BASE/name),key=lambda r:r[0]):
            rows = list(items)
            story = rows[0][1]
            owner = induction.source_id(story)
            edges = s.analyze(story).attestations
            previous.append((edges,owner))
            for n in (1,2):
                if len(previous)<=n:
                    continue
                for m, totals in zip((1,4),counts[n]):
                    f = synthesis._Frontier(protocol['noise'])
                    complete = True
                    for doc in previous[-n-1:]:
                        source = f.search([doc],s.budget)
                        t = synthesis._Cursor(s.revision,f,source).advance(m*s.budget*len(doc[0]))
                        complete &= t.complete
                    paths = [p for p in t.paths if p.steps[0].row.witness.owner==owner]
                    pending = [p for p in t.pending if p.path.steps[0].row.witness.owner==owner]
                    trials = [u for u in t.trials if u.observation.witness.owner==owner]
                    totals.update(stories=1,questions=len(rows),complete=complete,local_complete=t.complete,
                                  with_local_paths=bool(paths),local_paths=len(paths),
                                  forecasts=sum(not p.inverse for p in pending),
                                  inverse=sum(p.inverse for p in pending),tested=len(trials),
                                  matched=sum(u.matched for u in trials))
    return counts


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    print(json.dumps(replay(),indent=2,sort_keys=True))
