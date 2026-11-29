# Milestone 18 — validation, scope and remaining barriers

## Reproduction

Python 3.13.5, local standard library. No network or external model is required to
run the evaluation. Run from the unpacked release root:

```sh
python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/benchmark.py evaluation/reproduced_m18.json
PYTHONPATH=. python evaluation/run_holdout.py evaluation/reproduced_mask_holdout.json
PYTHONPATH=. python evaluation/external_holdout.py evaluation/reproduced_external_dev.json
PYTHONPATH=. python evaluation/generalization18.py evaluation/reproduced_generalization.json
PYTHONPATH=. python evaluation/time_read.py evaluation/reproduced_timing.json
(cd cemm_grounded && sha256sum -c ../evaluation/runtime18.sha256)
```

To compare against the earlier M17 zip, unpack it into a separate directory.
Run the same scripts with `PYTHONPATH=/absolute/path/to/m17` and confirm their
reported profile is `grounded-episode/17`. Do not overwrite reference receipts.
For timing comparisons run the two processes sequentially, not concurrently.
The runtime hash manifest was created before external holdout retrieval and
new directional case generation. Its own SHA256 is
`b4d8f107fa82e11bb055642c7365a6699c46e3508053fd960a1aa73bd3687cd2`.
All runtime file hashes were rechecked after evaluation. No runtime or seed edits
were made after freeze. The external corpus is purposive, not statistically random,
and not a third-party benchmark. It is small and cannot establish broad accuracy.

## Native corrections

* Distinct directional, destination and transfer contracts. Motion toward or away
  from an anchor has no arrival effect; an actual occurrence can invalidate an
  old location when the new location is unknown. This is not trajectory simulation.
* Property intervals retain property expressions and exact or symbolic bounds.
  Exact endpoints are compared in canonical units. Symbolic values remain
  qualitative; no invented numerical conversion or ordering is asserted.
* Demonstrative designations use a compatible prior situation's trace or event
  identity with source provenance. A prior source with a retained gap is not a
  naming candidate. Multiple compatible leaves remain unresolved. This handles a
  bounded immediately preceding naming situation, not universal discourse anaphora.
* The generic cause composition no longer converts every nominal factor to a
  happening. Only a known process/event can supply a happening without a separate
  lexical action. Unknown complements remain scoped holes.
* `World.fork()` uses the read-only episode seed and frozen trace records, copying
  mutable state. Temporary action assumptions explicitly detach the seed before
  changes. Direct external mutation of seed dictionaries is not supported; ordinary
  `deepcopy` still has normal independent-copy semantics. This is not persistent
  structural sharing for all world state.
* Seed additions include a small scientific/geographical taxonomy, direction
  markers, quantitative units and tide-level dimensions. These were added using
  the prior development corpus. Their coverage cannot be claimed as fresh learning.
  No new runtime module, third-party package or source-specific full-sentence rule.
  Runtime physical source lines: 7716 -> 7944 (+228, 2.95%); core seed bytes:
  82583 -> 88910 (+6327).

## Regression control

All **28/28** invariant tests passed. All previous 21 tests were retained;
seven added tests cover nonarrival, exact interval compatibility, symbolic range
non-invention, verified situation identity, ambiguous naming abstention, marked
open operands with clarification and isolated speculative state. The earlier
historical tests absent from the original M15 archive still cannot be audited.

| Content masking | Earlier development | M18 development | Earlier holdout | M18 holdout |
|---|---:|---:|---:|---:|
| 50% | 6/6 | 6/6 | 6/6 | 6/6 |
| 60% | 10/10 | 10/10 | 7/10 | 7/10 |
| 80% | 5/5 | 5/5 | 4/5 | 4/5 |
| Total | 21/21 | 21/21 | 17/21 | 17/21 |

These existing bounded causal/result and maintenance profiles are resolved after
explicit teaching, not autonomous recovery of arbitrary omitted knowledge.

## New post-freeze directional trial

Four new combinations of subject/action/destination are evaluated against the same
frozen M17 and M18 engines. Every two-of-three content-word mask is enumerated,
plus unmasked and fully content-masked stress cases. Articles and directional
markers are retained (the masks are not fractions of every word in the sentence).
The independent graph oracle uses `motion(subject, toward/away_from)` and rejects
both unsupported arrival and opposite direction. It requires exact graph matching,
complete native answer, replay verification, no outstanding gaps or clarification,
and no false foil before or after clarification. Nonces and expected responses
are deterministic, with random seed 182628. Source text is not rewritten.

| Mask | M17 resolved | M18 resolved | M18 initial retained graph/fragment |
|---|---:|---:|---:|
| 0% | 0/4 | 4/4 | 4/4 |
| 66.7% | 0/12 | 12/12 | 12/12 |
| 100% (stress) | 0/4 | 4/4 | 4/4 |
| Total | 0/20 | 20/20 | 20/20 |

