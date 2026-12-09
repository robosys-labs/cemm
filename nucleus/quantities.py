"""Exact unit-aware arithmetic dispatched explicitly, never from source code."""
from fractions import Fraction
import operator
import re
from .model import Number


UNITS = {
    "": (Fraction(1), ""), "count": (Fraction(1), ""),
    "s": (Fraction(1), "s"), "second": (Fraction(1), "s"), "seconds": (Fraction(1), "s"),
    "min": (Fraction(60), "s"), "minute": (Fraction(60), "s"), "minutes": (Fraction(60), "s"),
    "h": (Fraction(3600), "s"), "hour": (Fraction(3600), "s"), "hours": (Fraction(3600), "s"),
    "day": (Fraction(86400), "s"), "days": (Fraction(86400), "s"),
    "week": (Fraction(604800), "s"), "weeks": (Fraction(604800), "s"),
    "m": (Fraction(1), "m"), "mm": (Fraction(1,1000), "m"), "cm": (Fraction(1, 100), "m"), "km": (Fraction(1000), "m"),
    "mi": (Fraction(201168,125), "m"),
    "kg": (Fraction(1), "kg"), "g": (Fraction(1, 1000), "kg"),
    "m/s": (Fraction(1), "m/s"), "km/h": (Fraction(5,18), "m/s"),
    "L/s": (Fraction(1), "L/s"), "kg/s": (Fraction(1), "kg/s"),
    "L": (Fraction(1), "L"), "l": (Fraction(1), "L"), "ml": (Fraction(1, 1000), "L"), "mL": (Fraction(1, 1000), "L"),
    "K": (Fraction(1), "K"), "°C": (Fraction(1), "K"), "°F": (Fraction(5, 9), "K"),
    "delta_K": (Fraction(1), "delta_K"), "delta_°C": (Fraction(1), "delta_K"),
    "delta_°F": (Fraction(5, 9), "delta_K"),
    "delta_K/s": (Fraction(1), "delta_K/s"),
}

# Absolute temperatures and temperature differences have distinct native
# dimensions. An offset applies to a temperature reading, never to a change.
_TEMPERATURE_OFFSETS = {"K": Fraction(0), "°C": Fraction(27315, 100),
                        "°F": Fraction(45967, 180)}
_DECIMAL = r'[+\-−]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)'
_SCALAR = re.compile(r'(' + _DECIMAL + r')(?:[eE]([+\-−]?[0-9]+))?')
_SCIENTIFIC = re.compile(r'(' + _DECIMAL + r')\s*[×x*]\s*10\s*(?:\^\s*([+\-−]?[0-9]+)|([⁺⁻]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+))')
_SUPERSCRIPT = str.maketrans('⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻', '0123456789+-')
_RATE_DIMENSIONS = {'m', 'L', 'kg', 'delta_K'}


def exact_number(words_or_text):
    """Decode a bounded scalar spelling without binary floating point.

    Decimal, signed and base-ten scientific forms share the same exact native
    Number representation. This does not evaluate expressions, join separated
    digits, interpret uncertainty, or infer a value from an unknown unit.
    """
    text = words_or_text if isinstance(words_or_text, str) else ' '.join(map(str, words_or_text))
    text = text.strip()
    match = _SCALAR.fullmatch(text)
    if match:
        coefficient, exponent = match.groups()
    else:
        match = _SCIENTIFIC.fullmatch(text)
        if not match:return None
        coefficient, ordinary, raised = match.groups()
        exponent = ordinary if ordinary is not None else raised.translate(_SUPERSCRIPT)
    coefficient = coefficient.replace('−', '-')
    exponent = (exponent or '0').replace('−', '-')
    # Check before int/Fraction or exponentiation; all source arithmetic is
    # bounded even if Python permits a much larger integer allocation.
    if len(coefficient) > 130 or len(exponent.lstrip('+-')) > 3:
        raise ValueError('numeric_literal_budget')
    power = int(exponent)
    if abs(power) > 128:raise ValueError('numeric_literal_budget')
    value = Fraction(coefficient) * (Fraction(10) ** power)
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > 4096:
        raise ValueError('numeric_literal_budget')
    return value


def split_quantity(words, surfaces):
    """Separate a scalar/scale prefix from its longest licensed unit suffix.

    The adapter supplies unit spellings; native symbols are also accepted.
    Joining punctuation within a suffix supports ``° C`` and ``m / s`` from
    owned source tokens without rewriting the source or merging numerals.
    """
    words = list(words)
    for i in range(1, len(words)):
        suffix = [str(w) for w in words[i:]]
        joined = ' '.join(suffix)
        compact = ''.join(suffix)
        unit = next((surfaces[key] for key in (joined.casefold(), compact.casefold())
                     if key in surfaces), None)
        if unit is None and compact in UNITS and compact:unit = compact
        if unit is not None:return words[:i], unit
    return None


def parse_quantity(words, surfaces, numbers=None):
    """A quantity's lexical scalar and unit, prior to native normalization."""
    parts = split_quantity(words, surfaces)
    if parts is None:return None
    prefix, unit = parts
    value = exact_number(prefix)
    if value is None and len(prefix) == 1 and numbers:
        value = numbers.get(str(prefix[0]).casefold())
    return Number(value, unit) if value is not None else None


