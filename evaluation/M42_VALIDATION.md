# Milestone 42 — grounded behavior acquisition from consequences

## Scope and reproducibility

M42 connects the existing M31 retained conditional-action consequence model and simulator to M41 source-only acquisition and chronological observation comparison. The underlying model, proofs and journal are reused; no independent behavior engine or language-model dependency is introduced. Profile `grounded-episode/42` requires replay of earlier journals; no automatic migration is supplied.

```sh
python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/behavior_learning42.py /tmp/behavior42.json
PYTHONPATH=. python evaluation/support_assessment36.py /tmp/support42.json
PYTHONPATH=. python evaluation/procedures40.py /tmp/procedures42.json
sha256sum -c evaluation/runtime42.sha256
```

To reproduce the baseline, run the identical `behavior_learning42.py` evaluator with the unmodified M41 runtime on `PYTHONPATH` and the M41 working directory.

- Full regression suite: 278/278 passed (263 previous + 15 new), 92.415 seconds. See `evaluation/test_results42_release.txt`.
- Fifteen new focused tests passed (8.343 seconds). See `evaluation/test_results42_focused.txt`.
- Runtime Python lines: 12,878 → 13,063 (+185; +1.44%). Both seed JSON files are byte-identical to M41. No new runtime dependencies or LLM calls.
- Frozen support diagnostic: 30/57 verified obligations, all 24 problematic turns flagged and given clarification questions, zero supported test foils, across 42 cases and 54 turns. This is not a general accuracy guarantee. See `evaluation/support_assessment_m42.json`.
- Earlier published procedure diagnostic: 0/3 fully admitted, unchanged; see `evaluation/procedures_m42.json`.
- Three fresh purposively selected published sentences: 0/3 complete admission and 0/3 partial consequence-model admission on both M41 and M42. All preserve explicit document gaps and create no situated effect.

## Native architecture and invariants

1. An approved generic conditional may contain an unresolved action and a grounded result. The decoder must preserve exact participant identity, grounded kinds and an explicit link to the result bearer. The source must be a single unit, without occurrences, free variables, customer context, or unsupported roles. Revalidate through the existing action-rule contract and keep the original incomplete graph and provenance; do not install an action binding, claim an actual event or predict the actual customer state. This does not assume that every conditional expresses a causal law. The approved source supplies the stated expectation.
2. `acquire_support` returns a separate `action_models` list of admitted behavior source records. Missing participant categories create document learning targets. `seek_support` can retrieve them and retry. The same clean source-only replay path admits, exports and imports the raw source, not stored proof claims or situated histories. Unapproved sources, wrong kinds, ambiguous bearers, modal/temporal descriptions outside the supported contract, and tampered records are not admitted. Source digests check consistency, not authenticity. Independent sources with conflicting results remain disputed.
3. `assess_behavior(surface, at=None)` compares retained reports against native temporal observation windows and exact participant categories. Regular-form similarity is a tentative candidate, not a binding. Results: `needs_observation`, `consistent`, `discrepancy`, `disputed_sources`. Comparisons never assert a verified occurrence, causal law, or actual effect. A targeted clarification requests evidence about the missing outcome, meaning, or condition. An observation reply keeps the original conversational participants. An ambiguous event window is excluded. Source-only learning records do not interrupt a situated observation window; actual events and other uncertain steps still do.
4. When a subsequent independently grounded lexical lesson closes a model's open trigger, re-decode its original graph with that newly learned surface temporarily masked, then compare the fully grounded description. Only an exact role-preserving and result-preserving match becomes a complete conditional claim. If no such match exists, the earlier conditional remains incomplete. Withdrawal of the lexical lesson restores the open source; withdrawal of the source or its required conceptual grounding removes its use. No underlying customer effect is asserted by promotion.
5. Source-only transfer and historical reconstruction use the existing native journal and audit. The focused tests exercise source-only isolation, atomic rejection of tampering, repeat import, persistence, historical queries, source withdrawal, dependent category removal, and re-grounding. These are bounded tests, not proof of production-grade isolation or security.

## Authored development experiment

The synthetic action is intentionally unfamiliar. Document: `If a person zorks a computer, the computer becomes online.` Customer: `I have a computer. My computer is offline. I zorked it.` A hypothetical simulation assumes an occurrence and begins offline. M41 admits no model and cannot predict online. M42 retains one conditional model; the native proof supports the hypothetical online result. Simulation remains underdetermined, completes zero action steps and changes no customer state. The unknown verb is not installed as an executable action. A state conclusion without a transition verb remains an inference, not a state write.

| Supplied report after the unfamiliar action | M41 comparison | M42 comparison |
|---|---|---|
| No outcome | unavailable | needs_observation |
| Online | unavailable | consistent |
| Offline | unavailable | discrepancy |

A conflicting source that states the computer becomes offline produces `disputed_sources` in the focused tests; no outcome is arbitrarily selected. Authored inputs demonstrate the native mechanism, not an open-language generalization result. See `evaluation/behavior_learning_m41_baseline.json` and `evaluation/behavior_learning_m42.json`.

## Published source diagnostic

The frozen evaluator contains three short published sentences, selected purposefully for digital interactions and ordinary support instructions. The exact excerpts and URLs are preserved in the evaluator and receipts. No preprocessing of those sentences, new seed entries or targeted phrase bindings were used.

| Source / subject | M41 complete or partial model | M42 complete or partial model | Observed gap |
|---|---|---|---|
| Microsoft Learn, web client session ending on sign-out | 0 | 0 | `unknown_action_candidate:client` (compound nominal / predicate boundary, temporal clause) |
| Gmail Help, archive and inbox visibility | 0 | 0 | `external_description_unresolved_or_situated` (unknown action and coordinated negative/positive location statements) |
| IBM documentation, locked account and possible password reset | 0 | 0 | `external_description_unresolved_or_situated` (nested modality / role composition) |

All three report explicit document gaps, no actual customer state or occurrence, and zero complete or partial admitted models. A missing gap question or inaccurate action hint is still a potential decoder defect; generated questions have not been independently rated. The examples are not a statistically representative or blinded benchmark.

## Remaining priorities and limits

- The supported behavior sources are bounded explicit generic if-then descriptions with grounded, distinct role kinds and single native state effects or conclusions. More complex simultaneous conditions, multi-entity consequences, temporally scoped and modal effects, phrasal actions, unknown relations and new arbitrary action schemas remain incomplete.
- Acquire digital lifecycle concepts and actions with context-dependent ownership and temporal continuity. Focus on the published session, archive and account examples. Avoid replacing unresolved nominal/verb graphs with guessed lexical bindings.
- Generalize privacy-safe empirical knowledge across independent episodes with counterexamples and distinguishing conditions. M42 compares observations to a source model; it does not autonomously discover a missing causal condition, identify causal laws, or create a complete executable schema from observations.
- Acquire procedures spanning multiple sentences/paragraphs; connect the same learning loop to a real approved product knowledge base. Retrieval is host-supplied; no live crawling, source reliability evaluation, independent natural-language answer generation, or automatic action execution has been demonstrated.
