# CEMM Grounded Nucleus — Milestone 24

## Concepts learn through accumulated world relationships

An unfamiliar label may denote a conceptual identity. Its meaning emerges from native relationships, not from a mandatory dictionary definition. Preserve incomplete conceptual relationships and reconnect them when later experience establishes their dependencies. Do not turn provisional roles into facts, or conceptual descriptions into actual occurrences.

M24 introduces source-backed recovery of retained nominal dependencies and bounded recursive classification convergence. Both source provenance and later grounding evidence must support a recovered relationship. Native constraints govern admission; negation, possibility and conditional scope are preserved. Contradictions and withdrawal invalidate affected recoveries. Existing proof and audit infrastructure is reused; no separate truth store or extra English parser is introduced.

```python
from cemm_grounded import Engine, Ref, atom

with Engine() as e:
    e.read('A lerp is blorpy space. A velt is lerp.')
    q = atom('isa', subject=Ref('velt', 'kind'), kind=Ref('space', 'kind'))
    print(e.ask_meaning(q)['status'])  # unknown
    e.read('Blorpy space is space.')
    a = e.ask_meaning(q)
    assert e.verify(a)
    print(e.concept_grounding('lerp'))
    print(e.grounding_report())

with Engine() as e:
    e.read('Radiation is heat energy that travels through space. It travels through air.')
    a = e.ask('Where does radiation travel?')
    assert e.verify(a)
    print(a['bindings'])  # space, air; routes, not an arrival claim
```

The recovery pass is intentionally restricted to retained nonchronological conceptual meanings whose missing dependencies are nominal. Unknown actions and arbitrary property induction are not solved. Explicitly incompatible later classification can block an earlier acquired interaction without destroying its historical evidence. See VALIDATION.md for the remaining concept-versus-instance defect and failed unrestricted prose trials.

Run with standard-library Python from this directory:

```sh
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/convergence24.py evaluation/convergence_m24.json
PYTHONPATH=. python evaluation/diagnose22.py evaluation/diagnostic_m24_development.json
PYTHONPATH=. python evaluation/benchmark.py evaluation/milestone24_results.json
PYTHONPATH=. python evaluation/run_holdout.py evaluation/holdout24_results.json
PYTHONPATH=. python evaluation/generalization18.py evaluation/generalization_m24_directional.json
PYTHONPATH=. python evaluation/generalization19.py evaluation/generalization_m24_lexical.json native
sha256sum -c evaluation/runtime24.sha256
```

Compare M23 using the same convergence24.py with PYTHONPATH set to the M23 directory, running from outside either implementation directory. Older evaluation artifacts are retained for reproducibility. Journal profile 24 requires source replay; no automatic migration. No added runtime dependencies.
