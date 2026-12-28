# Unified Open-Slot Native Template Interpretation — Design (Corrected)

Date: 2026-12-28. Baseline: `83267e87` (Steps 1–3) plus regression fixes A1–A8.
Status: implemented foundational slice (`cemm_sapiens/templates.py`); promotion gates below remain to be run before any default enablement.

## Problem

CEMM has one executor but two constructors. Passages are built by `AcquiredLanguageMemory`/`Situation` into kernel events/frames/fluents; questions are built by a separate inverse stack (`questions.py`, `semantic_query.py`, `projection.py`, `semantics.py`, `nested.py`, ~6,800 lines) into `QueryPlan`s with a single hardcoded `?answer`. Measured consequences on this tree: `fourway` holdout `given` (gold passage + gold plan) 60/60 vs `question` (gold passage + raw question) 20/60 and `scene` (raw passage + gold plan) 0/60. Passage construction also loses topology questions need: `"The blue cup became red"` yields two simultaneously active open `color` states; `"Lena will water plants"` yields duplicate `intended` frames one of which is hidden from queries; `"What color was the ball?"` routes through an event instead of a fluent.

Question purposes (participants, state changes, objectives/causal links, descriptions, outcomes) are not five grammars. Each is an open position in one native structure:

| Purpose | Native topology with hole(s) |
|---|---|
| Participants | hole(s) in entity roles of a `t:frame` |
| State changes | hole on `from`/`to` of a `t:trans` (closed fluent intervals) |
| Objectives/causal | hole on endpoint/kind of a `t:edge` between two templates (kernel `add_cause` kinds) |
| Descriptions | hole on `value` (or relation) of a `t:fluent` |
| Outcomes | hole inside a template scoped by explicit phase/modality/time envelope |

## Decision

**Open-slot native templates** (chosen over isolated query-world elaboration and over a third grammar store). Statements parse to `goal='T'` templates; questions parse to `goal='Q'` templates wrapping the same inner `'T'` productions with a reporting envelope (`mode='bind'|'polar'`, hole list, aggregation). Both materialize/lower through one algebra in `cemm_sapiens/templates.py`.

## Corrections folded in (from deep review)

- **C1 partial construction:** clauses with no complete covering retain partial templates: grounded siblings materialize (`add_frame(missing_roles=...)`, `k.add_partial`); unknown spans become holes/obligations, never fake witnesses; learning uses only independent positive premises.
- **C2 raw-token entry:** unified parsing consumes `Language.tokens` (no tag-driven chunking); open spans up to `max_span_tokens` (default 6) with `chart.truncated` reported. Tag-free control includes multiword proper-ish and quantity-particle spans kept intact by literal anchors.
- **C3 separate goals:** `'T'` proposition vs `'Q'` envelope over shared inner productions.
- **C4 full topology:** `t:compute`, `t:window`, `t:ordinal`, `t:content` included; envelope carries aggregation/shape/ordinal/negate.
- **C5 primary vs secondary holes:** `h0` → `'?answer'` hard exact slot; secondary holes lower soft (penalty, never erase primary).
- **C6 compatible-refinement union:** parses of one clause merge only when bindings are compatible; conflicts stay separate interpretation worlds; mass aggregates by max per value, never summed across overlapping plans.
- **C7 transition honesty:** before-interval ends at `after_start-1` (inclusive `active()`); unknown `from` stays unknown; no fabricated initial values; causality only via licensed `t:edge`, never adjacency.
- **C8 coverage/certification:** `proof.covers_frontier_question` maps holes/ports from the plan (not literal `'?answer'` only); all Step 3 strict gates retained.
- **C9 pre-registered H_constructed metrics:** `M_gold_any`, `M_gold_port`, `M_op_match` on frozen dev contexts plus `fourway` decomposition; promotion floors: tag-free suite 100%, fourway holdout `scene`/`question` ≥ 0.60 unified-only, SQuAD-dev unified structural F1 ≥ 0.20 and ≥ Step 3 baseline, MC160 ≥ 0.20, prose answerable ≥ 0.30, `foil_supported` = 0, default panels 0 diffs. C12 dev ceiling spike first; locked holdout untouched.
- **C10 fallback accounting:** `unified=False` defaults byte-identical to Step 3; `unified_only` reported separately from `unified_with_legacy_fallback`.
- **C11 learning/retraction:** `teach_template` source-labelled; `retract(source)` revokes chart rules and template lessons; hypotheses never self-certify (`independent()` guards retained).
- **C12 lemma attestation:** independent evidence only (actions/lemmas/chart words/encounters/posteriors); no tag-only attestation; unattested stems stay provisional surface handles bridged by soft morph/kernel operator candidates.
- **C13 bounded chart cost:** positional categories from tree paths, span cap, temporary-source retraction, `truncated` → `incomplete`.
- **C14 non-goals:** no general syntax acquisition, arbitrary quantifier domains, durable tentative learning, general counterfactual simulation, legacy-module retirement, or locked-holdout evaluation in this milestone.
- **C15 polar algebra:** all grounded participants hard; True only from clean witness, False only from grounded refutation/opposite denied witness, else unknown. (Regression fixes A2 implement this for the frontier path.)
- **C16 kernel mention/empty-domain semantics:** constant mention fillers denote referent options in hard joins; unresolvable proper referents block every plan family.
- **C17 resource honesty:** compute outputs are bindings (no event binder); truncation propagates to `Decision.truncated`/missing and blocks `supported`; soft budget counts uncertain branches.

## Regression fixes landed with this slice (A1–A8)

A1 compute binder; A2 polar sequencing/`ev_id`/segregation; A3 proper-unknown blocking in `_compiler_frontier_plans`; A4 constant-mention hard joins in `logic._rows.match`; A5 truncation propagation; A6 uncertain-only soft budget (test replaced per C11); A7 primary-only clean stability set; A8 dead `_converted_legacy_plans` already absent (verified). Plus B1 probe dedup factors/evidence, B2 operator meanings+morph candidates, B3 fair interleave, B4 hole-general identity stability, B5 content-predicate port mapping, B6 token-gap span windows, C12 lemma attestation.

## Implemented slice

- `templates.py`: tree constructors/validation, `materialize` (frames with `missing_roles`, fluents, transitions with closed before-intervals, causal edges via `add_cause`, content links, windows, ordinals), `lower_query` (frame/fluent/transition/edge/content/compute/window/ordinal → hard/soft `QueryPlan` with `?answer` canonical hole), `execute_template` (Step 1 ranking, multi-hole rendering, strict attempt via `_certify_strict`).
- `language.py`: `Language.teach_template` (delegates to contrast-inducing `teach` with `goal='T'|'Q'`, `keep_names=False`) and `parse_template` (temporary open-span productions, retracted in `finally`).
- `acquired.py`: dedicated `template_language` store, `teach_template`/`parse_template`, retraction wiring.
- `facade.py`: opt-in `Sapiens(unified=True)` (default `False`): `teach_template(...)`, unified-kernel ingest on `read`, unified-first `comprehend` with legacy fallback only when no template parse exists.

## Remaining for promotion (not in this slice)

Starter-English claim→template bridge for unified reading; compatible-refinement union across chart parses; `covers_frontier_question` hole-general port audit for transitions/edges; frozen H_constructed measurement harness and C12 ceiling spike; panels under `unified=True`; persistence of template lessons across export/load.
