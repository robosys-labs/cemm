"""Language constructions for native cognitive operations.

A topic is an address in the meaning graph, including an as-yet empty address.
Constructing it supplies neither an entity witness nor evidence of knowledge.
The evaluator, rather than this adapter, determines what the agent knows.
"""
from .model import Atom, Form, Ref, Var, atom
from .world import Gap


TOPIC_OPERATIONS = frozenset(('know', 'learn'))
CONTENT_OPERATIONS = frozenset(('can_answer', 'sense_state'))


def topic(g, words, text, *, query=True):
    """Reconcile a topic before admitting a new, nonasserting concept handle."""
    if not words:
        raise Gap('cognitive_target_missing')
    if len(words) == 1 and str(words[0]).startswith('\0'):
        return Var(str(words[0])[1:], 'any')
    from .language import ARTICLE, AUX, BE, HAVE, PRONOUN, FUNCTION_WORDS
    low = [word.lower() for word in words]
    from .grounding_contracts import expression_contract
    label = ' '.join(low)
    expression = expression_contract(g.w.seed, label)
    # A known action used as the target denotes its actual operation contract.
    # Reconcile concrete session identities and established concepts first;
    # a matching spelling must not capture an independently named individual.
    if (expression is not None or len(words) == 1 and low[0] in g.w.forms) and not g.w.candidates(label):
        from .concepts import attestation
        concept = Ref(label, 'kind')
        if label not in g.w.seed['kinds'] and not attestation(g.w, concept):
            dependency = g.w.learned_forms.get(label)
            if dependency and dependency not in g.w.interpretation_refs:
                g.w.interpretation_refs.append(dependency)
            if expression is not None:
                g.w.interpretation_refs.extend(dep for dep in expression.get('dependencies', ())
                                               if dep not in g.w.interpretation_refs)
                return Ref(expression['id'], 'operation')
            return Ref(g.w.forms[low[0]], 'operation')
    # Exact references and structured nominals retain the existing ownership
    # rules. Query construction cannot introduce a real individual.
    trial = g.w.fork()
    try:
        value = type(g)(trial).np(words, text, query=True, concept=True,
                                  allow_new=False, allow_label=False)
        if set(trial.entities) != set(g.w.entities):
            raise Gap('cognitive_target_witness')
    except Gap as exc:
        from .grounding import blocking_gap
        if blocking_gap(exc):
            raise
        # The target slot owns this bounded nominal span. An open label may
        # name a new topic, but cannot swallow a clause, connective or pronoun.
        bare = words[1:] if low[0] in ARTICLE else words
        lowers = [word.lower() for word in bare]
        reserved = (FUNCTION_WORDS | BE | HAVE | AUX | PRONOUN |
                    set(g.w.seed['modal_forms']) | {'not', 'never', 'now', 'yet'} |
                    (set(g.w.forms) - set(g.w.seed['kinds'])))
        if (not 1 <= len(bare) <= 6 or any(word in reserved for word in lowers)
                or not all(word.replace('-', '').isalpha() for word in lowers)
                or low[0] in {'my', 'your', 'his', 'her', 'its', 'our', 'their'}):
            raise exc
        trial = g.w.fork()
        label = type(g)(trial).kind(words, allow_label=True)
        value = Ref(label, 'kind')
    if isinstance(value, Ref) and value.sort == 'kind':
        from .concepts import attestation
        if (value.name not in g.w.seed['kinds'] and value not in g.w.kind_edges()
                and not attestation(g.w, value)):
            # The surface identifies a learning/introspection target, not an
            # asserted category. A future snapshot can reconcile this address
            # with a concept or named entity learned from ordinary reading.
            value = Ref(value.name, 'topic')
    # Reconciliation is observational: keep dependency receipts, not a
    # speculative nominal's mutable discourse or temporary entity state.
    g.w.interpretation_refs.extend(
        ref for ref in trial.interpretation_refs if ref not in g.w.interpretation_refs)
    return value


