"""The web client records user actions. All assertions and answers belong to Sapiens."""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import RLock
import json

from cemm_sapiens import Sapiens, __version__
from cemm_sapiens.facade import segment
from cemm_sapiens.journal import Journal


class Conflict(Exception):
    """No changes were made. Refresh before issuing the command again."""


def field(body, key):
    value = body.get(key)
    if not isinstance(value, str) or not value.strip() or '\x00' in value:
        raise ValueError(f"Enter a valid {key}.")
    value.encode('utf-8')
    return value.strip()


def version(path):
    return sha256(path.read_bytes()).hexdigest() if path.exists() else 'empty'


def source_rows(mind):
    current = {r.rev for r in mind.current.records}
    return [dict(id=r.rev, source=r.source, kind=r.kind, data=r.data,
                 active=r.rev in current, shared=r.document == '*', time=r.valid)
            for r in mind.journal.records if r.kind != 'withdraw'
            and r.document in (mind.document, '*')]


def _num(value):
    return int(value) if float(value).is_integer() else value


def knowledge_snapshot(mind):
    """A display snapshot of the current native view for the chat UI.

    This is presentation only: it reads the already-built Situation
    (entities, typed state fluents, claims, quantities) and labels
    every id through the view's own labels. It never writes kernels,
    claims or journal records, and an empty story yields empty lists.
    """
    view = mind.current
    kernel = view.k
    labels = dict(getattr(view, 'labels', {}) or {})

    def label(entity_id):
        entity_id = str(entity_id)
        if entity_id in labels:
            return labels[entity_id]
        entity = kernel.entities.get(entity_id)
        if entity is not None and entity.aliases:
            return max(entity.aliases, key=entity.aliases.get)
        return entity_id

    def evidence_sources(evidence):
        seen = []
        for leaf in evidence or ():
            source = getattr(leaf, 'source', None)
            if source and source not in seen:
                seen.append(source)
        return seen

    # Current fluent per (subject, relation): the latest open interval,
    # falling back to the latest closed one.
    current_states = {}
    for state in kernel.states:
        key = (state.subject, state.relation)
        prior = current_states.get(key)
        rank = (state.end is None, state.start or 0)
        if prior is None or rank > prior[0]:
            current_states[key] = (rank, state)

    claims = list(getattr(view, 'claims', ()) or ())
    capabilities = {}
    for claim in claims:
        roles = dict(claim.roles)
        actor = roles.get('actor')
        if actor and claim.op not in ('be', 'state'):
            capabilities.setdefault(str(actor), set()).add(claim.op)

    entities = []
    for entity_id, entity in sorted(kernel.entities.items()):
        properties = {rel: [label(v) for v in sorted(values, key=lambda v: label(v))]
                      for rel, values in sorted(entity.properties.items())}
        states = []
        for (subject, relation), (_rank, state) in sorted(current_states.items()):
            if subject != entity_id:
                continue
            states.append(dict(relation=relation, value=label(state.value),
                               polarity=state.polarity,
                               mode=str(getattr(state.epistemic, 'value', state.epistemic)),
                               start=state.start, end=state.end,
                               confidence=_num(state.confidence),
                               sources=evidence_sources(state.evidence)))
        caps = sorted(capabilities.get(entity_id, ()))
        entities.append(dict(
            id=entity_id, label=label(entity_id),
            aliases=sorted(entity.aliases), types=sorted(entity.types),
            properties=properties, states=states, capabilities=caps,
            # Presentation flag: the kernel also tracks bare mention
            # artifacts (relation words, phrases); they carry no type,
            # property, state or action and the UI collapses them.
            mention_only=not (entity.types or properties or states or caps)))

    events = []
    for claim in claims:
        events.append(dict(
            id=str(getattr(claim, 'uid', '') or ''),
            op=claim.op,
            roles={role: label(value) for role, value in claim.roles
                   if role not in ('relation',)},
            sign=claim.sign, phase=claim.phase,
            missing=[str(m) for m in getattr(claim, 'missing_roles', ()) or ()],
            sources=evidence_sources(getattr(claim, 'proof', ()))))

    quantities = []
    for q in getattr(kernel, 'quantities', ()) or ():
        quantities.append(dict(
            id=str(getattr(q, 'identity', '') or ''), subject=label(q.subject),
            subject_id=str(q.subject), dimension=str(q.dimension),
            value=_num(q.value), unit=label(q.unit) if str(q.unit) in labels or str(q.unit) in kernel.entities else str(q.unit),
            exact=bool(getattr(q, 'exact', False)), start=getattr(q, 'start', None),
            confidence=_num(q.confidence)))

    claim_ops = {str(getattr(c, 'uid', '')): c.op for c in claims}
    blocked = []
    for entry in getattr(view, 'blocked', ()) or ():
        try:
            uid, reason = entry
        except (TypeError, ValueError):
            continue
        blocked.append(dict(claim=str(uid), op=claim_ops.get(str(uid), ''), reason=str(reason)))
    open_items = dict(blocked=blocked,
                      unsettled=len(getattr(view, 'unsettled', ()) or ()),
                      disputes=len(getattr(view, 'disputes', ()) or ()))
    return dict(revision=mind.revision, document=mind.document,
                entities=entities, events=events, quantities=quantities,
                open=open_items,
                counts=dict(entities=len(entities), events=len(events),
                            states=len(kernel.states), quantities=len(quantities)))


