"""Small reproducible receipt harness for external prose.

The harness separates what the reader retained from the source, what the query
decoder understood, what the native reasoner proved, what was rendered and how
long each operation took. It never upgrades a preferred reading answer into a
certified one and never counts a known gap or pending work as a pass.
"""
from __future__ import annotations
import json
import platform
import sys
import time
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

from .grounding import digest
from .model import Atom, Form, Ref, decode, encode
from .session import Engine

MANIFEST_SCHEMA = 'cemm.external_prose_manifest/1'
RECEIPT_SCHEMA = 'cemm.external_prose_receipt/1'

SPLITS = ('development', 'holdout')
MODES = ('chat', 'prose')
EXPECT_STATUSES = ('supported', 'denied', 'unknown', 'qualified', 'pending',
                   'known_gap', 'skipped')
VERDICTS = ('pass', 'fail', 'known_gap', 'pending', 'unmapped', 'skipped')

_READ_FIELDS = (
    'documents_decoded', 'documents_reused', 'units_decoded', 'units_reused',
    'refinement_checks', 'refinement_revisions', 'learning_work',
    'learning_exhausted', 'lexical_replay_required', 'lexical_replay_pending',
    'pending_refinements', 'recursive_exhausted', 'bounded_owned_paths',
    'exhausted', 'completed', 'pending_units', 'total_units',
    'reconstructed_units', 'source_reconstruction_complete',
    'reconstruction_complete',
)

_EXCLUDED_OUTCOME_KEYS = {
    'runtime', 'runtime_ns', 'host', 'hostname', 'timestamp', 'timings',
}
# Only the receipt's own delivery path is runtime metadata. A nested field
# named "output" may be part of a native outcome and must survive.
_TOP_LEVEL_EXCLUDED_KEYS = {'manifest_path', 'output', 'output_path', 'cwd'}


def _plain(value):
    """JSON-safe deterministic copy of a native value or answer fragment."""
    encoded = encode(value)
    return json.loads(json.dumps(encoded, sort_keys=True, ensure_ascii=False,
                                allow_nan=False, default=_json_default))


def _json_default(value):
    if isinstance(value, (set, frozenset)):
        return sorted(map(str, value))
    if hasattr(value, 'as_dict'):
        return _plain(value.as_dict())
    return str(value)


def load_manifest(path):
    """Load one JSON object; malformed JSON and non-objects are rejected."""
    text = Path(path).read_text(encoding='utf-8')
    try:
        manifest = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f'manifest_json: {exc}') from exc
    if not isinstance(manifest, dict):
        raise ValueError('manifest: expected a JSON object')
    return manifest


def _invalid(field, reason):
    raise ValueError(f'{field}: {reason}')


def _validate_participant(value, field):
    if (not isinstance(value, str) or not value.strip() or len(value) > 256
            or any(ord(char) < 32 or ord(char) == 127 for char in value)):
        _invalid(field, 'expected a non-empty printable participant name')


