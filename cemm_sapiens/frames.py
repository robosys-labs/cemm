"""Symmetric native frame candidates for statements and questions.

Consumes only curriculum tags, declared role maps, canonical native port names,
and language.lemma; contains no surface word lists. Span candidates retain
descriptor metadata (shades/attributes/quantities, definiteness, freshness)
so downstream soft terms can distinguish qualified referents.
"""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SpanCandidate:
    surface: str
    head: str
    head_lemma: str
    mass: float
    proper: bool = False
    indefinite: bool = False
    pronoun: bool = False
    definite: bool = False
    shades: tuple = ()
    attributes: tuple = ()
    quantities: tuple = ()


@dataclass(frozen=True, slots=True)
class FrameCandidate:
    identity: str
    operators: tuple
    roles: tuple
    quantities: tuple = ()
    phase: str = ''
    polarity: int = 1
    tense: str = ''
    strength: float = 1.0
    ask_kind: str = ''
    scope: str = ''


def _span_from_part(language, part, mass):
    surface = str(language._surface(part) or '').strip()
    if not surface:
        return None
    word = part.word
    shades = tuple(m.form for m in part.mods if m.has('color'))
    attributes = tuple(m.form for m in part.mods if m.has('attribute'))
    numbers = tuple(m.form for m in part.mods if m.has('number'))
    quantities = ((' '.join(numbers), None),) if numbers else ()
    return SpanCandidate(
        surface=surface,
        head=str(word.form),
        head_lemma=str(language.lemma(word.form)),
        mass=float(mass),
        proper=bool(word.proper),
        indefinite=bool(part.fresh),
        pronoun=bool(word.has('person_ref', 'pron_person', 'object_ref', 'pron_thing')),
        definite=bool(part.det),
        shades=shades,
        attributes=attributes,
        quantities=quantities,
    )


def canonical_port_map(language, frame, head_index=None):
    """Map raw grammar role names to canonical native kernel ports from data."""
    lex = language.lexicon
    data = getattr(lex, 'data', {}) or {}
    table = data.get('frontier_port_map', {}) or {}
    if head_index is None:
        head_index = next(
            (i for i, w in enumerate(frame.tokens) if w is frame.head), 0)
    construction = language._construction_rule(frame, head_index)
    rule_map = dict(construction.get('role_map', {})) if construction else {}
    out = {}
    for raw_role, part in frame.roles:
        if raw_role in rule_map:
            port = rule_map[raw_role]
        elif raw_role in table:
            port = table[raw_role]
        else:
            port = raw_role
        out.setdefault(raw_role, port)
    return out


def _finish_candidate(cid, ops, role_map, *, quantities=(), phase='', polarity=1,
                      tense='', strength=1.0, ask_kind='', scope=''):
    ops_sorted = tuple(sorted(ops.items(), key=lambda kv: (-kv[1], kv[0])))
    roles_sorted = tuple(sorted(role_map.items(), key=lambda kv: -sum(s.mass for s in kv[1])))
    return FrameCandidate(
        identity=cid, operators=ops_sorted, roles=roles_sorted,
        quantities=tuple(quantities), phase=str(phase or ''), polarity=int(polarity),
        tense=str(tense or ''), strength=float(strength), ask_kind=str(ask_kind or ''),
        scope=str(scope or ''))


def from_constructions(language, words, question=False, limit=16):
    """Build candidates from all retained chart Construction alternatives."""
    lex = language.lexicon
    constructions = tuple(lex.parse(tuple(words), question=question, carry=True))
    out = []
    for idx, frame in enumerate(constructions[:limit]):
        if question and not str(frame.head.form or '').strip():
            continue
        pmap = canonical_port_map(language, frame)
        grouped = {}
        for raw_role, part in frame.roles:
            if question and part.word.has('interrogative', 'placeholder'):
                continue
            port = pmap.get(raw_role, raw_role)
            sc = _span_from_part(language, part, frame.strength)
            if sc is None:
                continue
            group = grouped.setdefault(port, [])
            if all(g.surface != sc.surface for g in group):
                group.append(sc)
        roles = {p: tuple(sorted(v, key=lambda s: (-s.mass, -len(s.surface))))
                 for p, v in grouped.items()}
        mass = max(0.01, float(frame.strength))
        polarity = -1 if (frame.flags & {'neg', 'negative'}
                          or any(w.has('neg', 'negative') for w in frame.tokens)) else 1
        tense = 'past' if any(w.has('tense:past', 'form:completed') for w in frame.tokens) else (
            'future' if any(w.has('future') for w in frame.tokens) else '')
        phase = 'intended' if tense == 'future' else ''
        ops = {str(language.lemma(frame.head.form)): mass} if frame.head.form else {}
        out.append(_finish_candidate(
            f'c{idx}', ops, roles, phase=phase, polarity=polarity, tense=tense,
            strength=mass, ask_kind=(frame.request if question else '')))
    return tuple(out)


def pruned_mass_fraction(language, words, question=False, limit=16):
    lex = language.lexicon
    constructions = tuple(lex.parse(tuple(words), question=question, carry=True))
    if not constructions:
        return 0.0
    masses = [max(0.01, float(c.strength)) for c in constructions]
    total = sum(masses) or 1.0
    return sum(masses[limit:]) / total


def from_question_proposals(language, proposals, limit=16):
    out = []
    for idx, p in enumerate(tuple(proposals)[:limit]):
        roles = {}
        role_dict = dict(p.roles or ())
        for key, value in tuple(p.roles or ()):
            port = str(key)
            surf = str(value or '').strip()
            if not surf or port in ('phase', 'speaker', 'context', 'sign', 'answer_role'):
                continue
            head = surf.split()[-1]
            head_word = language.lexicon.word(head)
            sc = SpanCandidate(
                surface=surf, head=head, head_lemma=str(language.lemma(head)),
                mass=float(getattr(p, 'confidence', 1.0) or 1.0),
                proper=bool(head_word.proper),
                indefinite=False, pronoun=False)
            roles.setdefault(port, []).append(sc)
        roles = {k: tuple(v) for k, v in roles.items()}
        op = str(getattr(p, 'operator', '') or '')
        ops = {op: 1.0} if op else {}
        polarity = -1 if (role_dict.get('sign') in (-1, '-1')
                          or role_dict.get('negated') in (True, 'true', 1)) else 1
        out.append(_finish_candidate(
            f'qp{idx}', ops, roles,
            phase=str(role_dict.get('phase', '') or ''), polarity=polarity,
            ask_kind=str(getattr(p, 'requested', '') or ''),
            strength=float(getattr(p, 'confidence', 1.0) or 1.0)))
    return tuple(out)


def wh_port_candidates(language, ask_kind, occupied_ports):
    data = getattr(language.lexicon, 'data', {}) or {}
    table = data.get('request_ports', {}) or {}
    defaults = ('item', 'actor', 'value')
    ports = tuple(table.get(ask_kind, defaults))
    occupied = set(occupied_ports)
    return tuple(p for p in ports if p not in occupied)
