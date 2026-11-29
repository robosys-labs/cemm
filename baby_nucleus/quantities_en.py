"""Decode positive English inventory reports with explicit owners and quantities."""
import re
from fractions import Fraction

from .model import Frame, Mention, Observation


_WORD = r"[^\W\d_]+(?:[-'’][^\W\d_]+)*"
_SMALL = dict(zip(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(),
    range(20),
))
_TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
_FRACTIONS = {"half": 2, "halves": 2, "third": 3, "thirds": 3, "quarter": 4, "quarters": 4,
              "fourth": 4, "fourths": 4, "fifth": 5, "fifths": 5, "eighth": 8, "eighths": 8}
_PRONOUNS = set("i me you he him she her it we us they them someone somebody anyone anybody everyone everybody nobody something nothing who what".split())
_NONITEMS = set("a an the and or of per than at to from each few many much some more less fewer other several another half dozen couple pair only".split())
_IRREGULAR = {"people": "person", "children": "child", "men": "man", "women": "woman", "mice": "mouse",
              "buses": "bus", "pies": "pie", "ties": "tie", "cookies": "cookie", "movies": "movie"}
_COUNT = {"has", "had", "owns", "owned"}
_GIVE = {"gives", "gave", "hands", "handed"}
_RECEIVE = {"receives", "received"}
_SHARE = {"shares", "shared", "divides", "divided", "splits", "split"}


def _under_hundred(words):
    if len(words) == 1:
        return _SMALL.get(words[0], _TENS.get(words[0]))
    if len(words) == 2 and words[0] in _TENS and 1 <= _SMALL.get(words[1], 0) <= 9:
        return _TENS[words[0]] + _SMALL[words[1]]
    return None


def _cardinal(words):
    if len(words) >= 2 and 1 <= _SMALL.get(words[0], 0) <= 9 and words[1] == "hundred":
        if len(words) == 2:
            return _SMALL[words[0]] * 100
        rest = words[3:] if words[2] == "and" else words[2:]
        tail = _under_hundred(rest)
        return _SMALL[words[0]] * 100 + tail if tail is not None and tail > 0 else None
    return _under_hundred(words)


def _amount(text):
    if re.fullmatch(r"[0-9]+(?:[./][0-9]+)?", text):
        try:
            return Fraction(text)
        except ZeroDivisionError:
            return None
    mixed = re.fullmatch(r"([0-9]+) ([0-9]+)/([0-9]+)", text)
    if mixed:
        whole, part, denominator = map(int, mixed.groups())
        return whole + Fraction(part, denominator) if 0 < part < denominator else None
    if not re.fullmatch(r"[a-z]+(?:[ -][a-z]+)*", text):
        return None
    words = text.replace("-", " ").split()
    if words[-1] in _FRACTIONS:
        denom = _FRACTIONS[words[-1]]
        prefix, whole = words[:-1], 0
        if "and" in prefix:
            cut = len(prefix) - 1 - prefix[::-1].index("and")
            whole, prefix = _cardinal(prefix[:cut]), prefix[cut + 1:]
            if whole is None or not prefix:
                return None
        part = 1 if not prefix or prefix in (["a"], ["an"]) else _cardinal(prefix)
        plural = words[-1].endswith("s")
        if part is None or plural != (part != 1):
            return None
        return whole + Fraction(part, denom)
    if words in (["a"], ["an"], ["no"]):
        return Fraction(0 if words == ["no"] else 1)
    value = _cardinal(words)
    return Fraction(value) if value is not None else None


def _item(noun):
    if not re.fullmatch(_WORD, noun) or noun in _NONITEMS or noun in _PRONOUNS:
        return None
    if noun in _IRREGULAR:
        noun = _IRREGULAR[noun]
    elif noun.endswith("ies") and noun not in {"series", "species"}:
        noun = noun[:-3] + "y"
    elif noun.endswith(("ches", "shes", "sses", "xes", "zzes")):
        noun = noun[:-2]
    elif len(noun) > 1 and noun.endswith("s") and not noun.endswith(("ss", "us", "is")) and noun not in {"news", "series", "species"}:
        noun = noun[:-1]
    return Mention(noun, ("kind",))


def _counted(phrase, *, allow_no=False):
    quantity, _, noun = phrase.rpartition(" ")
    item = _item(noun)
    if not quantity or item is None or quantity == "no" and not allow_no:
        return None
    # A fraction of a single named unit is an absolute amount. A fraction of
    # the inventory needs a balance and is outside this observation's meaning.
    fractional_unit = re.fullmatch(r"(.+?) (?:of )?an?", quantity)
    if fractional_unit:
        quantity = fractional_unit[1]
        if not ("/" in quantity or "." in quantity or quantity.split()[-1] in _FRACTIONS):
            return None
    value = _amount(quantity)
    if value is None:
        return None
    return item, Mention(str(value), ("number",))


def _person(label):
    normalized = label.casefold()
    if (label[:1].isupper() and re.fullmatch(_WORD, label)
            and normalized not in _PRONOUNS | _NONITEMS | {'all', 'away', 'back', 'out', 'up'}):
        return Mention(normalized)
    return None


def _observation(predicate, **roles):
    return (Observation((Frame(predicate, tuple(roles.items())),)),)


def decode_quantity(text: str) -> tuple | None:
    if not isinstance(text, str) or not 0 < len(text) <= 512:
        return None
    line = " ".join(text.split()).removesuffix(".")
    parts = line.split(" ", 2)
    if len(parts) != 3:
        return None
    label, verb, body = parts
    verb = verb.casefold()
    subject = _person(label)
    if subject is None:
        return None
    if verb in _COUNT:
        counted = _counted(body.casefold(), allow_no=True)
        if counted:
            item, amount = counted
            return _observation("count", subject=subject, item=item, amount=amount)
    elif verb in _GIVE | _RECEIVE:
        marker = 'from' if verb in _RECEIVE else 'to'
        transfer = re.fullmatch(r'(.+) ' + marker + r' (' + _WORD + r')', body, re.I)
        if transfer:
            goods, other = transfer.groups()
        elif verb in _GIVE:
            other, _, goods = body.partition(" ")
        else:
            return None
        other, counted = _person(other), _counted(goods.casefold())
        if other and counted:
            giver, recipient = (other, subject) if verb in _RECEIVE else (subject, other)
            item, amount = counted
            return _observation("transfer", subject=giver, recipient=recipient, item=item, amount=amount)
    elif verb in _SHARE:
        division = re.fullmatch(r"(.+?) (?:equally|evenly) (among|amongst|between|into) (.+)", body.casefold())
        if not division:
            return None
        goods, marker, group_phrase = division.groups()
        groups = _counted(group_phrase)
        if not groups or (marker == "into" and groups[0].label not in {"group", "part", "portion", "share"}):
            return None
        count = groups[1]
        if not count.label.isdecimal() or int(count.label) == 0:
            return None
        remainder = re.fullmatch(r"(?:the remaining|the rest of the|all (?:of )?the) (" + _WORD + r")", goods)
        if remainder:
            item = _item(remainder[1])
            if item:
                return _observation("share", subject=subject, item=item, groups=count)
        counted = _counted(goods)
        if counted:
            item, amount = counted
            return _observation("share", subject=subject, item=item, groups=count, amount=amount)
    return None
