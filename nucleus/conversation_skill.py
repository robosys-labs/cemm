"""Optional conversational presentation and situated self-report skill.

Social conventions and the running application's capabilities are explicit
adapter knowledge, not synthetic nucleus answers. All assertions, property
questions, designations and teaching remain native source operations.
"""
from __future__ import annotations

import re
from .language import Grounder
from .model import Atom, Form, Ref, Var, Number, decode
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


def historical_report_reply(answer):
    """Keep an earlier self-report distinct from recorded runtime acquisition."""
    status=answer.get('native_status',answer.get('status'))
    if status=='supported':
        return 'The conversation supports that as a report about my earlier knowledge or learning. Actual learning changes can be inspected separately.'
    if status=='denied':
        return 'The retained sources dispute that report about my earlier knowledge or learning.'
    if status=='conflict':
        return 'The retained sources disagree about my earlier knowledge or learning.'
    return 'I have not established that earlier report from the sources available here.'


def reference_reply(answer):
    """Present evidence-backed identity uncertainty for any native query."""
    issue = answer['reference_issues'][0]
    if issue.get('state') == 'conflicted':
        return 'The sources give conflicting descriptions of this concept. Which description should be corrected?'
    reference = decode(issue['reference'])
    label = reference.name
    kinds = [decode(row['kind']).name for row in issue.get('classification_candidates', ())]
    common = [decode(value).name for value in issue.get('common_types', ())]
    text = ('The sources describe ' + label + ' as ' + ' and '.join(kinds[:4]) + '. ') if kinds else ''
    useful = [name for name in common if name != 'entity']
    if useful:
        text += 'Both descriptions support: ' + ', '.join(useful[:4]) + '. '
    return text + issue['question']


def missing_answer_text(answer, question):
    if answer.get('reference_issues'):
        return answer['reference_issues'][0]['question']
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
    definitions = [row for row in result.get('definition_view', {}).get('accepted', {}).values()
                   if row.get('external_source', {}).get('document') == source_id
                   and isinstance(row.get('surface'), str) and isinstance(row.get('known'), str)]
    if definitions:
        meanings = '; '.join('“' + row['surface'] + '” means “' + row['known'] + '”'
                             for row in definitions)
        return 'I’ve learned that ' + meanings + ' in this conversation.'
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



