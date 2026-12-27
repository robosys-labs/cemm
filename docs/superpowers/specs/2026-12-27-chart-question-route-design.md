# Unified chart question route — design

Date: 2026-12-27
Status: approved direction (2026-12-27); awaiting spec review

## Context

The standing SQuAD funnel (240 seed-frozen items) at audit time:

- no_plan: 74 — every compiler route yields zero plans
- plan_no_execution: 130
- executed_but_audit_fails: 5
- covered: 31 (supported 17, hypothesis 6, unresolved 8)

Route audit of all 74 no-plan items: `compile_graph`, `knowledge.parse`,
`semantics.inverse/plans`, and `Compiler._acquired` each return zero for
every one of them. `Lexicon.request()` returns an empty request type for
the dominant missing shapes:

- in-situ wh: "Plants lack **what** kind of immune cells?"
- wh-after-preposition: "inlaid **with what** objects?",
  "based on a novel **by what** author?"
- wh-head noun: "**What** halftime performer previously headlined…?"

The declarative statement chart (`Lexicon.parse(question=False)`) already
frames these token sequences. Question compilation is construction-
inventory-bound while statement parsing is general; that asymmetry is the
defect. Recent per-item patches (modal scope, embedded complements,
descriptor chains) each fixed a real mechanism but joined the same
route-proliferation pattern.

## Approach

Add one fallback route in `Compiler.compile()` (cemm_sapiens/questions.py):

1. **Gating.** The route runs only when the materialized request list from
   all existing routes is empty. It can therefore only convert current
   abstentions into executions; it never competes with or overrides an
   existing route. This bounds regression risk to the no-plan bucket.

2. **Wh-slot detection.** Tokenize the question and parse each chunk with
   the declarative chart. For each frame containing an interrogative
   token, the answer slot is the frame role whose part contains that
   token (as head word or among its modifiers). Role mapping:

   | frame role | slot |
   |---|---|
   | subject, agent | actor |
   | object, target | item |
   | descriptor_X | X |
   | location, possessor, origin, instrument, purpose, time, attribute, shade | itself |

   Fronted/inverted questions keep the existing learned-request routes;
   this route is for forms `Lexicon.request()` does not cover.

3. **Plan generation.** Other frame roles become bound surfaces
   (modifiers + head, in source order) and are passed through the existing
   `expand_event(op=lex(head.form), roles, slot)` machinery, reusing
   degradation to soft label terms, scalar handling, and — downstream in
   `compile()` — the modal frame+phase synthesis. No new query engine and
   no new curriculum constructions.

## Failure behavior

- No interrogative token, no declarative frame, or no wh-containing part:
  the route yields nothing; current abstention is preserved.
- Answer-shape: `expand_event` defaults apply (scalar unless the caller
  route overrides); the route does not special-case shapes.
- Spurious executions are the known risk. Revert triggers are unchanged:
  fresh-prose wrong > 0, neutral wrong > 0, or supported-tier EM drop.

## Alternatives considered

- **Always-on route** (competing with existing routes): rejected for the
  first implementation — gating-only-when-empty makes precision impact
  measurable and reversible.
- **Graph-pattern synthesis** (search claims for operators matching
  question content): rejected as primary; it duplicates the executor's
  job at compile time and needs its own precision guards. The existing
  relaxation ladder already covers pattern-level fallback at execution.
- **More curriculum question constructions** (data-only): rejected as
  primary — it is the surface-patching pattern this design replaces.

## Validation

Tests-first, authored controls for each missing shape:

- in-situ wh: "Plants lack adaptive immune cells." /
  "Plants lack what kind of immune cells?"
- wh-after-preposition: "Some boxes are inlaid with mother-of-pearl
  objects." / "…inlaid with what objects?"
- wh-head noun with fronted subject wh covered by existing routes
  (regression guard, unchanged behavior)
- by-phrase agent: "The miniseries was based on a novel by Alex Haley." /
  "…by what author?"

Then: full gate (checks/tests/acceptance), funnel (no_plan must drop;
report stage delta), fresh prose, neutral (wrong must stay 0),
sealed/blind/fables flip-diff, reseal.

## Non-goals

- No changes to statement decode, execution semantics, or the relaxation
  ladder.
- No new curriculum data.
- Operator-absent paraphrase coverage (separate bucket) is out of scope.
