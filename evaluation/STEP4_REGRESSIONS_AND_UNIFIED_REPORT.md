# Step 4 — Regression Fixes A1–A8 and Unified Open-Slot Template Slice

Baseline: `83267e87` (Step 3). Pre-registered `>0.62` SQuAD-dev gate: **NOT MET** (locked holdout not run).
All frontier measurements used `forbid_u5_weights`, `PYTHONHASHSEED=42`, frozen `lexical_language_v1.json`.

## Design spec

Corrected unified-interpretation design (C1–C17 folded in): `docs/superpowers/specs/2026-12-28-unified-template-interpretation-design.md`.

## Regression fixes (each with evidence before the fix)

- **A1 compute binder:** compute-output selected variables no longer receive `('event', var, '*')` (dev item executed 1 legacy row, 0 frontier rows before). `_hard_vars` now includes compute terms; outputs tracked separately.
- **A2 polar algebra:** polar plans evaluate both channels even when positive rows are empty; records carry `ev_id`; boolean values segregated from string candidates; missing labels committed-aware. Negative channel remains the native denied-witness (`Request.opposite` over denied rows), never absence.
- **A3 proper empty domains:** per-plan blocking in frontier conversion: a plan is blocked only when a preserved `label_role` term names an unresolvable proper surface with **no kernel entity label in its domain** (polar plans block on such surfaces). Whole-family blocking was tried and reverted on dev evidence (`amazon` label domain is non-empty).
- **A4 constant mention joins (kernel):** `logic._rows.match` expands constant mention fillers through `binding_options` (latent mention factor preserved). Before: `role ?e item m0` → 0 rows; after: referent rows.
- **A5 truncation honesty:** `Decision.truncated` + `'incomplete exploration'` missing propagate on graded/strict returns; strict certification skipped under truncation.
- **A6 soft budget:** partial soft branching charges only uncertain (latent) branches, mirroring hard-join materialization, with an absolute guard. Step 1 budget test replaced per C11 (now uses latent mention branches).
- **A7 stability set:** `clean_values` collects only primary-wh plans.
- **A8 dead code:** `_converted_legacy_plans`/`_CONVERTIBLE` verified already absent (no matches); no-op.
- **B1** probe dedup includes factors/evidence. **B2** operator candidates include learned `k.operator_meanings` (morph/kernel scan tried and reverted: junk stems demoted correct answers on dev). **B3** compiler-first order retained (interleaving tried and reverted: displaced stronger explanations; measured 0/300 starvation). **B4** identity stability generalised to plan hole variables. **B5** `content_predicate` maps to `item` port in `proof.covers_frontier_question` (legacy `covers_question` untouched). **B6** token-gap (not char-window) span locality in native rendering. **C11/B7** strict type gate remains `person`-specific plus kernel-typed answers.

Lemma attestation experiments (tag-free `attested`, no-root-assignment) were tried and **reverted on evidence**: canonical stems are load-bearing for learned operator posteriors (`glorped→glorpe`, `stamping→stamp` suites). Net lemma change vs Step 3: none (attestation restored verbatim). Pre-existing stem garbles (`turbine→turbin`, `flowed→flowe`, `rating→rat`) remain documented `H_constructed` defects for the next milestone; soft operator bridging was evaluated and reverted where it demoted correct dev answers.

## Unified template slice (opt-in, default off)

- New `cemm_sapiens/templates.py`: native tree algebra (`t:frame/fluent/trans/edge/content/compute/window/ordinal`, holes `'?h:<name>'` with `h0`→`'?answer'`), materialization (frames with `missing_roles`, fluents, transitions with closed before-intervals and clock advance, causal edges via `add_cause`, content links), mechanical lowering to hard/soft `QueryPlan`s, and `execute_template` (Step 1 ranking, multi-hole rendering, strict attempt).
- `Language.teach_template`/`parse_template` on the bidirectional `Chart` (goals `'T'`/`'Q'`, temporary open-span productions retracted in `finally`, specificity ranking, punctuation-edge stripping).
- `AcquiredLanguageMemory.template_language` store with source retraction wiring.
- `Sapiens(unified=False)` default; `unified=True` enables `teach_template`, unified-kernel ingest on `read`, and unified-first `comprehend` (legacy fallback only when no template parse exists; never counted as unified success).
- Tests (`checks/test_unified_templates.py`, `checks/test_frontier_regressions.py`): tag-free invented language (all custom tokens asserted tag-empty) covering all five purposes from unquestioned passage reading — participants, distinct transition from/to endpoints, purpose edge, description fluent, intended future frame — plus multi-hole execution, partial-template sibling retention, and retraction. Starter-English claim→template bridge and frozen `H_constructed` measurement harness are **not** in this slice (see spec Remaining).

## Verification

- Gate: `checks` **353 OK**, `tests` **283 OK**, `acceptance` **58 OK**.
- Legacy panels vs Step 3 (`Sapiens()` `decide`): sealed 40, blind 40, fables 17/13, fresh 50, fresh2 39, neutral 158/30 — **0 row diffs** on all six.

## Frontier graded measurements vs Step 3 (U5 guard)

| Metric | Step 3 | Step 4 | Notes |
|---|---|---|---|
| SQuAD-dev fallback | EM 0.0733 F1 0.1849 sup 9 | EM 0.0700 F1 0.1794 sup 11 | −0.0055 F1; supported 11 (3 EM) |
| SQuAD-dev structural | EM 0.0567 F1 0.1007 sup 9 | EM 0.0567 F1 0.0983 sup 11 | −0.0024 F1 |
| MC160 | 15/240 | 14/240 | −1 (mention-join rows change one winner) |
| prose_dev answerable/overall/foil_supported | 9/48, 21.67%, 0 | 9/48, 18.33%, 0 | Overall −2 foil passes (hypothesis values on foils; strict still 0 supported) |
| prose_holdout answerable/overall/foil_supported | 21/160, 18.0%, 0 | 20/160, 17.5%, 0 | −1 answerable |

The small dev dips trace to the kernel mention-join correctness fix (A4): plans whose constant mention fillers previously returned zero rows (abstention) now return explanation rows, surfacing graded hypotheses that sometimes outrank correct answers. Strict certification is unaffected in kind: `foil_supported` remains **0** on both prose fixtures, and `supported` still requires unique promoted denotation, committed source, `proof.validate`, and subset replay. Default-path (`unified=False`) panels are unchanged.

## Receipts

- `evaluation/m7_step4_squad_dev_graded.json`, `evaluation/m7_step4_squad_dev_graded_structural.json`
- `evaluation/m7_step4_mc160_graded.json`, `evaluation/m7_step4_prose_dev_v1.json`, `evaluation/m7_step4_prose_holdout_v1.json`

## Next

Promotion gates from the spec (C9): frozen `M_gold_*` H_constructed harness + C12 ceiling spike, starter claim→template bridge, compatible-refinement union, panels under `unified=True`, then story state/cause (Step 5) and LexicalSpace sense factors (Step 6). Locked `SQuAD-holdout` remains untouched until dev gates pass.
