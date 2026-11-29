# Milestone 17 — validation and limitations

## Reproduction

Executed on Python 3.13.5, using the standard library, in the unpacked release root:

```sh
python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/benchmark.py evaluation/reproduced_m17.json
PYTHONPATH=. python evaluation/run_holdout.py evaluation/reproduced_mask_holdout.json
PYTHONPATH=. python evaluation/external_holdout.py evaluation/reproduced_external_holdout.json
```

The baseline for the fresh external control was the extracted M16 runtime:
`PYTHONPATH=/path/to/m16 python evaluation/external_holdout.py evaluation/reproduced_m16.json`.
The unchanged M16 development and mask reports are preserved in `evaluation/`.
The fresh-control corpus is embedded in its script, with source URLs and a shared
SHA-256 digest in the M16/M17 receipts. It was selected after the runtime changes;
no tuning or lessons were applied to those sources.

## Semantic invariant tests

21/21 passed. The ten added tests cover shared-identity constraint propagation,
nonunique reference abstention, scoped entity restrictions, repair/replay of a nested
unknown action, nonassertion of an incomplete conditional, nonexecuting state domains,
rejection of invalid state domains, shared local temporal reference with modality,
native nominal-gloss equivalence, and exact per-form sense learning across reopen.
The earlier negative external-prose test no longer mandates a failed parse; the
invariant is absence of unjustified actual effects or an ungrounded relationship.
All eleven M16 test cases were retained, with that one negative case revised.
See `evaluation/test_results.txt`. The older suite referenced in M15 was absent
from the supplied archives and could not be audited.

## Vocabulary masking regression control

Exact target native graph with a verified native answer after explicit clarification:

| Content words masked | M16 development | M17 development | M16 holdout | M17 holdout |
|---|---:|---:|---:|---:|
| 50% | 6/6 | 6/6 | 6/6 | 6/6 |
| 60% | 10/10 | 10/10 | 7/10 | 7/10 |
| 80% | 5/5 | 5/5 | 4/5 | 4/5 |
| Total | 21/21 | 21/21 | 17/21 | 17/21 |

The exact target is scored only after reviewed replies supply the unknown action,
property or entity categories. Articles are retained and marked compound names can
be taught as one unit; these percentages do not describe all sentence tokens.
Initial graph/fragment coverage is 19/21 development and 20/21 holdout in M17.
There are still four holdout failures, including compound nominal head/category
boundaries. These are not claims about arbitrary prose at the same mask rate.

M17 development median initial read times are 13.18, 15.86 and 14.62 ms for the
three bands. Median learning plus verification: 88.04, 119.30 and 119.03 ms.
These timings are local wall-clock measurements, not production guarantees.

## Unmodified water-cycle development corpus (11 sentences)

| Outcome | M16 | M17 |
|---|---:|---:|
| Structurally gap-free graph | 1 | 3 |
| Partial native graph or fragment | 1 | 4 |
| Unresolved | 9 | 4 |
| Grounded source status | 1 | 2 |
| Partial source status | 1 | 5 |
| Unresolved source status | 9 | 4 |
| Total read time (ms) | 164.185 | 363.121 |

The source-status metric also checks outstanding clarification, unlike the
structural count. The third gap-free M17 graph still has an unresolved modal
sense. Structural retention measures the available graph/fragment, not
independently assessed translation accuracy. This is a development corpus, not
a fresh held-out benchmark. Examples of substantive changes:

- A process definition preserves the process owner and two typed physical forms.
  Equivalent nominal glosses are checked through native meaning identity.
- A nested causal clause retains the action hole and noun restriction rather than
  reducing the entire sentence to a construction error.
- A phase-range sentence retains a generic temporal relation, shared water
  bearer, and alternative state domain. Modal force still needs resolution.
- A motion-range sentence retains its route and collection of process operands;
  unknown process categories are still outstanding.

Remaining failures involve mixed coordination, nominalized quantities/causal
forces, complex definitional nominal attachment, unknown finite predicate splitting,
and other gaps. No sentence-specific source rule or benchmark answer was added.

## Fresh external control (8 sentences; six episodes)

Verbatim short excerpts from USGS earthquake education and NOAA tide/current
education. Source URLs and per-sentence reasons are in the frozen results.
No source replacements, teaching, or runtime changes based on these results.

| Outcome | M16 | M17 |
|---|---:|---:|
| Structurally gap-free | 1 | 1 |
| Partial graph/fragment | 0 | 2 |
| Unresolved | 7 | 5 |
| Fully grounded source | 0 | 0 |
| Partial source | 1 | 3 |
| Total read time (ms) | 175.445 | 208.960 |

The two new partial fragments are *scope skeletons only*: both matrix and condition
semantics are missing. Their retention is an improved clarification/resumption
boundary, not evidence of transferred semantic comprehension. The one gap-free
structure is a designation with incomplete contextual grounding in both versions.
No new external question-answering accuracy is claimed. This fresh control shows
why broad native nominal composition, reference continuity, path direction and
passive causal relationships must be addressed next. The benchmark is small and
not statistically representative of ordinary prose.

## Code growth, constraints, migration

Runtime Python physical lines 7,414 -> 7,716 (+302, +4.1%). No new runtime module,
third-party dependency, separate language reasoning engine or mathematical solver.
The seed is 2,436 bytes larger. Local shared-predicate resolution uses existing
candidate domains and grounding; arbitrary multi-clause global resolution is not
implemented. State-domain validation accepts concrete known categorical values,
not general variable-valued domain queries or continuous numerical intervals.
The existing mathematical and temporal executors remain in use. No full
multilingual sentence-level benchmark was executed. Language-adapter boundaries
remain English-specific in this release.

External prose reading is slower on the tested development corpus, in part because
more scoped candidate graphs are actually explored and retained. A profiler-driven
candidate pruning/deduplication pass is needed before claiming efficiency for
long prose. The snapshot has no general throughput or memory benchmark.

The journal profile is `grounded-episode/17`. Earlier profiles are deliberately
rejected to avoid silently reinterpreting stored meanings with new contracts.
Preserve the original journal; replay original source records and reviewed lessons
into a new journal. No automatic migration is provided.

A verified native answer confirms consistency with admitted native meaning and
its evidence, not correctness of translating an arbitrary external sentence.
Unrestricted comprehension, universal recovery at 50–80% missing content-word
grounding, full cross-sentence reference convergence, and general multilingual
comprehension remain outstanding.
