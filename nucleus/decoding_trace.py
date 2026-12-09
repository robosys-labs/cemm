"""Bounded observations of meaning construction, separate from proof evidence.

Speculative worlds share an observation log and copy their selected event IDs.
This records rejected alternatives without retaining their semantic mutations.
Character positions always refer to the untouched source; generated tokens have
no positions. A trace describes execution, not independent translation truth.
"""
from copy import deepcopy
from functools import wraps
from inspect import signature
from pathlib import Path
import re

from .model import Atom, Form, Ref, Number, Var, encode


# Orthographic title markers remain part of a name, not sentence boundaries.
# The period is included in the original token span, preserving source audits.
TITLE_ABBREVIATIONS=frozenset({'mr','mrs','ms','dr','prof','rev','sr','jr','st',
                               'gen','col','capt','lt','sgt'})


def _exception_origin(exc):
    """Read the actual leaf frame without formatting or loading source lines."""
    origin = exc.__traceback__
    if origin is None:
        return None
    while origin.tb_next is not None:
        origin = origin.tb_next
    code = origin.tb_frame.f_code
    return {'file': Path(code.co_filename).name, 'function': code.co_name,
            'line': origin.tb_lineno}


class SourceToken(str):
    def __new__(cls, value, start, end, source):
        obj = super().__new__(cls, value)
        obj.start, obj.end, obj.source = start, end, source
        return obj

    def __reduce__(self):
        return type(self), (str(self), self.start, self.end, self.source)

    def lower(self):
        return type(self)(super().lower(), self.start, self.end, self.source)

    def casefold(self):
        return type(self)(super().casefold(), self.start, self.end, self.source)


def source_tokens(text, contractions):
    """English tokens with owned scalar spellings and contraction spans."""
    start = len(text) - len(text.lstrip())
    value = text.strip().rstrip('.?!').replace('’', "'")
    positions = [(start+i, start+i+1) for i in range(len(value))]
    for old, replacement in contractions.items():
        matches = list(re.finditer(r'\b'+old+r'\b', value, re.I))
        for match in reversed(matches):
            a, b = match.span()
            owner = (positions[a][0], positions[b-1][1])
            value = value[:a]+replacement+value[b:]
            positions[a:b] = [owner]*len(replacement)
    tokens=[SourceToken(m.group(), positions[m.start()][0],
                        positions[m.end()-1][1], text)
            for m in re.finditer(r"(?<!\w)[+\-−]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+\-−]?[0-9]+)?|[⁺⁻]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+|[^\W\d_]+(?:-[^\W\d_]+)*|[0-9]+|[^\s]", value)]
    result=[];index=0
    while index<len(tokens):
        token=tokens[index]
        if (token.casefold() in TITLE_ABBREVIATIONS and index+1<len(tokens)
                and tokens[index+1]=='.' and token.end==tokens[index+1].start):
            result.append(SourceToken(str(token),token.start,tokens[index+1].end,text));index+=2
        else:result.append(token);index+=1
    return result


QUOTATION_PAIRS={'"':'"',"'":"'",'“':'”','‘':'’'}


def quotation_mark(token):
    """Use the owned source delimiter, before apostrophe normalization."""
    raw=token.source[token.start:token.end] if isinstance(token,SourceToken) else str(token)
    return raw if raw in {*QUOTATION_PAIRS,*QUOTATION_PAIRS.values()} else None


def _possessive_mark(tokens,index,owned):
    token=tokens[index]
    if (str(token)!="'" or index-1 not in owned or index+1 not in owned
            or not all(isinstance(tokens[j],SourceToken) for j in (index-1,index,index+1))
            or not str(tokens[index-1])[-1:].isalpha() or tokens[index-1].end!=token.start):return False
    if str(tokens[index+1]).casefold()=='s' and token.end==tokens[index+1].start:return True
    # A plural genitive has a complete owned suffix: bodies' cores. Keep its
    # apostrophe separate from an opening quote, with the original positions.
    return (str(tokens[index-1]).casefold().endswith('s')
            and token.end<tokens[index+1].start and str(tokens[index+1])[:1].isalpha()
            and str(tokens[index+1]).casefold() not in {'is','are','was','were','has','have','had','and','or','but','said'})


