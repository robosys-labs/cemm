"""Small English constructions for native property and designation slots.

These are query/statement adapters, not answer providers. Values are selected
from the same native state or designation relation used by ordinary reading.
"""
from .model import Atom, Ref, Var, atom
from .world import Gap

COPULA = {'is', 'are', 'am', 'was', 'were'}
POSSESSIVE = {'my': 'I', 'your': 'you'}


def dimension(g, words):
    low = [w.casefold() for w in words]
    if low[:1] == ['the']:
        low = low[1:]
    label = ' '.join(low)
    label = g.w.seed.get('state_question_aliases', {'colour': 'color'}).get(label, label)
    spec = g.w.seed.get('dimensions', {}).get(label)
    # Numerical questions already have a computation adapter. These slots
    # deliberately cover categorical states, not numeric expression syntax.
    if spec and spec.get('type') == 'enum':
        return label, spec['sort']
    return None


def value_surface(g, words):
    """Return (dimension, sort, owner tokens) for an explicit value question.

    Do not consume questions with extra clauses or temporal modifiers. The
    caller's native nominal decoder owns the remaining subject expression.
    """
    low = [w.casefold() for w in words]
    if len(low) < 4 or low[0] != 'what':
        return None
    if low[1] in {'is', 'are', 'am'}:
        if low[2] in POSSESSIVE:
            slot = dimension(g, words[3:])
            if slot:
                return (*slot, [POSSESSIVE[low[2]]])
        if 'of' in low[2:]:
            i = low.index('of', 2)
            slot = dimension(g, words[2:i])
            if slot and i + 1 < len(words):
                return (*slot, words[i+1:])
    for i in range(2, len(words)-1):
        if low[i] not in {'is', 'are', 'am'}:
            continue
        slot = dimension(g, words[1:i])
        if slot:
            return (*slot, words[i+1:])
    return None


def value_query(g, words, text):
    surface = value_surface(g, words)
    if surface is None:
        return None
    dim, sort, body = surface
    low = [w.casefold() for w in body]
    label = ' '.join(low[1:] if low[:1] in (['the'], ['a'], ['an']) else low)
    pronoun = low in (['i'], ['you'], ['he'], ['she'], ['it'], ['we'], ['they']) or low[:1] in (['my'], ['your'])
    subject = g.np(body, text, query=True, concept=not pronoun,
                   as_kind=not pronoun and not g.w.chronological and not g.w.candidates(label),
                   allow_new=False)
    return atom('state', subject=subject, dimension=dim, value=Var('answer', sort)), False


def designation(g, words, text, query):
    """Names are labels of a participant, not possessed physical entities."""
    if not getattr(g.w, 'conversational_reading', False):
        return None
    low = [w.casefold() for w in words]
    if query:
        if len(low) == 4 and low[:2] == ['what', 'is'] and low[2] in POSSESSIVE and low[3] == 'name':
            owner = [POSSESSIVE[low[2]]]
        elif len(low) == 4 and low[0] == 'what' and low[1] in {'is','are','am'} and low[3] == 'called':
            owner = words[2:3]
        else:
            return None
        ref = g.np(owner, text, query=True, allow_new=False)
        return atom('designation', subject=ref, label=Var('answer', 'text')), False
    if len(low) >= 4 and low[0] in POSSESSIVE and low[1:3] == ['name', 'is']:
        from .reading import designation_labels
        labels, _ = designation_labels(words[3:])
        if len(labels) != 1:
            raise Gap('ambiguous_designation')
        ref = g.np([POSSESSIVE[low[0]]], text, allow_new=False)
        return atom('designation', subject=ref, label=labels[0]), False
    return None


def intention_query(g, words, text):
    """Query the owner of a reported goal, not a completed action or a duty."""
    if not getattr(g.w, 'conversational_reading', False):
        return None
    low = [w.casefold() for w in words]
    if len(low) < 4 or low[:2] not in (['what','do'], ['what','does']):
        return None
    end = len(low)-2 if low[-2:] == ['to','do'] else len(low)
    if end < 4 or low[end-1] not in g.w.seed.get('intent_forms', ()):
        return None
    owner = g.np(words[2:end-1], text, query=True, allow_new=False)
    return atom('goal', owner=owner, content=Var('answer','meaning')), False
