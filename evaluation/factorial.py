"""Story entry × question entry on the sixteen development contrasts.

python3 -B evaluation/factorial.py > results/factorial.json
"""
from collections import Counter
from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
import json
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cemm_sapiens import Sapiens, QueryPlan, decision
from cemm_sapiens.questions import Request

PAIRS = ROOT/'contracts/pairs.json'
ARMS = ('text_compiled', 'text_reviewed', 'structured_compiled', 'structured_reviewed')


def claim(op, actor, item=None, **extra):
    return dict(op=op, actor=actor, **({'item': item} if item else {}), **extra)


def meaning(pair, variant):
    """Reviewed input assertions, grouped by source sentence. No implied effects."""
    def swap(a, b):
        return (b, a) if variant else (a, b)
    n, e = swap('Nora', 'Eli')
    a, b = swap('Ada', 'Ben')
    m, t = swap('Mia', 'Tom')
    start, end = swap('Osu', 'Yaba')
    year, other = swap('2015', '2019')
    job1, job2 = swap('baker', 'teacher')
    bag1, bag2 = swap('blue bag', 'red bag')
    first, second = swap('hat', 'bag')
    thought, real = swap('jar', 'bag')
    animal, rival = swap('cat', 'dog')
    rows = {
        'P01': [claim('push',n,'cart'), claim('watch',e)],
        'P02': [claim('help',e,n)],
        'P03': [claim('move','Ada',origin=start,to=end)],
        'P04': [claim('move','Ada',time=year,to='Yaba'), claim('move','Ben',time=other,to='Yaba')],
        'P05': [[claim('be','Emeka Obi',job1), claim('be','Ruth Cole',job2),
                 claim('meet','Emeka Obi','Ruth Cole')]],
        'P06': [claim('hold','Nora',bag1), claim('hold','Eli',bag2)],
        'P07': [[claim('want',m,'open the box'), claim('open',m,'box',phase='intended')],
                claim('open',t,'box')],
        'P08': [claim('take',a,'key',sign=-1), claim('take',b,'key')],
        'P09': [claim('own','Ada','ball'), claim('lend' if variant else 'give','Ada','ball',to='Ben')],
        'P10': [claim('put','Ada','coin',to='box'), claim('move','Ada','coin',to='cup' if variant else 'bag')],
        'P11': [claim('own','Nora',first), claim('own','Eli',second),
                claim('go','Nora',to='farm'), claim('go','Eli',to='shop')],
        'P12': [claim('own','Mia','book'), claim('give','Mia','book',to=a),
                claim('move','Ada',to='Kano'), claim('move','Ben',to='Lagos')],
        'P13': [claim('be','ring',location=thought,speaker='Nora'), claim('be','ring',location=real)],
        'P14': [[claim('make',animal,'cup',effect='fall'), claim('fall','cup',cause=animal)],
                claim('run',rival,particle='away')],
        'P15': [claim('have','Ada','coins',amount='5',unit='coins'),
                claim('give',a,'coins',amount='2',unit='coins',to=b)],
        'P16': [claim('be','zup','guide'), claim('be',b,'zup'), claim('be',a,'cook')]
    }
    return [r if isinstance(r,list) else [r] for r in rows[pair]]


def event(op, **roles):
    return (('event','?event',op), *(('role','?event',k,v) for k,v in roles.items()))


def state(rel, subject, value):
    return (('state',rel,subject,value),)


# One question per pair. @ marks an exact reference to bind against the view.
# Unspecified roles stay open. Both variants share an unchanged query.
HOLE = '?answer'
REFERENCE = {
    'P01': event('push',actor=HOLE,item='@cart'),
    'P02': event('help',item=HOLE),
    'P03': event('move',actor='@Ada',origin=HOLE),
    'P04': event('move',actor='@Ada',to='@Yaba',time=HOLE),
    'P05': state('kind',HOLE,'@baker'),
    'P06': event('hold',actor=HOLE,item='@blue bag') + state('color','@blue bag','@blue'),
    'P07': event('open',actor=HOLE,item='@box'),
    'P08': event('take',actor=HOLE,item='@key'),
    'P09': state('owner','@ball',HOLE),
    'P10': state('location','@coin',HOLE),
    'P11': state('owner','@hat','?p') + event('go',actor='?p',to=HOLE),
    'P12': state('recipient','@book','?p') + event('move',actor='?p',to=HOLE),
    'P13': state('nora::location','@ring',HOLE),
    'P14': event('make',actor=HOLE,item='@cup',effect='@fall'),
    'P15': (('quantity','@Ada','coin',HOLE,'coin'),),
    'P16': state('kind',HOLE,'@guide')
}