def quotation_regions(tokens):
    """Balanced outer delimiter addresses, including owned nested quotes.

    None means an incomplete/mismatched owner, not permission to remove it.
    Regions use original token indices; their contents retain source spans.
    """
    stack=[];regions=[];owned=set(range(len(tokens)))
    for index,token in enumerate(tokens):
        mark=quotation_mark(token)
        if mark is None:continue
        possessive=_possessive_mark(tokens,index,owned)
        if (possessive and index+1<len(tokens) and str(tokens[index+1]).casefold()=='s'
                and token.end==tokens[index+1].start):continue
        if stack and mark==stack[-1][1]:
            start,_=stack.pop()
            if not stack:regions.append((start,index))
        elif possessive:continue
        elif mark in QUOTATION_PAIRS:
            if len(stack)>=12:return None
            stack.append((index,QUOTATION_PAIRS[mark]))
        else:return None
    return None if stack else tuple(regions)


def unowned_quotation(tokens, indices=None):
    """A source-owned genitive clitic is not a quotation delimiter.

    Require exact adjacent source spans: the English adapter already decodes
    apostrophe + s as possessive. No token is removed or rewritten here.
    An actual opening/closing quote elsewhere still blocks raw island search.
    """
    indices=tuple(range(len(tokens))) if indices is None else tuple(indices)
    owned=set(indices)
    for i in indices:
        if quotation_mark(tokens[i]) is None or _possessive_mark(tokens,i,owned):continue
        return True
    return False


def _terms(value, include_pending=True):
    if not include_pending and isinstance(value, Atom) and value.predicate == 'unresolved_nominal':
        return
    if isinstance(value, (Atom, Form, Ref, Number, Var)):
        yield value
    if isinstance(value, Atom):
        for _, term in value.roles:
            yield from _terms(term, include_pending)
    elif isinstance(value, Form):
        for term in value.args:
            yield from _terms(term, include_pending)
        yield from _terms(value.domain, include_pending)


def _contexts(value, scopes=()):
    if isinstance(value, (Atom, Form, Ref, Number, Var)):
        yield value, scopes
    if isinstance(value, Atom):
        for role, term in value.roles:
            yield from _contexts(term, scopes+(value.predicate+'.'+role,))
    elif isinstance(value, Form):
        for index, term in enumerate(value.args):
            yield from _contexts(term, scopes+(value.op+f'[{index}]',))
        yield from _contexts(value.domain, scopes+(value.op+'.domain',))


def _value(result):
    if isinstance(result, tuple) and result and isinstance(result[0], (Atom, Form, Ref, Number, Var)):
        return result[0]
    return result if isinstance(result, (Atom, Form, Ref, Number, Var, str)) else None


def traced(stage, words_arg='words'):
    """Observe a Grounder method, composition function, or World operation."""
    def decorate(function):
        parameters = signature(function)

        @wraps(function)
        def wrapped(*args, **kwargs):
            owner = args[0] if args else None
            world = getattr(owner, 'w', owner)
            observer = getattr(world, 'decoding_observer', None)
            if observer is None:
                return function(*args, **kwargs)
            arguments = parameters.bind_partial(*args, **kwargs)
            arguments.apply_defaults()
            bound = arguments.arguments
            event = observer.begin(stage, function, bound.get(words_arg), bound)
            selected = set(world._decode_selected)
            try:
                result = function(*args, **kwargs)
            except Exception as exc:
                world._decode_selected = selected
                observer.reject(event, exc)
                raise
            else:
                observer.succeed(event, result)
                # A None result means a recognizer did not match. A native
                # contract returning None is instead a successful check.
                used = result is not None or stage in {'native_contract', 'native_admission'}
                if used and event is not None:
                    world._decode_selected.add(event['id'])
                elif not used:
                    world._decode_selected = selected
                return result
            finally:
                observer.end(event)
        return wrapped
    return decorate


