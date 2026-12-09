"""Native, replayable changes in knowledge derived from the existing journal.

No event store or independent knowledge flags are maintained. A change compares
two exact journal prefixes and expresses the difference as immutable meanings.
Withdrawn support remains observable as history without remaining current fact.
"""
from .grounding import digest
from .model import Atom, Form, Number, Ref, atom, decode, encode
from .world import Gap


def _query(engine, target):
    if isinstance(target, Ref):
        return atom('know', subject=engine.w.self_ref, object=target)
    if isinstance(target, (Atom, Form)):
        from .native_contracts import operator_shape, builtin_literal_problem
        def validate(node):
            if isinstance(node, Atom):
                shape = operator_shape(engine.w, node)
                if shape['known'] and not shape['valid']:
                    raise Gap(shape['reason'])
                problem = builtin_literal_problem(node)
                if problem:
                    raise Gap(problem)
                for _, value in node.roles:
                    if isinstance(value, (Atom, Form)):validate(value)
            elif isinstance(node, Form):
                for value in node.args:validate(value)
                if isinstance(node.domain, (Atom, Form)):validate(node.domain)
        validate(target)
        return atom('know_that', subject=engine.w.self_ref, content=target)
    raise Gap('knowledge_change_requires_reference_or_meaning')


def _supported(answer):
    receipt = answer.get('cognition', {})
    rows = [row['meaning'] for row in receipt.get('facts', ())
            if row.get('status') == 'supported' and row.get('premise_derivation_valid')]
    if receipt.get('native_contract') and receipt.get('inspection_verified'):
        rows.extend(receipt['native_contract']['terms'])
    if (answer.get('status') == 'supported' and receipt.get('operation') == 'know_that'
            and receipt.get('content_status') == 'supported'
            and receipt.get('inspection_verified')):
        rows.append(receipt['target'])
    return {digest(row): row for row in rows}


def _observation(engine, rows, query, source_scope, unit_budget):
    # A fresh in-memory journal reconstruction uses the pinned registration at
    # that revision. It must not apply a newer implementation profile to past
    # evidence or change the live engine's reader/cache/revision.
    from .session import Engine
    with Engine(diagnostics=False, _upgrade_cognition=False, _journal_prefix=rows) as snapshot:
        if source_scope is not None and source_scope not in snapshot.support_scopes:
            raise Gap('knowledge_change_scope_not_present_at_revision')
        return snapshot.ask_meaning(query, source_scope=source_scope, unit_budget=unit_budget)


def _semantic_observation(answer):
    """Discard reader scheduling diagnostics; retain evidence and meaning."""
    return {'status': answer.get('native_status', answer.get('status')),
            **{key: answer.get(key) for key in ('query', 'cognition', 'bindings', 'projection', 'trace')}}


def change_receipt(engine, target, before, after, *, before_revision, after_revision,
                   source_scope, unit_budget):
    """Use observations already made during acquisition; replay is separate."""
    query = _query(engine, target)
    rows = engine.db.execute('SELECT seq,op,payload FROM episode_log WHERE seq<=? ORDER BY seq',
                             (after_revision,)).fetchall()
    before_rows = rows[:before_revision]
    from .inspection_replay import capture_horizon
    horizons = {'before': capture_horizon(before), 'after': capture_horizon(after)}
    before, after = _semantic_observation(before), _semantic_observation(after)
    result = _change(engine, target, query, before, after, before_rows, rows,
                     before_revision, after_revision, source_scope, unit_budget, horizons)
    result['replay_verified'] = verify_change(engine, result)
    return result


def compare_observations(engine, before, after, *, unit_budget=128):
    """Compare exact native observations, including progress within one revision."""
    if not engine._current():raise Gap('stale_session_reopen')
    if not isinstance(before, dict) or not isinstance(after, dict):
        raise Gap('knowledge_comparison_requires_inspections')
    if (before.get('query') != after.get('query') or
            before.get('source_scope') != after.get('source_scope')):
        raise Gap('knowledge_comparison_requires_same_native_query_and_scope')
    query = decode(before.get('query'))
    if not isinstance(query, Atom) or query.predicate not in {'know', 'know_that'}:
        raise Gap('knowledge_comparison_requires_knowledge_inspections')
    roles = dict(query.roles)
    target = roles.get('content') if query.predicate == 'know_that' else roles.get('object')
    if query != _query(engine, target):raise Gap('knowledge_comparison_requires_runtime_self')
    start, end = before.get('revision'), after.get('revision')
    if type(start) is not int or type(end) is not int or not 1 <= start <= end <= engine.seq:
        raise Gap('invalid_knowledge_change_revisions')
    if type(unit_budget) is not int or not 1 <= unit_budget <= engine.MAX_PROSE_UNITS:
        raise Gap('invalid_cognitive_budget')
    return change_receipt(engine, target, before, after, before_revision=start, after_revision=end,
                          source_scope=before.get('source_scope'), unit_budget=unit_budget)