def _validate_case(case, index, case_ids, probe_ids, policy):
    where = f'cases[{index}]'
    if not isinstance(case, dict):
        _invalid(where, 'expected an object')
    case_id = case.get('id')
    if not isinstance(case_id, str) or not case_id.strip():
        _invalid(where + '.id', 'expected a non-empty string')
    if case_id in case_ids:
        _invalid(where + '.id', f'duplicate case id {case_id!r}')
    case_ids.add(case_id)
    if case.get('split') not in SPLITS:
        _invalid(where + '.split', 'expected development or holdout')
    if case.get('mode') not in MODES:
        _invalid(where + '.mode', 'expected chat or prose')
    source = case.get('source')
    if not isinstance(source, str) or not source.strip():
        _invalid(where + '.source', 'expected a non-empty string')
    probes = case.get('probes')
    if not isinstance(probes, list) or not probes:
        _invalid(where + '.probes', 'expected a non-empty list')
    if len(probes) > policy['max_probes_per_case']:
        _invalid(where + '.probes', 'exceeds policy.max_probes_per_case')
    if case['mode'] == 'chat':
        turns = case.get('turns')
        if not isinstance(turns, list) or not turns:
            _invalid(where + '.turns', 'chat cases require turns')
        turn_ids = set()
        for turn_index, turn in enumerate(turns):
            turn_where = f'{where}.turns[{turn_index}]'
            if not isinstance(turn, dict):
                _invalid(turn_where, 'expected an object')
            turn_id = turn.get('id')
            if not isinstance(turn_id, str) or not turn_id.strip():
                _invalid(turn_where + '.id', 'expected a stable non-empty id')
            if turn_id in turn_ids:
                _invalid(turn_where + '.id', f'duplicate turn id {turn_id!r}')
            turn_ids.add(turn_id)
            if not isinstance(turn.get('text'), str) or not turn['text'].strip():
                _invalid(turn_where + '.text', 'expected a non-empty string')
            for field in ('speaker', 'addressee'):
                if field not in turn:
                    _invalid(turn_where + '.' + field, 'missing chat envelope')
                _validate_participant(turn[field], turn_where + '.' + field)
        if ' '.join(turn['text'] for turn in turns) != source:
            _invalid(where + '.source', 'must equal the space-joined chat turn text')
    elif case.get('turns'):
        _invalid(where + '.turns', 'prose mode takes no chat turns')
    for probe_index, probe in enumerate(probes):
        probe_where = f'{where}.probes[{probe_index}]'
        if not isinstance(probe, dict):
            _invalid(probe_where, 'expected an object')
        probe_id = probe.get('id')
        if not isinstance(probe_id, str) or not probe_id.strip():
            _invalid(probe_where + '.id', 'expected a non-empty string')
        if probe_id in probe_ids:
            _invalid(probe_where + '.id', f'duplicate probe id {probe_id!r}')
        probe_ids.add(probe_id)
        if not isinstance(probe.get('question'), str) or not probe['question'].strip():
            _invalid(probe_where + '.question', 'expected a non-empty string')
        if probe.get('kind') not in ('original', 'semantic_target'):
            _invalid(probe_where + '.kind', 'expected original or semantic_target')
        envelope = probe.get('envelope')
        if envelope is not None:
            if case['mode'] != 'chat':
                _invalid(probe_where + '.envelope', 'only chat probes take an envelope')
            if (not isinstance(envelope, dict) or not envelope
                    or not set(envelope) <= {'speaker', 'addressee'}):
                _invalid(probe_where + '.envelope',
                         'expected speaker and/or addressee overrides')
            for field, value in envelope.items():
                _validate_participant(value, f'{probe_where}.envelope.{field}')
        native = probe.get('native')
        if native is not None:
            if not isinstance(native, dict):
                _invalid(probe_where + '.native', 'expected an encoded native meaning')
            try:
                template = decode(native)
            except (ValueError, TypeError, KeyError) as exc:
                _invalid(probe_where + '.native', f'invalid native meaning: {exc}')
            if not isinstance(template, (Atom, Form)):
                _invalid(probe_where + '.native', 'expected an Atom or Form')
            if envelope is not None:
                _invalid(probe_where + '.envelope',
                         'a native probe supplies its own participants')
        expect = probe.get('expect')
        if not isinstance(expect, dict):
            _invalid(probe_where + '.expect', 'expected an object')
        if expect.get('status') not in EXPECT_STATUSES:
            _invalid(probe_where + '.expect.status', 'expected ' + ', '.join(EXPECT_STATUSES))
        if not isinstance(expect.get('rationale'), str) or not expect['rationale'].strip():
            _invalid(probe_where + '.expect.rationale', 'expected a non-empty string')


