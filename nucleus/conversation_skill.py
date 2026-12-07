"""Optional conversational presentation and situated self-report skill.

Social conventions and the running application's capabilities are explicit
adapter knowledge, not synthetic nucleus answers. All assertions, property
questions, designations and teaching remain native source operations.
"""
from __future__ import annotations

import re
from .language import Grounder
from .model import Atom, Ref, Var, decode
from .conversation_language import value_surface
from .seed import load_seed

WH = {'what', 'who', 'where', 'when', 'why', 'how', 'which'}
AUX = {'am', 'is', 'are', 'was', 'were', 'do', 'does', 'did', 'can', 'could', 'will', 'would', 'should', 'have', 'has', 'may', 'must'}
SOCIAL = {
    'greeting': {'hi', 'hello', 'hey', 'good morning', 'good afternoon', 'good evening'},
    'thanks': {'thanks', 'thank you', 'many thanks'},
    'farewell': {'bye', 'goodbye', 'see you later', 'good night'},
}
# These phrases identify speech acts, not factual question/answer examples.
SELF_FORMS = {
    'runtime_status': {'how are you', 'how are you doing', 'how are you today', 'how do you feel', 'are you okay', 'are you ok', 'are you working', 'how is it going'},
    'identity': {'what is your name', 'what are you called', 'who are you', 'what should i call you', 'whats your name'},
    'capabilities': {'what can you do', 'what do you do', 'what are your capabilities', 'how can you help', 'what can you help me with'},
}


def normalized(text):
    text = text.casefold().replace('’', "'")
    text = re.sub(r"\b(what|who|how)'s\b", r'\1 is', text)
    return ' '.join(re.findall(r"[^\W_]+", text))


def social_intent(text):
    phrase = normalized(text)
    if phrase.endswith(' cemm'):
        candidate = phrase[:-5]
        if candidate in SOCIAL['greeting'] or candidate in SELF_FORMS['runtime_status']:
            phrase = candidate
    # Accept a greeting before a complete social question, not before a
    # substantive assertion/question that belongs to the native reader.
    for greeting in sorted(SOCIAL['greeting'], key=len, reverse=True):
        if phrase.startswith(greeting+' '):
            tail = phrase[len(greeting)+1:]
            if tail in SELF_FORMS['runtime_status']:
                return 'runtime_status'
    for act, phrases in (*SOCIAL.items(), *SELF_FORMS.items()):
        if phrase in phrases:
            return act
    return None


def is_question(text, engine):
    if text.rstrip().endswith('?'):
        return True
    words = Grounder(engine.w).tokens(text)
    return len(words) > 1 and words[0].casefold() in WH | AUX


def situated_reply(intent, name, operations):
    """Report this running interface; never report an artificial feeling."""
    if intent == 'greeting':
        return 'Hello! How are you? What would you like to talk about?', {'speech_act':'greeting'}
    if intent == 'thanks':
        return 'You’re welcome.', {'speech_act':'acknowledgement'}
    if intent == 'farewell':
        return 'Goodbye! We can continue our conversation whenever you return.', {'speech_act':'farewell'}
    if intent == 'runtime_status':
        return 'I’m running and ready to chat. How are you?', {'runtime_status':'responding', 'claims_subjective_feeling':False}
    if intent == 'identity':
        return f'My name is {name}. I’m a conversational reasoning system.', {'runtime_name':name}
    if intent == 'capabilities':
        return ('I can ' + '; '.join(operations) + '. If I don’t understand something, you can explain or correct it. I don’t know everything yet.',
                {'available_operations':list(operations)})
    raise ValueError('unknown social intent')


def teaching_reply(engine, goal, answer, raw):
    """Expand an unambiguous short reply in the exact pending native slot.

    Typed category/value replies are ordinary source sentences. No direct
    AST admission, global synonym, witness or answer cache is created.
    Return the ordinary source sentence, or None for other inputs.
    """
    if answer.get('native_status', answer.get('status')) != 'unknown':
        return None
    query = decode(answer.get('query'))
    g = Grounder(engine.w)
    words = g.tokens(raw)
    goal_words = g.tokens(goal)
    low_goal = [w.casefold() for w in goal_words]
    # First-turn name inquiry has no retained participant yet. A complete
    # declaration introduces the named speaker via the existing chat envelope.
    # Capitalized labels only; full declarations remain the general path.
    if low_goal == ['what','is','my','name'] and (query is None or isinstance(query, Atom) and query.predicate == 'designation'):
        if 1 <= len(words) <= 3 and all(re.fullmatch(r"[^\W\d_]+(?:-[^\W\d_]+)*", w) and w[0].isupper() for w in words):
            return 'My name is ' + ' '.join(words) + '.'
    if not isinstance(query, Atom):
        return None
    roles = dict(query.roles)
    if query.predicate == 'isa' and isinstance(roles.get('kind'), Var) and isinstance(roles.get('subject'), Ref) and roles['subject'].sort == 'kind':
        # A known category answer can fill a type slot. Require the same
        # explicit nominal as the native query and a registered category.
        from .world import Gap
        if low_goal[:3] not in (['what','is','a'], ['what','is','an']) or not 1 <= len(words) <= 4:
            return None
        try:
            owner = g.kind(goal_words[2:], allow_label=True)
            kind = g.kind(words)
        except Gap:
            return None
        if owner != roles['subject'].name or kind not in engine.seed['kinds']:
            return None
        # A complete clause is not a short category response.
        if any(w.casefold() in {'i','you','he','she','it','we','they','is','are','am','not','and','or'} for w in words):
            return None
        label = ' '.join([words[0].casefold(), *words[1:]]) if words[0].casefold() in {'a','an','the'} else ' '.join(words)
        if words[0].casefold() not in {'a','an','the'}:
            label = ('an ' if label[0].casefold() in 'aeiou' else 'a ') + label
        subject = ' '.join(goal_words[2:])
        return subject[:1].upper() + subject[1:] + ' is ' + label + '.'
    if query.predicate != 'state':
        return None
    if not isinstance(roles.get('value'), Var) or not isinstance(roles.get('subject'), Ref):
        return None
    surface = value_surface(g, goal_words)
    if surface is None or len(words) != 1:
        return None
    dimension, sort, owner = surface
    if roles['dimension'] != dimension or roles['value'].sort != sort:
        return None
    value = words[0].casefold()
    lexical = engine.seed.get('properties', {}).get(value)
    if not lexical or lexical[0] != dimension:
        return None
    decoded = decode(lexical[1])
    if not isinstance(decoded, Ref) or decoded.sort != sort:
        return None
    # Preserve the actual query's nominal expression, not a guessed entity.
    # Reject indefinites and anaphoric owners; they could introduce a new
    # witness or depend on focus changed by an unrelated turn.
    low = [w.casefold() for w in owner]
    if low[:1] in (['a'], ['an']) or low in (['it'], ['he'], ['she'], ['they'], ['we']):
        return None
    if any(not re.fullmatch(r"[^\W\d_]+(?:-[^\W\d_]+)*", w) for w in owner):
        return None
    subject = ' '.join(owner)
    verb = 'am' if low == ['i'] else 'are' if low == ['you'] else 'is'
    return f'{subject[:1].upper()}{subject[1:]} {verb} {value}.'