def proposition(g, words, text):
    """Construct an owned proposition without asserting its contents."""
    if not words:
        raise Gap('cognitive_proposition_missing')
    formal = getattr(g.w, 'expression_content', None)
    if ([str(word).casefold() for word in words] == ['it']
            and isinstance(formal, Var) and formal.sort in {'meaning', 'proposition'}):
        # A disposable definition compiler introduces this typed formal.
        # Ordinary pronouns continue through the owned reference resolver.
        return formal
    from .composition import compose
    failure = None
    # Query construction owns references strictly. The source composer also
    # supplies conjunction and temporal clause grammar; use it only inside
    # the same witness-free, nonasserting proposition transaction.
    for query in (True, False):
        trial = g.w.fork()
        trial.descriptive_scope = True
        trial.inquiry_scope = True
        gg = type(g)(trial)
        try:
            node, completed = (compose(gg, words, text, query=query)
                               or gg.clause(words, text, query))
            if set(trial.entities) != set(g.w.entities):
                raise Gap('cognitive_proposition_witness')
            break
        except Gap as exc:
            from .grounding import blocking_gap
            if blocking_gap(exc):
                raise
            failure = exc
    else:
        raise failure
    g.w.interpretation_refs.extend(
        ref for ref in trial.interpretation_refs if ref not in g.w.interpretation_refs)
    return Form('past', (node,)) if completed else node


def predicate(g, subject, head, tail, text, *, query=False):
    """The verb's native binding selects a topic or proposition operation."""
    operation = g.w.forms.get(head)
    if operation not in TOPIC_OPERATIONS | CONTENT_OPERATIONS:
        return None
    if not tail:
        raise Gap('cognitive_target_missing')
    low = [word.lower() for word in tail]
    # Present deictic time inspects the selected current snapshot. Past forms
    # remain explicit semantic scopes and never inspect current memory.
    if query and low[-1:] == ['now']:
        tail = tail[:-1]
        low = low[:-1]
    if operation in CONTENT_OPERATIONS:
        body=tail[1:] if low[:1] in (['that'],['whether']) else tail
        node=atom(operation,subject=subject,content=proposition(g,body,text))
    elif low[:1] == ['that']:
        if operation != 'know':
            raise Gap('cognitive_proposition_operation_unavailable')
        node = atom('know_that', subject=subject,
                    content=proposition(g, tail[1:], text))
    else:
        body = tail[1:] if low[:1] == ['about'] else tail
        node = atom(operation, subject=subject, object=topic(g, body, text))
    g.w.check_frame(node)
    if head in g.w.learned_forms:
        g.w.interpretation_refs.append(g.w.learned_forms[head])
    if operation in ({'know'} | CONTENT_OPERATIONS) and (head in g.w.seed['completed_forms']
                                or query and getattr(g.w, 'past_query', False)):
        return Form('past', (node,))
    return node