def _social_kind(mind, text):
    """Classify a purely conversational turn by curriculum tags.

    Social conventions are skill-layer behavior: they are recognized
    from this language's declared greeting/farewell/courtesy and
    wellbeing vocabulary, never from spellings in code, and they only
    ever fill a turn the native reader left unanswered.
    """
    lang = getattr(mind, 'language', None)
    if not lang:
        return None
    words = [w for chunk in lang.lexicon.chunks(text) for w in chunk
             if not w.has('comma', 'quote')]
    if not words:
        return None
    def has(*tags):
        return any(w.has(*tags) for w in words)
    if has('farewell'):
        return 'farewell'
    if has('courtesy'):
        return 'courtesy'
    if has('greeting'):
        return 'greeting'
    if has('wellbeing_cue') and has('second_person'):
        return 'wellbeing'
    if has('second_person') and has('interrogative'):
        return 'identity'
    return None

def _social_text(mind, kind):
    lang = getattr(mind, 'language', None)
    if not lang or not kind:
        return None
    return lang.lexicon.data.get('chat_skill', {}).get(kind)

def _pure_social(mind, text):
    """True when every content token is social/droppable vocabulary."""
    lang = getattr(mind, 'language', None)
    if not lang:
        return False
    words = [w for chunk in lang.lexicon.chunks(text) for w in chunk
             if not w.has('comma', 'quote')]
    return bool(words) and all(
        w.has('greeting', 'farewell', 'courtesy', 'drop', 'skip', 'discourse',
              'expletive', 'location_ref')
        for w in words)

def respond(mind, question):
    decision = mind.decide(question)
    # Preserve exactly what the engine returned at this revision. A later
    # correction or retraction does not rewrite a prior question's answer.
    trace = mind.explain(question)
    replay = None
    if decision.status in ('supported', 'contradicted', 'assumed', 'disputed'):
        replay = mind.verify(question, decision)
    result = dict(question=question, value=decision.value, status=decision.status,
                alternatives=decision.alternatives, evidence=decision.evidence,
                replay=replay, trace=trace)
    if decision.status == 'unknown':
        kind = _social_kind(mind, question)
        text = _social_text(mind, kind)
        if text:
            result['skill'] = text
            result['skill_kind'] = kind
        else:
            # No certified reading: present the best tentative guess
            # (the opt-in span channel) explicitly labeled tentative.
            # The native decision above stays unknown in the trace;
            # certification gates warrant, not availability -- a
            # graded guess a user can correct beats silence, and it
            # is never presented as supported.
            guess = mind.predict(question)
            if guess.status == 'tentative' and guess.value is not None:
                result['value'] = guess.value
                result['status'] = 'tentative'
                result['alternatives'] = list(guess.alternatives)
                result['evidence'] = list(guess.evidence)
    return result


