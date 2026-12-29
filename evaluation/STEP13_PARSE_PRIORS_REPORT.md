# Step 13 — Parse-Level Slot Priors: Incompatibility Filtering and Sense Bonus

Baseline: `0e85b10f` (Step 12). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## What changed

- **`tree_incompatible`** (`templates.py`): a template tree is incompatible when a grounded role filler resolves to a typed entity whose `role_compatibility` against the learned `(predicate, role)` prior is < 0.34 (prior exists, filler type essentially disjoint).
- **Parse selection ordering:** best-of-trees selection in unified `comprehend` and `unified_only_eval` now ranks by `(supported, incompatible, hypothesis, coverage tier, -role_score)`. Type-incompatible parses demote below compatible ones even at equal coverage.
- **Predicate sense bonus** in `tree_role_score`: unknown predicates earn bonus proportional to learned `operator_meanings` posterior mass on a kernel-attested operator (in addition to the known-operator bonus).
- **Surface-type fallback priors:** when a unified entity has no learned types, `learn_role_priors` derives soft type evidence from curriculum word data for its display surface (`person` for proper/person/animate forms, `thing` for nominal forms). Priors only; never construction gates.

## Measured results (U5 guard)

Receipts: `evaluation/m7_step13_school_grammar_probe.json`, `evaluation/m7_step13_unified_only.json`.

| Metric | Step 12 | Step 13 |
|---|---|---|
| Probe unified | 11/11 | **11/11** |
| SQuAD unified-only EM/F1 | 0.0133 / 0.0268 | 0.0133 / 0.0268 (unchanged) |
| MC160 unified-only EM/F1 | 0.0333 / 0.0541 | 0.0333 / 0.0541 (unchanged) |

Unit-verified: `water/actor=plants` is incompatible while `water/actor=Lena` is compatible. End-to-end dev selection is unchanged because incompatible parses rarely win coverage tiers on dev items (wrong parses usually lose on coverage first). Honest negative for measurable gain in this slice; the mechanism is in place for parse-level filtering when priors strengthen.

## Verification

Gate: `checks` **358 OK**, `tests` **283 OK**, `acceptance` **58 OK**. Default path untouched (priors live only on unified views).

## Next

Extractive-first selection (Step 14): prefer answers realized as contiguous familiar source spans over generative reconstructions at equal coverage, with generative clause composition as unconditional fallback.
