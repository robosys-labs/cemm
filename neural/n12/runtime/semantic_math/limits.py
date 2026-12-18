"""Per-operation resource policy, separate from the native language semantics.

Legacy defaults preserve earlier experiment receipts. Applications may replace
these limits for a work unit; a refused work unit is not a negative world fact.
None means the caller delegates that resource to the host rather than imposing
an additional runtime limit. Policies are scoped and never alter stored data.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass, fields


class ResourceLimitExceeded(ValueError):
    def __init__(self, resource, limit, actual, message):
        self.resource, self.limit, self.actual = resource, limit, actual
        super().__init__(message)

    def data(self):
        return {"status": "resource_exhausted", "resource": self.resource,
                "limit": self.limit, "actual": self.actual, "meaning": "no semantic conclusion"}


@dataclass(frozen=True)
class ExecutionLimits:
    snapshot_entities: int | None = 256
    snapshot_cells: int | None = 4096
    program_roles: int | None = 32
    program_inputs: int | None = 32
    program_writes: int | None = 64
    expression_nodes: int | None = 512
    expression_depth: int | None = 24
    codec_nodes: int | None = 512
    codec_depth: int | None = 24
    projection_evidence: int | None = 4096
    projection_rules: int | None = 256
    rule_premises: int | None = 8
    event_batch: int | None = 32
    atom_arguments: int | None = 32
    evidence_parents: int | None = 32
    embedded_statements: int | None = 128
    interpretation_events: int | None = 64
    interpretation_statements: int | None = 128
    definition_rules: int | None = 64
    consequence_definitions: int | None = 128

    def __post_init__(self):
        for field in fields(self):
            value = getattr(self, field.name)
            if value is not None and (type(value) is not int or value < 1):
                raise ValueError("resource limits must be positive integers or null")

    def data(self):
        return asdict(self)


_CURRENT = ContextVar("cemm_execution_limits", default=ExecutionLimits())


def current_limits():
    """Return the immutable active policy for scoped execution/cache identity."""
    return _CURRENT.get()


def check_limit(resource, actual, message):
    limit = getattr(_CURRENT.get(), resource)
    if limit is not None and actual > limit:
        raise ResourceLimitExceeded(resource, limit, actual, message)


@contextmanager
def execution_limits(policy):
    if not isinstance(policy, ExecutionLimits):
        raise TypeError("expected an explicit execution resource policy")
    token = _CURRENT.set(policy)
    try:
        yield policy
    finally:
        _CURRENT.reset(token)