def validate_manifest(manifest):
    """Return None for a frozen bounded manifest, else name the invalid field."""
    if not isinstance(manifest, dict):
        _invalid('manifest', 'expected an object')
    if manifest.get('schema') != MANIFEST_SCHEMA:
        _invalid('schema', f'expected {MANIFEST_SCHEMA!r}')
    if manifest.get('frozen') is not True:
        _invalid('frozen', 'must be true')
    policy = manifest.get('policy')
    if not isinstance(policy, dict):
        _invalid('policy', 'expected an object')
    for key, low, high in (('unit_budget', 1, Engine.MAX_PROSE_UNITS),
                          ('max_cases', 1, 256),
                          ('max_probes_per_case', 1, 64)):
        value = policy.get(key)
        if type(value) is not int or not low <= value <= high:
            _invalid('policy.' + key, f'expected an integer in [{low}, {high}]')
    cases = manifest.get('cases')
    if not isinstance(cases, list) or not cases:
        _invalid('cases', 'expected a non-empty list')
    if len(cases) > policy['max_cases']:
        _invalid('cases', 'exceeds policy.max_cases')
    case_ids, probe_ids = set(), set()
    for index, case in enumerate(cases):
        _validate_case(case, index, case_ids, probe_ids, policy)
    if 'sha256' in manifest:
        if manifest['sha256'] != manifest_sha256(manifest):
            _invalid('sha256', 'does not match the canonical manifest digest')


def manifest_sha256(manifest):
    """Canonical 64-character digest over the native value encoding.

    A pinned self-digest is excluded so validation and the receipt agree on
    exactly the same manifest content.
    """
    if isinstance(manifest, dict) and 'sha256' in manifest:
        manifest = {key: value for key, value in manifest.items()
                    if key != 'sha256'}
    return digest(manifest)


def proof_stage(answer):
    """Native proof facts only; status never implies certification."""
    if not isinstance(answer, dict):
        answer = {}
    native_status = answer.get('native_status', answer.get('status'))
    proof_verified = bool(answer.get('proof_verified'))
    complete = bool(answer.get('complete'))
    preferred = bool(answer.get('premise_derivation_valid'))
    pending = bool(answer.get('pending')) or bool(
        (answer.get('coverage') or {}).get('pending_source_units'))
    query_open = bool(answer.get('query_open'))
    query_gap = answer.get('query_gap') is not None
    # Completeness of the current proof is not completeness of the source or
    # query. A pending suffix or an open/gapped query keeps the answer
    # uncertified even if this prefix verified.
    certified = (proof_verified and complete and not pending
                 and not query_gap and not query_open)
    if certified:
        tier = 'certified'
    elif preferred:
        tier = 'preferred'
    elif pending:
        tier = 'pending'
    elif query_gap or query_open:
        tier = 'query_open'
    else:
        tier = 'unknown'
    bindings = _plain(answer.get('bindings') or [])
    return {
        'native_status': native_status,
        'claim_tier': tier,
        'certified': certified,
        'preferred': preferred,
        'proof_verified': proof_verified,
        'complete': complete,
        'native_complete': bool(answer.get('native_complete', complete)),
        'dependency_check_complete': answer.get('dependency_check_complete'),
        'dependency_conflicts': _plain(answer.get('dependency_conflicts') or []),
        'goal_dependencies': _plain(answer['goal_dependencies'])
        if 'goal_dependencies' in answer else None,
        'bindings': bindings,
        'binding_count': len(bindings),
    }


def decode_stage(answer):
    """Query decoding facts, computed without consulting proof status."""
    if not isinstance(answer, dict):
        return {'decoded': False, 'query_open': False, 'query_gap': 'invalid_answer'}
    query = answer.get('query')
    gap = answer.get('query_gap')
    query_open = answer.get('query_open')
    if query_open is None and query is not None:
        try:
            from .language import unresolved
            query_open = unresolved(decode(query))
        except (ValueError, TypeError, KeyError):
            # A malformed encoded query is open, not silently decoded.
            query_open = True
    return {
        'decoded': query is not None and gap is None,
        'query_open': bool(query_open) if query_open is not None else False,
        'query_gap': None if gap is None else str(gap),
    }


def _strip_runtime(value, top=False):
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            if key in _EXCLUDED_OUTCOME_KEYS or key.endswith('_ns'):
                continue
            if top and key in _TOP_LEVEL_EXCLUDED_KEYS:
                continue
            result[key] = _strip_runtime(item)
        return result
    if isinstance(value, list):
        return [_strip_runtime(item) for item in value]
    return value


