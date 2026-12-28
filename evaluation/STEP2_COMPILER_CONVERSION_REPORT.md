# Step 2 — Native Multi-Operator Compiler → Frontier Plan Conversion

Commit baseline: `88d05994` (Step 1, per-row three-valued soft execution).
Pre-registered `>0.62` SQuAD-dev gate status: **NOT MET** (unchanged; locked `SQuAD-holdout` not run).
All frontier benchmark measurements below ran with `forbid_u5_weights` and `PYTHONHASHSEED=42`, on the frozen lexical language (`lexical_language_v1.json`, loaded once per run, `learning=False`).

## What changed

- `cemm_sapiens/frontier.py`
  - Removed `_CONVERTIBLE` filtering and flat single-`?ev` legacy conversion (`_converted_legacy_plans`).
  - Added `compiler_request_plan(view, req, config)` and `_compiler_frontier_plans`, which convert every `Compiler` `Request` topology into native `QueryPlan`s:
    - **Hard kernel terms:** exact answer slot (`role`/`participant`/`frame_role`/`state`/`qualified`/`boundary_state`/`historical_state`/`path`/`content`/`ordinal` terms binding selected variables or `?answer`), scope (`context::op` prefixes and `::` scoped relations preserved on equivalences too), polarity (`polarity` on frame-space variables; native positive sign filtering on event-space hard joins), chronology, `state`/`qualified`/`state_window`/`boundary_state`/`historical_state`, `content`/`content_frame`/`content_predicate`, `path`/`path_qualifier`, `causal_link`/`cause`, `compute`, `temporal`, `quantity`/`quantity_window`, `enclosed`/`departed`, `not`, and operand-defining constraints for `compute` variables.
    - **Soft terms:** operator identity → `soft op` (event namespace) or `soft frame_op` (frame namespace) with curriculum `lexicon.groups` equivalences (scope-preserving); non-answer role fillers → `soft role`, `soft participant`, `soft frame_role`; non-answer concrete-subject `state` terms → `soft state`; scalar-bound `amount` descriptor pairs (not compute inputs) → `soft scalar` quantity checks. Compiler's own `plan.soft` `label_role` terms are preserved as soft terms.
    - **Namespace safety:** event variables stay in event-ID space and frame variables in `frame:` ID space. Variables that were only bound by softened constraints receive a hard namespace domain binder (`event var *` or `polarity`+`phase`), never a cross-namespace constraint. Every selected variable is bound in the hard join or domain binder.
    - **Request metadata preserved:** `select` (including multi-select `?member0, ?member1`), `aggregation`, `answer_shape` (`entity_set`, `entity`, `scalar`, `spatial`), `polar`/`negate` (with native `Request.opposite()` constraints for polar negative witness), and chronological `ordinal` selection using native event ticks / record valid times.
  - Candidate (`FrameCandidate`) path retained alongside converted `Compiler` plans (compiler plans added first, deduplicated on full plan/metadata signature, bounded by `max_plans`):
    - Ambiguous referential spans (`len(ids) > 1`) emit **one candidate per retained referent** (bounded by `FrontierConfig.max_referent_options`, default 4), never a bare-head `frame_label` substitution.
    - Unseen proper referents not in passage text remain blocked (`blocked=True`); unresolved common spans keep soft `frame_label` penalty.
    - Descriptors decompose into separate soft `frame_role` terms on native roles `shade`/`shade_target`, `<port>_attribute`, and `amount` (`_descriptor_terms`).
  - `execute_frontier`:
    - Consumes per-row `row.coverage` from `solve_partial` (no `coverage_by_value` recompute), ranks lexicographically by `(violations, -satisfied, unknown, -mass)` and aggregates mass per value by max across plans (never summed across overlapping plans).
    - Deduplicates explanation rows by bindings, handles aggregated rows whose bindings tuple is empty, selects chronological ordinals, evaluates polar propositions natively as booleans (`True`/`False` with `Request.opposite()` negative witnesses), skips truncated rows and reports `incomplete` on assignment-budget exhaustion with no candidates.
    - Graded `comprehend` (`graded=True`) surfaces values only for non-contradicted (`viol == 0`) best candidates as `hypothesis` (or `supported` if strict certification passes); contradicted-only pools yield `unresolved` with `value=None` and alternatives. `unknown` is returned only when no candidate rows exist (or budget exhausted as `incomplete`).
    - Strict channel (`graded=False` and `Sapiens(frontier=True).decide`) never returns `status='hypothesis'` with a value: uncertified results have `value=None` (and `facade.decide` strips hypothesis values from legacy fall-through on frontier-enabled instances only; legacy `Sapiens()` `decide` is untouched).
    - Reports per-term soft coverage on `Decision.term_coverage` (field added with default `()`).
  - `_render_value` handles multi-variable bindings, native frame/claim `qualify`, native `SemanticFrame.quantities` / shade / attribute roles, numeric values (`int` for integral floats, supporting aggregated `count`/`sum`), `frame:` answer descriptions via `view.display`, and `entity_set` joins using the language's taught conjunction form from `lexicon.joiner_form('conj', exclude=('alternative','contrast','consequence'))` (no hardcoded surface conjunction).
- `cemm_sapiens/logic.py` (partial/soft evaluation only; hard `_rows` joins untouched)
  - Added `participant` to accepted 5-tuple soft kinds, evaluated three-valued through `_rows`' existing participant/collection logic.
  - Added `_soft_probe_rows`: soft role/participant/state probes expand constant mention fillers through `kernel.binding_options` so a mention token in a query filler matches its retained referent options (with mention latent factors and evidence preserved) instead of failing to match the mention token itself.
