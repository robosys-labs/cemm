"""Learning transactions.

``LearningLoop`` lives in :mod:`cemm_neon.learn.loop` and is imported
explicitly so the package initializer never creates an import cycle with the
grounding lattice.
"""
from .transaction import LearningTransaction, total_variation

__all__ = ["LearningTransaction", "total_variation"]
