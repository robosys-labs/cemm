"""Exact unit-aware arithmetic dispatched explicitly, never from source code."""
from fractions import Fraction
import operator
from .model import Number


UNITS = {
    "": (Fraction(1), ""), "count": (Fraction(1), ""),
    "s": (Fraction(1), "s"), "second": (Fraction(1), "s"), "seconds": (Fraction(1), "s"),
    "min": (Fraction(60), "s"), "minute": (Fraction(60), "s"), "minutes": (Fraction(60), "s"),
    "h": (Fraction(3600), "s"), "hour": (Fraction(3600), "s"), "hours": (Fraction(3600), "s"),
    "day": (Fraction(86400), "s"), "days": (Fraction(86400), "s"),
    "week": (Fraction(604800), "s"), "weeks": (Fraction(604800), "s"),
    "m": (Fraction(1), "m"), "mm": (Fraction(1,1000), "m"), "cm": (Fraction(1, 100), "m"), "km": (Fraction(1000), "m"),
    "kg": (Fraction(1), "kg"), "g": (Fraction(1, 1000), "kg"),
    "m/s": (Fraction(1), "m/s"), "km/h": (Fraction(5,18), "m/s"),
    "L/s": (Fraction(1), "L/s"), "kg/s": (Fraction(1), "kg/s"),
    "L": (Fraction(1), "L"), "l": (Fraction(1), "L"), "ml": (Fraction(1, 1000), "L"), "mL": (Fraction(1, 1000), "L"),
}


def canonical(number):
    if not isinstance(number, Number):
        raise TypeError("Expected a typed exact Number")
    factor, unit = UNITS.get(number.unit, (Fraction(1), number.unit))
    return Number(number.value * factor, unit)


def calculate(operation, left, right):
    a, b = canonical(left), canonical(right)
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
    if operation == "div" and a.unit in {"m","L","kg"} and b.unit=="s":
        return Number(a.value / b.value,a.unit+"/s")
    if operation == "mul":
        for rate,elapsed in ((a,b),(b,a)):
            if rate.unit in {"m/s","L/s","kg/s"} and elapsed.unit=="s":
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