def reviewed_compiler(template):
    class Reviewed:
        def __init__(self, view):
            self.view, self.unknown = view, set()

        def compile(self, _question):
            def bind(term):
                if not term.startswith('@'):
                    return term
                ids = self.view.resolve(term[1:], False)
                if len(ids) != 1:
                    self.unknown.add(term + ' matches ' + str(len(ids)))
                    return None
                return ids[0]
            goals = tuple(tuple(bind(x) for x in g) for g in template)
            if not self.unknown:
                yield Request(QueryPlan((HOLE,), goals))
    return Reviewed


def inspect(model, question, template=None):
    # Scoped injection at the question boundary applies to verification, too.
    # Both arms use the same native solver, policy, renderer and proof checker.
    manager = (patch.object(decision,'Compiler',reviewed_compiler(template))
               if template is not None else nullcontext())
    with manager:
        d = model.decide(question)
        verified = bool(d.value is not None and model.verify(question,d))
        return dict(value=d.value,status=d.status,verified=verified,program=d.program,
                    sources=d.evidence,proofs=d.proofs,missing=d.missing,
                    alternatives=d.alternatives,truncated=d.truncated)


def trace(v):
    return [dict(source=c.proof[0].source, op=c.op, sign=c.sign, phase=c.phase, scope=c.context,
                 roles={k:v.display(x) for k,x in c.roles}) for c in v.claims]


def evaluate(pair, variant, story, question):
    reviewed = meaning(pair, variant)
    arms, inputs = {}, {}
    for name in ('text','structured'):
        model = Sapiens()
        if name == 'text':
            model.read(story)
        else:
            for i,group in enumerate(reviewed,1):
                model.assert_events(group,source='r'+str(i))
        view = model.current
        inputs[name] = dict(entities=view.labels,claims=trace(view),blocked=view.blocked)
        for question_type in ('compiled','reviewed'):
            template = REFERENCE[pair] if question_type=='reviewed' else None
            arms[name+'_'+question_type] = inspect(model,question,template)
    def signature(side):
        return Counter(json.dumps(x,sort_keys=True) for x in inputs[side]['claims'])
    left,right = signature('text'),signature('structured')
    return dict(pair=pair,variant=variant,story=story,question=question,structured=reviewed,
                reference=REFERENCE[pair],views=inputs,arms=arms,
                missing_from_text=[json.loads(x) for x in (right-left).elements()],
                extra_in_text=[json.loads(x) for x in (left-right).elements()])


def main():
    # Build the four predictions before accessing any answer fields.
    inputs = [(p[0],i,p[3+i][0],p[2]) for p in json.loads(PAIRS.read_text()) for i in (0,1)]
    assert len(inputs)==32 and {p[0] for p in inputs}==set(REFERENCE)
    rows = [evaluate(*args) for args in inputs]
    gold = {(p[0],i):p[3+i][1:] for p in json.loads(PAIRS.read_text()) for i in (0,1)}
    patterns = Counter()
    for r in rows:
        refs = {decision.option_key(x) for x in gold[r['pair'],r['variant']]}
        for arm in r['arms'].values():
            arm['hit'] = bool(arm['verified'] and arm['status']=='supported' and
                              not arm['truncated'] and decision.option_key(arm['value']) in refs)
        pattern = ''.join(str(int(r['arms'][k]['hit'])) for k in ARMS)
        r['pattern'] = pattern
        patterns[pattern] += 1
    def both(k):
        return sum(rows[i]['arms'][k]['hit'] and rows[i+1]['arms'][k]['hit'] and
                   rows[i]['arms'][k]['value']!=rows[i+1]['arms'][k]['value'] for i in range(0,32,2))
    scores = {k:dict(verified_hits=sum(r['arms'][k]['hit'] for r in rows),
                     pairs_both_changed=both(k),
                     statuses=Counter(r['arms'][k]['status'] for r in rows)) for k in ARMS}
    result = dict(
        design='Development diagnosis on 16 previously known minimal pairs. All 32 stories enter all four arms.',
        method=['Reviewed assertions use sentence-level sources and explicit referents. They contain no computed answers.',
                'Reviewed questions have one invariant native template per pair. Unique exact anchors are required and unknowns are not guessed.',
                'Only the compiler is substituted within each reviewed evaluation. The public policy and source replay stay in both arms.',
                'Credit requires a supported, verified answer matching a listed form. Missing anchors, uncertainty and truncation receive zero.',
                'Patterns show hits in arm order. Whole-story claim differences can survive successful question answering.'],
        pairs_sha256=sha256(PAIRS.read_bytes()).hexdigest(),arm_order=ARMS,scores=scores,
        patterns=patterns,stories_with_claim_differences=sum(bool(r['missing_from_text'] or r['extra_in_text']) for r in rows),
        rows=rows)
    print(json.dumps(result,indent=2,ensure_ascii=False))


if __name__ == '__main__':
    main()
