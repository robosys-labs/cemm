"""Four-way decomposition (given / scene / question / both) on generated native episodes.

Modes follow Ultra's four-way matrix:
  given    = supplied gold native passage frames + supplied gold query structure
  scene    = raw passage prose + supplied gold query structure
  question = supplied gold native passage frames + raw question prose
  both     = raw passage prose + raw question prose
Templates are evaluation-only data; no runtime code imports this module.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cemm_sapiens.nucleus import BeliefKernel, Epistemic, QueryPlan
from cemm_sapiens import Sapiens

FAMILIES = {
    'dev': {
        'move': ('{a} moved the {o} from the {p} to the {q}.', '{a} carried the {o} to the {q}'),
        'give': ('{a} gave the {o} to {b}.', '{b} received the {o} from {a}'),
        'see': ('{a} saw {b} near the {p}.', '{a} noticed {b} by the {p}'),
    },
    'holdout': {
        'move': ('{a} shifted the {o} out of the {p} into the {q}.', '{a} transported the {o} into the {q}'),
        'give': ('{a} handed the {o} over to {b}.', '{b} took possession of the {o} from {a}'),
        'see': ('{a} spotted {b} beside the {p}.', '{a} glimpsed {b} near the {p}'),
    },
}

PEOPLE = ['Lena', 'Milo', 'Sara', 'Owen', 'Nora', 'Kian', 'Mira', 'Theo', 'Ayla', 'Rafi']
OBJECTS = ['lantern', 'basket', 'kettle', 'blanket', 'mirror', 'pillow', 'compass', 'flask']
PLACES = ['porch', 'shelf', 'garden', 'table', 'corner', 'stairs', 'balcony', 'hallway']


def _op_for(fam_key):
    return {'move': 'move', 'give': 'give', 'see': 'see'}[fam_key]


def _make_case(idx, split):
    fam_key = ('move', 'give', 'see')[idx % 3]
    a = PEOPLE[idx % len(PEOPLE)]
    b = PEOPLE[(idx + 3) % len(PEOPLE)]
    o = OBJECTS[idx % len(OBJECTS)]
    p = PLACES[idx % len(PLACES)]
    q = PLACES[(idx + 2) % len(PLACES)]
    tmpl, _ = FAMILIES[split][fam_key]
    story = tmpl.format(a=a, b=b, o=o, p=p, q=q)
    if idx % 2 == 1:
        distractor = FAMILIES[split]['move'][0].format(
            a=b, o=OBJECTS[(idx + 1) % len(OBJECTS)], p=q, q=p)
        story = story + ' ' + distractor
    op = _op_for(fam_key)
    if fam_key == 'move':
        roles = {'actor': a.lower(), 'item': o.lower(), 'origin': p.lower(), 'to': q.lower()}
        wh_port = 'item'
        qword = f'What did {a} move' if split == 'dev' else f'What did {a} shift'
        question = f'{qword} from the {p} to the {q}?'
        expected_label = o
        gold_q_ports = {'actor': a.lower(), 'origin': p.lower(), 'to': q.lower()}
    elif fam_key == 'give':
        roles = {'actor': a.lower(), 'item': o.lower(), 'to': b.lower()}
        wh_port = 'item'
        question = f'What did {a} give to {b}?' if split == 'dev' else f'What did {a} hand over to {b}?'
        expected_label = o
        gold_q_ports = {'actor': a.lower(), 'to': b.lower()}
    else:
        roles = {'actor': a.lower(), 'item': b.lower(), 'location': p.lower()}
        wh_port = 'item'
        question = f'Who did {a} see near the {p}?' if split == 'dev' else f'Who did {a} spot beside the {p}?'
        expected_label = b
        gold_q_ports = {'actor': a.lower(), 'location': p.lower()}
    return {
        'id': f'{split}-{idx}', 'family': fam_key, 'story': story, 'question': question,
        'roles': roles, 'gold_q_op': op, 'gold_q_ports': gold_q_ports,
        'wh_port': wh_port, 'expected_label': expected_label,
    }


def cases(split):
    return [_make_case(i, split) for i in range(120)]


def _label_of(kernel, ident):
    ent = kernel.entities.get(ident)
    if ent and ent.aliases:
        return sorted(ent.aliases.items(), key=lambda kv: -kv[1])[0][0]
    return str(ident)


def _native_id(kernel, label):
    for eid, ent in kernel.entities.items():
        if label in ent.aliases or eid == label:
            return eid
    eid = kernel.new_entity(label)
    kernel.alias(eid, label, 1.0)
    return eid


def _inject_gold(kernel, case):
    role_ids = {}
    for port, surface in case['roles'].items():
        role_ids[port] = _native_id(kernel, surface.lower())
    kernel.add_event(_op_for(case['family']), role_ids,
                     phase='actual', epistemic=Epistemic.REPORTED,
                     execute=False, identity='gold1')
    return kernel


def _plan_for_roles(op, q_ports, wh_port, kernel=None):
    terms = [('frame', '?ev', op), ('phase', '?ev', 'actual')]
    for port, label in q_ports.items():
        if kernel is not None:
            eid = _native_id(kernel, label)
            terms.append(('frame_role', '?ev', port, eid))
    terms.append(('frame_role', '?ev', wh_port, '?answer'))
    return QueryPlan(('?answer',), tuple(terms))


def given_kernel_and_plan(case):
    k = BeliefKernel()
    _inject_gold(k, case)
    plan = _plan_for_roles(_op_for(case['family']), case['gold_q_ports'], case['wh_port'], k)
    return k, plan


def _matches(d_value, expected_label):
    if d_value is None:
        return False
    s = str(d_value).casefold().strip()
    e = expected_label.casefold().strip()
    return s == e or s.endswith(' ' + e) or ('the ' + e) == s


def _question_mode_ok(case):
    from cemm_sapiens.questions import Compiler
    s_q = Sapiens()
    s_q.assert_event(_op_for(case['family']), **case['roles'])
    reqs = list(Compiler(s_q.current).compile(case['question']))
    for r in reqs:
        rows = list(s_q.current.k.solve(r.plan)) or list(s_q.current.k.solve_partial(r.plan))
        for row in rows:
            if _matches(s_q.current.display(row.value), case['expected_label']):
                return True
    return False


def run_fourway(split='dev', limit=60):
    cs = cases(split)[:limit]
    modes = {m: [] for m in ('given', 'scene', 'question', 'both')}
    for case in cs:
        k, plan = given_kernel_and_plan(case)
        rows = k.solve(plan)
        modes['given'].append(any(
            _matches(_label_of(k, r.value), case['expected_label']) for r in rows))

        s_scene = Sapiens().read(case['story'])
        vk = s_scene.current.k
        plan_scene = _plan_for_roles(_op_for(case['family']),
                                     case['gold_q_ports'], case['wh_port'], vk)
        r_scene = vk.solve(plan_scene)
        modes['scene'].append(any(
            _matches(s_scene.current.display(r.value), case['expected_label'])
            for r in r_scene))

        try:
            modes['question'].append(_question_mode_ok(case))
        except Exception:
            modes['question'].append(False)

        d_both = Sapiens().read(case['story']).decide(case['question'])
        modes['both'].append(_matches(d_both.value, case['expected_label']))

    return {
        'split': split, 'n': len(cs),
        'modes': {
            m: {'count': sum(vals), 'total': len(vals),
                'rate': round(sum(vals) / len(vals), 4)}
            for m, vals in modes.items()
        },
    }
