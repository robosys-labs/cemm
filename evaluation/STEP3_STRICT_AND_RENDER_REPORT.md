# Step 3 — Native Answer Realization and Frontier Strict Certification

Baseline commit: `844308fb` (Step 2, native multi-operator Compiler→frontier conversion).
Pre-registered `>0.62` SQuAD-dev gate status: **NOT MET** (unchanged; locked `SQuAD-holdout` not run).
All frontier evaluations below used `forbid_u5_weights`, `PYTHONHASHSEED=42`, frozen `lexical_language_v1.json` loaded once per run (`learning=False`).

## Context: external diagnosis of a different CEMM runtime

A separate external diagnosis (`Language.acquire()` recognition-index check, measured-program inventory of 1,138 observations → 950 forms, measured-statement-reader ledger producing 28/11,119 units, 10,387 SQuAD failures with 2,060 plans) was reviewed and verified against this tree:

- **It did not measure `cemm_sapiens`.** There is no `Language.acquire()` anywhere under `C:\dev\cemm`, no recognition index, and no measured-statement-reader ledger. On 40 SQuAD-dev paragraphs (203 text units) in this runtime, Sapiens produced claims for **203/203** units during `read()` (1,035 claims, 1,035 kernel events, 1,022 states) before any question arrives.
- **What genuinely transfers (verified on Sapiens):**
  1. **`H* ∉ H_constructed` is our real ceiling:** soft/ranking improvements cannot recover interpretations the passage/question construction never produced (gold appeared in converted Compiler pools on only ~11% of SQuAD-dev items in Step 2).
  2. **Autonomous construction acquisition is disconnected from plain reading:** reading 40 SQuAD paragraphs with `learning=True` vs `learning=False` yielded identical claims/events and 0 promoted constructions (`AcquiredLanguageMemory._rebuild_constructions` requires ≥2 independent certified rehearsal/anchor pairings). This remains a structural acquisition gap (not fixed by loosening proof gates).
  3. **Concrete Sapiens `H_constructed` corruptions measured:** `language.lemma` returns stems like `'turbin'`, `'funde'`, `'registere'`, `'flowe'`, `'rat'` (`morph.lemmas('rate') == ('rat',)`); `'turbine'`/`'funded'` have empty word tags; `'Doctor Who'` splits with `'who'` tagged `interrogative` producing `'doctor'`/`'what doctor story'` labels; `'at least three hundred eggs'` tags `'at'` as `prep:location` yielding `location='least three hundred eggs'`.
- **Plan adjustment:** after this bounded Step 3, insert a dedicated passage-side `H_constructed` / source-event construction milestone before the story-state and lexical-sense steps (lemma selection with lexical evidence, language-data multiword proper/particle boundaries with custom-language controls, episode/time inheritance, and source-event role coverage measured *before* answer ranking). See next steps below.

## What changed in Step 3

- **`cemm_sapiens/frontier.py` — native answer realization (`_render_value`, `_native_nominal_span_label`)**
  - Removed ad-hoc `shade + label` and `<port>_attribute + label` string concatenation.
  - Realizes entity answers from native entity display (`view.display`), contiguous source token spans (`view.spans` adjusted by record `offset`) for native quantity phrases (`SemanticFrame.quantities` / amount entity spans) and native occurrence descriptor roles (`shade` with `shade_target`, `<wh_port>_attribute`) plus active native `color`/`attribute` fluents for homonym disambiguation. The candidate window must contain every normalized token of the base label (superset guard — never truncates `'New York'` to `'York'`) and every token in the window must lie inside a selected native span, be punctuation from lexicon `edges` data, or carry curriculum `drop`/`number`/`ordinal`/`color`/`attribute` tags.
  - Applies `dependencies.qualify` (native extent/content/link and time-direction fluents) afterward, formats scalar ledger values via `view.k.scalars`/`view.display` (integral floats as integers), renders `frame:` answers via `view.display`, and joins `entity_set` tuples with the language's declared conjunction form (`joiner_form('conj', ...)`). Quantity from `SemanticFrame.quantities` is used as data fallback only when no source slice carried it.
