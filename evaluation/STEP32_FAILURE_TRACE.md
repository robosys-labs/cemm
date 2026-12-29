# Step 32 — Failure Trace: Construction Dominates Ranking

Sample: 40 failing SQuAD-dev items (F1 <= 0.2) from `evaluation/m7_step30_unified_only.json`, rebuilt with the frozen lexical language, school grammar applied, under the U5 guard. Classification via `evaluation/hconstructed.py` `measure_item` on the unified kernel.

## Buckets

| Bucket | Count | Share | Layer |
|---|---|---|---|
| `gold_absent_from_graph` | 18 | 45% | grounding (passage construction) |
| `wrong_port` | 8 | 20% | interpretation (port mapping) |
| `no_question_proposal` | 8 | 20% | question construction |
| `wrong_operator` | 2 | 5% | operator/lemma |
| `ranking_or_execution` | 4 | 10% | selection within ceiling |

**90% of sampled failures are construction (grounding, port, proposal, operator); 10% are ranking.** This quantitatively supports the diagnosis that grounding → interpretation → representation dominates, and that ranking work cannot lift F1 while the constructed ceiling is ~0.10.

## Recurring patterns

1. **Dependent role paths carry the answer.** `dammed` lives at `attribute/modifier` while the request opens `attribute`; `Border Reiver` at `descriptor_possessor`; landmarks at `location/landmark`. Requesting a base port currently ignores its owned dependents.
2. **Base participant vs described value.** For `What was Tesla's father's occupation?`, gold `priest` is on an allowed port with an equivalent operator, yet the hole binds the possessor (`Father`) rather than the described value.
3. **Missing proposals.** 8/40 questions produce no curriculum proposal (e.g. `People of what nationality invented the steam turbine?`), so no plan exists at all.
4. **Gold never grounded.** 18/40 gold answers are absent from the graph (e.g. `drainage channels`, `Newton's Third`, `20th Century`).

## Consequences for the next work

- Port requests must open owned dependent subpaths (`P/...`) as explicit alternatives, with their owner retained (never flattening to the head).
- Rank described values above the bearer when the question requests the description.
- Proposal coverage (nominal wh-heads, "what nationality", "other than X") remains the question-side gap.
- Ranking fixes are worth at most ~10 points of the sampled failures until construction improves.

Receipts: `evaluation/m7_step30_unified_only.json`; sample rows reproducible from the recorded script logic (kernel rebuild is deterministic under `PYTHONHASHSEED=42`).
