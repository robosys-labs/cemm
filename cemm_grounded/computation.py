"""Bounded pure numeric expressions and simultaneous hypothetical effects.

Expressions use the same typed terms, with compute:* predicate signatures.
No expression runs Python or admits its results as observations. The host owns
authorization and must provide independent evidence of any external outcome.
"""
from types import MappingProxyType
from .model import Atom, Number, Ref, Var
from .quantities import calculate, canonical


class UnresolvedComputation(ValueError):
    pass


def _evaluate(expression, state, bindings, budget):
    state, bindings = state or {}, bindings or {}

    def run(node, depth=0):
        budget[0] -= 1
        if budget[0] < 0 or depth > 32:
            raise UnresolvedComputation("computation_budget")
        if isinstance(node, Number) or type(node) is bool:
            return node
        if isinstance(node, Var):
            value = bindings.get(node, bindings.get(node.name))
            if (isinstance(value, Number) and node.sort not in {"quantity", "number", "value", "any"}
                    or type(value) is bool and node.sort not in {"boolean", "value", "any"}):
                raise ValueError("Binding does not satisfy the computation slot type")
            if not isinstance(value, Number) and type(value) is not bool:
                raise UnresolvedComputation("unbound_value:" + node.name)
            return value
        if isinstance(node,Atom) and node.predicate=='property_of':
            value=state.get(node)
            if not isinstance(value,Number):raise UnresolvedComputation('unobserved_owned_property')
            return value
        if not isinstance(node, Atom) or not node.predicate.startswith("compute:"):
            raise ValueError("Expected a typed numeric computation")
        operation, roles = node.predicate[8:], dict(node.roles)
        if operation == "read":
            if set(roles) != {"slot"} or not isinstance(roles["slot"], Ref) or roles["slot"].sort != "slot":
                raise ValueError("A state read requires one slot reference")
            slot = roles["slot"].name
            value = state.get(slot)
            if not isinstance(value, Number) and type(value) is not bool:
                raise UnresolvedComputation("unobserved_slot:" + slot)
            return value
        if set(roles) != {"left", "right"}:
            raise ValueError("A binary operation requires left and right operands")
        left, right = run(roles["left"], depth+1), run(roles["right"], depth+1)
        if operation in {"and", "or"}:
            if type(left) is not bool or type(right) is not bool:
                raise ValueError("Boolean operations require Boolean operands")
            return left and right if operation == "and" else left or right
        return calculate(operation, left, right)

    return run(expression)


def _budget(max_work):
    if type(max_work) is not int or not 1 <= max_work <= 1000000:
        raise ValueError("A bounded positive work allowance is required")
    return [max_work]


def evaluate(expression, state=None, bindings=None, *, max_work=512):
    return _evaluate(expression, state, bindings, _budget(max_work))


def preview(state, updates, *, condition=True, bindings=None, max_work=512):
    """All expressions read the same pre-state; returned effects are hypothetical."""
    if not isinstance(state, dict) or not isinstance(updates, dict) or len(updates) > 64 or len(state) > 4096:
        raise ValueError("Explicit state and at most 64 named updates are required")
    if any(not isinstance(key, str) or not key or (not isinstance(value, Number) and type(value) is not bool)
           for key, value in state.items()):
        raise ValueError("State slots require nonempty names and immutable typed values")
    budget = _budget(max_work)
    budget[0] -= len(state)
    if budget[0] < 0:
        raise UnresolvedComputation("snapshot_budget")
    before = MappingProxyType(dict(state))
    guard = _evaluate(condition, before, bindings, budget)
    if type(guard) is not bool:
        raise ValueError("An effect condition must be Boolean")
    if guard is not True:
        return {"status": "blocked", "mode": "hypothetical", "updates": {}}
    result = {}
    for slot, expression in updates.items():
        if not isinstance(slot, str) or slot not in before:
            raise ValueError("An effect requires an existing declared state slot")
        value = _evaluate(expression, before, bindings, budget)
        old = before[slot]
        if isinstance(old, Number):
            if not isinstance(value, Number) or canonical(old).unit != canonical(value).unit:
                raise ValueError("Effect changes the slot's dimension")
        elif type(old) is not bool or type(value) is not bool:
            raise ValueError("Effect changes the slot's value type")
        result[slot] = value
    return {"status": "enabled", "mode": "hypothetical", "updates": result,
            "state": {**before, **result}}


