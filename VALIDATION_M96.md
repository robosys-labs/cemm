# M96 — Narrative continuity, temporal qualification and target category learning

## Scope

Paired development comparison against the supplied M95 implementation. No seed changes, external dependencies, frozen benchmark manifest changes or reinstatement of retired suites. Native historical relationships remain descriptive, not executed event occurrences. This is a bounded repair, not a general narrative interpreter.

## Results

| Measure | M95 | M96 |
|---|---:|---:|
| Historical target questions (supported or probable-supported) | 3/7 | 7/7 |
| Unsupported positives on no-positive controls | 4/13 | 0/13 |
| Acquired variants of one category definition | 1/3 | 3/3 |
| Retained category variants after reopening | 1/3 | 3/3 |
| Realistic frozen answerable questions correct | 4/25 | 4/25 |
| Appropriate abstentions | 10/10 | 10/10 |
| Source units with lexical graph candidates | 7/40 | 8/40 |
| Adaptive lexical teaching/correction/transfer/retention | 5/6 each | 5/6 each |
| Approved-source acquisition | 2/2 | 2/2 |
| Adaptive consequence acquisition/correction/transfer/retention | 4/4 each | 4/4 each |
| Active integrity suite | 45/45 | 51/51 |

M96 narrative target results comprise five supported and two probable-supported answers. No events were executed in the paired narrative episodes. A no-positive control represents a question without adequate support, not necessarily a logically false proposition. The three learning trials use the same concept in separate fresh stores with different wording; they are not three independently learned concepts. The baseline has two trials that were never acquired; its withdrawal-to-provisional count therefore cannot establish successful withdrawal for those two. In M96 all three acquisitions survive reopening, transfer and return to provisional after withdrawal. Existing adaptive learning evaluations remain unchanged. The realistic benchmark remains an observation, not a release gate. The beaver-purpose scoring mismatch documented in M95 remains unchanged; manual review counts the additional purpose answer as structurally correct (5/25), without modifying the frozen scorer.

## Changes

- Preserve explicit past scope for seeded completed surface forms and selected copular/possessive past forms. Apply the same past scope to supported inverted questions. Historical facts do not imply present facts.
- Keep discourse references from positive past propositions accessible without asserting their nested propositions in present time. Use known living-entity evidence for animate pronouns as a soft preference, not an absolute identity rule.
- Use native place-selection facets and frame checks for bounded bare destination expressions. Retain unresolved initial adverb-like fragments as open scope rather than swallowing them into a destination name. Exact source-owned place references can be used by corresponding native questions.
- Share target-specific category decoding between reviewed clarification and external learning. When ordinary decoding cannot recover a category, an explicitly requested learning target may be anchored to a bare subject of an indefinite classification complement. Reject competing entity identity and validate native category relation. No general article-free category assumption or automatic proper-name reclassification.
- Expose the open-scope flag in native graph alternative inspection.

## External passage observation

In the frozen Aesop passage, “He went sadly home.” now has alternatives `past(go(subject=dog,destination=home))` and `past(go(subject=nice piece,destination=home))`. Previously it had no graph candidate. Scope remains open; the actual antecedent is not established and the realistic questions do not improve. In the controlled narrative “A dog once had a bone. He went to a room.” the dog movement question is probable-supported and its historical possession is supported. Neither present possession nor bone movement receives a positive answer.

## Reproduction

From M96 root:

```sh
PYTHONPATH=. python -m unittest discover -s tests
PYTHONPATH=. python evaluation/narrative96.py evaluation/narrative96_replay.json
PYTHONPATH=. python evaluation/realistic91.py evaluation/realistic96_replay.json
PYTHONPATH=. python -m evaluation.adaptive92 evaluation/adaptive92_replay.json
PYTHONPATH=. python -m evaluation.adaptive93 evaluation/adaptive93_replay.json
```

To compare M95, run the M96 narrative script with M95 on PYTHONPATH, in a neutral working directory. See `evaluation/narrative96_m95.json`, `evaluation/narrative96_m96.json`, `evaluation/realistic96_m96.json`, `evaluation/adaptive92_m96.json`, `evaluation/adaptive93_m96.json`, and `evaluation/tests96_active.txt` for executed receipts. Frozen manifest SHA-256: `3d7e90e303695f100af63de12ba2af8e8883c174882c3f0920a929ed182c5dea`.

## Limitations / next work

No general tense/aspect model or causal chronology inferred; same-form or ambiguous completed verbs may remain open. Animate-reference evidence is heuristic, not calibrated. The reader still uses conceptual kind handles in these examples, not independently grounded instance identities for every narrative participant. An intervening undecodable sentence can prevent later pronoun binding. Unknown modifiers may still withhold an answer entirely. Next: retain persistent source-owned actor identities and locally scoped unknown relations, so relevant evidence survives unrelated gaps; then measure learning from realistic narrative explanations, transfer and selective repair. No performance improvement claimed. Retired construction tests were not rerun.