def cognitive_reply(answer, seed, _depth=0):
    """Present native introspection receipts without deciding what is known.

    The evaluator owns evidence, polarity, uncertainty and search bounds. This
    adapter only names the resulting native meanings; its text is never taught
    back to the knowledge state.
    """
    receipt = answer.get('cognition')
    if not isinstance(receipt, dict):
        return None
    labels = answer.get('render_labels', {})
    if receipt.get('operation') in {'and', 'or'} and _depth < 8:
        parts = [cognitive_reply({**operand, 'render_labels': labels}, seed, _depth+1)
                 for operand in receipt.get('operands', ())]
        if parts and all(part is not None for part in parts):
            return '\n'.join(parts)
    def term(value, depth=0):
        if depth > 5:
            return 'the nested meaning'
        if isinstance(value, Ref):
            if value.sort == 'kind':
                return value.name
            return labels.get(value.name, value.name if ':' not in value.name else 'the referenced participant')
        if isinstance(value, Var):
            return 'the requested information'
        if isinstance(value, Number):
            return str(value.value) + (' ' + value.unit if value.unit else '')
        if isinstance(value, str):
            return value
        if isinstance(value, Form):
            if value.op == 'not':
                return 'it is not the case that ' + term(value.args[0], depth+1)
            join = {'and': ' and ', 'or': ' or '}.get(value.op)
            if join:
                return join.join(term(child, depth+1) for child in value.args)
            return value.op + ' (' + '; '.join(term(child, depth+1) for child in value.args) + ')'
        if not isinstance(value, Atom):
            return 'the requested information'
        roles = dict(value.roles)
        render = lambda field: term(roles[field], depth+1)
        if value.predicate == 'isa' and set(roles) == {'subject', 'kind'}:
            classification = (' is a kind of ' if isinstance(roles['subject'], Ref)
                              and roles['subject'].sort == 'kind' else
                              ' is an ' if render('kind')[:1].casefold() in 'aeiou' else ' is a ')
            return render('subject') + classification + render('kind')
        if value.predicate == 'state' and set(roles) == {'subject', 'dimension', 'value'}:
            words = [word for word, spec in seed.get('properties', {}).items()
                     if spec[0] == roles['dimension'] and decode(spec[1]) == roles['value']]
            if words:
                return render('subject') + ' is ' + words[0]
            return render('subject') + ' has ' + str(roles['dimension']) + ' ' + render('value')
        if value.predicate == 'designation' and set(roles) == {'subject', 'label'}:
            return render('subject') + ' is called ' + render('label')
        if value.predicate in {'has', 'in'} and set(roles) == {'subject', 'object'}:
            return render('subject') + (' has ' if value.predicate == 'has' else ' is in ') + render('object')
        if value.predicate in {'know', 'know_that'}:
            target = 'content' if 'content' in roles else 'object'
            return render('subject') + ' knows ' + render(target)
        spec = seed.get('frames', {}).get(value.predicate, {})
        if 'subject' in roles and set(roles) == {'subject', 'object'} and spec:
            forms = spec.get('forms', ())
            verb = forms[1] if len(forms) > 1 else value.predicate
            return render('subject') + ' ' + verb + ' ' + render('object')
        return value.predicate.replace('_', ' ') + ' (' + ', '.join(
            role + ': ' + term(operand, depth+1) for role, operand in value.roles) + ')'
    target = decode(receipt.get('target'))
    state = receipt.get('state')
    label = term(target) if target is not None else 'that topic'
    if receipt.get('reason') == 'native_epistemic_assessment_not_implemented':
        return 'I have not assessed my understanding of ' + label + '. Ask me something specific about it so we can check.'
    native = receipt.get('native_contract')
    if isinstance(native, dict) and state == 'known':
        mode = native.get('mode')
        if native.get('family') == 'cognition':
            action = ('inspect the available knowledge' if mode == 'inspect'
                      else 'acquire knowledge from supplied evidence')
            text = 'I have a native ' + str(native.get('operation', label)) + ' operation to ' + action + '.'
        else:
            description = {'describe_state':'a descriptive state', 'model_state':'a modeled state relation',
                           'model_event':'a modeled action', 'describe':'a descriptive relation',
                           'evaluate':'a computation'}.get(mode, 'a semantic operation')
            text = 'I have a native model of ' + str(native.get('operation', label)) + ' as ' + description + '.'
            roles = native.get('role_types', {})
            if roles:
                text += ' Its roles are ' + ', '.join(role + ': ' + domain for role, domain in roles.items()) + '.'
            effects = native.get('specification', {}).get('effects', ())
            if effects:
                text += ' The contract describes ' + str(len(effects)) + ' modeled state change' + ('s' if len(effects)!=1 else '') + '.'
        if native.get('accepts_open_target'):
            text += ' It can work with unfamiliar topics.'
        return text
    if receipt.get('mode') == 'acquire':
        if state == 'rejected':
            return 'I could not apply that correction. Which statement should I correct?'
        if state == 'needs_evidence':
            return 'I am ready to learn about ' + label + '. Tell me something about it, or give me text to read.'
        if state == 'acquired':
            return 'I have integrated new information about ' + label + ' from the supplied evidence.'
        if state == 'unchanged':
            return 'I retained the supplied evidence, but it did not add new knowledge about ' + label + '.'
        return 'I understood part of the supplied evidence about ' + label + ', but some meanings are still unresolved.'
    if state == 'available':
        if receipt.get('capability') == 'acquire':
            return 'Yes. I can learn about ' + label + ' from explanations and text you provide.'
        if receipt.get('capability') == 'inspect':
            return 'Yes. I can inspect the knowledge available about ' + label + '.'
    if receipt.get('operation') == 'know_that':
        content_status = receipt.get('content_status')
        if state in {'known', 'partial'} and content_status == 'supported':
            return 'I have support for that claim in the knowledge available here.'
        if content_status == 'denied':
            return 'I have evidence against that claim in the knowledge available here.'
        if content_status == 'conflict' or state == 'conflicted':
            return 'I have conflicting evidence about that claim.'
        return 'I have not established that claim from the knowledge available here.'
    if receipt.get('reason') == 'cognitive_target_ambiguous':
        return 'I found more than one possible meaning for ' + label + '. Which one do you mean?'
    direct_types = set()
    for row in receipt.get('facts', ()):
        meaning = decode(row.get('meaning'))
        if (isinstance(meaning, Atom) and meaning.predicate == 'isa'
                and any(part.get('rule') == 'asserted' for part in row.get('projection', {}).values())):
            direct_types.add(dict(meaning.roles).get('subject'))
    facts = []
    for row in receipt.get('facts', ()):
        if row.get('status') not in {'supported', 'preferred_supported'}:
            continue
        if any(part.get('rule') == 'unresolved_identity_candidate' for part in row.get('projection', {}).values()):
            continue
        meaning = decode(row.get('meaning'))
        if (isinstance(meaning, Atom) and meaning.predicate == 'isa'
                and dict(meaning.roles).get('subject') in direct_types
                and row.get('projection') and all(part.get('rule') == 'taxonomy_transitivity'
                                                for part in row['projection'].values())):
            continue
        if meaning is not None:
            text = term(meaning)
            if text not in facts:
                facts.append(text)
    if state == 'conflicted':
        return 'I have conflicting information about ' + label + '. You can inspect or correct its sources.'
    issues = receipt.get('reference_issues', ())
    if issues:
        issue = issues[0]
        candidates = [term(decode(row['meaning'])) for row in issue.get('classification_candidates', ())]
        text = ('What remains supported here: ' + '; '.join(facts[:4]) + '. ') if facts else ''
        if candidates:
            text += 'The sources give these competing descriptions: ' + '; '.join(candidates[:4]) + '. '
        return text + issue['question']
    if facts:
        text = 'What I know here: ' + '; '.join(facts[:6]) + '.'
        if len(facts) > 6 or not receipt.get('search_complete', True):
            text += ' This is a bounded summary of the available information.'
        if receipt.get('open_dependencies'):
            text += ' Some related meanings are still unresolved.'
        return text
    if state == 'unfamiliar':
        return 'I do not have substantive knowledge about ' + label + ' here yet. You can explain it to me.'
    if state == 'partial':
        return 'I have encountered ' + label + ', but its meaning is still incomplete.'
    return 'I have not finished resolving what I know about ' + label + '.'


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
