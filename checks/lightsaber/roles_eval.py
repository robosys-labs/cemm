"""Isolate the effect of shared roles on the unchanged inspected panels."""
from collections import Counter
from contextlib import contextmanager
from hashlib import sha256
import json
import sys
from unittest.mock import patch

from cemm_lightsaber import roles
from cemm_lightsaber.facade import Reader
from cemm_lightsaber.validation import validate
from .composition_eval import BASE, HERE, PANEL, cases, digest, normalize
from .change_eval import signature

DIR = HERE/'roles'


@contextmanager
def unlinked():
    """Keep all words, partitions, questions and older solvers fixed."""
    with patch.object(roles,'extend',side_effect=lambda *args:args[-1]), \
         patch.object(roles.Index,'narrow',return_value=None), \
         patch.object(roles,'links',return_value=()):
        yield


def outcome(r, text):
    p = r.ask(text)
    assert p.validation == validate(r.snapshot(),p.request,p.solution,p.binding)
    return p


def intervention(story,q,p,chart):
    """Remove only independent matching spans. The requested clause
    stays byte identical and no token position is added or removed."""
    targets,others,controls = set(),set(),{}
    for o in getattr(p.solution.interpretation,'options',()):
        row = o.row
        if o.answer!=p.best or not isinstance(row,roles.Binding) or row.implicit:
            continue
        targets.add((row.address.start,row.address.end))
        a = row.ports[o.port]
        for link in chart.links:
            if a in link.ports:
                others.update((b.start,b.end) for b in link.ports if b!=a)
        words = row.witness.value
        i,j = row.cut
        side = words[j:] if o.port else words[:i]
        controls.update(first=side[0][0],last=side[-1][0],
                        whole=' '.join(x[0] for x in side))
    if not targets or not others or any(
            a<hi and lo<b for a,b in others for lo,hi in targets):
        return
    chars = list(story)
    for a,b in sorted(others):
        for i in range(a,b):
            if not chars[i].isspace():
                chars[i] = chr(0xe000+i)
    edited = ''.join(chars)
    assert len(edited)==len(story) and all(edited[a:b]==story[a:b] for a,b in targets)
    assert len(story.split())==len(edited.split())
    # Perturb unrelated characters with the same edit count
    # when a suitable control exists. Never move the target or the probe.
    placebo = list(story)
    left = sum(x!=y for x,y in zip(story,edited))
    for i,c in enumerate(story):
        if not left:
            break
        if (c.isalnum() and not any(a<=i<b for a,b in targets|others)
                and c.casefold() not in q.casefold()):
            placebo[i] = chr(0xe000+i)
            left -= 1
    r = Reader(seed=())
    masked = outcome(r,edited+'\n'+q)
    control = None if left else outcome(r,''.join(placebo)+'\n'+q)
    stored = Reader(seed=())
    stored.ingest(story,root='a',family='a')
    history = stored.journal()
    original = outcome(stored,q)
    assert signature(outcome(Reader.replay(history),q))==signature(original)
    stored.correct('a',edited,new_root='b')
    changed = outcome(stored,q)
    restored = outcome(Reader.replay(history),q)
    stored.retract('b')
    assert outcome(stored,q).best is None and restored.best==original.best
    return dict(targets=sorted(targets),removed=sorted(others),masked=masked.best,
                control=control.best if control else None,placebo_available=not left,
                controls=controls,stored=original.best,corrected=changed.best,
                restored=restored.best,withdrawn=True)


def audit():
    protocol = json.loads((PANEL/'protocol.json').read_text())
    archived = json.loads((HERE/'correspondence/audit.json').read_text())
    total = Counter()
    result = {}
    for name in protocol['independent']:
        assert digest(BASE/name)==protocol['sha256'][name]
        scores,records,changes = Counter(),[],{}
        seen = set()
        for i,(sid,story,q,answers) in enumerate(cases(BASE/name)):
            r = Reader(seed=(),budget=protocol['budget'],observation_noise=protocol['noise'])
            prompt = story+'\n'+q
            before = r.journal()
            if sid not in seen:
                chart = r.role_preview(story)
                seen.add(sid)
                last = sid,story
                scores.update(stories=1,with_links=bool(chart.links),links=len(chart.links),
                              with_implicit=bool(chart.implicit),
                              incomplete=bool(chart.incomplete))
            assert last==(sid,story)
            p = outcome(r,prompt)
            with unlinked():
                off = outcome(r,prompt)
            assert before==r.journal()
            prior = archived[name]['assignments'][i]
            assert prior[:2]==[sid,signature(off)],(name,i,sid)
            changed = signature(p)!=signature(off)
            swap = intervention(story,q,p,chart) if p.best is not None and p.best!=off.best else None
            # The answer keys have no role in finding, binding or masking evidence.
            gold = set(map(normalize,answers))
            def hit(v):
                return v is not None and normalize(v) in gold
            gain = hit(p.best) and not hit(off.best)
            independent = bool(gain and swap and not hit(swap['masked']) and
                               swap['placebo_available'] and hit(swap['control']))
            stronger = independent and not any(map(hit,swap['controls'].values()))
            scores.update(questions=1,determinate=bool(gold),changed=changed,
                          before_candidates=bool(off.solution.bindings),
                          candidates=bool(p.solution.bindings),
                          before_answers=off.best is not None,answered=p.best is not None,
                          before_exact=hit(off.best),exact=hit(p.best),gained=gain,
                          lost=hit(off.best) and not hit(p.best),
                          new_wrong=p.best is not None and not hit(p.best) and p.best!=off.best,
                          wrong=p.best is not None and not hit(p.best),
                          foil_errors=not gold and p.best is not None,
                          masked_gain=independent,beyond_all_side_controls=stronger,
                          estimate_exact=hit(p.estimate),before_estimate_exact=hit(off.estimate),
                          new_information=gain and not hit(off.estimate),
                          in_first_five=any(hit(b.value) for b in p.solution.bindings[:5]))
            records.append([sid,sha256(q.encode()).hexdigest(),p.best,off.best,
                            int(hit(p.best)),int(hit(off.best)),int(independent)])
            if changed:
                changes[i] = dict(previous=off.estimate,current=p.estimate,revision=p.revision,
                    ranked=[(j,b.value,b.weight,b.missing) for j,b in enumerate(p.solution.bindings,1)],
                    evidence=[(e.owner,e.address.start,e.address.end)
                              for e,_,_ in p.validation.replay_trace],
                    open=p.validation.open_dependencies,intervention=swap)
        result[name] = dict(counts=scores,records=records,changes=changes)
        total.update(scores)
    assert (total['stories'],total['questions'],total['determinate'])==(116,504,462)
    return dict(scores=total,panels=result)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    report = audit()
    result = json.dumps(report,sort_keys=True,separators=(',',':'),allow_nan=False)
    if '--verify' in sys.argv:
        assert json.loads(result)==json.loads((HERE/'revision/audit.json').read_text())
        print('Verified 504 paired unassisted trials, interventions and source replay.')
    else:
        print(result)