- Tests: `checks/test_frontier_compiler_plans.py` (15 new tests: multi-event retention, compute/state hard retention, scope/equivalence soft op names, causal/state topologies, `plan.soft` preservation, non-filtered topology compile, ambiguous span per-referent branching, descriptor decomposition, mention filler expansion, `participant` soft kind, `entity_set` multi-select and rendering, aggregation, polar bool/strict safety, strict no-hypothesis-value + `term_coverage`, and custom-language taught operator equivalence control with zero English surface forms).

## Gate and controls

- Full gate (`PYTHONHASHSEED=42`): `checks` **336 OK**, `tests` **283 OK**, `acceptance` **58 OK** (was 321/283/58 at Step 1; +15 new tests).
- Chat adapter (`tests/test_chat.py`): **12 OK** (includes local web server, clarification, retraction, tentative guess, native hypothesis presentation).
- Legacy panels (`Sapiens()` `decide`), exact row comparison against Step 1 receipts:
  - Sealed: 40/40 pass — **0 row diffs**
  - Blind: 40/40 pass — **0 row diffs**
  - Fables: 17 pass / 13 miss — **0 row diffs**
  - Fresh 1: 50/50 — **0 row diffs**
  - Fresh 2: 39/39 — **0 row diffs**
  - Neutral: 158 pass / 30 miss / 0 wrong — **0 row diffs**
- Legacy `evaluation/funnel.py` (240): stages identical (`plan_no_execution` 166, `no_plan` 26, `executed_but_audit_fails` 12, `covered_decide_supported` 21, `covered_decide_hypothesis` 7, `covered_decide_unresolved` 8); EM 0.0417, F1 0.0547; role accuracy 123/123 triples, recall 1.0.
- Frontier strict `Sapiens(frontier=True).decide` on SQuAD-dev 300: 22 `supported` (same supported count and same 5.0 summed EM as legacy `Sapiens().decide`), 50 `unresolved`, 228 `unknown`, **0 `hypothesis`-with-value** (legacy fall-through on `frontier=True` `Situation` still differs on 7 non-`supported` rows from `frontier=False`, all non-hypothesis after this change).

## Frontier graded measurements vs Step 1 (U5 guard, frozen lexical language)

| Panel / channel | Step 1 | Step 2 | Delta / notes |
|---|---|---|---|
| SQuAD-dev 300 graded (`cfg_fallback_lex.json`, lexical fallback on) | EM 0.0733, F1 0.1889, supported 0 | EM 0.0733, F1 **0.1855**, supported 0 | F1 −0.0034, EM 0; non-lexical `structural_or_certified` F1 **0.3081** vs **0.2259** (count 48 vs 76); lexical-alignment share rose 224→252. |
| SQuAD-dev 300 graded structural (`config_path=None`, fallback off) | EM 0.0567, F1 **0.1074**, supported 0 | EM 0.0567, F1 **0.1013**, supported 0 | F1 −0.0061, EM unchanged. Legacy `Compiler` token hints and native soft fillers move 109 items to contradicted-only abstention (`unresolved`, `value=None`); new conversions cover topologies Step 1 dropped. |
| MC160 open-answer graded (structural, 240 questions, 60 stories) | **11/240** (0.0458), 0 crashes | **15/240** (0.0625), 0 crashes | +4 pass (+36% relative). |
| `prose_dev_v1` graded structural | answerable 9/48 (0.1875), overall 13/60 (0.2167), foil pass 4/12, foil_supported 0 | answerable **9/48** (0.1875), overall **13/60** (0.2167), foil pass **4/12**, foil_supported 0 | Identical headline and skill rates (cause 0, literal 0.25, reference 0.5, state 0). |
| `prose_holdout_v1` graded structural | answerable 17/160 (0.1062), overall 29/200 (0.145), foil pass 12/40, foil_supported 0 | answerable **21/160** (0.1313), overall **36/200** (0.18), foil pass **15/40** (0.375), foil_supported **0** | Answerable +4 questions, overall +7 questions; skills: cause 0→0.025, literal 0.0732→0.0976, reference 0.3333→0.4103, state 0.025→0. |

`prose_holdout_v1` here is the pre-frozen M0 story fixture used in prior story gate runs (unchanged hash), not the locked SQuAD `holdout` split. Locked `SQuAD-holdout` was not run.

## Receipts

- `evaluation/m7_step2_squad_dev_graded.json`
- `evaluation/m7_step2_squad_dev_graded_structural.json`
- `evaluation/m7_step2_mc160_graded.json`
- `evaluation/m7_step2_prose_dev_v1.json`
- `evaluation/m7_step2_prose_holdout_v1.json`

## Honest limitations and next steps (Steps 3–5)

- Strict frontier `supported` on `comprehend` remains 0/300: `Decision` probe certification still omits `positive` sources and full soft-promoted-to-hard subset replay. Step 3 addresses strict certification, stability, and native answer realization via entities/fluents (including replacing any remaining descriptor string assembly in `_render_value`).
- Story `state` skill on `prose_holdout_v1` and causal state transitions are still weak (Step 4: `state_window`/`boundary_state`/`historical_state` and curriculum transition data).
- Unseen verb operator priors through native `k.lexicon` sense factors remain for Step 5; string-span `lexical_alignment_candidates` remains off by default and untouched.
- Strict `supported` remains conservative (never fires without proof validation), and legacy `Sapiens()` `decide`/funnel are unchanged (0 panel flips).