class DecodeTrace:
    def __init__(self, world, text, input_id, limit=1024, input_kind='text'):
        from .inspection import lexical_index, source_coverage
        self.text, self.input_id, self.limit = text, input_id, limit
        self.input_kind = input_kind
        self.index = lexical_index(world) if input_kind == 'text' else {}
        self.coverage = source_coverage(world, text, self.index) if input_kind == 'text' else None
        self.events, self.stack, self.values = [], [], {}
        self.dropped = 0

    def _spans(self, words):
        if isinstance(words, str) and not isinstance(words, SourceToken):
            return ([[0, len(self.text)]], 'exact') if words == self.text else ([], 'unmapped')
        tokens = [words] if isinstance(words, SourceToken) else words or []
        spans = set()
        for word in tokens:
            if not isinstance(word, SourceToken):
                continue
            if word.source == self.text:
                offset = 0
            else:
                # A directly sliced request prefix may tokenize a substring.
                # Only its unique literal occurrence licenses an offset.
                if not word.source or self.text.count(word.source) != 1:
                    continue
                offset = self.text.index(word.source)
            spans.add((offset+word.start, offset+word.end))
        return ([list(x) for x in sorted(spans)], 'exact' if spans else 'unmapped')

    def begin(self, stage, function, words, bound):
        if len(self.events) >= self.limit:
            self.dropped += 1
            self.stack.append(None)
            return None
        parent = next((event for event in reversed(self.stack) if event is not None), None)
        spans, origin = self._spans(words)
        if not spans and words is None and parent:
            spans, origin = deepcopy(parent['spans']), 'inherited'
        row = {'id': f'd{len(self.events)+1}', 'parent': parent['id'] if parent else None,
               'stage': stage, 'component': function.__module__+'.'+function.__qualname__,
               'spans': spans, 'span': [min(x[0] for x in spans), max(x[1] for x in spans)] if spans else None,
               'span_origin': origin, 'outcome': 'pending'}
        arguments = {**bound, **bound.get('options', {})}
        inputs = {k: encode(v) for k, v in arguments.items()
                  if k in {'s', 'subject', 'anchor', 'owner', 'expected', 'query',
                           'scoped', 'as_kind', 'concept', 'frame', 'relation', 'meaning', 'node'}}
        if inputs:
            row['inputs'] = inputs
        owner = bound.get('self', bound.get('g', bound.get('world')))
        world = getattr(owner, 'w', owner)
        node = bound.get('meaning', bound.get('node'))
        if stage in {'native_contract', 'native_admission'} and isinstance(node, Atom):
            spec = world.seed['frames'].get(node.predicate, {})
            row['contract'] = {'predicate': node.predicate, 'roles': deepcopy(spec.get('roles', {})),
                               'actual': encode(dict(node.roles))}
        elif stage == 'role_binding' and world is not None:
            frame = bound.get('frame')
            spec = world.seed['frames'].get(frame, {})
            row['contract'] = {'predicate': frame, 'roles': deepcopy(spec.get('roles', {})),
                               'pattern': deepcopy(spec.get('pattern', [])),
                               'adjuncts': deepcopy(spec.get('adjuncts', {})),
                               'subject': encode(bound.get('s'))}
        self.events.append(row)
        self.stack.append(row)
        return row

    def succeed(self, event, result):
        if event is None:
            return
        event['outcome'] = 'success' if result is not None or event['stage'] in {'native_contract', 'native_admission'} else 'no_match'
        value = _value(result)
        if value is not None:
            event['value'] = encode(value)
            self.values[event['id']] = value

    def reject(self, event, exc):
        if event is None:
            return
        from .world import Gap
        event.update(outcome='rejected' if isinstance(exc, Gap) else 'error', reason=str(exc))
        if getattr(exc, 'detail', None):
            event['detail'] = encode(exc.detail)
        origin = _exception_origin(exc)
        if origin is not None:
            event['origin'] = origin
        previous = getattr(exc, '_cemm_decode_trace', None)
        if previous is not None and previous[0] != id(self):
            previous = None
        alternatives = [getattr(cause, '_cemm_decode_trace', None)
                        for cause in getattr(exc, 'causes', ())]
        alternatives = [info for info in alternatives if info and info[0] == id(self)]
        event['caused_by'] = list(dict.fromkeys(([previous[1]] if previous else [])+
                                               [info[1] for info in alternatives]))
        event['cause_kind'] = 'propagation' if previous else 'alternative_rejections' if alternatives else 'origin'
        origins = previous[3] if previous else tuple(dict.fromkeys(
            origin for info in alternatives for origin in info[3])) if alternatives else (event['id'],)
        # Attach a small marker to this actual exception. An id-only registry
        # would accidentally link unrelated errors after Python reused an id.
        exc._cemm_decode_trace = (id(self), event['id'], previous[2] if previous else event['id'], origins)

    def end(self, event):
        self.stack.pop()

    def finish(self, world, failure=None):
        source_claims = [key for key in world.claims
                         if world.traces[key].input_id == self.input_id
                         and world.traces[key].rule == 'source_meaning']
        terms = {term for key in source_claims for term in _terms(world.claims[key][0])}
        contexts = {}
        for key in source_claims:
            for term, scopes in _contexts(world.claims[key][0]):
                item = {'claim': key, 'path': list(scopes)}
                if item not in contexts.setdefault(term, []):
                    contexts[term].append(item)
        selected = getattr(world, '_decode_selected', set())
        for row in self.events:
            value = self.values.get(row['id'])
            row['disposition'] = ('rejected' if row['outcome'] in {'rejected', 'error'}
                                  else 'discarded' if row['id'] not in selected
                                  else 'committed' if value in terms
                                  else 'selected')
            if row['disposition'] == 'committed':
                row['source_membership'] = contexts[value]
        final_failure = None
        if failure is not None:
            info = getattr(failure, '_cemm_decode_trace', None)
            final_failure = {'reason': str(failure),
                             'event': info[1] if info and info[0] == id(self) else None,
                             'origin_event': info[2] if info and info[0] == id(self) else None,
                             'origin_events': list(info[3]) if info and info[0] == id(self) else []}
            if not final_failure['origin_events']:
                origin = _exception_origin(failure)
                if origin is not None:
                    final_failure['unobserved_origin'] = origin
        gaps = [deepcopy(g) for g in world.gaps if g['input'] == self.input_id]
        by_id = {event['id']: event for event in self.events}
        faults = []
        for event_id in (final_failure or {}).get('origin_events', ()):
            event = by_id[event_id]
            fault = {key: deepcopy(event[key]) for key in
                     ('id', 'stage', 'component', 'reason', 'origin', 'spans',
                      'span_origin', 'inputs', 'contract', 'detail') if key in event}
            fault['source_segments'] = [self.text[a:b] for a,b in event['spans']]
            faults.append(fault)
        if final_failure and not faults:
            faults.append({'reason': str(failure),
                           'origin': final_failure.get('unobserved_origin'),
                           'span_origin': 'unobserved', 'source_segments': []})
        return {'input': self.input_id, 'text': self.text, 'input_kind': self.input_kind,
                'events': deepcopy(self.events),
                'outcome': 'rejected' if failure is not None else 'incomplete' if gaps else 'decoded',
                'retained_gaps': gaps,
                'failure': final_failure, 'truncated': bool(self.dropped), 'dropped_events': self.dropped,
                'event_limit': self.limit, 'initial_coverage': self.coverage,
                'source_claims': source_claims, 'word_integration': self._integration(terms),
                'diagnosis': {'observed_faults': faults,
                              'pending_operands': self._pending_operands(world, gaps),
                              'unresolved_meanings': [{'reason': g['reason'], 'detail': g['detail']} for g in gaps],
                              'policy': 'observed execution failures and retained holes; no guessed root-cause classification'},
                'authority': 'diagnostic_only_not_proof_or_translation_certification',
                'membership_policy': 'committed means a term retained in its exact source scope, not an independently asserted proposition'}

    def _pending_operands(self, world, gaps):
        """Locate retained dependencies in their actual parent contracts.

        These are observed open obligations, not guesses about which head or
        modifier meaning should replace them. Discarded candidates do not enter.
        """
        from .model import decode
        from .nominals import is_pending
        from .transitions import role_types
        found = {}

        def visit(value, path=(), requirements=()):
            if is_pending(value):
                roles = dict(value.roles)
                row = found.setdefault(value, {
                    'operand': encode(value), 'paths': [], 'requirements': [],
                    'origin_events': [event['id'] for event in self.events
                                      if event['stage'] == 'nominal'
                                      and event['disposition'] in {'selected', 'committed'}
                                      and self.values.get(event['id']) == value],
                    'status': 'unresolved', 'authority': 'retained_dependency_not_type_evidence'})
                if list(path) not in row['paths']:
                    row['paths'].append(list(path))
                for requirement in requirements:
                    if requirement not in row['requirements']:
                        row['requirements'].append(requirement)
                start, end = roles.get('start'), roles.get('end')
                if isinstance(start, Number) and isinstance(end, Number):
                    a, b = int(start.value), int(end.value)
                    if 0 <= a < b <= len(self.text) and self.text[a:b] == roles['surface']:
                        row['source_span'] = {'start': a, 'end': b, 'text': self.text[a:b]}
                return
            if isinstance(value, Atom):
                frame = world.seed['frames'].get(value.predicate)
                types = role_types(frame) if frame else world.seed.get('relations', {}).get(value.predicate, {}).get('roles', {})
                for role, child in value.roles:
                    child_path = path+(value.predicate+'.'+role,)
                    requirement = ({'path': list(child_path), 'predicate': value.predicate,
                                    'role': role, 'expected': types[role]},) if role in types else ()
                    visit(child, child_path, requirements+requirement)
            elif isinstance(value, Form):
                for index, child in enumerate(value.args):
                    visit(child, path+(value.op+f'[{index}]',), requirements)
                visit(value.domain, path+(value.op+'.domain',), requirements)

        for gap in gaps:
            visit(decode(gap['detail'].get('meaning')))
        return list(found.values())

    def _integration(self, terms):
        """A conservative lexical-to-native alignment estimate.

        Only primitive nominal/predicate bindings count. A clause-wide parent
        cannot credit unrelated words by finding a matching descendant. This is
        an execution-based estimate; independent gold translation remains needed.
        """
        if self.coverage is None:
            return None
        rows = deepcopy(self.coverage['words'])
        for row in rows:
            row['integrated'] = False
            row['events'] = []
        for event in self.events:
            if event['disposition'] != 'committed' or event['span_origin'] != 'exact':
                continue
            if event['stage'] not in {'nominal', 'predicate'}:
                continue
            value = self.values.get(event['id'])
            for row in rows:
                if not row['available'] or not any(a <= row['span'][0] and row['span'][1] <= b for a,b in event['spans']):
                    continue
                owner = row['owner']
                if owner:
                    label = ' '.join(x['word'].casefold().replace('’', "'") for x in rows[owner[0]:owner[1]])
                else:
                    label = row['word'].casefold()
                choices = self.index.get(label, ())
                permitted = {'kind', 'identity', 'property'} if event['stage'] == 'nominal' else {'relation', 'property', 'function'}
                matched = any(c['role'] in permitted and self._align(c, value) for c in choices)
                if matched:
                    row['integrated'] = True
                    row['events'].append(event['id'])
        known = sum(r['integrated'] for r in rows)
        nonfunction = sum(not r['function'] for r in rows)
        nknown = sum(r['integrated'] and not r['function'] for r in rows)
        pct = lambda a,b: round(100*a/b, 2) if b else None
        return {'word_count': len(rows), 'integrated_words': known,
                'integrated_pct': pct(known, len(rows)), 'nonfunction_words': nonfunction,
                'integrated_nonfunction_words': nknown, 'nonfunction_integrated_pct': pct(nknown, nonfunction),
                'words': rows, 'metric': 'conservative_source_word_native_alignment_estimate',
                'certifies_contextual_correctness': False}

    @staticmethod
    def _align(candidate, native_value):
        # A scoped definition can retain a hole in its source graph. Its
        # candidate head and expected type are metadata, not word grounding.
        terms = set(_terms(native_value, include_pending=False))
        role, value = candidate['role'], candidate['value']
        if role in {'kind', 'identity'}:
            return any(encode(t) == value for t in terms if isinstance(t, Ref))
        if role == 'relation':
            return any(isinstance(t, Atom) and t.predicate == value for t in terms)
        if role == 'property' and isinstance(value, (list, tuple)) and len(value) == 2:
            dimension, state = value
            # A negative lexical binding (closed -> not open) cannot be
            # credited by an unrelated positive open state in this output.
            def signed(term, negative=False):
                if isinstance(term, Atom):
                    if term.predicate == 'state':
                        roles = dict(term.roles)
                        if roles.get('dimension') == dimension:
                            actual = roles.get('value')
                            if isinstance(state, bool) and isinstance(actual, bool):
                                yield (not actual if negative else actual) == state
                            else:
                                yield not negative and encode(actual) == state
                    for _, child in term.roles:
                        yield from signed(child)
                elif isinstance(term, Form):
                    for child in term.args:
                        yield from signed(child, not negative if term.op == 'not' else negative)
            # Reconstructing from the set would lose operator ownership.
            return any(signed(native_value))
        if role == 'function':
            if value in {'is', 'are', 'was', 'were', 'be', 'am'}:
                return any(isinstance(t, Atom) and t.predicate in {'isa', 'state', 'in'} for t in terms)
            if value in {'not', 'and', 'or', 'if', 'because'}:
                operator = {'if':'if', 'because':'because'}.get(value, value)
                return any(isinstance(t, Form) and t.op == operator for t in terms)
        return False