def question(g, words, text):
    """Select contents of knowledge, preserving the ordinary agent resolver."""
    low = [word.lower() for word in words]
    if low[:1]==['can']:
        # This construction supplies an explicit task, unlike broad modal
        # capability over a topic. The ordinary question compiler still owns
        # the inner sentence, including its WH variables and reference domain.
        positions=[index for index in range(2,len(words)) if low[index]=='answer']
        choices=[]
        for index in positions:
            body=words[index+1:]
            if body and body[0].lower() in {'whether','if'}:body=body[1:]
            if not body:continue
            trial=g.w.fork();trial.descriptive_scope=True;trial.inquiry_scope=True
            gg=type(g)(trial)
            try:
                subject=gg.np(words[1:index],text,query=True,allow_new=False)
                content,completed=gg._decode_words(body,text,True)
                if set(trial.entities)!=set(g.w.entities):raise Gap('cognitive_proposition_witness')
                if completed:content=Form('past',(content,))
                node=atom('can_answer',subject=subject,content=content)
                trial.check_frame(node);choices.append((node,trial))
            except Gap:
                continue
        if choices:
            if len({node for node,_ in choices})!=1:raise Gap('cognitive_question_ambiguous')
            node,trial=choices[0]
            g.w.interpretation_refs.extend(ref for ref in trial.interpretation_refs
                                          if ref not in g.w.interpretation_refs)
            return node,False
    if len(low) < 4 or low[0] != 'what' or low[1] not in {'do', 'does', 'did'}:
        return None
    choices = []
    for index in range(3, len(words)):
        surface = low[index]
        lexical = None
        if surface not in g.w.forms:
            from .lexical_reconciliation import select_form
            lexical = select_form(g.w, surface, category='action', record=False)
            if lexical is not None:
                surface = lexical['target']
        if g.w.forms.get(surface) != 'know':
            continue
        from .grounding_contracts import expression_contract
        if expression_contract(g.w.seed, surface) is not None:
            # A composition is not an alias for the carrier frame. Turning
            # it directly into a primitive selector would lose its operands
            # or conditions; unsupported selector lifting stays unresolved.
            continue
        tail = words[index + 1:]
        if tail and tail[-1].lower() == 'now':
            tail = tail[:-1]
        if tail and tail[0].lower() != 'about':
            continue
        trial = g.w.fork()
        gg = type(g)(trial)
        try:
            subject = gg.np(words[2:index], text, query=True, allow_new=False)
            if tail:
                target = topic(gg, tail[1:], text)
                node = atom('knowledge', subject=subject, object=target,
                            content=Var('answer', 'meaning'))
            else:
                node = atom('know', subject=subject, object=Var('answer', 'any'))
            gg.w.check_frame(node)
            if surface in trial.learned_forms:
                trial.interpretation_refs.append(trial.learned_forms[surface])
            if lexical is not None:
                from .lexical_reconciliation import record_selection
                record_selection(trial, lexical)
            if low[1] == 'did':
                node = Form('past', (node,))
            choices.append((node, trial))
        except Gap:
            continue
    if not choices:
        return None
    if len({node for node, _ in choices}) != 1:
        raise Gap('cognitive_question_ambiguous')
    node, trial = choices[0]
    g.w.interpretation_refs.extend(
        ref for ref in trial.interpretation_refs if ref not in g.w.interpretation_refs)
    return node, False


def request_tokens(g, text):
    """Cheap lexical preflight for the host's explicit acquisition requests.

    These are the same polite imperative envelopes as the source reader. A
    capability question without the polite marker remains only a question.
    """
    if not isinstance(text, str) or not text.strip():
        return None
    words = g.tokens(text)
    low = [word.lower() for word in words]
    polite = False
    if low[:1] == ['please']:
        words = words[1:]
        polite = True
    elif (len(low) > 3 and low[0] in {'can', 'could', 'would', 'will'}
          and low[1:3] == ['you', 'please']):
        words = words[3:]
        polite = True
    if not words or text.rstrip().endswith('?') and not polite:
        return None
    from .cognition import OPERATIONS
    operation = OPERATIONS.get(g.w.forms.get(words[0].lower()))
    return words if operation is not None and operation.mode == 'acquire' else None


def request(g, text):
    """Construct one self-directed request in an enrolled host conversation.

    Using the existing imperative constructor keeps scope explicit and avoids
    treating the leading verb as a newly invented proper-name subject.
    """
    words = request_tokens(g, text)
    if words is None:
        return None
    enrolled = getattr(g.w, 'chat_participants', {})
    if (g.w.addressee != g.w.self_ref or g.w.self_ref not in enrolled.values()
            or g.w.speaker not in enrolled.values()):
        return None
    trial = g.w.fork()
    try:
        meaning = type(g)(trial).instruction(words, text)
    except Gap:
        return None
    if (not isinstance(meaning, Form) or meaning.op != 'request'
            or not isinstance(meaning.args[0], Atom)):
        return None
    from .cognition import OPERATIONS
    content = meaning.args[0]
    operation = OPERATIONS.get(content.predicate)
    if (operation is None or operation.mode != 'acquire'
            or dict(content.roles).get('subject') != g.w.self_ref):
        return None
    return meaning