def canonical(number):
    if not isinstance(number, Number):
        raise TypeError("Expected a typed exact Number")
    factor, unit = UNITS.get(number.unit, (Fraction(1), number.unit))
    return Number(number.value * factor + _TEMPERATURE_OFFSETS.get(number.unit, 0), unit)


def difference_unit(unit):
    """Expected native dimension for a change in the given state unit."""
    entry = UNITS.get(unit)
    if entry is None:return None
    return 'delta_K' if entry[1] == 'K' else entry[1]


def as_difference(number):
    """Interpret an explicitly described amount of change, without offsets.

    The caller establishes difference context (for example, ``by 2 °C``).
    Endpoint readings must instead use canonical(), which preserves offsets.
    """
    if not isinstance(number, Number):raise TypeError('Expected a typed exact Number')
    if number.unit not in UNITS:raise ValueError('Unknown difference dimension')
    return canonical(Number(number.value, 'delta_' + number.unit)) if number.unit in _TEMPERATURE_OFFSETS else canonical(number)


def calculate(operation, left, right):
    a, b = canonical(left), canonical(right)
    if operation in {'add', 'sub'} and 'K' in {a.unit, b.unit}:
        if operation == 'sub' and a.unit == b.unit == 'K':
            return Number(a.value - b.value, 'delta_K')
        if a.unit == 'K' and b.unit == 'delta_K':
            return Number(a.value + b.value if operation == 'add' else a.value - b.value, 'K')
        if operation == 'add' and a.unit == 'delta_K' and b.unit == 'K':
            return Number(a.value + b.value, 'K')
        raise ValueError('Incompatible absolute temperature operation')
    if operation == "pow":
        if b.unit or b.value.denominator!=1 or not 1<=b.value<=8:
            raise ValueError("Power requires a bounded positive integer")
        exponent=int(b.value)
        # Powers of canonical dimensions retain exact dimensions. Do not
        # admit arbitrary unit strings as physical dimensions.
        base,sep,prior=a.unit.partition('^')
        if base and (base not in {v[1] for v in UNITS.values()} or sep and (not prior.isdigit() or not 1<=int(prior)<=64)):
            raise ValueError("Unknown powered dimension")
        power=exponent*(int(prior) if sep else 1)
        if power>64:raise ValueError("Dimension exponent budget")
        if max(a.value.numerator.bit_length(),a.value.denominator.bit_length())*exponent>4096:
            raise ValueError("Power value budget")
        return Number(a.value**exponent,base+(f'^{power}' if base and power!=1 else ''))
    if operation in {"add", "sub", "lt", "le", "eq", "ge", "gt"}:
        if a.unit != b.unit:
            raise ValueError("Incompatible dimensions")
        result = {"add": operator.add, "sub": operator.sub, "lt": operator.lt,
                  "le": operator.le, "eq": operator.eq, "ge": operator.ge,
                  "gt": operator.gt}[operation](a.value, b.value)
        return result if isinstance(result, bool) else Number(result, a.unit)
    if operation == "mul" and (not a.unit or not b.unit):
        return Number(a.value * b.value, a.unit or b.unit)
    if operation == "div" and (not b.unit or a.unit == b.unit):
        return Number(a.value / b.value, "" if a.unit == b.unit else a.unit)
    if operation == "div" and a.unit in _RATE_DIMENSIONS and b.unit=="s":
        return Number(a.value / b.value,a.unit+"/s")
    if operation == "mul":
        for rate,elapsed in ((a,b),(b,a)):
            if rate.unit.endswith('/s') and rate.unit[:-2] in _RATE_DIMENSIONS and elapsed.unit=="s":
                return Number(rate.value * elapsed.value,rate.unit[:-2])
    raise ValueError("Operation outside the bounded scalar profile")


def quantity_unit(value):
    """Canonical physical dimension of an exact or symbolic quantity.

    Qualitative scales are retained as given; never invent numeric endpoints.
    Unknown unit labels are not silently treated as a new physical dimension.
    """
    from .model import Atom, Ref
    if isinstance(value,Number):
        return UNITS[value.unit][1] if value.unit in UNITS else None
    if isinstance(value,Atom) and value.predicate=='quantity_scale':
        unit=dict(value.roles).get('unit')
        if isinstance(unit,Ref) and unit.sort=='unit' and unit.name in UNITS:
            return UNITS[unit.name][1]
    return None


def interval_compatible(expected_unit,lower,upper):
    """True for dimensionally consistent bounds, false for contradictory
    bounds, None for an ungrounded property/unit. Symbolic ordering is a
    source description, not a numeric assertion of size or distance.
    """
    a,b=quantity_unit(lower),quantity_unit(upper)
    if a is None or b is None or expected_unit is None:return None
    if a!=b or a!=expected_unit:return False
    if isinstance(lower,Number) and isinstance(upper,Number):
        return canonical(lower).value<=canonical(upper).value
    return True
