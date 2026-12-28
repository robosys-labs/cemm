# Step 6 — Passage Construction: Bridge Occurrence Parity and Gated Lexical Sense Bridging

Baseline: `8eefcd3f` (Step 5). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## What changed

- **Bridge occurrence parity** (`templates_from_claims`): all claim roles preserved verbatim on bridge frames (shade/attribute/descriptor roles no longer converted away); `be`/`state` claims materialize both a fluent and their original frame; transition `become` frames carry the dimension role (`color`/`result`). Contextual claims still skipped.
- **LexicalSpace sense bridging in soft operator candidates** (`frontier._operator_names`, unified views only): graded `lexical_operator_priors` posteriors for the queried operator plus kernel-attested operators whose posteriors point back to it (cached per language/kernel operator set). Ungated bridging was measured harmful on the default path (structural F1 0.0983→0.0875, MC160 14→11) and is therefore gated to views marked `_unified` (set by `Sapiens._unified_situation`); default frontier behavior is byte-identical to Step 5 (verified: identical dev summaries).
- **Unified scene diagnostic** (`evaluation/hconstructed.py`): raw passage read into the unified kernel + programmatic gold template executed through unified lowering (row-level match, soft operator bridging active).

## Measured results (U5 guard, frozen lexical language)

Harness receipt: `evaluation/m7_step6_hconstructed_dev.json`.

| Metric | Step 5 unified | Step 6 unified | Legacy (unchanged) |
|---|---|---|---|
| `M_gold_any` | 117/300 (39.0%) | **118/300 (39.33%)** | 118/300 (39.33%) |
| `M_gold_port` | 57/300 (19.0%) | **61/300 (20.33%)** | 69/300 (23.0%) |
| `M_op_match` | 21/300 (7.0%) | **26/300 (8.67%)** | 31/300 (10.33%) |
| fourway unified scene dev60 | — | **60/60** | legacy scene dev 60/60 |
| fourway unified scene holdout60 | — | **60/60** | legacy scene holdout **0/60** |

Default-path dev (unchanged from Step 5, verified identical summaries): SQuAD structural F1 **0.0983** (EM 0.0567, supported 11/3.0), fallback F1 **0.1794** (EM 0.0700), MC160 **14/240**, prose_dev overall 18.33% ans 9/48, prose_holdout ans 20/160 overall 17.5%, `foil_supported` **0** on both fixtures. Receipts: `evaluation/m7_step6_*.json`.

## Interpretation

Passage-side construction on fourway holdout templates was already role-correct (`shifte/hand/spot` frames with exact gold roles); the `scene=0` failure was operator equivalence, now bridged in unified views by gated lexical sense factors (unified scene 60/60 row-level). On SQuAD-dev prose, unified occurrence coverage reaches legacy parity on `M_gold_any`; remaining port/op gaps trace to descriptor-role ports outside `request_ports` and predicate scope/lemma differences. Lexical bridging must stay opt-in: diffuse posteriors demote correct explanations on the default path.

## Verification

Gate: `checks` **354 OK**, `tests` **283 OK**, `acceptance` **58 OK**.

## Next

1. Story state/cause through unified `t:trans`/`t:edge` on story fixtures (state skill currently 0.0).
2. Raise unified `M_gold_port`/`M_op_match` toward legacy parity (descriptor port mapping, predicate scope bridging at construction time).
3. Starter-English unified question parsing (taught `goal='Q'` grammar from reading repairs) so unified-only comprehension can be measured end-to-end on SQuAD-dev/MC160, not only scene rows.
