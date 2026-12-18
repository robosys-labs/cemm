"""CEMM 1.3. The native interface can run without the optional experiment client."""
from .nucleus import Nucleus, Answer, ask
from .logic import Kind, Ref, T, F, U, B

_client = ("Learner", "Scene", "Reading", "Prediction")
__all__ = ("Nucleus", "Answer", "ask", "Kind", "Ref", "T", "F", "U", "B") + _client

def __getattr__(name):
    if name not in _client:
        raise AttributeError(name)
    from . import learning
    globals()[name] = getattr(learning, name)
    return globals()[name]
