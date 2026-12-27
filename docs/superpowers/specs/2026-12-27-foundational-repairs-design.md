# Foundational repairs: occurrence-owned meaning, symmetric questions, joint reconstruction, independent verification

Date: 2026-12-27
Status: approved direction (2026-12-27); awaiting spec review

## Context

Recent rounds (Phases 4l–4w) each fixed a real mechanism, but the funnel
census shows the remaining losses are not one mechanism — they are the
downstream symptoms of four representation gaps. Current funnel
(240 seed-frozen SQuAD items): no_plan 26, plan_no_execution 167,
executed_but_audit_fails 12, covered 35 (supported 21, hypothesis 6,
unresolved 8), EM 3.33%, F1 4.43%.

Audited gaps, mapped to the four principles:

1. **Occurrence-owned meaning.** In `AcquiredLanguageMemory._claims`
   (cemm_sapiens/acquired.py), amount/shade/attribute/unit are frame-global
   `common` fields: the last part's number modifiers overwrite earlier
   ones, and `unit` attaches to the whole frame. The kernel/situation side
   then re-derives the measured subject heuristically
   (`_inventory`: unit from `roles.unit or item or actor-if-cop`). Two
   quantities in one clause (building number 7 vs year 1979) collide
   because neither is owned by its participant.
2. **Symmetric question representation.** Only the Phase 4t chart route
   parses questions as frames, and even it converts parts back to surface
   strings and re-resolves each port independently through
   `nested.descriptions()`. Per-port independent resolution is where
   bound misses come from (49 items): each port picks a fragment entity
   by label (`electronegativity oxygen`, actor=`estimated`) instead of
   binding the question frame's parts jointly to one witnessed event.
3. **Joint reconstruction before ranking.** `decision.execute` executes
   rival plans independently and ranks by completion/stability/mass;
   `_soft_ok_row` (Phases 4v/4w) adjudicates per-term coverage after the
   fact. Nothing checks that a candidate's predicate, participants, and
   qualifiers bind together in a single source occurrence — with owned
   quantities — before ranking. Joint failures land in the "other"
   bucket (24 items).
4. **Independent outcome verification.** `proof.validate` checks
   provenance/replay and `proof.covers_question` audits against taught
   inverse proposals, but decide surfacing and the funnel audit now use
   different standards (an item can be decide=hypothesis and
   funnel=audit-fail simultaneously). Verification does not recompute
   coverage from source anchors — including outstanding and
   contradictory evidence — as the single standard both paths share.

Rejected after measurement (do not revisit as primaries): execution-gated
chart fallback (11 executions, 1 net correct), bound-entity fragmentation
(0 same-head fragments among 87 missed terms), unknown-word verb geometry
in `roots()` (supported 21→20, reverted), port demotion (0 correct added).

## Repairs

### FDD-1: Occurrence-owned meaning in `_claims`

Every amount/attribute/shade/unit emitted from a part's modifiers records
its owning role (the native role of the part that carried it), alongside
the existing flat fields. Single-measured-part frames are unchanged
(backward compatible). `Situation._inventory` derives the measured
subject from the owning role's filler first, falling back to current
derivation. The existing `_shade_role`/`shade_target` mechanism is the
precedent to generalize, not a new pattern.

Test: authored two-quantity clause ("7 Lincoln Square … completed in
June 1979" shape) — each amount owned by its participant; existing
quantity tests unchanged.

### FDD-2: Symmetric frame-template question plans

`Compiler._chart_question` binds question frame parts **jointly** against
witnessed claim frames before falling back to per-port surface
resolution: candidate claim events (same operator family via lemma /
curriculum groups / morph, the existing equivalence evidence) provide
per-role filler candidates; part surfaces resolve against those fillers
first (aliases + descriptor chains), and only unresolved parts degrade
through the existing `descriptions()`/soft-label machinery. Legacy routes
are untouched; the chart route remains gated to the empty-plan fallback
only (Phase 4t/4u gating semantics preserved — execution-gated chart
fallback was measured and rejected).

Test: authored bound-miss shapes (question NP resolving to the claim's
entity via joint binding where per-port resolution picked a fragment).

### FDD-3: Joint reconstruction check before ranking

In `decision.execute`, a candidate row's ranking key gains a joint
consistency component: all hard terms, the answer port, and every owned
qualifier (FDD-1) must bind within a single source occurrence
interpretation — the kernel join already enforces per-plan event
identity; FDD-3 extends the check to qualifier ownership (an amount
whose owning participant is not the bound filler demotes the candidate
below jointly-consistent rivals regardless of mass). Surfacing tiers are
unchanged; this only reorders candidates within existing tiers.

Test: authored two-quantity/two-entity clause where the scalar belongs
to the other participant.

### FDD-4: Verification unification in `proof.py`

One coverage audit used by both `decide` surfacing and the funnel:
recompute per-term coverage from source anchors (claim alignments /
accounting), classifying each soft term as satisfied / violated /
unknown with its owning role. `covers_question` accepts chart frame
templates (port completeness against the question frame's parts, not
only taught inverse proposals). The 4v/4w possessor/satisfied-pinned
rules move into this audit as named tiers (supported = complete;
hypothesis = hard core verified, violations confined to non-identity
roles; unresolved otherwise), so decide and audit can no longer diverge.
`Decision` retains existing fields (value/status/estimate/coverage/
missing) — presentation shape unchanged.

Test: audit/decide agreement on the Korean-boxes and blue-basket shapes.

## Measurement gates (every phase)

- Full gate: checks + tests + acceptance green.
- Funnel stage delta reported per phase (no_plan, no_execution,
  audit_fails, covered tiers, EM/F1); a phase that moves no stage and
  no EM/F1 is reported as representation-only, not a gain.
- Panels: sealed/blind 40/40, fables flip-diff, fresh identical or
  explained, neutral wrong=0. Revert triggers unchanged: fresh wrong>0,
  neutral wrong>0, supported-tier EM drop.
- Role accuracy (`evaluation/role_accuracy.json`) must not regress.

## Non-goals

- No SQuAD-specific vocabulary, constructions, or answer handling.
- No new curriculum data; no changes to statement decode scoring beyond
  FDD-1 ownership fields.
- No changes to chat presentation or social skill layer.
- Operator-absent paraphrase coverage (separate long tail) is out of
  scope except where FDD-2 joint binding incidentally covers it.
