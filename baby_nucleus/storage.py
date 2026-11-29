"""Lossless JSON for native journal terms and compiled arithmetic programs."""
from dataclasses import fields, is_dataclass
from fractions import Fraction

from .model import Advice, Definition, Entry, Frame, Mention, Naming, Observation, Selection, Unparsed
from .programs import Function, Program, Term


TYPES = {kind.__name__:kind for kind in (
    Advice, Definition, Entry, Frame, Mention, Naming, Observation, Selection, Unparsed,
    Function, Program, Term)}


def encode(value):
    if is_dataclass(value):
        return {"type":type(value).__name__, "fields":{f.name:encode(getattr(value,f.name)) for f in fields(value)}}
    if isinstance(value,tuple):
        return [encode(x) for x in value]
    if isinstance(value,Fraction):
        return {"fraction":str(value)}
    return value


def decode(value):
    if isinstance(value,list):
        return tuple(decode(x) for x in value)
    if isinstance(value,dict):
        if set(value)=={"fraction"}:
            return Fraction(value["fraction"])
        kind = TYPES.get(value.get("type"))
        if kind is None:
            raise ValueError("Unknown native journal term")
        return kind(**{k:decode(v) for k,v in value["fields"].items()})
    return value
