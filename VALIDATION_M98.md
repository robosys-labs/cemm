# M98 — Source-owned contextual activation

## Scope

M97 source and realistic corpus are the baseline. Source-owned lexical senses, nominal hypotheses, and typed role candidates are activated before full proposition search. This breaks the dependency on previous successfully composed propositions for some contextual noun evidence. It does not solve generalized joint semantic composition. All activation records are nonasserting. Existing native graph/proof pathways remain responsible for usable answers. The historical concept-level WH query now targets the native historical relation with an appropriate variable sort instead of requiring an executed situation.

Changes: `meaning_search.py`, `meaning_graph.py`, `continuous_meaning.py`, `composition.py`. Net runtime +210 lines (222 additions, 12 removals). No new seed vocabulary, runtime modules or dependencies. The English activation pass is bounded to 96 tokens and nominal spans of up to four words; each native role retains at most four candidate operands. Source spans are local to each unit. The lexical index is cached and invalidated on knowledge revision; no new persistent knowledge is introduced by activation itself. The existing reviewed journal and full passage rebase are retained.

## Frozen realistic evaluation

Same manifest SHA256 `3d7e90e303695f100af63de12ba2af8e8883c174882c3f0920a929ed182c5dea`, same questions and scorer. Five public-source passages, 40 source units, 25 answerable questions and 10 unanswerable controls.

| Metric | M97 | M98 |
|---|---:|---:|
| Correct frozen graded | 4/25 | 5/25 |
| Correct strict | 3/25 | 4/25 |
| Missed graded | 20/25 | 19/25 |
| Scorer incorrect | 1/25 | 1/25 |
| Appropriate abstention | 10/10 | 10/10 |
| Source units with lexical graph candidates | 8/40 | 9/40 |

The unchanged scorer-incorrect beaver purpose response structurally represents increasing the depth of water; manual inspection counts 5/25 -> 6/25, not a change to the frozen score. The additional correct answer is the inner core's solid state. Dog, Peter Rabbit and spending passage scores remain zero. Activation cannot be counted as comprehension: 38/40 M98 units have nominal hypotheses, 22/40 have open contracts, 17/40 have open contracts but no native graph candidate at all. M97 did not expose the same chart so these chart counts do not establish paired coverage improvement by themselves.

## Direct observations

`evaluation/activation98.py` runs identical cases against both versions and captures full source rows, questions and learning receipts:

* `A dog blarked a norvel. A child had norvel.` — M97 unknown, M98 partial agreement on historical possession. Source-only noun mention from unit 0 survives and helps unit 1. A reviewed definition `Norvel is a device.` grounds the existing reader, and withdrawal returns it to partial agreement without source mutation. No present-tense fact or actual event is inferred.
* `Rabbits lived in a sand-bank.` — the M97 English historical WH query fails; M98 retrieves `sand-bank` via source-relative native proof. No executed event is introduced. Present location remains unknown.
* `The warm, weathered interior wall is flarn.` — M98 retrieves the partial nominal state. Negative, modal, fictional, disjunctive and competing-description controls do not produce positive answers in the selected tests. This projection is a deliberately bounded definite affirmative matrix nominal property heuristic, not general scope induction.
* The actual rabbit passage produces a counted nominal hypothesis `little rabbits` (count 4) in unit 0, then a contextual subject candidate for `live` in unit 1, with the marked location `sand-bank`. No complete proposition, group membership, or location answer is produced.
* In the actual beaver coordination unit, `live` and `eat` contracts both have `beavers` as a source-supported possible subject. The place/object remain open. No full coordinated meaning is achieved.

## Learning and integrity

Final active suite: 61/61 passed (57 inherited, 4 new); `evaluation/tests98_active.txt`. Four new tests protect source ownership, nonassertion, historical retrieval, correction/withdrawal and selected scope contrasts. No retired gates reinstated. Adaptive92: 5/6 interactive lessons, corrections, transfers and restart retention; 2/2 approved source acquisition/transfer/restart; no stale positives in tested controls. Adaptive93: 4/4 consequence acquisition, corrections, transfers and retained models; no incorrect scope, stale effects, unconditional positives or actual events. All final scripts exited zero. No latency improvement claimed; runtime timings in receipts were obtained during concurrent local test runs and are not comparable performance measurements.

## Reproduction

From milestone root:
```
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/realistic91.py evaluation/realistic98_replay.json
PYTHONPATH=. python evaluation/activation98.py evaluation/activation98_replay.json
PYTHONPATH=. python evaluation/adaptive92.py evaluation/adaptive92_replay.json
PYTHONPATH=. python evaluation/adaptive93.py evaluation/adaptive93_replay.json
```
For M97 paired activation replay use absolute `PYTHONPATH` pointing to the extracted M97 directory, run the M98 evaluation script from a neutral directory. Receipts included. M98.patch includes source/tests/evaluation script/docs, not generated receipts.

## Limitations and next experiment

Source preactivation consumes nominal familiarity and supports bounded property projection, but the open-role inventory is still diagnostic/provisional; a generalized joint constraint solver does not yet consume all its candidates to produce connected meanings. Nominal hypotheses are generated by existing lexical recognition plus bounded delimiters; they can contain unresolved or incorrectly attached tokens. Exact shorter definite-reference suffixes are local hypotheses, not independently identified instances or acquired synonyms. The plural count hypothesis is not a proven group or entity count. Contextual reference evidence and role ordering remain heuristic and may miss valid senses. Guarded property projection uses a bounded set of scope exclusions, not a complete guarantee against arbitrary embedded scope. Unknown native operation senses and lexical mappings persist. The question correction covers historical kind-level WH queries, not general interrogative/declarative unification. No broad performance or generalization claim. The next foundational experiment must feed activated native contracts into a common joint role/scope constraint computation using existing graphs, then test on the same unmodified failing narrative paragraphs before adding more language handling.
