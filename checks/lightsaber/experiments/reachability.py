"""Separate availability of a path from transfer of a learned relation.

Only use documents preceding the current one in the original panel.
Each condition starts with a fresh ledger. Charge every document the same
work and complete each budget extension on the original pinned cut.
"""
from collections import Counter
from itertools import groupby
import json

from cemm_lightsaber import induction
from cemm_lightsaber.facade import Reader
from ..composition_eval import BASE, PANEL, cases, digest


def audit():
    config = json.loads((PANEL/'protocol.json').read_text())
    totals = {n:[Counter(),Counter()] for n in (0,1,2)}
    rows = []
    for file in config['independent']:
        assert digest(BASE/file) == config['sha256'][file]
        previous = []
        for sid, items in groupby(cases(BASE/file),key=lambda r:r[0]):
            group = list(items)
            story = group[0][1]
            owner = induction.source_id(story)
            for n, scores in totals.items():
                if n>len(previous):
                    continue
                r = Reader(seed=())
                for doc in previous[len(previous)-n:]:
                    k = induction.source_id(doc)
                    r.ingest(doc,root=k,family=k)
                before = r.journal()
                t = r.meaning_preview(story)
                cap = t.work
                for i,counts in enumerate(scores):
                    if i and not t.complete:
                        t = t.resume(3*cap)
                    # Necessary condition for exact application of a rule
                    # without a paraphrase bridge. An earlier path may have
                    # supplied an inverse orientation of a later one.
                    signatures = set()
                    for x in t.explanations:
                        for sig,_,_ in x.programs():
                            signatures.add(sig)
                    def local(path):
                        return path.steps[0].row.witness.owner==owner
                    paths = [p for p in t.paths if local(p)]
                    pending = [p for p in t.pending if local(p.path)]
                    trials = [u for u in t.trials if u.observation.witness.owner==owner]
                    applications = [p for p in paths if p.signature in signatures or
                                    p.reverse().signature in signatures]
                    proposals = [p for p in pending if not p.inverse]
                    counts.update(stories=1,questions=len(group),complete=t.complete,
                                  with_earlier_rules=any(x.outcome.witness.owner!=owner
                                                         for x in t.explanations),
                                  with_local_paths=bool(paths), shape_overlaps=len(applications),
                                  proposed=len(proposals),inverse=len(pending)-len(proposals),
                                  tested=len(trials),matched=sum(u.matched for u in trials))
                    if pending or trials:
                        rows.append([file,sid,n,i,len(proposals),len(pending),len(trials)])
                assert before==r.journal()
            previous.append(story)
    assert [totals[n][0]['stories'] for n in totals]==[116,113,110]
    return dict(totals=totals,active=rows)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    print(json.dumps(audit(),sort_keys=True,indent=2))
