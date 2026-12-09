"""Shared native operator shapes, independent of grounding and truth.

Frames and relational operators keep their declared seed contracts. The small
built-in algebra uses one role registry so evaluators and diagnostics cannot
silently disagree about whether an operator exists. Literal compatibility,
source support and admission remain the responsibilities of their callers.
"""
from .model import Atom, Form, Number, Var


BUILTIN_ROLES = {
    'isa': frozenset(('subject', 'kind')),
    'has': frozenset(('subject', 'object')),
    'in': frozenset(('subject', 'object')),
    'state': frozenset(('subject', 'dimension', 'value')),
    'state_delta': frozenset(('subject', 'dimension', 'value')),
    'designation': frozenset(('subject', 'label')),
    # Produced by World.projected and the owned-count parser/computation.
    # Registration does not turn a count of members into a count of types.
    'owner': frozenset(('subject', 'object')),
    'count': frozenset(('subject', 'object', 'count')),
    # A standalone source quote owns a proposition without naming a speaker.
    'quotation': frozenset(('content',)),
    'computation_value': frozenset(('expression', 'value')),
    # Reified observations use the same immutable meaning algebra. These
    # shapes describe a receipt; admitting a source description does not run
    # its operation or verify its historical observation.
    'operation_mode': frozenset(('subject', 'family', 'mode')),
    'operation_expansion': frozenset(('subject', 'content')),
    'operation_role': frozenset(('subject', 'role', 'domain', 'accepts_open')),
    'operation_effect': frozenset(('subject', 'index', 'content')),
    'operation_guard': frozenset(('subject', 'index', 'content')),
    'knowledge_change': frozenset(('subject', 'target', 'content', 'before', 'after', 'scope')),
    'knowledge_snapshot': frozenset(('revision', 'interpretation', 'scope')),
    'knowledge_added': frozenset(('subject', 'content')),
    'knowledge_removed': frozenset(('subject', 'content')),
    'knowledge_newly_observed': frozenset(('subject', 'content')),
    'knowledge_no_longer_observed': frozenset(('subject', 'content')),
    'knowledge_unchanged': frozenset(('subject', 'target')),
    'knowledge_comparison_open': frozenset(('subject', 'target')),
}

# Computation already has native typed operators. Expose the same contract to
# construction/diagnostics rather than treating their goals as unknown facts.
from .computation import BINARY_OPERATIONS
BUILTIN_ROLES.update({'compute:'+op:frozenset(('left','right')) for op in BINARY_OPERATIONS})


def operator_shape(world, node):
    """Describe a registered operator's role shape without grounding its roles."""
    if not isinstance(node, Atom):
        return {'known': False, 'valid': False, 'family': None,
                'reason': 'undefined_native_contract'}
    from .transitions import role_shape
    from .relational import contract
    from .cognition import contract_shape
    roles = dict(node.roles)
    frame = world.seed['frames'].get(node.predicate)
    if frame and frame.get('derived_expression'):
        # A lexical carrier supplies grammar only. Its validated composition
        # must be instantiated before it can become a native claim or query.
        return {'known': True, 'valid': False, 'family': 'composition',
                'reason': 'grounding_expression_requires_instantiation'}
    relation = contract(world, node)
    cognitive = contract_shape(node)
    if cognitive is not None:
        family, valid = 'cognition', cognitive
    elif frame:
        family, valid = 'frame', role_shape(frame, roles)
    elif relation:
        family, valid = 'relation', set(roles) == set(relation['roles'])
    elif node.predicate in BUILTIN_ROLES:
        family, valid = 'builtin', set(roles) == BUILTIN_ROLES[node.predicate]
    else:
        return {'known': False, 'valid': False, 'family': None,
                'reason': 'undefined_native_contract'}
    return {'known': True, 'valid': bool(valid), 'family': family,
            'reason': None if valid else family + '_role_shape'}


def builtin_literal_problem(node):
    """Literal prerequisites for existing builtins, not grounding evidence.

    The count constructor and count_evidence computation use nonnegative exact
    integers without physical units. A query may leave the number open, but an
    arbitrary participant variable cannot masquerade as a numeric count.
    """
    from .cognition import literal_problem
    problem = literal_problem(node)
    if problem is not None:
        return problem
    if isinstance(node,Atom) and node.predicate=='state_delta':
        fields=dict(node.roles)
        from .model import Ref
        if (set(fields)!={'subject','dimension','value'}
                or not isinstance(fields['subject'],(Ref,Var))
                or not isinstance(fields['dimension'],str) or not fields['dimension']):
            return 'state_delta_role_shape'
        value=fields['value']
        valid=isinstance(value,Number) or isinstance(value,Var) and value.sort in {'quantity','number','value','any'}
        return None if valid else 'state_delta_quantity_type'
    if isinstance(node,Atom) and node.predicate=='quotation':
        fields=dict(node.roles);content=fields.get('content')
        valid=(set(fields)=={'content'} and (isinstance(content,(Atom,Form))
               or isinstance(content,Var) and content.sort in {'meaning','proposition'}))
        return None if valid else 'quotation_requires_meaning_content'
    if not isinstance(node, Atom) or node.predicate != 'count':
        return None
    value = dict(node.roles).get('count')
    if isinstance(value, Var):
        valid = value.sort in {'number', 'quantity', 'any'}
    else:
        valid = (isinstance(value, Number) and not value.unit
                 and value.value.denominator == 1 and value.value >= 0)
    return None if valid else 'count_requires_nonnegative_dimensionless_integer'