- **`cemm_sapiens/frontier.py` — strict certification (`_certify_strict` and helpers)**
  - Requires all soft terms on the winning explanation row `'satisfied'` (zero violated, zero unknown), non-empty `non_wh_terms`, and `obligations_covered`.
  - **Stability:** `clean_values` (values with full clean coverage across all non-blocked plans) must contain **exactly one distinct value**; tries up to 8 eligible explanation records for that value deterministically.
  - **Kernel-typed answers and primary slot:** `raw_ans` must be a native kernel entity, scalar entity, or numeric value (not a bare predicate string); candidate-path plans must use curriculum-primary `wh_port` (`primary_wh`, index 0 in `request_ports`); `person` answers require native `'person'` type.
  - **Committed source & reference stability:** `_committed_strict` requires a positive (`sign > 0`), non-rival (`not interpretation`) committed claim on supporting evidence; `_identity_stable` checks the answer role's `identity_domains` leading option.
  - **Soft promoted to hard (`_promoted_hard_plan`, `_promoted_replays`):** promotes satisfied soft `role`/`participant`/`frame_role`/`state`/`frame_phase`/`op`/`frame_op`/`scalar` terms to hard kernel terms **keeping join variables intact** (never substituting variable tokens, which would disconnect joins); promoted plan must denote **only** the certified raw value (`{r.value} == {expected_raw}`). Soft-only label terms remain soft and must also replay satisfied.
  - **Explicit non-vacuous question coverage (C6):** calls new `proof.covers_frontier_question` before proof validation.
  - **Proper proof validation:** `Decision` includes `positive=evidence`, `negative=()`, `proofs=((row.value, leaves),)`, `proof_hash` over `(plan_hash, proofs, value, status, program)`, `semantic_hash`, `term_coverage`; `proof.validate` must return True and `evidence` must be a subset of record sources ∪ `language.provenance_sources`.
  - **Subset replay through frontier executor:** when evidence covers a strict subset of records, builds `witness_view = Situation(sub_records, view.k.beam, language, frontier=True)` and recursively runs `execute_frontier(witness_view, question, graded=False, _replaying=True)`, requiring `(status='supported', value=best_value)` (`_replaying` prevents unbounded recursion; `facade._frontier_replays` also calls with `_replaying=True`). Source withdrawal therefore revokes `supported` (tested).
- **`cemm_sapiens/proof.py` — `covers_frontier_question` (additive only; legacy `covers_question` untouched)**
  - Non-vacuous: returns `False` if `language.questions(question)` is empty (never `all([])`). Requires the plan's canonical answer slot to be declared in curriculum `request_ports` for a proposal's `requested` kind (or native `causal_link` for `reason`), operator compatibility via curriculum `lexicon.groups`/`semantic_operator`/`k.operator_meanings` (skipping `cop`/`aux` tagged forms), all passage-resolved non-wh roles of that proposal to match the winning occurrence's roles (or scalar equivalents), and native `'person'` type for `person` requests.
- **Tests:** added `checks/test_frontier_strict_and_render.py` (10 tests: clean fact `comprehend` & `decide` `supported` with `validate` and subset replay, location fluent certification, multi-value ambiguity blocking `supported`, withdrawal invalidating `supported`, `_certify_strict` direct positive/negative, `covers_frontier_question` non-vacuity and wrong-slot rejection, source-span rendering, taught conjunction form, custom-language certification control). Per C11, updated one obsolete Step 1 assertion in `checks/test_soft_per_row_coverage.py` (`test_strict_decide_falls_through_uncertified_frontier_hypothesis`) that expected clean Lena buy to remain an uncertified `'hypothesis'` — fall-through is now tested on an ambiguous two-value passage while clean facts certify.

## Verification

- Full gate (`PYTHONHASHSEED=42`): `checks` **345 OK**, `tests` **283 OK** (includes chat 12), `acceptance` **58 OK**.
- Legacy panels (`Sapiens()` `decide`) vs Step 2: sealed (40 pass), blind (40 pass), fables (17 pass / 13 miss), fresh1 (50 pass), fresh2 (39 pass), neutral (158 pass / 30 miss / 0 wrong) — **0 row diffs** on all six.
- Legacy `evaluation/funnel.py` (240): stages unchanged (`plan_no_execution` 166, `no_plan` 26, `executed_but_audit_fails` 12, `covered_decide_supported` 21, `covered_decide_hypothesis` 7, `covered_decide_unresolved` 8), EM 0.0417, F1 0.0547, role accuracy 123/123 recall 1.0.
- String-literal audit of Step 3 diff in `cemm_sapiens/`: canonical native identifiers, curriculum tags, regexes, and native quantity data only (no English surface words or word lists).

## Measured frontier results (U5 guard, frozen lexical language)

