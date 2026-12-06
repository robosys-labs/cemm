"""Source-defined actions with one participant and fixed native arguments."""

from .grounding import constraints
from .model import Atom, Form, Ref, Var, decode, encode
from .transitions import state_literals
from .world import Gap


SUBJECT = Var('@defined_subject', 'any')


def bind_subject(node, subject):
    """The admitted templates contain no quantifiers or secondary variables."""
    if node == SUBJECT:
        return subject
    if isinstance(node, Atom):
        return Atom(node.predicate, tuple((role, bind_subject(value, subject)) for role, value in node.roles))
    if isinstance(node, Form):
        return Form(node.op, tuple(bind_subject(value, subject) for value in node.args))
    return node


def source_template(world, phrase, action):
    """Decode with a variable controller, then replay against the source reading.

    Only a declared category role or a state condition on that controller
    can be closed this way. An instance-valued noun still needs a witness.
    """
    from .language import Grounder
    from .external_learning import _source_context
    view = _source_context(world)
    # The following predicate receives its controller explicitly. An embedded
    # addressee or private episode referent cannot supply a fixed argument.
    view.instructional_scope = False
    view.descriptive_scope = True
    g = Grounder(view)
    words = g.tokens(phrase)
    markers = world.seed.get('nominal_reference_markers', {})
    if any(markers.get(w.casefold()) in {'definite','pointing'} for w in words):
        return None
    try:
        template = g.pred(SUBJECT, words, phrase, scoped=True)
    except Gap:
        return None
    if (not isinstance(template, Atom) or template.predicate != action.predicate
            or view.entities or view.events or view.history):
        return None
    spec = world.seed['frames'][action.predicate]
    roles = dict(template.roles)
    if roles.pop('subject', None) != SUBJECT or not roles:
        return None
    for key, value in roles.items():
        if key in spec.get('category_roles', ()) and isinstance(value, Ref) and value.sort == 'kind':
            continue
        if (spec.get('state_complement') == ['subject', key]
                and state_literals(value, SUBJECT)):
            continue
        return None
    if bind_subject(template, Ref('person','kind')) != action:
        return None
    return {'frame':action.predicate, 'roles':{}, 'bound_meaning':encode(template)}


def use_template(world, surface, template, subject, tail):
    if tail:
        raise Gap('defined_action_arguments_already_bound', {'surface':surface, 'unconsumed':' '.join(tail)})
    node = bind_subject(decode(template), subject)
    world.check_frame(node)
    if not constraints(world, node):
        raise Gap('incompatible_roles')
    return node