def outcome_view(receipt):
    """Deterministic semantic outcome: no runtime, host paths or timestamps."""
    return _strip_runtime(_plain(receipt), top=True)


def verdict(probe_receipt):
    """One probe verdict. Known gaps and pending work are never passes."""
    if not isinstance(probe_receipt, dict):
        return 'unmapped'
    if probe_receipt.get('skipped'):
        return 'skipped'
    expect = probe_receipt.get('expect') or {}
    expected = expect.get('status') if isinstance(expect, dict) else None
    if expected == 'skipped':
        return 'skipped'
    proof = probe_receipt.get('proof') or {}
    decode = probe_receipt.get('decode') or {}
    native_status = proof.get('native_status')
    tier = proof.get('claim_tier')
    pending_observed = (bool(probe_receipt.get('pending'))
                        or tier == 'pending')
    # A declared gap or pending probe is a prediction about observed state.
    # Once the native answer is supported/denied the expectation is stale and
    # must fail rather than being echoed as a permanent non-pass.
    if expected == 'known_gap':
        if native_status in {'supported', 'denied'}:
            return 'fail'
        return 'pending' if pending_observed else 'known_gap'
    if expected == 'pending':
        if native_status in {'supported', 'denied'}:
            return 'fail'
        if pending_observed:
            return 'pending'
        return 'known_gap' if native_status == 'unknown' else 'pending'
    if probe_receipt.get('known_gap'):
        if native_status in {'supported', 'denied'}:
            return 'fail'
        return 'known_gap'
    if probe_receipt.get('pending'):
        return 'pending'
    if pending_observed:
        # Unfinished source work may still add opposing evidence, so a
        # currently supported prefix is not a pass.
        return 'pending'
    if expected not in EXPECT_STATUSES or native_status is None:
        return 'unmapped'
    if expected == 'unknown':
        # "Unknown" is only evaluated when the query actually decoded and is
        # neither open nor gapped; otherwise this is an absent mapping.
        if decode.get('query_gap') is not None or decode.get('query_open'):
            return 'unmapped'
        return 'pass' if native_status == 'unknown' else 'fail'
    if expected == 'supported':
        return 'pass' if native_status == 'supported' else 'fail'
    if expected == 'denied':
        return 'pass' if native_status == 'denied' else 'fail'
    if expected == 'qualified':
        return 'pass' if tier == 'preferred' and native_status in {'supported', 'denied'} else 'fail'
    return 'unmapped'


def _reading_view(result):
    work = result.get('work') or {}
    partial = result.get('partial_sources') or []
    total = work.get('total_units', len(partial))
    return {
        'source_units': total,
        'retained_units': work.get('reconstructed_units', len(partial)),
        'rootless_units': max(0, total - len(partial)),
        'open_units': sum(1 for row in partial if row.get('current_open')),
        'pending_units': work.get('pending_units', 0),
        'exhausted': bool(work.get('exhausted')),
        'completed': bool(work.get('completed')),
        'work': {field: _plain(work[field]) for field in _READ_FIELDS if field in work},
    }


def _redact(text, redacted):
    return '[holdout redacted]' if redacted else text


