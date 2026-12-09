"""Bounded reproduction of an observed source-reading horizon.

A query allowance is work for one call, not the cumulative amount already read.
Definition discovery can also invalidate earlier decoded units. Replay therefore
matches both independent frontiers and the exact observation, and never replaces
an endpoint with a more complete interpretation merely to make it reproducible.
"""
from .grounding import digest
from .world import Gap


_HORIZON_FIELDS = frozenset({
    'total_units', 'reconstructed_units', 'definition_frontier',
    'lexical_replay_pending', 'pending_refinements',
})


def _count(value):
    return type(value) is int and value >= 0


def _valid_horizon(horizon):
    return (isinstance(horizon, dict) and set(horizon) == _HORIZON_FIELDS
            and all(_count(horizon[key]) for key in
                    ('total_units', 'reconstructed_units', 'definition_frontier', 'pending_refinements'))
            and horizon['reconstructed_units'] <= horizon['total_units']
            and horizon['definition_frontier'] <= horizon['total_units']
            and type(horizon['lexical_replay_pending']) is bool)


def capture_horizon(answer):
    """Capture cumulative reading state; an episode observation has no horizon.

    ``source_units`` inventories retained input, including unread units. It may
    supply the total only; the consumed horizon must come from reading_work.
    """
    work = answer.get('reading_work')
    if work is None:
        return None
    if not isinstance(work, dict):
        raise ValueError('invalid_inspection_reading_work')
    total = work.get('total_units', answer.get('source_units'))
    pending = work.get('definition_discovery_pending')
    if not _count(total) or not _count(pending) or pending > total:
        raise ValueError('invalid_inspection_definition_frontier')
    horizon = {
        'total_units': total,
        'reconstructed_units': work.get('reconstructed_units'),
        'definition_frontier': total - pending,
        'lexical_replay_pending': work.get('lexical_replay_pending'),
        'pending_refinements': work.get('pending_refinements'),
    }
    if not _valid_horizon(horizon):
        raise ValueError('invalid_inspection_horizon')
    return horizon


def replay_observation(rows, query, source_scope, unit_budget,
                       expected_semantic, horizon, max_rounds=512):
    """Reproduce one endpoint from its pinned journal, or report it unresolved.

    ``expected_semantic`` is knowledge_changes._semantic_observation(answer).
    The returned answer is a replay candidate; callers must require ``matched``
    before treating it as the recorded endpoint. Work is bounded independently
    of any live reader, and a failed replay does not negate current evidence.
    """
    from .knowledge_changes import _semantic_observation
    from .session import Engine

    work = {'rounds': 0, 'requested_units': 0, 'budgets': [], 'attempts': 0,
            'last_horizon': None, 'last_semantic_digest': None}
    answer = None

    def result(matched, reason):
        return {'matched': matched, 'answer': answer, 'reason': reason, 'work': work}

    if (type(unit_budget) is not int or not 1 <= unit_budget <= Engine.MAX_PROSE_UNITS
            or type(max_rounds) is not int or not 1 <= max_rounds <= 512):
        return result(False, 'invalid_inspection_replay_budget')
    if not isinstance(expected_semantic, dict):
        return result(False, 'invalid_inspection_replay_observation')
    if (source_scope is None and horizon is not None
            or source_scope is not None and (not isinstance(source_scope, str) or not source_scope
                                            or not _valid_horizon(horizon))):
        return result(False, 'invalid_inspection_replay_horizon')
    expected_digest = digest(expected_semantic)

    def inspect(snapshot, budget):
        nonlocal answer
        work['rounds'] += 1
        work['requested_units'] += budget
        work['budgets'].append(budget)
        answer = snapshot.ask_meaning(query, source_scope=source_scope, unit_budget=budget)
        actual_horizon = capture_horizon(answer)
        actual_digest = digest(_semantic_observation(answer))
        work['last_horizon'] = actual_horizon
        work['last_semantic_digest'] = actual_digest
        return actual_horizon, actual_digest

    def matched(actual):
        return actual[0] == horizon and actual[1] == expected_digest

    complete = (horizon is not None
                and horizon['reconstructed_units'] == horizon['total_units']
                and horizon['definition_frontier'] == horizon['total_units']
                and not horizon['lexical_replay_pending'] and not horizon['pending_refinements'])
    fast_budget = min(Engine.MAX_PROSE_UNITS,
                      max(unit_budget, horizon['reconstructed_units'])) if complete else None
    # Ordinary complete views usually replay in one call. If the original
    # smaller schedule affected evidence order, try that schedule from a fresh
    # snapshot instead of continuing the failed fast attempt.
    attempts = [fast_budget, None] if fast_budget is not None and fast_budget != unit_budget else [None]
    try:
        for fast in attempts:
            if work['rounds'] >= max_rounds:
                break
            work['attempts'] += 1
            with Engine(diagnostics=False, _upgrade_cognition=False, _journal_prefix=rows) as snapshot:
                if source_scope is not None and source_scope not in snapshot.support_scopes:
                    return result(False, 'knowledge_change_scope_not_present_at_revision')
                if source_scope is None:
                    actual = inspect(snapshot, unit_budget)
                    return result(matched(actual), 'matched' if matched(actual) else 'inspection_semantic_mismatch')
                if fast is not None:
                    actual = inspect(snapshot, fast)
                    if matched(actual):
                        return result(True, 'matched')
                    continue
                seen = set()
                actual_horizon = None
                while work['rounds'] < max_rounds:
                    discovered = actual_horizon['definition_frontier'] if actual_horizon else 0
                    remaining = horizon['definition_frontier'] - discovered
                    if remaining < 0 or remaining == 0 and discovered < horizon['total_units']:
                        return result(False, 'inspection_definition_frontier_reached')
                    budget = min(unit_budget, remaining) if remaining > 0 else unit_budget
                    actual = inspect(snapshot, budget)
                    actual_horizon, actual_digest = actual
                    if matched(actual):
                        return result(True, 'matched')
                    if actual_horizon['total_units'] != horizon['total_units']:
                        return result(False, 'inspection_source_inventory_mismatch')
                    if actual_horizon['definition_frontier'] > horizon['definition_frontier']:
                        return result(False, 'inspection_definition_frontier_passed')
                    signature = digest([actual_horizon, actual_digest])
                    if signature in seen:
                        return result(False, 'inspection_replay_no_progress')
                    seen.add(signature)
    except (Gap, ValueError, TypeError, KeyError, AttributeError) as exc:
        work['error'] = str(exc)
        return result(False, 'inspection_replay_failed')
    return result(False, 'inspection_replay_round_budget')
