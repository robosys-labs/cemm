# Foundational repairs (revised after decode/operate audit) — design v2

Date: 2026-12-27
Status: v1 approved direction; v2 revised after audit subagent report (ses_d48e130e), awaiting re-approval

## Context

Funnel at audit time: no_plan 26, plan_no_execution 167,
executed_but_audit_fails 12, covered 35, EM 3.33%, F1 4.43%.

A read-only audit (2026-12-27) traced the full pipeline
`Lexicon.parse → _claims → Claim → Situation._execute →
EventHypothesis/SemanticFrame/StateFluent/QuantityFluent →
Compiler/nested → logic.execute → decision ranking → proof/funnel audit`
and found 18 role/predicate translation sites (~14 distinct tables).
The original FDD plan (v1) would have added more layers in
acquired/situation/questions/decision/proof — widening the
decode/operate disconnect. This v2 redesign moves every repair into the
native claim/frame algebra or the single shared choke point, and deletes
downstream re-derivation instead of supplementing it.

## Repairs (revised)

### FDD-1R: Typed owned qualifier tuples through Claim into frames

`_claims` already computes per-part descriptors in `_part_desc`
(acquired.py). Instead of flat `amount_owner`/`unit_owner` meta-roles
(minted as entities by `_read`, paired inconsistently with last-wins
`amount`), emit structured tuples on the claim dict:

- `quantities=((native_role, amount_surface, unit_surface_or_None), ...)`
  one entry per measured part, in source order;
- `shades=((native_role, shade_surface), ...)` replacing `_shade_role`
  string plumbing;
- `attributes=((native_role, attribute_surface), ...)` for
  `<role>_attribute` descriptors.

`Situation._read` stores them as typed fields on `Claim` (new fields
after `relation_policy`, synthesized in exactly one place from flat
fields for legacy/single-quantity claims). `_execute` passes them through
`add_event`/`add_frame` into `SemanticFrame` fields with defaults.
`_inventory` consumes quantity tuples deterministically
(subject = filler of owning role, dimension = unit surface); the
heuristic subject/unit derivation (situation.py:2267-86) and the
shade/attribute prior-claim scans (1884–1932) are deleted for
tuple-backed claims and retained only as legacy fallback. Flat
`amount`/`unit`/`shade` claim fields remain for compatibility with
existing consumers, now derived from the tuples (first quantity) instead
of last-wins overwrites.

### FDD-2R: Single witness filter at `nested.arguments`

All compiler routes share `nested.arguments` (product of per-role
`descriptions()` candidates). Add the witness filter there: retain only
candidate combinations witnessed by a single claim (same operator
family via existing lemma/groups/morph evidence; bound idents must appear
as that claim's fillers in the corresponding roles). If filtering empties
the product, fall back to the unfiltered product (flexible-by-default:
never worse than today). No changes to `_chart_question` gating; no new
equivalence computation (reuse the compatibility test already in
`semantics.plans`).

### FDD-3R: Quantity owner in the kernel

`QuantityFluent` gains `event` and `role` owner fields (defaulted for
legacy rows), populated from FDD-1R tuples at write time.
`logic._rows` gains owner binding on the existing
`quantity`/`quantity_window` branches (or one `quantity_of` branch).
Inconsistent candidates then fail the hard join or report violated soft
coverage identically for decide, funnel, and proof. No `decision.py`
ranking changes.

### FDD-4R: One coverage tier function, funnel trusts decide

- Hoist `_soft_ok_row`'s rule into a named function over
  `QueryResult.coverage` in `logic.py` (coverage already lives there),
  called by both `decision.py` and `evaluation/funnel.py`.
- Funnel covered tiers become `decide().status` directly (already
  computed); delete the duplicate audit expression (funnel.py:82-89).
- `proof.py` is unchanged except: test whether chart-template plans pass
  `covers_question` today (generic fallback may already be vacuous-true);
  only if a test proves a hijack (e.g. inverse-obligations early return)
  fix it there. No coverage recomputation in proof; `validate` remains
  provenance/replay only.

## Measurement gates (every phase, unchanged)

Full gate green; funnel stage delta per phase; role accuracy no
regression; sealed/blind 40/40, fables flip-diff, fresh identical or
explained, neutral wrong=0. Revert triggers: fresh/neutral wrong>0,
supported-tier EM drop. A phase with zero stage/EM movement is reported
as representation-only.

## Non-goals (unchanged)

No SQuAD-specific vocabulary or constructions; no new curriculum data;
no chat-layer changes; no new translation tables — each phase above
either deletes a re-derivation or moves it into the one shared site.
