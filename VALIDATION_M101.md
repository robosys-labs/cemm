# M101 — attention-driven native hypothesis construction

## Scope
M100 ranked existing interpretations. M101 extends that state into bounded role-domain prioritization, preservation of independently owned but scope-open roots, and native hypotheses for an unresolved action. This is not a replacement for the serial decoder, not autonomous word-sense acquisition, and not a new parser. No seed or dependency changes.

### Runtime changes
- `meaning_search.activate_source`: keep bounded role domains rather than silently dropping all but four local candidates; prioritize markers, active context and native type compatibility. Record incomplete search domains.
- `meaning_graph`: independent role-address activation from admitted lexical roots; prioritize activated role and frame candidates. Preserve a compatible source-owned prefix as scope-open when remaining attachment is unresolved and previous independent context supports its exact controller/frame. Do not promote it to agreement. For an independently recognized unresolved action, activate frames with compatible role shapes and native participant types; spread one hop from active frame effects/may-change dimensions when the same role address was independently activated. Use `contract_action_options` and pure native interaction rehearsal. Keep unknown reading, do not manufacture lexical evidence or events. Limit prediction to eight frame checks by default, with explicit unsearched alternatives; context cannot rule out inactive frames.
- `grounding`: optional frame restriction on existing action-option computation, defaults unchanged.
- `continuous_meaning`: retain predicted operations as nonlexical, scope-open alternatives only when the original action is unresolved and the searched active domain is not truncated. The same learning-needs interface carries the candidate alternatives without accepting them as lessons. An explicit teaching or withdrawal uses the existing journal and reinterprets the passage.

## Paired authored diagnostics
Reproduce: `PYTHONPATH=/path/to/M100 python evaluation/attention101.py evaluation/attention101_m100.json` and `PYTHONPATH=. python evaluation/attention101.py evaluation/attention101_m101.json`.

| Prior source / subsequent source | M100 contextual operation hypotheses | M101 ordered frame hypotheses |
|---|---|---|
| A child opens a box. A child daxes a box. | none | open 1.7; close 0.25 |
| A child closes a box. A child daxes a box. | none | close 1.7; open 0.25 |
| A machine heats food. A machine vasks food. | none | heat 1.7; cool 0.25 |
| A child daxes a box. | none | none |
| A machine heats food. A machine vasks water. | none | heat 1.1 |

Scores are uncalibrated activation weights, not probabilities of word meaning. All five action examples retain unresolved status before teaching. The contextual candidates are generated before questioning. The competing close/cool frames arise through shared native effect dimensions. The same-participant constraint bounds this spreading. In the different-object thermal example, only the previously activated frame is generated. All contextual alternatives are hypotheses, with unknown alternative explicitly retained.

For the last thermal example, prior context suggests heat; the reader still answers both queried water operations unknown. Reviewed lesson `vasks means cools.` removes the speculative interpretation, and the existing reader answers `Does a machine cool water?` supported, while heating water remains unknown. Withdrawal reopens the action and removes the supported answer. Original source remains unchanged, and there are no executed events. M100 already supports teaching; the new capability is producing and exposing the revisable contextual predictions before teaching. The two opening/closing diagnostic contexts are not evidence of actual word meanings.

## Frozen external benchmark
Same manifest SHA256 `3d7e90e303695f100af63de12ba2af8e8883c174882c3f0920a929ed182c5dea`.

| Metric | M100 | M101 |
|---|---:|---:|
| Graded correct | 6/25 | 6/25 |
| Strict correct | 4/25 | 4/25 |
| Appropriate abstentions | 10/10 | 10/10 |
| Units with lexical graph candidate | 11/40 | 12/40 |
| Units with native operation activation | 22/40 | 22/40 |
| Units with native activation but no graph candidate | 15 | 15 |

The sole added lexical graph candidate is the Aesop source `the dog had meat in his mouth.` The retained native root is past(has(dog, meat)), scope-open because the attachment remains unresolved. It is not a supported assertion or new benchmark answer. Individual dog identities remain unresolved. This benchmark is a frozen development corpus, not a random independent holdout. The manual purpose-answer discrepancy from M95 is not added to the frozen score.

## Learning and integrity
72 active semantic-integrity tests passed (68 inherited + four new). New tests cover context-dependent alternatives, unsearched budget remainder, teaching/withdrawal, and scope-open prefix safety. Existing adaptive92: 5/6 teaching, correction, transfer and retention, 2/2 approved-source acquisition, no stale positive answers or tested scope false positive. Adaptive93: 4/4 acquisition, correction, transfer and retention, zero stale effects, unconditional positives, scope errors or executed events in those cases. Final realistic replay and adaptive suite run against the packaged runtime. Retired historical construction gates remain retired.

Run `PYTHONPATH=. python -m unittest discover -s tests -v`; `PYTHONPATH=. python evaluation/realistic91.py evaluation/realistic101_m101.json`; `PYTHONPATH=. python evaluation/activation98.py evaluation/activation101_m101.json`; analogous `adaptive92.py` and `adaptive93.py`. Raw receipts are in `evaluation/`.

## Limitations and next gate
Net runtime growth: 126 lines across four existing modules. The existing source-owned unknown action and role candidates must be generated first; no unrestricted joint composition or independent instance identities. The attention state is still heuristic, one-hop and bounded; the majority of external sentences remain uncomposed. A scope-open retained tree is a disposable graph hypothesis, not verified source truth; the existing conservative retrieval policy refuses it. No improvement in answer accuracy, production performance, calibration, or unrestricted autonomous acquisition is claimed. Next gate: reuse role-address attention to generate *partial* operation structures directly from independently activated source fragments, before a complete unknown-action root exists; then compare candidate coverage, correction cost and scope integrity on untouched external passages. Stop growing speculative providers if the ablation fails to improve actual external comprehension.
