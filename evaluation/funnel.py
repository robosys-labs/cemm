"""Standing comprehension funnel harness (AGENTS.md release duty).

Reports, on a seed-frozen SQuAD dev sample, where comprehension is
lost: no_plan (compilation produced no plan), plan_no_execution,
executed_but_audit_fails, and covered decision statuses -- plus
decide() EM/F1.  Also scores decode role accuracy against
evaluation/role_accuracy.json.

Usage:
  python -B evaluation/funnel.py [--n 240] [--roles] [--out funnel.json]

The SQuAD dev file is cached under the system temp dir
(cemm_squad_dev_v11.json) and downloaded once if absent.
"""
import sys, os, json, re, string, random, collections, tempfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from cemm_sapiens import Sapiens
from cemm_sapiens.questions import Compiler
from cemm_sapiens.proof import covers_question
from cemm_sapiens.logic import soft_coverage_ok

HERE = pathlib.Path(__file__).resolve().parent
URL = 'https://rajpurkar.github.io/SQuAD-explorer/dataset/dev-v1.1.json'
CACHE = pathlib.Path(tempfile.gettempdir()) / 'cemm_squad_dev_v11.json'


def normalize(s):
    s = (s or '').lower()
    s = ''.join(c for c in s if c not in string.punctuation)
    s = re.sub(r'\b(a|an|the)\b', ' ', s)
    return ' '.join(s.split())


def span_f1(pred, gold):
    p, g = normalize(pred).split(), normalize(gold).split()
    if not p or not g:
        return 1.0 if p == g else 0.0
    common = collections.Counter(p) & collections.Counter(g)
    n = sum(common.values())
    if n == 0:
        return 0.0
    prec, rec = n / len(p), n / len(g)
    return 2 * prec * rec / (prec + rec)


def load_sample(n):
    if not CACHE.exists():
        import urllib.request
        urllib.request.urlretrieve(URL, CACHE)
    data = json.load(open(CACHE, encoding='utf8'))
    items = []
    for article in data['data']:
        for para in article['paragraphs']:
            for qa in para['qas']:
                items.append(dict(context=para['context'], question=qa['question'],
                                  answers=[a['text'] for a in qa['answers']]))
    random.Random(42).shuffle(items)
    return items[:n]


def _covered(v, question, r):
    """Funnel audit tier: executable plan that covers the question
    and (for soft plans) has a row passing the same defeasible
    surfacing tier decide() uses (logic.soft_coverage_ok)."""
    if not covers_question(v, question, (r.plan.constraints,)):
        return False
    if not getattr(r.plan, 'soft', ()):
        return True
    ans_roles = {_t[2] for _t in r.plan.constraints
                 if len(_t) == 4 and _t[3] == '?answer'}
    def is_descriptor(token):
        if getattr(v, 'language', None) is None:
            return False
        w = v.language.lexicon.word(token)
        return w is not None and w.has('color', 'attribute')
    return any(soft_coverage_ok(row.coverage, answer_roles=ans_roles,
                                descriptor_token=is_descriptor)
               for row in v.k.solve_partial(r.plan))


def funnel(n=240):
    sample = load_sample(n)
    stages = collections.Counter()
    ems, f1s = [], []
    for it in sample:
        s = Sapiens().read(it['context'])
        v = s.current
        try:
            comp = Compiler(v)
            reqs = list(comp.compile(it['question']))
        except Exception:
            stages['compile_exception'] += 1
            ems.append(0.0); f1s.append(0.0)
            continue
        if not reqs:
            stages['no_plan'] += 1
        else:
            executable = [r for r in reqs if (v.k.solve_partial(r.plan)
                        if getattr(r.plan, 'soft', ()) else v.k.solve(r.plan))]
            if not executable:
                stages['plan_no_execution'] += 1
            elif not [r for r in executable
                      if _covered(v, it['question'], r)]:
                stages['executed_but_audit_fails'] += 1
            else:
                stages[f"covered_decide_{s.decide(it['question']).status}"] += 1
        d = s.decide(it['question'])
        pred = '' if d.value is None else str(d.value)
        ems.append(max(1.0 if normalize(pred) == normalize(a) else 0.0
                       for a in it['answers']))
        f1s.append(max(span_f1(pred, a) for a in it['answers']))
    return dict(n=len(sample), stages=dict(stages),
                em=round(sum(ems) / len(ems), 4), f1=round(sum(f1s) / len(f1s), 4))


def role_accuracy():
    cases = json.load(open(HERE / 'role_accuracy.json', encoding='utf8'))
    hit = total = 0
    misses = []
    for case in cases:
        s = Sapiens().read(case['text'])
        v = s.current
        labels = {eid: normalize(v.labels.get(eid, '')) for eid in v.labels}
        for exp in case['expect']:
            total += 1
            found = any(c.op == exp['op']
                        and normalize(exp['label']) in labels.get(dict(c.roles).get(exp['role'], ''), '')
                        for c in v.claims)
            hit += found
            if not found:
                misses.append(dict(text=case['text'][:60], expect=exp))
    return dict(cases=len(cases), triples=total, correct=hit,
                recall=round(hit / total, 3) if total else 0.0, misses=misses)


if __name__ == '__main__':
    args = sys.argv[1:]
    n = 240
    if '--n' in args:
        n = int(args[args.index('--n') + 1])
    result = {}
    if '--roles' in args or not args:
        result['role_accuracy'] = role_accuracy()
        print('role_accuracy:', json.dumps(result['role_accuracy'], indent=1))
    if '--roles' not in args:
        result['funnel'] = funnel(n)
        print('funnel:', json.dumps(result['funnel'], indent=1))
    if '--out' in args:
        out = args[args.index('--out') + 1]
        json.dump(result, open(out, 'w', encoding='utf8'), indent=1)
        print('wrote', out)
