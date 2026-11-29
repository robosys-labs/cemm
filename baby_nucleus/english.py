"""A small English adapter. Unconsumed words keep the whole input open."""
import re

from .model import Advice, Clarification, Definition, Frame, Goal, Mention, Naming, Observation, Unparsed
from .quantities_en import _item as quantity_item


_WORD = re.compile(r"[^\W\d_]+(?:[-'][^\W\d_]+)*")
_INSTRUCTION = re.compile(
    rf"if\s+an?\s+({_WORD.pattern})\s+is\s+({_WORD.pattern})\s*,\s*({_WORD.pattern})\s+it[.!]?",
    re.IGNORECASE,
)
_PRONOUN = {'i', 'me', 'we', 'us', 'you', 'it', 'he', 'him', 'she', 'her', 'they', 'them'}
_DETERMINERS = {'a', 'an', 'the', 'my', 'your'}
_BE = {'am', 'is', 'are'}
_DO = {'do', 'does'}
_MODAL = {'may', 'might', 'can', 'could'}
_MARKERS = {'through': 'route', 'to': 'goal', 'from': 'origin'}
_BLOCKED = {'if', 'unless', 'while', 'because', 'then', 'or', 'and', 'never', 'only',
            'which', 'who', 'that', 'but', 'before', 'after', 'whether', 'without'}
_FUNCTION = _PRONOUN | _DETERMINERS | _BE | _DO | _MODAL | set(_MARKERS) | _BLOCKED | {
    'not', 'no', 'was', 'were', 'did', 'will', 'would', 'must', 'should', 'shall', 'had',
    'has', 'have', 'be', 'being', 'been', 'means', 'mean', 'meant', 'called', 'with', 'in', 'at', 'for',
    'by', 'of', 'on', 'as', 'about', 'this', 'these', 'those', 'some', 'every', 'any', 'all'}
_VALUES = {'offline', 'online', 'on', 'off', 'ready', 'active', 'inactive', 'open', 'closed',
           'broken', 'working', 'connected', 'disconnected', 'available', 'unavailable'}
_EXPAND = {"i'm": ('I', 'am'), "you're": ('you', 'are'), "it's": ('it', 'is'),
           "isn't": ('is', 'not'), "aren't": ('are', 'not'), "don't": ('do', 'not'),
           "doesn't": ('does', 'not'), "can't": ('can', 'not'), 'cannot': ('can', 'not')}


def _tokens(text):
    body = text.strip().replace('’', "'")
    if body.endswith(('.', '!', '?')):
        body = body[:-1].rstrip()
    words = body.split()
    if not 1 <= len(words) <= 32 or any(not _WORD.fullmatch(w) for w in words):
        return ()
    return tuple(part for word in words for part in _EXPAND.get(word.casefold(), (word,)))


def _base(word, context, *, bare=False):
    surface = word.casefold()
    if surface in _FUNCTION or not surface.isalpha():
        return None
    anchored = context.anchor(surface)
    if anchored:
        return anchored
    if bare or context.known(surface):
        return surface
    if surface.endswith('ies') and len(surface) > 3:
        return surface[:-3] + 'y'
    if surface.endswith(('ches', 'shes', 'sses', 'xes', 'zes', 'oes')):
        return surface[:-2]
    if surface.endswith('s') and not surface.endswith(('ss', 'us', 'is')):
        return surface[:-1]
    if surface.endswith(('ed', 'ing')):
        return None
    return surface


def _referent(context, pronoun):
    choices = tuple(context.referents(pronoun))
    return choices[0] if len(choices) == 1 else None


def _nominal(words, context, *, subject=False):
    """Read one nominal and return its possibilities, length and possessive owner."""
    if not words:
        return (), 0, None
    first = words[0].casefold()
    if first in _PRONOUN:
        if first not in {'i', 'me', 'you', 'it'}:
            return (), 0, None
        ref = _referent(context, first)
        return ((ref,) if ref is not None else ()), 1, None
    det = first if first in _DETERMINERS else None
    i = 1 if det else 0
    if i >= len(words):
        return (), 0, None
    word = words[i]
    label = word.casefold()
    if label in _FUNCTION or "'" in label:
        return (), 0, None
    if det in {'my', 'your'}:
        owner = _referent(context, 'i' if det == 'my' else 'you')
        if owner is None:
            return (), 0, None
        return (Mention(owner.label + '/' + label, kind=label),), i + 1, owner
    if det in {'a', 'an'}:
        reads = ('entity', 'kind')
        if subject:
            return (Mention(label, ('entity',), 'fresh'), Mention(label, ('kind',))), i + 1, None
    elif det == 'the':
        reads = ('entity',)
    else:
        reads = tuple(context.readings(label))
        if word[:1].isupper() and reads != ('kind',):
            reads = ('entity',)
    return (Mention(label, reads),), i + 1, None


