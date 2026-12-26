"""Input adapters.  Adapters propose graph structure but never answer."""
from .text_en import EnglishAdapter
from .perception import Observation, PerceptionAdapter

__all__ = ["EnglishAdapter", "Observation", "PerceptionAdapter"]