def missing_answer_text(answer, question):
    if normalized(question) == 'what is my name':
        return 'I don’t know your name yet. What should I call you?'
    if answer.get('query_gap'):
        return 'I don’t understand that question yet. Could you say it another way, or explain the words I’m missing?'
    query = decode(answer.get('query'))
    if isinstance(query, Atom):
        roles = dict(query.roles)
        if query.predicate == 'state' and isinstance(roles.get('value'), Var):
            return 'I don’t know that value yet. Can you tell me? You can give me the value or teach me in a full sentence.'
        if query.predicate == 'designation':
            return 'I don’t know that name yet. Can you tell me in a sentence?'
    return 'I don’t know the answer yet. Can you teach me something about it?'


def acknowledgement(result, source_id, speaker):
    if result.get('applied') is False:
        return 'I couldn’t apply that correction yet. Can you make it more specific?'
    if result.get('applied') is True:
        return 'Thanks for correcting me. I’ve reconsidered the affected meanings.'
    rows = [r for r in result.get('partial_sources', ()) if r.get('source', {}).get('document') == source_id]
    if not rows:
        return 'I haven’t found a clear meaning in that yet. Can you explain it another way?'
    if any(r.get('current_open', r.get('open')) for r in rows):
        return 'I understood part of that, but I still need some help.'
    reader = result.get('reader')
    if len(rows) == 1 and reader is not None:
        root = decode(rows[0].get('refined_root'))
        if isinstance(root, Atom) and root.predicate in {'state', 'designation'}:
            world = reader.inspect()['native_world']
            roles = dict(root.roles)
            entity = world.entities.get(roles.get('subject'))
            if entity is not None and entity.label == speaker.casefold() and entity.display is not None:
                if root.predicate == 'designation' and isinstance(roles.get('label'), str):
                    return f"Nice to meet you, {roles['label']}."
                if root.predicate == 'state' and isinstance(roles.get('dimension'), str):
                    # Render only a grounded state, using the same lexicon.
                    dim, value = roles['dimension'], roles.get('value')
                    options = [word for word, spec in world.seed.get('properties', {}).items()
                               if spec[0] == dim and decode(spec[1]) == value]
                    if options:
                        word = options[0]
                        return f'I understand — you’re {word}. What would you like to do?'
    return 'I’ve retained that in our conversation. You can ask me about it or teach me more.'


def render_goal(answer, seed):
    """Render simple source-backed goal contents without opaque participant IDs."""
    if answer.get('native_status') != 'supported' or not answer.get('native_complete') or not answer.get('dependency_check_complete') or answer.get('dependency_conflicts') or answer.get('goal_dependencies',{}).get('pending'):
        return None
    query = decode(answer.get('query'))
    if not isinstance(query, Atom) or query.predicate != 'goal':
        return None
    owner = dict(query.roles).get('owner')
    values = []
    for row in answer.get('bindings', ()):
        content = decode(row.get('answer'))
        if not isinstance(content, Atom):
            return None
        roles = dict(content.roles)
        if roles.get('subject') != owner:
            return None
        if set(roles) == {'subject', 'object'} and isinstance(roles['object'], Ref) and roles['object'].sort == 'kind' and (content.predicate == 'has' or content.predicate in seed.get('frames',{})):
            verb = 'have' if content.predicate == 'has' else content.predicate
            values.append(verb + ' ' + roles['object'].name)
        else:
            return None
    if not values:
        return None
    return 'From what you’ve taught me, the goal is to ' + '; or '.join(dict.fromkeys(values)) + '.'


def profile(name):
    """Small explicit chat prior, pinned by the native journal on creation.

    These state words are not universal changes to the ordinary-prose seed.
    The software participant is an agent, not a fabricated human speaker.
    No sample-world facts (including sky color) are preloaded.
    """
    seed = load_seed()
    seed['kinds']['conversational software'] = ['software', 'system', 'inanimate']
    seed['chat_participant_kinds'] = {name.casefold(): 'conversational software'}
    for word in ('hungry', 'happy', 'sad', 'tired', 'well'):
        seed['properties'].setdefault(word, [word, True])
    seed['properties'].setdefault('fine', ['well', True])
    return seed
