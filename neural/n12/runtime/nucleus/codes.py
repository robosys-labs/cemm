from dataclasses import dataclass,fields,is_dataclass
from enum import Enum,IntEnum

@dataclass(frozen=True,slots=True)
class Atom:
    id:int
    def __post_init__(self):
        if type(self.id) is not int:raise TypeError(C.E154)

# Numeric protocol. External diagnostic descriptions live in the adapter.
class C(Enum):
    E001, SUPPORT, LAMBDA, FORALL, EXISTS, ALPHA_RENAMING, BOUND, FREE = range(1, 9)
    E009, E010, ORDERED, COUNT_IN, E013, AND, OR, E016 = range(9, 17)
    BEFORE, AFTER, E019, ADDRESS, E021, SAMPLE_STATE, SHAPE, E024 = range(17, 25)
    E025, CONTRAST, E027, E028, E029, OBSERVATION_OFFER, DOMAIN, STATE = range(25, 33)
    E033, E034, EXAMPLE, E036, GROW, E038, UNRESOLVED_DEPENDENCY, E040 = range(33, 41)
    E041, E042, VIA, E044, SET, E046, WHEN, E048 = range(41, 49)
    UNRESOLVED_WRITE, E050, E051, SCHEMA, INDUCED, INSTRUMENTED, PARTIAL = range(49, 56)
    E056, CORRESPONDS, E058, E059, TRANSITION, E061, E062, E063 = range(56, 64)
    ABSENT, E065, E066, E067, E068, E069, E070, IN = range(64, 72)
    ALIGNMENT, E073, E074, E075, E076, ACTUAL, LEARNED_CONTRACTS, SOURCE = range(72, 80)
    OPEN_SLOT, E081, E082, E083, E084, E085, INPUT, UTTERANCE = range(80, 88)
    OCCURS, DESCRIBES, SURFACE, E091, LEARNED, E093, E094, E095 = range(88, 96)
    E096, E097, NOT, SAME, PREDICATE, SLOT, E102, PROJECTED = range(96, 104)
    ASSERT, DENY, E106, SEQUENCE, E108, E109, E110, INTERPRETED = range(104, 112)
    E112, E113, E114, E115, RULE_INVOCATION, ABSTRACTION, E118, OBSERVED = range(112, 120)
    NATIVE, FORM, E122, E123, E124, E125, E126, LIMIT = range(120, 128)
    INCONSISTENT, E129, SUPPORTED, E131, CONFLICT, REFUTED, AMBIGUOUS, OPEN = range(128, 136)
    E136, E137, FIELD, E139, E140, E141, E142, E143 = range(136, 144)
    E144, E145, FACET, E147, E148, E149, E150, RETAINED = range(144, 152)
    E152, E153, E154, E155, E156, E157, E158, E159 = range(152, 160)
    E160, E161, E162, MEASURE, CALL, READING, TRACE = range(160, 167)
    LIKE, CONTAINS, ADD, SUB, READ, INVOKE, TRIAL = range(167,174)

def time_of(t=0,**kw):return t
def sign_of(sign=True,**kw):return sign

def validate(x):
    if x is None or type(x) in (bool,int,float,C,Atom) or isinstance(x,IntEnum):return
    if type(x) is type and x in (bool,int,float,C,Atom,tuple):return
    if type(x) in (tuple,frozenset):
        for v in x:validate(v)
    elif type(x) is not type and is_dataclass(x):
        for field in fields(x):validate(getattr(x,field.name))
    else:raise TypeError(C.E154)