def _redact_strings(value):
    """Keep goal-dependency structure but never its source-derived strings."""
    if isinstance(value, dict):
        return {key: _redact_strings(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_redact_strings(item) for item in value]
    if isinstance(value, str):
        return '[holdout redacted]'
    return value


def _redact_envelope(envelope, redacted):
    if not envelope:
        return None
    return {key: _redact(value, redacted) for key, value in envelope.items()}


def _holdout_stages(decode_row, proof_row):
    """Redact source-derived stage fields without dropping their structure."""
    decode_row = dict(decode_row or {})
    gap = decode_row.get('query_gap')
    if gap is not None:
        # The code is a frozen diagnostic name; its suffix may quote source
        # or question text.
        decode_row['query_gap'] = str(gap).split(':', 1)[0]
    proof_row = dict(proof_row or {})
    if proof_row.get('goal_dependencies') is not None:
        proof_row['goal_dependencies'] = _redact_strings(
            proof_row['goal_dependencies'])
    return decode_row, proof_row


def _walk_native(node):
    yield node
    if isinstance(node, Atom):
        for _, value in node.roles:
            yield from _walk_native(value)
    elif isinstance(node, Form):
        for arg in node.args:
            yield from _walk_native(arg)
        if node.domain is not None:
            yield from _walk_native(node.domain)


def _collect_subjects(node, pattern, found):
    """Collect values at SUBJECT placeholders of one native pattern."""
    if isinstance(pattern, str) and pattern == 'SUBJECT':
        if isinstance(node, Ref):
            found.add(node)
        return
    if isinstance(pattern, Atom):
        if not isinstance(node, Atom) or node.predicate != pattern.predicate:
            return
        pattern_roles, node_roles = dict(pattern.roles), dict(node.roles)
        if set(pattern_roles) != set(node_roles):
            return
        for role, expected in pattern_roles.items():
            _collect_subjects(node_roles[role], expected, found)
        return
    if isinstance(pattern, Form):
        if (not isinstance(node, Form) or node.op != pattern.op
                or len(node.args) != len(pattern.args)):
            return
        for actual, expected in zip(node.args, pattern.args):
            _collect_subjects(actual, expected, found)
        if pattern.domain is not None and node.domain is not None:
            _collect_subjects(node.domain, pattern.domain, found)


def _resolve_subject(template, sources):
    """Resolve SUBJECT from one unique matching native occurrence, or None."""
    found = set()
    for row in sources or ():
        root = row.get('refined_root')
        if root is None:
            continue
        for part in _walk_native(decode(root)):
            _collect_subjects(part, template, found)
    return found.pop() if len(found) == 1 else None


def _substitute_subject(value, subject):
    if isinstance(value, str) and value == 'SUBJECT':
        return subject
    if isinstance(value, Atom):
        return Atom(value.predicate, tuple(
            (role, _substitute_subject(item, subject))
            for role, item in value.roles))
    if isinstance(value, Form):
        return Form(value.op, tuple(_substitute_subject(arg, subject)
                                    for arg in value.args),
                    var=value.var,
                    domain=(_substitute_subject(value.domain, subject)
                            if value.domain is not None else None))
    return value


def run_case(case):
    """Read one case in a fresh in-memory Engine and return its receipt."""
    if not isinstance(case, dict):
        raise ValueError('case: expected an object')
    case_id = case.get('id')
    if not isinstance(case_id, str) or not case_id.strip():
        raise ValueError('case.id: expected a non-empty string')
    split = case.get('split', 'development')
    if split not in SPLITS:
        raise ValueError('case.split: expected development or holdout')
    mode = case.get('mode', 'chat')
    if mode not in MODES:
        raise ValueError('case.mode: expected chat or prose')
    source = case.get('source')
    if not isinstance(source, str) or not source.strip():
        raise ValueError('case.source: expected a non-empty string')
    probes = case.get('probes')
    if not isinstance(probes, list):
        raise ValueError('case.probes: expected a list')
    unit_budget = case.get('unit_budget', 128)
    if type(unit_budget) is not int or not 1 <= unit_budget <= Engine.MAX_PROSE_UNITS:
        raise ValueError('case.unit_budget: invalid prose unit budget')
    turns = case.get('turns')
    if mode == 'chat' and not isinstance(turns, list):
        raise ValueError('case.turns: chat cases require turns')
    redacted = split == 'holdout'
    source_scope = 'probe:' + case_id
    engine = Engine(diagnostics=False)
    try:
        started = time.perf_counter_ns()
        if mode == 'chat':
            reading = engine.read_chat(turns, source_scope=source_scope,
                                       unit_budget=unit_budget)
        else:
            reading = engine.read_prose(
                [{'id': case_id, 'text': source}], source_scope=source_scope,
                unit_budget=unit_budget)
        read_ns = time.perf_counter_ns() - started
        reading_view = _reading_view(reading)
        pending_source = bool(
            reading_view['pending_units']
            or (reading.get('work') or {}).get('lexical_replay_pending')
            or not reading_view['completed'])
        probe_rows = []
        ask_total = render_total = 0
        base_envelope = ({'speaker': turns[-1].get('speaker'),
                          'addressee': turns[-1].get('addressee')}
                         if mode == 'chat' and turns else {})
        for probe in probes:
            if not isinstance(probe, dict):
                raise ValueError('case.probes: expected objects')
            question = probe.get('question')
            if not isinstance(question, str) or not question.strip():
                raise ValueError('case.probes.question: expected a non-empty string')
            expect = probe.get('expect') or {}
            override = probe.get('envelope') or {}
            if override:
                if mode != 'chat':
                    raise ValueError('case.probes.envelope: only chat probes take an envelope')
                if not isinstance(override, dict) or not set(override) <= {'speaker', 'addressee'}:
                    raise ValueError('case.probes.envelope: expected speaker/addressee overrides')
                for field, value in override.items():
                    _validate_participant(value, f'case.probes.envelope.{field}')
            envelope = {**base_envelope, **override} if mode == 'chat' else {}
            envelope_row = _redact_envelope(envelope, redacted)
            native_template = probe.get('native')
            if expect.get('status') == 'skipped':
                row = {
                    'probe_id': probe.get('id'),
                    'kind': probe.get('kind'),
                    'question': _redact(question, redacted),
                    'question_sha256': sha256(question.encode()).hexdigest(),
                    'expect': {
                        'status': expect.get('status'),
                        'rationale': _redact(expect.get('rationale', ''), redacted),
                    },
                    'answer_status': None,
                    'decode': {'decoded': False, 'query_open': False, 'query_gap': None},
                    'proof': proof_stage({}),
                    'rendered': _redact('[skipped]', redacted),
                    'envelope': envelope_row,
                    'skipped': True,
                    'pending': False,
                    'timings': {'ask_ns': 0, 'render_ns': 0},
                }
                row['verdict'] = verdict(row)
                probe_rows.append(row)
                continue
            native_query = None
            if native_template is not None:
                template = decode(native_template)
                subject = _resolve_subject(template, reading.get('partial_sources'))
                if subject is None:
                    row = {
                        'probe_id': probe.get('id'),
                        'kind': probe.get('kind'),
                        'question': _redact(question, redacted),
                        'question_sha256': sha256(question.encode()).hexdigest(),
                        'expect': {
                            'status': expect.get('status'),
                            'rationale': _redact(expect.get('rationale', ''), redacted),
                        },
                        'answer_status': None,
                        'decode': {'decoded': False, 'query_open': False,
                                   'query_gap': None},
                        'proof': proof_stage({}),
                        'rendered': _redact('[native query unresolved]', redacted),
                        'envelope': None,
                        'native': True,
                        'native_gap': 'subject_unresolved',
                        'pending': False,
                        'timings': {'ask_ns': 0, 'render_ns': 0},
                    }
                    row['verdict'] = verdict(row)
                    probe_rows.append(row)
                    continue
                native_query = _substitute_subject(template, subject)
                envelope_row = None
            started = time.perf_counter_ns()
            if native_query is not None:
                answer = engine.ask_meaning(native_query, source_scope=source_scope,
                                            unit_budget=unit_budget)
            else:
                answer = engine.ask(question, source_scope=source_scope,
                                    unit_budget=unit_budget, **envelope)
            ask_ns = time.perf_counter_ns() - started
            started = time.perf_counter_ns()
            rendered = engine.render(answer)
            render_ns = time.perf_counter_ns() - started
            ask_total += ask_ns
            render_total += render_ns
            decode_row = decode_stage(answer)
            proof_row = proof_stage(answer)
            if redacted:
                decode_row, proof_row = _holdout_stages(decode_row, proof_row)
            row = {
                'probe_id': probe.get('id'),
                'kind': probe.get('kind'),
                'question': _redact(question, redacted),
                'question_sha256': sha256(question.encode()).hexdigest(),
                'expect': {
                    'status': expect.get('status'),
                    'rationale': _redact(expect.get('rationale', ''), redacted),
                },
                'answer_status': answer.get('status'),
                'decode': decode_row,
                'proof': proof_row,
                'rendered': _redact(rendered, redacted),
                'envelope': envelope_row,
                'native': native_query is not None,
                'pending': bool(pending_source or
                                (answer.get('coverage') or {}).get('pending_source_units')),
                'timings': {'ask_ns': ask_ns, 'render_ns': render_ns},
            }
            row['verdict'] = verdict(row)
            probe_rows.append(row)
        return {
            'case_id': case_id,
            'split': split,
            'mode': mode,
            'source': _redact(source, redacted),
            'source_sha256': sha256(source.encode()).hexdigest(),
            'reading': reading_view,
            'probes': probe_rows,
            'timings': {'read_ns': read_ns, 'ask_ns': ask_total,
                        'render_ns': render_total},
        }
    finally:
        engine.close()


def _summary(cases):
    counts = {name: 0 for name in VERDICTS}
    for case in cases:
        for probe in case['probes']:
            counts[probe['verdict']] += 1
    return {
        'cases': len(cases),
        'probes': sum(counts.values()),
        'verdicts': counts,
        'passed': counts['pass'],
        'failed': counts['fail'],
        'known_gaps': counts['known_gap'],
        'pending': counts['pending'],
        'unmapped': counts['unmapped'],
        'skipped': counts['skipped'],
        'failures': counts['fail'] + counts['unmapped'],
    }


def run_manifest(manifest, split=None):
    """Run a validated manifest and return (receipt, summary)."""
    validate_manifest(manifest)
    if split is not None and split not in SPLITS:
        raise ValueError('split: expected development or holdout')
    policy = manifest['policy']
    selected = [case for case in manifest['cases']
                if split is None or case['split'] == split]
    if split is not None and not selected:
        raise ValueError(f'split: no cases selected for {split}')
    started = time.perf_counter_ns()
    cases = [run_case({**case, 'unit_budget': policy['unit_budget']})
             for case in selected]
    runtime_ns = time.perf_counter_ns() - started
    summary = _summary(cases)
    receipt = {
        'schema': RECEIPT_SCHEMA,
        'manifest_sha256': manifest_sha256(manifest),
        'split': split,
        'cases': cases,
        'summary': summary,
        'runtime_ns': runtime_ns,
        'host': {'platform': sys.platform, 'python': platform.python_version()},
        'timestamp': datetime.now(timezone.utc).isoformat(),
    }
    return receipt, summary


_USAGE = 'usage: python -m nucleus.prose_evaluation MANIFEST [--output RECEIPT.json]'


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    manifest_path = output = None
    index = 0
    while index < len(args):
        arg = args[index]
        if arg in {'-h', '--help'}:
            print(_USAGE)
            return 0
        if arg == '--output':
            if index + 1 >= len(args):
                return 2
            output = args[index + 1]
            index += 2
            continue
        if arg.startswith('--output='):
            output = arg.split('=', 1)[1]
            if not output:
                return 2
            index += 1
            continue
        if arg.startswith('-') or manifest_path is not None:
            return 2
        manifest_path = arg
        index += 1
    if manifest_path is None:
        return 2
    try:
        manifest = load_manifest(manifest_path)
        validate_manifest(manifest)
        receipt, summary = run_manifest(manifest)
    except (OSError, ValueError) as exc:
        print(f'invalid input: {exc}', file=sys.stderr)
        return 2
    payload = json.dumps(receipt, indent=2, sort_keys=True, ensure_ascii=False,
                         allow_nan=False)
    if output is not None:
        try:
            Path(output).write_text(payload + '\n', encoding='utf-8')
        except OSError as exc:
            print(f'invalid output: {exc}', file=sys.stderr)
            return 2
    else:
        print(payload)
    if summary['failures']:
        return 1
    if summary['pending']:
        return 3
    return 0


if __name__ == '__main__':
    sys.exit(main())