class Conversation:
    """Serialize local turns. A complete native checkpoint is the unit of publication."""

    def __init__(self, path):
        self.path = Path(path).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.lock = RLock()
        self._read()

    def _read(self):
        if not self.path.exists():
            return Sapiens(), {'documents': ['d1'], 'turns': []}
        _, metadata = Journal.load(self.path)
        if 'chat_v1' not in metadata:
            raise ValueError('Choose a dedicated chat checkpoint path.')
        return Sapiens.load(self.path), metadata['chat_v1']

    def _save(self, mind, history, expected):
        # Reuse the reader's serializer, including new fields introduced in later releases.
        with TemporaryDirectory(dir=self.path.parent) as private:
            scratch = Path(private) / 'reader'
            mind.save(scratch)
            journal, metadata = Journal.load(scratch)
            metadata['chat_v1'] = history
            if version(self.path) != expected:
                raise Conflict('Another window changed this conversation. Review the latest state.')
            journal.checkpoint(self.path, **metadata)

    @staticmethod
    def _view(mind, history, stamp):
        return dict(engine=__version__, revision=mind.revision, stamp=stamp,
                    documents=history['documents'], document=mind.document,
                    sources=source_rows(mind), knowledge=knowledge_snapshot(mind),
                    turns=[t for t in history['turns'] if t['doc'] == mind.document])

    def state(self):
        with self.lock:
            return self._view(*self._read(), version(self.path))

    def submit(self, body):
        if not isinstance(body, dict):
            raise ValueError('Expected a conversation request.')
        with self.lock:
            expected = version(self.path)
            if body.get('stamp') != expected:
                raise Conflict('This story has changed. Review it before sending again.')
            # A rejected turn discards the in-memory working copy only.
            mind, history = self._read()
            action = field(body, 'action')
            if action in ('new', 'switch'):
                docs = history['documents']
                if action == 'new':
                    name = f'd{len(docs)+1}'
                    docs.append(name)
                else:
                    name = field(body, 'document')
                    if name not in docs:
                        raise ValueError('Unknown story.')
                mind.new_episode(name)
            else:
                turn = self._apply(mind, history, action, body)
                turn.update(doc=mind.document, revision=mind.revision)
                # Store the same JSON representation received by the browser.
                history['turns'].append(json.loads(json.dumps(turn, allow_nan=False)))
            self._save(mind, history, expected)
            return self._view(mind, history, version(self.path))

    def _apply(self, mind, history, action, body):
        start = mind.revision
        source = f'r{start+1}'
        if action in ('talk', 'read', 'ask'):
            text = field(body, 'text')
            text_to_read, question = text, None
            if action == 'ask':
                text_to_read, question = '', text
            elif action == 'talk' and text.endswith('?'):
                parts = list(segment(text))
                question, pos = parts[-1]
                text_to_read = text[:pos].strip()
                if '?' in text_to_read:
                    raise ValueError('Ask one question per turn.')
            social_kind = (_social_kind(mind, text_to_read)
                           if text_to_read and _pure_social(mind, text_to_read)
                           else None)
            if social_kind and not question:
                # Pure conversation (greetings, thanks, farewells) is
                # skill behavior, not story evidence: do not write it
                # into the reading journal.
                return dict(kind='social', user=text, skill=_social_text(mind, social_kind),
                            skill_kind=social_kind,
                            note='Conversational skill response (not a reading answer).')
            if text_to_read:
                mind.read(text_to_read)
            turn = dict(user=text, kind='read' if not question else 'ask')
            if text_to_read:
                turn['records'] = [r.source for r in mind.journal.records[start:]]
                turn['note'] = 'Added to this story as reported text.'
            if question:
                turn.update(respond(mind, question))
            return turn
        if action == 'teach':
            word, meaning = field(body, 'word'), field(body, 'meaning')
            if not all(x.isalpha() for x in (word, meaning)):
                raise ValueError('Use one verb in each field.')
            mind.teach_operator(word.casefold(), meaning.casefold(), source=source)
            return dict(kind=action, user=f'Teach “{word}” as “{meaning}”',
                        note='Saved this verb lesson for all stories.', records=[source])
        if action == 'clarify':
            choice = field(body, 'choice')
            last = next((t for t in reversed(history['turns']) if t['doc'] == mind.document), {})
            if (last.get('status') != 'unresolved' or last.get('revision') != start
                    or choice not in last.get('alternatives', [])):
                raise Conflict('Ask again to see the current alternatives.')
            q = last['question']
            mind.clarify(q, choice, source=source)
            return dict(kind=action, user=f'I mean {choice}.', records=[source],
                        note='Applied this clarification in the current story.', **respond(mind, q))
        if action in ('correct', 'retract'):
            target = body.get('id')
            if type(target) is not int:
                raise ValueError('Select a record.')
            row = next((r for r in mind.current.records if r.rev == target), None)
            if row is None:
                raise Conflict('That record is no longer active here.')
            if action == 'correct':
                replacement = field(body, 'text')
                if row.kind != 'text' or len(list(segment(replacement))) != 1 or replacement.endswith('?'):
                    raise ValueError('Replace one active sentence with one statement.')
                mind.correct(target, replacement, source=source)
                return dict(kind=action, user=f'Correct {row.source} → {replacement}',
                            note='Replaced that statement at its original story time.', records=[source])
            # A correction has a withdrawal and replacement sharing one source.
            # Retracting the pair restores the original observation.
            mind.retract(row.source)
            return dict(kind=action, user=f'Retract {row.source}',
                        note='Rebuilt the current story from the remaining sources.')
        raise ValueError('Unknown conversation action.')