Neither engine completed an arrival or opposite-direction foil in these cases.
M18 median initial read time for the 66.7% mask cases was 3.87 ms in the paired
trial. This demonstrates held-out lexical/operand composition within a bounded
relationship family, not broad construction or world-domain generalization.
Teaching provides the actual unknown category/action; information cannot be
inferred uniquely merely from the percentage of known words. The 100% case
retains grammatical anchors and does not demonstrate learning without evidence.

## Reused external development corpora

| Corpus and outcome | M17 | M18 |
|---|---:|---:|
| Original water cycle: structural complete / partial / unresolved | 3 / 4 / 4 | 3 / 4 / 4 |
| Former fresh 8-sentence control: grounded / partial / unresolved | 0 / 3 / 5 | 5 / 0 / 3 |

Newly grounded descriptions on the reused 8-sentence set include a possible fault
length interval, tidal directional motion under generic temporal conditions,
explicit naming of a prior movement, and a nominal earthquake cause. These are
source-status counts, not independently established exact translations. The
three remaining failures concern reciprocal relative movement, nested event
identification and compound spatial modification. The former holdout is now
clearly a development set because it informed implementation changes.

## Truly unseen external prose: frozen runtime

Six public agency pages from five topic areas (astronomy, metrology, public
health, wind energy, weather) were selected after runtime freeze, yielding seven
verbatim sentences including one contiguous two-sentence excerpt. The source
URLs, text, predeclared human semantic obligations, native probes and foils are in
`evaluation/generalization18.py`. No teaching, rewriting, or runtime adjustment
was allowed. This is a small purposive diagnostic, not a randomized sample.

| Outcome | M17 | M18 |
|---|---:|---:|
| Fully grounded sources | 0/7 | 0/7 |
| Partial sources | 1/7 | 1/7 |
| Unresolved sources | 6/7 | 6/7 |
| Predeclared native positive probes verified | 1/4 | 1/4 |
| False positive foil queries completed | 0/4 | 0/4 |

The one correct native answer is Earth's moon count. The word `moon` still needs
category grounding, so the source is partial. The four probes assess selected
semantic obligations, not whole-sentence comprehension. Two sources have no
adequate native probe in the current profile; their obligations remain recorded
and their sentences count in the full external denominator. The source-relative
report is distinct from proof verification, which validates the retained
interpretation rather than independently certifying translation. No blanket
false-positive rate can be inferred from four negative controls.

Observed failure traces in M18:

| Source | Gap | Root limitation |
|---|---|---|
| Moon | copular_complement_unresolved | progressive event plus rate/distance modifier |
| Earth | unknown category | taxonomy clarification, count graph retained |
| Metrology | nominal_budget | relational property owner, grouped digits, compound unit |
| Hygiene | invalid_kind | coordinated subjects and participial state, multiple objects |
| Wind | nominal_budget | compound nominal and nested relative-clause ownership |
| Lightning (first sentence) | copular_complement_unresolved | passive event with temporal subordinate |
| Lightning (second sentence) | unresolved_nominal:lightning discharge | missing compound head grounding, shared controlled effect |

Recognized word coverage improved in the Moon/metrology examples without improving
semantic decoding. The dominant limitation is whole-clause candidate segmentation
and closure when multiple scope and nominal constraints interact. The next
fundamental direction is a single incremental, typed partial-meaning constraint
worklist across clause/nominal boundaries, sharing the existing native contracts,
with alternative interpretations and evidence tracked without asserting unowned
operands. Do not add a special construction merely to pass one of these sentences.
These are future priorities, not implemented functionality in this release.

## Performance

Seven-run medians, same harness and interpreter, separate sequential processes:

| Development set | M17 median ms | M18 median ms | Ratio |
|---|---:|---:|---:|
| 8 sentences | 187.896 | 83.666 | 2.25x |
| 11 sentences | 389.095 | 120.398 | 3.23x |

Raw timings are in `evaluation/timing17.json` and `evaluation/timing18.json`.
Read times exclude report construction and proof verification. These local
wall-clock values are not throughput guarantees. The prior controlled mask
benchmark was run concurrently with other diagnostic trials and its timings
should not be used as a controlled speed comparison. The runtime is not proven to
scale to large documents or knowledge bases.

## Compatibility and limitations

Journal profile is `grounded-episode/18`; old journals are not migrated silently.
Preserve old records and lessons and replay into a new journal. No automatic
migration is supplied. The bounded English adapter is not a multilingual parser.
Exact arithmetic does not model arbitrary physical laws. Native proof checking
is not an independent natural-language translation certification. Arbitrary
unknown terms can be underdetermined even if many words are known. The release
supports reliable controlled directional recovery after teaching; it does not
establish unrestricted external-prose generalization or complete multilingual
language acquisition. No tests were removed from M17.