def inspect_change(engine, target, *, before_revision, after_revision=None,
                   source_scope=None, unit_budget=128):
    """Observe supported content gained/lost between two journal revisions.

    A lost supporting fact is not a negated fact. The comparison is a historical
    observation and remains replayable after subsequent correction or retraction.
    """
    if not engine._current():
        raise Gap('stale_session_reopen')
    after_revision = engine.seq if after_revision is None else after_revision
    if (type(before_revision) is not int or type(after_revision) is not int
            or not 1 <= before_revision <= after_revision <= engine.seq):
        raise Gap('invalid_knowledge_change_revisions')
    if type(unit_budget) is not int or not 1 <= unit_budget <= engine.MAX_PROSE_UNITS:
        raise Gap('invalid_cognitive_budget')
    if source_scope is not None and (not isinstance(source_scope, str) or not source_scope):
        raise Gap('invalid_source_scope')
    query = _query(engine, target)
    rows = engine.db.execute('SELECT seq,op,payload FROM episode_log WHERE seq<=? ORDER BY seq',
                             (after_revision,)).fetchall()
    before_rows = rows[:before_revision]
    before = _observation(engine, before_rows, query, source_scope, unit_budget)
    after = _observation(engine, rows, query, source_scope, unit_budget)
    from .inspection_replay import capture_horizon
    horizons = {'before': capture_horizon(before), 'after': capture_horizon(after)}
    result = _change(engine, target, query, _semantic_observation(before), _semantic_observation(after),
                     before_rows, rows, before_revision, after_revision, source_scope, unit_budget, horizons)
    result['replay_verified'] = verify_change(engine, result)
    return result


def _change(engine, target, query, before, after, before_rows, rows,
            before_revision, after_revision, source_scope, unit_budget, horizons):
    old, new = _supported(before), _supported(after)
    observed_new = [value for key, value in new.items() if key not in old]
    observed_missing = [value for key, value in old.items() if key not in new]
    before_complete = bool(before.get('cognition', {}).get('search_complete'))
    after_complete = bool(after.get('cognition', {}).get('search_complete'))
    # A bounded result window cannot establish that an unlisted fact lacked
    # support. Retain useful observations without turning pagination or an
    # exhausted search into a claimed acquisition/withdrawal.
    added = observed_new if before_complete else []
    removed = observed_missing if after_complete else []
    newly_observed = [] if before_complete else observed_new
    no_longer_observed = [] if after_complete else observed_missing
    terms = [atom('knowledge_added', subject=engine.w.self_ref, content=decode(value)) for value in added]
    terms.extend(atom('knowledge_removed', subject=engine.w.self_ref, content=decode(value)) for value in removed)
    terms.extend(atom('knowledge_newly_observed', subject=engine.w.self_ref, content=decode(value))
                 for value in newly_observed)
    terms.extend(atom('knowledge_no_longer_observed', subject=engine.w.self_ref, content=decode(value))
                 for value in no_longer_observed)
    complete = before_complete and after_complete
    content = (Form('and', tuple(terms)) if len(terms) > 1 else terms[0] if terms else
               atom('knowledge_unchanged' if complete else 'knowledge_comparison_open',
                    subject=engine.w.self_ref, target=target))
    def snapshot(revision, horizon):
        return atom('knowledge_snapshot', revision=Number(revision),
                    interpretation=Ref(digest(horizon), 'interpretation_horizon'),
                    scope=Ref(source_scope or 'episode', 'source_scope'))
    meaning = atom('knowledge_change', subject=engine.w.self_ref, target=target, content=content,
                   before=snapshot(before_revision, horizons['before']),
                   after=snapshot(after_revision, horizons['after']),
                   scope=Ref(source_scope or 'episode', 'source_scope'))
    observation_valid = all(answer.get('cognition', {}).get('inspection_verified') for answer in (before, after))
    basis = {'before': digest(before_rows), 'after': digest(rows)}
    return {'mode': 'knowledge_change', 'state': ('observed' if complete else 'partial') if observation_valid else 'unresolved',
            'id': 'knowledge-change:' + digest([encode(query), source_scope, basis, horizons])[:32],
            'target': encode(target), 'query': encode(query), 'meaning': encode(meaning),
            'added': added, 'removed': removed,
            'newly_observed': newly_observed, 'no_longer_observed': no_longer_observed,
            'before': before, 'after': after,
            'before_revision': before_revision, 'after_revision': after_revision,
            'source_scope': source_scope, 'unit_budget': unit_budget, 'journal_basis': basis,
            'interpretation_horizons': horizons,
            'journal_operations': [{'revision': seq, 'operation': op}
                                   for seq, op, _ in rows[before_revision:]],
            'inspection_verified': bool(observation_valid), 'comparison_complete': bool(complete),
            'removed_means_lost_support': True, 'committed': False,
            'certifies_truth': False, 'authorizes_action': False}


def verify_change(engine, receipt):
    """Replay both historical observations; altered meanings/bases are rejected."""
    if (not isinstance(receipt, dict) or receipt.get('mode') != 'knowledge_change'
            or not receipt.get('inspection_verified') or not engine._current()):
        return False
    try:
        start, end = receipt['before_revision'], receipt['after_revision']
        if type(start) is not int or type(end) is not int or not 1 <= start <= end <= engine.seq:return False
        rows = engine.db.execute('SELECT seq,op,payload FROM episode_log WHERE seq<=? ORDER BY seq', (end,)).fetchall()
        previous = rows[:start]
        if receipt['journal_basis'] != {'before': digest(previous), 'after': digest(rows)}:return False
        target = decode(receipt['target']);query = _query(engine, target)
        if encode(query) != receipt['query']:return False
        from .inspection_replay import replay_observation
        observed = {}
        for key, prefix in (('before', previous), ('after', rows)):
            replay = replay_observation(prefix, query, receipt.get('source_scope'), receipt['unit_budget'],
                                        receipt[key], receipt['interpretation_horizons'][key])
            if not replay['matched']:return False
            observed[key] = _semantic_observation(replay['answer'])
        fresh = _change(engine, target, query, observed['before'], observed['after'], previous, rows,
                        start, end, receipt.get('source_scope'), receipt['unit_budget'],
                        receipt['interpretation_horizons'])
        expected = {key:value for key,value in receipt.items() if key != 'replay_verified'}
        return digest(fresh) == digest(expected)
    except (Gap, ValueError, TypeError, KeyError, AttributeError):
        return False