| Metric | Step 2 | Step 3 | Notes |
|---|---|---|---|
| SQuAD-dev 300 graded (fallback `cfg_fallback_lex.json`) | EM 0.0733, F1 0.1855, supported 0 | EM 0.0733, F1 **0.1849**, `supported_count` **9** (`supported_em` 3.0) | `supported` now fires with valid proofs; non-lexical structural F1 0.3044. Overall F1 −0.0006 from source-span label choices. |
| SQuAD-dev 300 graded structural (fallback off) | EM 0.0567, F1 0.1013, supported 0 | EM 0.0567, F1 **0.1007**, `supported_count` **9** (`supported_em` 3.0) | Strict `supported` fires (was 0). |
| MC160 graded structural (240) | 15/240 (0.0625), 0 crashes | **15/240** (0.0625), 0 crashes | Preserved Step 2 gain over Step 1 (11/240). |
| `prose_dev_v1` graded structural | ans 9/48 (18.75%), overall 13/60 (21.67%), foil_supported 0 | ans **9/48** (18.75%), overall **13/60** (21.67%), `foil_supported` **0**, `supported` on answerable 2 (1 exact EM) | Unchanged headline rates, 0 foil supported. |
| `prose_holdout_v1` graded structural | ans 21/160 (13.13%), overall 36/200 (18.0%), foil_supported 0 | ans **21/160** (13.13%), overall **36/200** (18.0%), `foil_supported` **0**, `supported` on answerable 6 (2 exact EM) | Preserved Step 2 gains; `foil_supported` restored to 0 after tightening. |
| Frontier strict `Sapiens(frontier=True).decide` on SQuAD-dev 300 | supported 22 (5.0 EM sum), `hypothesis`-with-value 0 | EM **0.0267**, F1 **0.0418**, supported 28 (7.0 EM sum), `hypothesis`-with-value **0** | EM above legacy `Sapiens().decide` (EM 0.0233, F1 0.0457, supported 22). |

### Important interpretation note (AGENTS.md)

`proof.validate` and source-subset replay establish **source-relative provenance consistency**, not correctness of decoding. On SQuAD-dev, 9 graded answers reach `supported` (3 exact-match EM; others include numeric/span equivalents such as `5000000` vs `5 million` and partial spans such as `1421` vs `1421 to 1904`, plus mis-decoded passage roles such as `item` = `number` on a Tesla write event). Legacy `decide` on the same frozen pool likewise certifies 22 `supported` with 5.0 summed EM. Decode/role quality is reported separately from proof validity and is the target of the upcoming `H_constructed` milestone. Foil false-assertion rate (`status='supported'` on foils) is **0.00** on both prose fixtures (gate ≤ 0.10).

## Receipts

- `evaluation/m7_step3_squad_dev_graded.json`
- `evaluation/m7_step3_squad_dev_graded_structural.json`
- `evaluation/m7_step3_mc160_graded.json`
- `evaluation/m7_step3_prose_dev_v1.json`
- `evaluation/m7_step3_prose_holdout_v1.json`

## Next steps (adjusted plan after considering the external diagnosis)

1. **`H_constructed` source-event construction milestone (inserted next, before story state/cause and LexicalSpace sense factors):**
   - Measure **passage-side source-event and role coverage before question ranking** on frozen SQuAD-dev prose and story fixtures (gold-answer entity present as a role filler of a correctly identified native predicate/operator; role accuracy; proper-name and quantity-particle nominal boundaries; unresolved operand retention).
   - Repair native lemma selection against lexical evidence (no over-stripping final `e` into `'turbin'`/`'flowe'`/`'funde'`/`'rat'` stems) using language morphology/inventory data and native `operator_meanings` — with custom-language controls proving lessons teach morphology cues.
   - Repair multiword proper-name and quantifier-particle boundaries through **language data** (`inventory`/`phrases`/construction rules taught via lessons — e.g. invented multiword proper names containing an interrogative-tagged token and invented multiword quantity particles must stay intact in a custom-language test, with zero English surface strings in code).
   - Preserve and inherit episode/time context (`Cotchery 2015`-style constraints) as scoped, uncertainty-bearing dependencies rather than hard verbatim-sentence filters.
   - Do not auto-promote co-occurrence guesses into facts or self-teaching constructions; keep hypotheses revisable with dependencies, and never relax scope/polarity/authorization boundaries.
2. **Story state/cause (previously Step 4):** `state_window`/`boundary_state`/`historical_state` and curriculum transition/composition data for custody/location/quantity transitions.
3. **Lexical sense factors (previously Step 5):** `LexicalSpace` only via native sense factors (`k.lexicon`) for unseen verbs; keep string-span `lexical_alignment_candidates` off by default and never in strict `decide`.
