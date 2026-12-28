"""Context manager forbidding U5 pre-trained joint.npz use in native paths."""
from contextlib import contextmanager


@contextmanager
def forbid_u5_weights():
    from cemm_sapiens import proposals
    real_span = proposals.span_evidence
    decoder = None
    try:
        from cemm_sapiens.proposals import decoder as _decoder
        decoder = _decoder
        decoder.model.cache_clear()
    except Exception:
        decoder = None
    try:
        import numpy as np
    except Exception:
        np = None
    real_load = getattr(np, 'load', None) if np is not None else None

    def guarded_load(file, *args, **kwargs):
        name = str(getattr(file, 'name', file)).replace('\\', '/')
        if name.endswith('joint.npz'):
            raise AssertionError(f'U5 pre-trained weights forbidden in native comprehension: {name}')
        return real_load(file, *args, **kwargs)

    def forbidden_span(*args, **kwargs):
        raise AssertionError('U5 span_evidence forbidden in native comprehension')

    if np is not None and real_load is not None:
        np.load = guarded_load
    proposals.span_evidence = forbidden_span
    try:
        yield
    finally:
        if np is not None and real_load is not None:
            np.load = real_load
        proposals.span_evidence = real_span
        if decoder is not None:
            try:
                decoder.model.cache_clear()
            except Exception:
                pass
