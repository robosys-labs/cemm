# M110 — Continuous dialogue perspective and source-owned utterances

## Architecture

M109's sentence segmentation treated punctuation inside quotes as ordinary sentence boundaries and could concatenate the trailing part of an utterance with independent narration. Its primary situated scoped join also assumed that the speaker preceded the speech verb. M110 recognizes balanced source quotation spans before splitting units, ignores word-internal apostrophes as delimiters, and retains an unfinished quotation as a single open span. Consecutive explicit reports remain separate, and a comma-delimited interrupted attribution retains both quoted portions. A cursor over source intervals avoids allocating a set of every character. The native scoped composer accepts prefix, postposed and interrupted attributions using original source tokens and their offsets. It recognizes a named vocative only when it resolves to a unique established compatible person, and rejects a conflict with an explicit address. No recipient is inferred merely from the recent topic or a preceding speech turn.

Within one directly attributed quote, punctuation-delimited utterances reuse the existing scoped operand constructor with the same speaker and recipient. Questions, requests, negative requests and attributed assertions retain their separate native force. Outer perspective is restored. The native speech tree contains the conjunction of utterances, not a new set of asserted states or executed events. In the explicitly owned multi-utterance case, an unresolved utterance retains its semantic fragment as an open attachment. Existing grounded-subtree projection can recover the independently decoded prefix as attributed speech (not naked content); the source remains partial. Later unknown content does not prevent retrieval of that prefix. Later utterances following an unresolved one are not independently projected by this new path. Scope guards still exclude unresolved/ambiguous recipients and unlicensed witnesses. The source receipt contains exact speaker and explicit address spans and utterance token-span lists. This is bounded segmentation and contextual composition, not arbitrary dialogue pragmatics.

Four existing Python modules changed, net +141 runtime LOC. No seed changes, new runtime modules or external dependencies.

## Paired native dialogue diagnostics

The identical `evaluation/utterance110.py` ran using M109 and final M110. M109: 0/7 answerable queries; M110: 7/7. The seven probes include one mixed-force quotation, one interrupted attribution, one postposed attribution, one named vocative, two questions on the same pair of explicitly addressed consecutive turns, and one independently recoverable attributed prefix. These are six authored diagnostic passages (one reused for two questions), not a blind external benchmark. All 28 unrelated/naked-state/action controls on these cases were nonpositive in both versions. On a further four scope-control passages, 3/4 M109 and 4/4 M110 abstained on all three queries per passage. In particular, the malformed source `Alice says to Bob, "You are warm. A child opens a box.` made M109 return supported to `Does a child open a box?`; M110 returns unknown. The incomplete quote does not establish an actual action. In the evaluated cases no durable entities/events were created.

The learning episode `Alice says to Bob, "You are warm. You dax the box."` retains the reported warmth as a partial agreement and the unknown action as a learning requirement. One reviewed lesson `Dax means close.` yields the full conjunction with closed agreement. Correction to `Dax means opens.` replaces the reported operation; withdrawal restores the partial report and the learning need. M109 returned unknown throughout the corresponding episode. No unquoted state/action was asserted. The lesson uses the same durable Engine journal; the reader still conservatively regenerates its source after revisions.

## Frozen realistic external replay

Same source manifest and deterministic scorer, situated profile. M109 and M110 both 7/25 graded, 6/25 agreement-based correct, 10/10 appropriate abstentions. All 35 question grades unchanged. The number of lexical graph-bearing units remains 14. The quote boundary correction changes source segmentation from 40 to 42 units, so a rate comparison must use the respective denominators. Specifically the actual Peter Rabbit excerpt now keeps the complete interrupted speech together, the following standalone quotation together, and the later basket-taking narration independent (M109 joined parts of those regions). The garden permission question remains unknown: Mrs. Rabbit's identity, implicit group audience and nested permission/prohibition/possessives remain ungrounded. No claim of recovering the external instruction or increasing broad comprehension.

## Adaptive learning and integrity

Final runtime: all six lexical acquisition, correction, transfer and restart-retention episodes, 2/2 approved-source acquisitions, 4/4 consequence-learning episodes with correction, transfer and restart retention. No stale effects or unconditional positives in the tested cases. Raw final adaptive protocol receipts in `evaluation/adaptive110_situated/`. The full active suite passed 119/119 in one run (83.834 seconds). After that run, an additional unbalanced-quotation subcase and a naked action check were added to an existing test; all six utterance tests passed on the strengthened test file (7.963 seconds). No runtime changed after the full test run. The previous false assertion is also directly covered by the paired evaluator. See `evaluation/tests110_final.txt` and `evaluation/tests110_utterance.txt`.

## Reproduce

```sh
PYTHONPATH=. python evaluation/utterance110.py evaluation/utterance110_m110.json
PYTHONPATH=/absolute/path/to/M109 python evaluation/utterance110.py evaluation/utterance110_m109.json
PYTHONPATH=. python evaluation/realistic91.py evaluation/realistic110_situated.json --situated
PYTHONPATH=. python evaluation/adaptive103.py evaluation/adaptive110_situated
PYTHONPATH=. python -m unittest discover -s tests -v
```

## Limitations and next priorities

The primary situated profile remains opt-in. Quotation segmentation is a bounded non-nested delimiter scanner, not complete typographic analysis; nested quotations, ambiguous apostrophes, embedded reporting verbs, multiple speakers within a quotation and other punctuation conventions require further work. Explicit established speakers/recipients or uniquely grounded named vocatives are required; bare follow-up quotes and implicit dialogue audiences are not resolved automatically. The multiple-utterance composition is limited to native decodable content and cannot infer dialogue authority, compliance, group-to-member permission or arbitrary speaker intent. The underlying graph still uses serial providers and replays passages after learning. No production performance improvement or general language comprehension improvement is claimed. The next highest-value target is source-owned implicit participant/relationship activation with explicit competing scopes, and using the shared native situation to resolve follow-up references and ordinary state/action fragments rather than introducing another separate dialogue decoder.
