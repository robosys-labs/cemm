# M94 — Meaning-first foundational correction

## Basis and scope

M93 archive is the baseline. The preceding 44-unit audit motivated the work. The changes are in the existing native language adapter, meaning search, graph scope review, continuous reader and unit segmenter. No seed JSON, dependencies, or runtime module additions. No historical brittle tests were restored. Net runtime growth: 220 physical Python lines across five modules, including comments and whitespace.

## Final frozen realistic benchmark

Same manifest SHA-256 `3d7e90e303695f100af63de12ba2af8e8883c174882c3f0920a929ed182c5dea` and same 25 answerable / 10 unanswerable questions. Deterministic grading remains unchanged.

| Metric | M93 | Final M94 |
|---|---:|---:|
| Correct graded answers | 1/25 | 4/25 |
| Correct agreement-based answers | 1/25 | 3/25 |
| Additional correct provisional answer | 0 | 1 |
| Missed answerable questions | 24 | 21 |
| Appropriate abstentions | 10/10 | 10/10 |
| Lexical graph candidate units | 3/44 | 7/40 |
| Reading exceptions | 0 | 0 |

M94: dog 0/5, beaver 3/5, moon 1/5, rabbit 0/5, spending 0/5. Supported answers: lodges are structures; interior structure warm; Moon has core. Provisional binding: beavers live in waterways. Segmentation changed only because the honorific boundary handling now retains names. Candidate count is diagnostic, not comparable as an exact fixed denominator. An intermediate run had 8/40 graph candidate units; explicit past-scope protection reduced the final count to 7/40 without changing answers. This is a development corpus used to diagnose failures, not a blind holdout or population accuracy estimate.

## Changes and paired audit

`evaluation/foundation94.py` is an observational replay, with raw proposals, source alternatives, consensus, query answer, and learning targets in `foundation94_m93.json` and `foundation94_m94.json`. It runs against either version.

- Known bare mass and plural operands no longer need articles to participate in possession. Unknown bare complement ambiguity is kept open; `has gone` cannot be promoted to possession. Explicit count retains the native count-bound contract; known plural morphology normalizes only when the category has evidence.
- Subject temporal adjuncts do not erase the participant. `A dog once had a bone` retains a past-scoped possession; it does not support a current possession claim. Full dog passage retains a past relation to the opaque nominal `nice piece`, with attachment unresolved; meat and dinner are not fully understood. Whole-passage graph retention remains limited.
- Unknown plural category hypotheses and compound nominal head classification become usable; `Lodges are structures` and the full lodge sentence now support the matching question. The exact ungrounded label is retained; lexical equivalence between arbitrary unknown singular/plural forms is not asserted.
- Contiguous genitive apostrophe-s is distinguished from a quotation. The exact genitive identity is retained. A query-local capitalized head can address that source identity, without establishing global aliases or generic Moon possession.
- Known marked frame patterns can generate relations such as `live(subject=beavers, place=waterways)`. Trailing supplementary material is retained, not asserted. The existing lexical domain check remains in the shared add path. Known ordered native frames can retain a matrix relation with a bounded, deferred attachment; purposes remain open.
- Lexical evidence now uses anchor 1.0, content tokens 0.75, articles/punctuation 0.05, other function words and listed temporal adjuncts 0.35 instead of uniform 0.55; classification article prior reduced from 2.0 to 0.5. These are uncalibrated heuristic ranking features, not confidence probabilities or authorization to remove governing negation/modality.
- Source-consensus local question retrieval uses native structural matching over positively owned common roots. It permits exact conceptual answer references, not guessed instances. It is a provisional, noncommitted answer path; opposing matching negation, multiple bindings, and unsupported scopes block it. This does not replace the strict proof system. Pronoun-specific full path requirements remain.
- Shared source concepts feed the existing learning-target mechanism. An acquired definition for `norvel` is reusable by the original reader. No independent store or new fact admission path is introduced.

## Integrity and learning

42/42 tests passed (34 inherited, eight added invariant tests); all old construction-specific gates remain retired. The added tests protect local semantic retention, aspect, counts, negation, modality, disjunction, historical/current distinction, contradiction, source acquisition and sentence boundaries. No expected numeric candidate scores or external benchmark outcomes are unit-test assertions.

| Learning evaluation | M93 | M94 |
|---|---:|---:|
| Original reader repaired after one lexical lesson | 5/6 | 5/6 |
| Corrected, transferred, retained | 5/6 each | 5/6 each |
| Approved-source definitions acquired | 2/2 | 2/2 |
| Consequence models acquired, corrected, transferred, retained | 4/4 each | 4/4 each |
| Stale consequences after correction | 0 | 0 |
| Incorrect scope / unconditional positives in explanation diagnostics | 0 / 0 | 0 / 0 |

Learning is still constrained to reviewed lessons and supported approved-source contracts. No general learning-rate improvement or production performance gain is claimed. Timing was measured under concurrent local evaluation and is not suitable for comparative latency claims.

## Reproduction

From package root, run `PYTHONPATH=. python -m unittest discover -s tests -v`, `PYTHONPATH=. python evaluation/realistic91.py evaluation/replay.json`, `PYTHONPATH=. python evaluation/adaptive92.py evaluation/lexical_replay.json`, `PYTHONPATH=. python evaluation/adaptive93.py evaluation/explanation_replay.json`, and `PYTHONPATH=. python evaluation/foundation94.py evaluation/paired_trace.json`.

## Limitations and next work

The changes still rely on bounded English recognition heuristics and separate existing decoder/graph pathways. Unknown compound nominal relations, temporal/adverb attachment, arbitrary possessives, coordinated events, pronoun tracking, narrative events and instructional prose remain incomplete. The explicit `once had` fix is not a universal tense model. Source agreement can represent an opaque classification rather than independently grounded world truth. Unknown action senses still need stronger fragment construction. Source-local query addresses are limited and not general coreference. Selection weights are not learned. The final benchmark is only 16%; 21 answerable questions remain missed. Prioritize recursive role activation with open operands, source-level semantic identity and transfer from ordinary explanations; improve question interpretation using shared semantic construction rather than further standalone retrieval heuristics. Dependency-selective repair remains outstanding. Retired tests were not rerun.