def translate_point(point, transform):
    """Exact 2-D translation between declared local coordinate frames.
    Not geodetic conversion, rotation, or an inferred real-world position.
    """
    if not isinstance(point,Atom) or point.predicate!='point' or not isinstance(transform,Atom) or transform.predicate!='translation':
        raise ValueError('Expected point and translation meanings')
    p,t=dict(point.roles),dict(transform.roles)
    if set(p)!={'frame','x','y'} or set(t)!={'source','target','dx','dy'} or p['frame']!=t['source']:
        raise ValueError('Frame or coordinate mismatch')
    if not all(isinstance(r,Ref) and r.sort=='frame' for r in (p['frame'],t['source'],t['target'])):
        raise ValueError('Declared coordinate frame required')
    if any(not isinstance(n,Number) or canonical(n).unit!='m' for n in (p['x'],p['y'],t['dx'],t['dy'])):
        raise ValueError('Length coordinates required')
    from .model import atom
    return atom('point',frame=t['target'],x=calculate('add',p['x'],t['dx']),y=calculate('add',p['y'],t['dy']))


def interval_relation(first, second):
    """Allen relations for nonzero, closed, exact time intervals in one clock."""
    def bounds(n):
        if not isinstance(n,Atom) or n.predicate!='interval':raise ValueError('Expected time interval')
        r=dict(n.roles)
        if set(r)!={'clock','start','end'} or not isinstance(r['clock'],Ref) or r['clock'].sort!='clock':raise ValueError('Declared clock required')
        a,b=canonical(r['start']),canonical(r['end'])
        if a.unit!='s' or b.unit!='s' or a.value>=b.value:raise ValueError('Nonzero ordered time interval required')
        return r['clock'],a.value,b.value
    c,a,b=bounds(first);d,x,y=bounds(second)
    if c!=d:raise ValueError('Incompatible clocks')
    if b<x:return 'before'
    if b==x:return 'meets'
    if a>y:return 'after'
    if a==y:return 'met_by'
    if a==x and b==y:return 'equals'
    if a==x:return 'starts' if b<y else 'started_by'
    if b==y:return 'finishes' if a>x else 'finished_by'
    if a<x and b>y:return 'contains'
    if a>x and b<y:return 'during'
    return 'overlaps' if a<x else 'overlapped_by'


def predict_frequency(trials, prior=(1,1)):
    """Beta-Bernoulli posterior mean from explicitly identified binary trials.
    Identity deduplicates; caller must justify comparable, independent trials.
    This estimate is not a logical truth or a calibrated language confidence.
    """
    from fractions import Fraction
    if len(prior)!=2 or any(type(v)!=int or v<=0 for v in prior):raise ValueError('Positive integer prior required')
    seen={}
    for key,outcome in trials:
        if not isinstance(key,str) or not key or type(outcome) is not bool:raise ValueError('Explicit trial identity and outcome required')
        if key in seen and seen[key]!=outcome:raise ValueError('Conflicting trial outcome')
        seen[key]=outcome
        if len(seen)>10000:raise ValueError('Trial budget')
    yes=sum(seen.values());no=len(seen)-yes
    return {'mean':Number(Fraction(prior[0]+yes,sum(prior)+len(seen))), 'successes':yes,'failures':no,'trial_ids':tuple(sorted(seen)), 'assumption':'comparable independent Bernoulli trials'}
