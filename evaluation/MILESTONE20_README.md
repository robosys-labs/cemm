# CEMM Grounded Nucleus — Milestone 20

Standard-library Python engine for source-relative native meaning, reviewed
lexical acquisition, constrained composition and replay-verifiable answers.
This release continues Milestone 19. No network, model or external dependency
is required to execute the packaged experiments.

## Changes

- Raw source-word lexical availability, with original spans, non-overlapping
  multiword matches, separate content/function counts and pre-read snapshots.
- Native role contracts narrow the possible meaning of an unresolved action
  across repeated uses, subject to an explicit shared-sense hypothesis. The
  resulting candidates are reviewable suggestions, never automatic bindings.
- Independent positive siblings survive incomplete coordinated and causal
  scopes without projecting uncertain disjunctions or dependent references.
- Unknown exact singular labels are not destructively stemmed. Explicit
  classification can preserve an asserted relationship between opaque concepts
  while requesting their missing category grounding.

## Grounding-aware reading

```python
from cemm_grounded import Engine
from cemm_grounded.inspection import source_coverage
with Engine() as c:
    sentence = 'Water is very blarpy, and ice is cold.'
    print(source_coverage(c.w, sentence))  # before reading
    c.read(sentence)
    print(c.grounding_report(include_prefix=True))
```

`source_coverage` reports **lexical availability**, not proof that each word's
contextual sense has been correctly selected. Counts exclude punctuation; an
orthographic contraction, hyphenated form or grouped number is one source unit.
The nonfunction denominator includes unclassified unknown words. The index is
conservative and does not enumerate every grammatical construction (for example,
`type of` can be recognized compositionally while `type` lacks a lexical anchor).
The optional prefix report replays within the current journal revision. It is
not a historical snapshot of what was known before later reviewed lessons.
For causal evaluation, capture `source_coverage` immediately before each read.

## Reproduce

```sh
python -m unittest discover -s tests -v
sha256sum -c evaluation/runtime20.sha256
sha256sum -c evaluation/holdout20.sha256
PYTHONPATH=. python evaluation/generalization20.py evaluation/reproduced_external20.json external
PYTHONPATH=. python evaluation/generalization20.py evaluation/reproduced_shared20.json shared
PYTHONPATH=. python evaluation/benchmark.py evaluation/reproduced_masked.json
PYTHONPATH=. python evaluation/run_holdout.py evaluation/reproduced_prior_holdout.json
PYTHONPATH=. python evaluation/generalization18.py evaluation/reproduced_directional.json
PYTHONPATH=. python evaluation/generalization19.py evaluation/reproduced_native.json
```

The initial frozen M20 runtime differs from the final runtime only in
`language.py`. In a **separate copy** of the archive, `patch -p1 <
evaluation/restore_initial20.patch` (on one shell line) restores the initial
runtime, whose hash manifest is `evaluation/runtime20_initial.sha256`.
The initial receipts and final development reruns are both preserved. To run
the common coverage instrument against M19, unpack the original M19 archive
separately and use its root as `PYTHONPATH` while executing the absolute path
to M20's `evaluation/generalization20.py`.

## Results and limits

44/44 invariant tests. Original controlled benchmarks: 21/21 development,
17/21 vocabulary holdout, 20/20 directional and 60/60 native lexical cases.
New repeated-relation experiment: 12/12 shared-sense candidate domains narrowed
to the intended frame; 10/12 exact recoveries after teaching on the initial
frozen build, 12/12 on the final rerun after fixing label morphology.

The new unrestricted sample has 12 sentences and 14 gold semantic obligations.
On the initial frozen build, 0/12 sentences were fully grounded, 0/12 partial,
and 0/4 mapped native positive probes verified. After reviewing those failures,
the final build retains one partial taxonomy interpretation with a verified
native positive probe. The remaining 11 are unresolved. Ten of 14 obligations
were not mapped to native probes and count as unverified. The final rerun is
not a fresh independent holdout. No claim of reliable unrestricted prose or
universal vocabulary induction is made. See VALIDATION.md.

Journal profile: `grounded-episode/20`. Replay earlier journals into a new
journal; no automatic migration. No seed expansion or new runtime module.