def _clause(words, context, *, base_licensed=False):
    subjects, i, owner = _nominal(words, context, subject=True)
    if not subjects or i == len(words):
        return None
    tail = words[i:]
    head = tail[0].casefold()
    scope = 'asserted'
    if head in _DO:
        if len(tail) < 3 or tail[1].casefold() != 'not':
            return None
        scope, tail = 'negated', tail[2:]
    elif head in _MODAL:
        if len(tail) < 2 or tail[1].casefold() == 'not':
            return None
        scope, tail = 'possible', tail[1:]
    head = tail[0].casefold()
    arguments = []
    if head in _BE or (head == 'be' and scope == 'possible'):
        if len(tail) == 3 and tail[1].casefold() == 'not' and scope == 'asserted':
            scope, tail = 'negated', (tail[0], tail[2])
        if len(tail) != 2:
            return None
        value = tail[1].casefold()
        if value not in _VALUES and (value in _FUNCTION or tail[1][:1].isupper()):
            return None
        predicate = 'state'
        arguments.append(('value', Mention(value, ('value',) if value in _VALUES else ('open_value',))))
    else:
        base_licensed = base_licensed or scope in {'possible', 'negated'}
        predicate = _base(tail[0], context, bare=base_licensed)
        if predicate is None or (predicate == head and not base_licensed and not context.known(head)):
            return None
        j = 1
        while j < len(tail):
            marker = tail[j].casefold()
            role = _MARKERS.get(marker, 'object')
            if role == 'object' and j != 1 or any(r == role for r, _ in arguments):
                return None
            if marker in _MARKERS:
                j += 1
            operands, size, _ = _nominal(tail[j:], context)
            if len(operands) != 1:
                return None
            arguments.append((role, operands[0]))
            j += size
    frames = tuple(Frame(predicate, (('subject', s), *arguments), scope) for s in subjects)
    ownership = None
    if owner is not None and scope == 'asserted':
        ownership = Frame('owns', (('subject', owner), ('object', subjects[0])))
    return frames, ownership


def _question(words, context):
    low = tuple(w.casefold() for w in words)
    project = None
    if low[:2] == ('through', 'what'):
        project, words, low = 'route', words[2:], low[2:]
    elif low[:1] == ('where',):
        project, words, low = 'goal', words[1:], low[1:]
    elif low[:1] == ('what',):
        project, words, low = 'object', words[1:], low[1:]
    if not low or low[0] not in _BE | _DO:
        return None
    if low[0] in _BE and project is not None:
        return None
    _, n, _ = _nominal(words[1:], context, subject=True)
    if not n:
        return None
    subject, rest = words[1:1+n], words[1+n:]
    if low[0] in _BE:
        rest = (words[0], *rest)
    elif rest[:1] and rest[0].casefold() == 'not':
        rest = (words[0], *rest)
    parsed = _clause((*subject, *rest), context, base_licensed=low[0] in _DO)
    if parsed is None:
        return None
    frames, _ = parsed
    if len(frames) != 1 or project in dict(frames[0].roles):
        return None
    return frames[0], project


def question(text: str, context) -> Goal | None:
    words = _tokens(text)
    low = tuple(word.casefold() for word in words)
    if not low or set(low) & _BLOCKED:
        return None
    if low[:5] == ('what', 'should', 'i', 'do', 'about'):
        subjects, size, _ = _nominal(words[5:], context, subject=True)
        if len(subjects) == 1 and size == len(words) - 5:
            return Goal('advice', (('subject', subjects[0].label),))
        return None
    if len(low) == 3 and low[:2] == ('what', 'is') and low[2] not in _FUNCTION:
        return Goal('meaning', (('word', low[2]),))
    if len(low) >= 6 and low[:2] == ('how', 'many') and low[3] in _DO and low[-1] == 'have':
        item = quantity_item(low[2])
        owners, size, _ = _nominal(words[4:-1], context, subject=True)
        if item is not None and len(owners) == 1 and size == len(words) - 5:
            return Goal('balance', (('owner', owners[0].label), ('item', item.label)))
        return None
    result = _question(words, context)
    if result is None:
        return None
    frame, project = result
    return Goal(frame.predicate, tuple((key, val.label) for key, val in frame.roles), project, frame.scope)


def decode(text: str, context) -> tuple[object, ...]:
    instruction = _INSTRUCTION.fullmatch(text.strip())
    if instruction:
        kind, state, verb = (word.casefold() for word in instruction.groups())
        base = _base(verb, context)
        if (kind not in _FUNCTION and (state not in _FUNCTION or state in _VALUES)
                and base == verb and "'" not in kind + state):
            return (Advice(kind, state, verb),)
        return (Unparsed(text),)
    words = _tokens(text)
    low = tuple(w.casefold() for w in words)
    open_input = (Unparsed(text),)
    if not words or set(low) & _BLOCKED:
        return open_input
    if text.rstrip().endswith('?'):
        parsed = _question(words, context)
        if parsed is None or parsed[1] is not None or parsed[0].scope != 'asserted':
            return open_input
        frame = parsed[0]
        return (Observation((Frame(frame.predicate, frame.roles, 'question'),)),)
    if len(low) == 6 and low[:2] == ('i', 'meant') and low[2] not in _FUNCTION:
        reading = {('as', 'a', 'kind'): 'kind', ('as', 'an', 'individual'): 'entity'}.get(low[3:])
        if reading:
            return (Clarification(low[2], reading),)
    if 'means' in low:
        if len(low) == 5 and low[0] == 'to' and low[2:4] == ('means', 'to'):
            word, target = _base(low[1], context, bare=True), _base(low[4], context, bare=True)
        elif len(low) == 3 and low[1] == 'means':
            word, target = _base(low[0], context), _base(low[2], context)
        else:
            return open_input
        return (Definition(word, target),) if word and target else open_input
    name = low[1:] if low[0] in {'the', 'this'} else low
    if (len(name) == 4 and name[0] in {'process', 'action', 'interaction', 'event'}
            and name[1:3] == ('is', 'called') and name[3] not in _FUNCTION):
        return (Naming(name[3]),)
    parsed = _clause(words, context)
    if parsed is None:
        return open_input
    alternatives, owner = parsed
    items = (Observation(alternatives),)
    return (Observation((owner,)), *items) if owner is not None else items
