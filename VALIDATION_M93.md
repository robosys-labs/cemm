# M93 — Learning consequences from explanatory prose

## Architecture

M92 could acquire reviewed lexical definitions and category descriptions through the continuous reader. Its existing Engine could also retain validated partial action models, but those durable models did not participate in the reader's operation frontier. M93 connects these paths rather than adding a second learning store or an action schema for each word.

- `ContinuousMeaning.acquire()` now uses existing source support acquisition with reader-derived native participant topics, category targets and action hints. The candidate/round budgets are shared. Approved explanation text, not benchmark questions or expected effects, is supplied to the learner.
- The operation frontier revalidates locally retained and durable source-admitted models together. It reports the distinct source receipts and only accepts a modeled reuse when its matched models belong to the approved or local frontier. The existing native simulator evaluates compatible roles, subtype scope and consequences. Effects remain hypothetical, not actual events, unconditional assertions, lexical equivalences or authorization to act.
- `learning_needs()` retains incomplete action identities while attaching known conditional consequences at source-unit/role addresses. When each affected use has partial effect evidence, the next question narrows to the remaining information rather than requiring an entire word definition again.
- `correct_explanation(step, document)` revalidates a reviewed replacement in the source-only prefix and a detached episode before committing the existing `replace` journal operation. It changes one consequence report, not the action identity or participant domain. Other independent reports survive; invalid replacement leaves the old evidence intact. Domain changes need separately reviewed evidence. Withdrawal and reopening use the existing journal.

No seed or language adapter changes, external dependencies, new storage system or LLM were added. Knowledge changes still trigger full continuous-passage regeneration; dependency-selective replay is not implemented.

## Paired adaptive diagnostic

`evaluation/adaptive93.py` contains four authored, initially unknown action episodes: container access, computer availability, device color and water temperature. Each receives one explanatory sentence, then one corrected explanatory sentence. Transfer changes the participant to a compatible subtype; a foil uses an incompatible participant. The input to acquisition does not include any native effect, expected answer or lexical synonym. These are exposed development diagnostics, not an independently sampled general-language benchmark. M92 is also given an explicit existing-Engine acquisition workaround, so the comparison distinguishes missing integration from missing model storage.

| Measurement | M92 | M93 |
|---|---:|---:|
| Correct modeled consequence before explanation | 0/4 | 0/4 |
| Original reader after one explanation | 0/4 | 4/4 |
| Durable model in Engine (M92 workaround included) | 4/4 | 4/4 |
| Original reader after Engine acquisition | 0/4 | 4/4 |
| Fresh subtype transfer before correction | 0/4 | 4/4 |
| Original reader after correction | 0/4 | 4/4 |
| Fresh subtype transfer after correction | 0/4 | 4/4 |
| Correct consequence after reopen | 0/4 | 4/4 |
| Old consequence after correction | 0/4 | 0/4 |
| Incorrect-scope foil with any modeled consequence | 0/4 | 0/4 |
| Positive unconditional state answer | 0/4 | 0/4 |
| Corrected consequence after withdrawal | 0/4 | 0/4 |
| Events created | 0 | 0 |
| Non-progress journal operations per correction | 2 | 1 |

Local observed M93 median acquisition 198.38 ms and correction 71.50 ms (4 two-unit episodes; these calls include reader inspection). M92's acquisition median 15.83 ms does not include its subsequent explicit Engine workaround; its correction median 155.79 ms does not do the same successful repair. These are not controlled speed comparisons. Each M93 acquisition and correction regenerates both units. Ordinary unchanged inspections generate zero new units; no end-to-end dependency-selective speedup is claimed.

## Earlier learning and realism

The M92 adaptive script was rerun: 5/6 authored lexical lessons succeed in the original reader after acquisition, repair, fresh transfer and reopening; all six needs are identified. The access episode still fails natural-language question composition. Both archived public definition lessons succeed after acquisition, transfer and reopen (2/2), with zero wrong-scope positives. No old corrected or withdrawn positive survives. No new public source was retrieved.

Frozen five-passage realistic prose observation (unchanged input manifest): 1/25 correct answerable questions, 10/10 appropriate unknowns, 3/44 source units with lexical graph candidates, zero reading exceptions. This remains identical to M92. It is unassisted reading, not an adaptive teaching benchmark. No improvement to general external comprehension or arbitrary explanatory paraphrase is demonstrated.

## Active integrity gate

34/34 tests passed (29 retained M92 checks plus 5 new checks covering explanatory reuse, subtype scope, atomic correction and reopening, independent contradiction, repeated-source deduplication and zero budget). The retired historical tests are not reinstated as gates.

## Reproduction

From the extracted package root:

```sh
PYTHONPATH=.:tests python -m unittest discover -s tests -v
PYTHONPATH=. python -m evaluation.adaptive93 evaluation/replay93.json
PYTHONPATH=. python -m evaluation.adaptive92 evaluation/replay92.json
PYTHONPATH=. python -m evaluation.realistic91 evaluation/realistic_replay.json
```

M92 baseline: run the same `evaluation/adaptive93.py` by absolute path with `PYTHONPATH` pointing at the extracted M92 package root. The script includes its existing-Engine workaround. Raw receipts and logs are in `evaluation/`.

## Remaining work

Learning still relies on a supported native conditional/participant interpretation and explicit source approval. Partial consequence reuse is not a complete new operation contract; general learning from ordinary multi-paragraph prose, autonomous target retrieval, natural causal paraphrases, and arbitrary conceptual corrections remain open. Add independently collected, staged multi-paragraph learning episodes and measure the amount of reusable knowledge acquired per teacher turn. For performance, replace whole-passage regeneration with dependency-addressed invalidation and re-evaluation while retaining the existing native ownership and scope invariants.
