"""Exact values for cemm-ember: booleans, entity labels, quantities.

Quantities are Fractions with a unit string. Units canonicalise only through
explicitly taught conversions (alias -> canonical, scale); no unit ontology is
seeded. Arithmetic is exact and returns None (unresolved) on unit/type errors
rather than guessing.
"""
from dataclasses import dataclass
from fractions import Fraction


class _Unknown:
    def __repr__(self):
        return 'UNKNOWN'


UNKNOWN = _Unknown()


@dataclass(frozen=True)
class Qty:
    amount: Fraction
    unit: str = ''

    def __post_init__(self):
        object.__setattr__(self, 'amount', Fraction(self.amount))
        if not isinstance(self.unit, str):
            raise TypeError('unit must be a string')

    def __repr__(self):
        return f"{self.amount}{self.unit or ''}".strip() or '0'


def Q(amount, unit=''):
    """Quantity constructor. Floats are rejected: exactness is the contract."""
    if isinstance(amount, float):
        raise TypeError('floats are not exact; use int, Fraction or str')
    return Qty(Fraction(amount), unit)


def normalize(v):
    """User value -> canonical internal value (bool | str | Qty)."""
    if type(v) is bool or isinstance(v, str):
        return v
    if isinstance(v, Qty):
        return v
    if isinstance(v, float):
        raise TypeError('floats are not exact')
    if isinstance(v, (int, Fraction)):
        return Qty(Fraction(v), '')
    raise TypeError(f'unsupported value {v!r}')


def canonical_unit(unit, conversions):
    if unit in conversions:
        return units_canonical(unit, conversions)
    return unit, Fraction(1)


def units_canonical(unit, conversions):
    """(canonical unit, scale from canonical-expression to unit).

    conversions: {alias: (canonical, scale)} meaning 1 alias = scale canonical.
    Chains are followed with a cycle guard.
    """
    scale = Fraction(1)
    seen = set()
    while unit in conversions and unit not in seen:
        seen.add(unit)
        unit, s = conversions[unit]
        scale *= s
    return unit, scale


def to_canonical(q, conversions):
    if not isinstance(q, Qty):
        return q
    cu, s = units_canonical(q.unit, conversions)
    return Qty(q.amount * s, cu)


def encode_value(v):
    if type(v) is bool:
        return ['b', v]
    if isinstance(v, str):
        return ['e', v]
    if isinstance(v, Qty):
        return ['q', str(v.amount), v.unit]
    raise TypeError(repr(v))


def decode_value(x):
    tag = x[0]
    if tag == 'b':
        return bool(x[1])
    if tag == 'e':
        return str(x[1])
    if tag == 'q':
        return Qty(Fraction(x[1]), x[2])
    raise ValueError(f'bad encoded value {x!r}')


def encode_addr(addr):
    return [encode_value(addr[0]), [encode_value(k) for k in addr[1:]]]


def decode_addr(x):
    return (decode_value(x[0]),) + tuple(decode_value(k) for k in x[1])


def encode_snapshot(snap):
    return [[encode_addr(a), encode_value(v)] for a, v in snap.items()]


def decode_snapshot(rows):
    return {decode_addr(a): decode_value(v) for a, v in rows}


def add(a, b, conv):
    a, b = to_canonical(a, conv), to_canonical(b, conv)
    if not (isinstance(a, Qty) and isinstance(b, Qty)) or a.unit != b.unit:
        return None
    return Qty(a.amount + b.amount, a.unit)


def sub(a, b, conv):
    a, b = to_canonical(a, conv), to_canonical(b, conv)
    if not (isinstance(a, Qty) and isinstance(b, Qty)) or a.unit != b.unit:
        return None
    return Qty(a.amount - b.amount, a.unit)


def mul(a, b, conv):
    a, b = to_canonical(a, conv), to_canonical(b, conv)
    if not (isinstance(a, Qty) and isinstance(b, Qty)):
        return None
    unit = '*'.join(u for u in (a.unit, b.unit) if u)
    return Qty(a.amount * b.amount, unit)


def div(a, b, conv):
    a, b = to_canonical(a, conv), to_canonical(b, conv)
    if not (isinstance(a, Qty) and isinstance(b, Qty)) or b.amount == 0:
        return None
    if not a.unit or not b.unit:
        unit = a.unit or b.unit
    elif a.unit == b.unit:
        unit = ''
    else:
        unit = f'{a.unit}/{b.unit}'
    return Qty(a.amount / b.amount, unit)


def compare(op, a, b, conv):
    """Comparisons only within one canonical unit (or both dimensionless)."""
    a, b = to_canonical(a, conv), to_canonical(b, conv)
    if isinstance(a, Qty) and isinstance(b, Qty):
        if a.unit != b.unit and not (a.unit == '' or b.unit == ''):
            return None
        x, y = a.amount, b.amount
    elif type(a) is type(b) and type(a) in (bool, str):
        x, y = a, b
    else:
        return None
    op = {'<': 'lt', '<=': 'le', '>': 'gt', '>=': 'ge', '==': 'eq', '=': 'eq',
          '!=': 'ne'}.get(op, op)
    return {'lt': x < y, 'le': x <= y, 'gt': x > y, 'ge': x >= y,
            'eq': x == y, 'ne': x != y}[op]


def same_value(a, b, conv):
    a, b = to_canonical(a, conv), to_canonical(b, conv)
    return a == b
