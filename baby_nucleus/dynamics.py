"""Exact, source-scoped quantity simulations over already interpreted frames.

`simulate(frames, initial=None)` accepts an ordered iterable of objects with
`predicate`, `roles` (iterable of name/Mention pairs), and `scope`. Only a
frame with scope exactly ``asserted`` changes the simulated actual state.
Mention has a string `label` and a `readings` tuple; numeric mentions require
exactly ("number",), participants exactly ("entity",), and items either
("kind",) or ("entity",). No source text
is parsed here, and an ungrounded or ambiguous frame remains a gap.

Canonical roles:
  count:    owner or subject, item, amount
  transfer: owner or subject, recipient, item, amount
  share:    owner or subject, item, groups; optional amount
A share records an exact per-group quantity in `shares`. It does not perform
a transfer or consume a balance.  Unknown balances are absent from `balances`;
absence does not mean zero. Exact fractions are used throughout.
"""
from dataclasses import dataclass
from fractions import Fraction
import re
from collections.abc import Mapping


@dataclass(frozen=True)
class Simulation:
    """A fresh snapshot; mutating `balances` cannot mutate an input or another run."""
    balances: dict[tuple[str, str], Fraction]
    gaps: tuple[str, ...]
    shares: tuple[Fraction, ...]


_NUMBER = re.compile(r"^[+-]?(?:[0-9]+(?:/[0-9]+)?|[0-9]+\.[0-9]+)$")


def _amount(value):
    # No float conversion: approximate binary values are not exact observations.
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, Fraction)):
        return Fraction(value)
    if not isinstance(value, str) or len(value) > 256 or not _NUMBER.fullmatch(value):
        return None
    try:
        return Fraction(value)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def _roles(frame):
    try:
        pairs = tuple(frame.roles)
        if any(not isinstance(row, (tuple, list)) or len(row) != 2 or not isinstance(row[0], str) for row in pairs):
            return None
        result = dict(pairs)
        return result if len(result) == len(pairs) else None
    except (AttributeError, TypeError, ValueError):
        return None


def _entity(value):
    label = getattr(value, 'label', None)
    readings = getattr(value, 'readings', None)
    if not isinstance(label, str) or not label or readings != ('entity',):
        return None
    return label


def _item(value):
    label = getattr(value, 'label', None)
    readings = getattr(value, 'readings', None)
    if not isinstance(label, str) or not label or readings not in (('kind',), ('entity',)):
        return None
    return label


def _number(value):
    return _amount(getattr(value, 'label', None)) if getattr(value, 'readings', None) == ('number',) else None


def _owner(roles):
    left = _entity(roles['owner']) if 'owner' in roles else None
    right = _entity(roles['subject']) if 'subject' in roles else None
    if 'owner' in roles and left is None or 'subject' in roles and right is None:
        return None
    if left is not None and right is not None and left != right:
        return None
    return left if left is not None else right


def simulate(frames, initial=None):
    """Return an isolated exact snapshot, without mutating `frames` or `initial`.

    `initial` is a mapping (owner-label, item-label) -> exact int, Fraction,
    decimal or rational string. Invalid initial entries are omitted and reported.
    Inconsistent observations or impossible transfers make affected balances
    unresolved for the remainder of this run, rather than choosing a fact.
    Unknown/missing non-asserted scope, roles, types and values never change state.
    Each gap is a stable `frame:index:code` or `initial:code` string. Indices
    are zero-based in the input frame sequence. `shares` contains only exact,
    independently valid per-group quantities, in input order.
    """
    balances = {}
    gaps = []
    shares = []
    conflicted = set()
    if initial is not None:
        if not isinstance(initial, Mapping):
            gaps.append('initial:invalid_mapping')
        else:
            for key, raw in initial.items():
                if (not isinstance(key, tuple) or len(key) != 2 or
                        not all(isinstance(part, str) and part for part in key)):
                    gaps.append('initial:invalid_key')
                    continue
                n = _amount(raw)
                if n is None or n < 0:
                    gaps.append('initial:invalid_count')
                    conflicted.add(key)
                    continue
                balances[key] = n
    # Accept a single semantic frame as well as an ordered collection.
    if hasattr(frames, 'predicate') and hasattr(frames, 'roles'):
        frames = (frames,)
    try:
        iterator = iter(frames)
    except TypeError:
        return Simulation(balances, tuple(gaps + ['frames:invalid_sequence']), ())
    for i, frame in enumerate(iterator):
        def gap(code):
            gaps.append(f'frame:{i}:{code}')
        if getattr(frame, 'scope', None) != 'asserted':
            gap('scope_not_asserted')
            continue
        predicate = getattr(frame, 'predicate', None)
        if predicate not in ('count', 'transfer', 'share'):
            gap('unsupported_predicate')
            continue
        roles = _roles(frame)
        if roles is None:
            if predicate == 'transfer':
                # The affected participants cannot be determined.
                balances.clear()
            gap('invalid_or_duplicate_roles')
            continue
        allowed = {'owner', 'subject', 'item', 'amount'}
        if predicate == 'transfer':
            allowed.add('recipient')
        if predicate == 'share':
            allowed.add('groups')
        if set(roles) - allowed:
            if predicate == 'transfer':
                balances.clear()
            gap('unrecognized_role')
            continue
        owner = _owner(roles)
        item = _item(roles.get('item'))
        if owner is None or item is None:
            if predicate == 'transfer':
                # An unresolved actor or item could affect any held balance.
                balances.clear()
            gap('unresolved_owner_or_item')
            continue
        key = owner, item
        if predicate == 'share':
            groups = _number(roles.get('groups'))
            if groups is None or groups.denominator != 1 or groups <= 0:
                gap('invalid_groups')
                continue
            amount = _number(roles['amount']) if 'amount' in roles else balances.get(key)
            if amount is None or amount < 0 or key in conflicted:
                gap('share_amount_unresolved')
                continue
            if key in balances and amount > balances[key]:
                gap('share_exceeds_balance')
                continue
            shares.append(amount / groups)
            continue
        amount = _number(roles.get('amount'))
        if amount is None or amount < 0:
            if predicate == 'transfer':
                recipient = _entity(roles.get('recipient'))
                if recipient is None:
                    for old in tuple(balances):
                        if old[1] == item:
                            balances.pop(old)
                else:
                    balances.pop(key, None)
                    balances.pop((recipient, item), None)
            gap('invalid_amount')
            continue
        if predicate == 'count':
            if key in conflicted or key in balances and balances[key] != amount:
                balances.pop(key, None)
                conflicted.add(key)
                gap('inconsistent_count')
            else:
                balances[key] = amount
            continue
        recipient = _entity(roles.get('recipient'))
        if recipient is None:
            for old in tuple(balances):
                if old[1] == item:
                    balances.pop(old)
            gap('unresolved_recipient')
            continue
        destination = recipient, item
        if key in conflicted or destination in conflicted:
            balances.pop(key, None)
            balances.pop(destination, None)
            conflicted.update((key, destination))
            gap('transfer_conflicting_balance')
            continue
        if key in balances and balances[key] < amount:
            balances.pop(key, None)
            balances.pop(destination, None)
            conflicted.update((key, destination))
            gap('transfer_exceeds_balance')
            continue
        if key == destination:
            continue
        if key in balances:
            balances[key] -= amount
        else:
            gap('source_balance_unknown')
        if destination in balances:
            balances[destination] += amount
        else:
            gap('recipient_balance_unknown')
    return Simulation(balances, tuple(gaps), tuple(shares))
