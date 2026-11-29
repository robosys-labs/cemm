# CEMM Grounded Nucleus — Milestone 23

## First principle: a concept is an accumulated world model, not a dictionary entry

An unknown label may denote a conceptual identity whose meaning emerges from known relationships. Keep that identity in the source graph, attach compatible native relationships, retain the unknown dependencies, and refine the same identity through subsequent experience. A concept handle is not itself a fact, material object, or event.

Milestone 23 adds source-local conceptual reference, compositional specialization from existing taxonomy, and read-only native interaction rehearsal. It does not add a radiation-specific vocabulary entry. This is experimental source-relative reasoning, not a complete world simulator or a solved natural-language parser.

```python
from cemm_grounded import Engine, Ref, atom

with Engine() as e:
    e.read('Radiation is heat energy that travels through space.')
    print(e.concept_grounding('radiation'))
    print(e.ask('Is radiation heat energy?'))
    motion = atom('motion', subject=Ref('radiation', 'kind'),
                  route=Ref('space', 'kind'))
    print(e.simulate_interaction(motion))
    e.read('It travels through air.')
    print(e.concept_grounding('radiation'))
```

`concept_grounding` exposes attestation, taxonomy, source meanings, role requirements, rehearsal and unresolved dependencies. Rehearsal checks typed native contracts, constraints and guards and exposes conditional effects; it does not assert facts or execute events. Contextual role requirements constrain an unknown concept but are not independent positive taxonomy proofs. An actual event still requires grounded actual participants.

The compound constructor licenses a uniquely supported specialization from existing or source-backed taxonomy, not from an arbitrary unknown modifier. It preserves the exact compound identity and provenance and does not infer reverse synonymy. English lexical seed unchanged. The native seed adds a spatial-participant category to allow energy as well as physical things to participate in motion. This is an explicit ontology modeling decision, not quantitative physical simulation.

Run from this directory with standard-library Python:

```sh
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/concept_convergence23.py evaluation/concept_convergence23.json
PYTHONPATH=. python evaluation/diagnose22.py evaluation/diagnostic_m23_development.json
PYTHONPATH=. python evaluation/benchmark.py evaluation/milestone23_results.json
PYTHONPATH=. python evaluation/run_holdout.py evaluation/holdout23_results.json
PYTHONPATH=. python evaluation/generalization18.py evaluation/generalization_m23_directional.json
PYTHONPATH=. python evaluation/generalization19.py evaluation/generalization_m23_lexical.json native
```

Journal profile 23; earlier journals require source replay into the new profile. See VALIDATION.md for actual outcomes and limitations. No additional runtime dependencies.
