# Guarded head retention through an unresolved action argument

Date: 2026-12-07
Status: approved design (slice 1)

## Problem

Ordinary support sentences lose independently usable meaning when one argument
cannot be attached.

Verified on the shipped webchat:

| Input | Native grounding |
|---|---|
| `I can log in.` | 1/1 source known |
| `I cannot log in.` | 1/1 source known |
| `I can log in to my account.` | 0/1 source known |
| `I cannot log in to my account.` | 0/1 source known |

The retained root for the last sentence is:

```
unresolved_fragment(surface="cannot log in to my account", subject=e1,
                     reason="predicate_open:unconsumed_action_arguments:login")
```

The `login` head, its subject and the `can`/`not` polarity are all discarded, so
`Can I log in?` has no native evidence and returns "I don't know".

## Cause

`nucleus/language.py:2329` raises `unconsumed_action_arguments:<frame>` after
the required roles of an action frame are bound. The error propagates out of
`modal()`, which had already composed the modal/negation envelope, and the
clause fallback at `nucleus/language.py:3455-3468` replaces the whole predicate
span with one opaque fragment.

## Approved change (slice 1)

1. At the frame boundary, when all required roles are bound, `check_frame`
   passes, and unconsumed tail words remain, return a source-owned guarded
   fragment instead of raising:

   ```
   unresolved_fragment(
       subject=<clause subject>,
       content=<atom(frame, bound roles)>,
       surface=<unconsumed remainder>,
       reason="action_attachment_unresolved",
       attachment=<owned open attachment>)
   ```

2. The existing `modal()` envelope is preserved around the fragment, including
   `negated=True`, because the fragment is returned inside `scoped_predicate`.

3. The fragment is not an assertion, occurrence, witness, effect, admission or
   teaching example. It remains open.

4. The clarification/dependency path names the retained head and the exact
   unresolved remainder. If the existing `goal_dependencies` /
   `partial_consequences` path does not connect, the fallback is a clarification
   receipt, never an unguarded yes/no answer.

## Rejected alternative

Longest-prefix re-parsing at the clause boundary: expensive, heuristic cut, and
it bypasses the frame's own role accounting.

## Acceptance criteria

- The refined root for `I cannot log in to my account.` contains the `login`
  head and the modal negation, plus the unresolved remainder.
- No new native assertion, occurrence, witness or effect is created.
- The restriction remains open (`current_open` true).
- Existing simple state/designation QA probes are unchanged.
- The before/after probe matrix is reported, including unchanged cases.

## Out of scope

- Unconditional yes/no answering of `Can I log in?`.
- How-to/method questions.
- Email triage and deployment concerns.

## Risks and mitigation

Returning fragments too eagerly could mask genuine parse errors. The fragment
path applies only when `check_frame` succeeds, required roles are complete, and
the remainder is non-empty; otherwise the original error is raised.

## Validation (slice 1)

Implemented in `nucleus/language.py` (frame boundary), `nucleus/goal_dependencies.py`
(guarded receipt) and `nucleus/session.py` (rendering).

- `python -m unittest tests.test_partial_meaning -v`: 7 tests pass.
- Before/after on 17 unchanged probes: only `I cannot log in to my account.`
  moved (source coverage 0/1 to 1/0); the other 16 probes are identical.
- Smoke matrix (spatial question, location rendering, name, door state,
  conditional reading, server location) is identical to a pristine HEAD
  worktree.
- `Can I log in?` still returns `unknown`. It now renders:
  `I understood that you cannot log in, but I have not resolved "to my account".
  Can you describe how they belong together?`
- The source remains `current_open`; no `login` assertion is created.
- Limitation: this is guarded partial reporting, not yes/no comprehension. The
  grounding counter is not an accuracy score and its movement is not claimed
  as a comprehension gain.

## Slice 2: the marked remainder is owned, not opaque

The unconsumed remainder is passed through the existing
`reading.event_marked_arguments` constructor. For `to my account` the retained
fragment now carries:

```
attachment = marked_argument(
    marker = "to",
    value  = possessed(owner=<speaker>, subject=Ref("account", kind)))
```

- `to` is owned as the marker, `my` as possession by the actual speaker, and
  `account` as the account kind. The phrase is no longer an opaque span.
- The marked argument lives on the fragment envelope. `login` has no declared
  attachment role, and the frame contract correctly rejects an invented one
  (`incompatible_roles`), so no extra role is forced onto the frame.
- The role of the marked argument is still unselected and is asked about, not
  guessed. No type, role or occurrence is asserted.
- The guarded receipt now reads: `I understood that you cannot log in, and I
  understood "to my account" as a marked argument, but I have not selected its
  role in that action. Which role does it play?`
- `python -m unittest tests.test_partial_meaning -v`: 8 tests pass.
- The 17-probe matrix is unchanged from slice 1 apart from the target; the
  six-case smoke matrix is identical to the pristine HEAD baseline.
- Remaining open: selecting the role and resolving the modal negation scope.
  These are separate native gaps and are not claimed as solved here.

## Slice 3: contraction scope and clarification policy

- A contracted negation (`cannot`, `can't`) shares one source span between
  the modal and `not`; that ownership now yields `Form('not', modal(...))`, so
  `I cannot log in.` answers `Can I log in?` with **denied**. A separated
  `can not` keeps its genuinely ambiguous scope and remains unknown.
- Clarifications are now restricted to entities, concepts, expected outcomes
  and state change. The generic structural questions ("Which participants and
  relationships belong together...", "describe its participants...") are no
  longer generated. Reference-identity questions about an ambiguous entity
  remain.
- `I cannot log in to my account.` now generates no clarification at all. Its
  receipt states the retained modal and the owned marked argument.
- `python -m unittest tests.test_partial_meaning -v`: 11 tests pass.
- The 17-probe matrix changed only for the target sentence; the six-case smoke
  matrix is identical to the HEAD baseline.
- Logical limit: with the attachment, the source is `not(can(refinement))`.
  That does not determine `not(can(core))`, so the yes/no stays unknown unless
  the attachment is established as essential to the action. Without the
  attachment, the contracted negation is decisive.

## Slice 4: grounded marked references are supportive context

Stated product principle: entities/concepts are primary targets; markers like
`to` and possessives like `my` are supportive and clarify the entity.

- When the unconsumed remainder parses as a marked argument and its operand is
  fully attested (no free variables, no unresolved native atoms, all referenced
  kinds/entities known), the marked phrase is treated as supportive context:
  the action core is kept and the modal/negation envelope is applied to it.
  `I cannot log in to my account.` -> `Can I log in?` is **denied**;
  `I can log in to my account.` -> **supported**.
- An unattested operand (`to the flux capacitor`) does not get this treatment:
  the action stays a guarded fragment and the question stays unknown.
- `I can not log in to my account.` remains unknown: separated negation scope
  is unresolved.
- Tradeoff: for the supportive case the marked argument is not part of the
  semantic root. The raw source text remains in the journal and is re-readable;
  no structural clarification is asked.
- `python -m unittest tests.test_partial_meaning -v`: 10 tests pass.
- The 17-probe matrix changed only for the target sentence; the smoke matrix is
  identical to the HEAD baseline.

## Review of the external-comprehension pass

Kept (each changed an external outcome):
- contracted `cannot`/`can't` resolves to outer negation; `can not` stays open;
- structural clarifications are no longer asked;
- a fully attested marked reference is supportive context, so `I cannot log in
  to my account.` answers `Can I log in?` with No, and the positive form with Yes;
- an unattested remainder keeps the licensed head and the owned marked operand
  as a guarded fragment with a readable receipt.

Reverted as unproven surface area:
- a definite-kind fallback in query reference resolution: it changed the
  internal gap (`missing_reference` -> `literal_kind_mismatch`) but no external
  answer in any probe;
- decision-log writes that were not retained after the reading snapshot.

Measured external blockers, not yet fixed:
- BE inversion in query mode: `Is the cat on the mat?` ->
  `question_inversion_unresolved`; the correct uninverted order is attempted,
  but the copular locative complement does not parse in query mode.
- Instrument/agent modeling: `Did the key open the door?` fails because
  `open.subject` requires a person; an inanimate instrument is not represented.
- Same-form tense: `I reset the password.` cannot answer `Did I reset the
  password?` because `reset` is present/past ambiguous.
- Passive state: `I am logged in.` cannot answer `Am I logged in?`.

## Slice 5: tense from explicit expressions, generalized

- A fronted past expression (`Yesterday, ...`) now licenses the same native
  `did` operator the suffix path already used. `Yesterday I reset the
  password.` answers `Did I reset the password?` with Yes.
- The rule applies to any known verb surface that has no already-completed past
  form. It no longer consults the fixed `same_form_tenses` list, so the pattern
  learned from known cases applies to unknown same-form verbs.
- All vocabulary comes from the seed data (`relative_temporal_adverbs`,
  `forms`, `completed_forms`); no word is added in code.
- Without a temporal expression, `I reset the password.` remains open: the
  nucleus does not guess present vs past.
- Remaining: question morphology for verbs such as `set`, `cut`, `read` and
  `put` still fails after the source is read; there is no general tense learner
  beyond explicit expressions and existing morphology.
- `python -m unittest tests.test_partial_meaning -v`: 13 tests pass.

## Slice 6: source-owned answers render their labels

- A reading answer now carries `render_labels` for only the references it
  actually binds, and `Engine.render` prefers those over the live-world map.
- `Where is the server?` -> `Berlin`; `Where is the cat?` -> `box`;
  `Who opens the door?` -> `Dana`. No internal trace IDs are shown.
- Control unchanged: `What is my name?` -> `Son`.
- This is display identity, not new reasoning: the binding and its proof are
  unchanged.
- `python -m unittest tests.test_partial_meaning -v`: 15 tests pass.

## Slice 7: declared multiword predicates after the copula

- A copular complement that is a declared predicate phrase (`logged in`) is
  composed as a predicate instead of being forced through nominal
  classification. The rule reads `predicate_phrases` from the seed; no word is
  added in code.
- `I am logged in.` -> `Am I logged in?` is now **supported**.
- Controls unchanged: `The cat is happy.`, `The cat is in the box.`,
  `What is my name?`, `Is the account locked?`.
- `I was born in Berlin.` -> `Was I born in Berlin?` now parses but remains
  unknown: the past copula + predicate path is a separate gap.
- `python -m unittest tests.test_partial_meaning -v`: 16 tests pass.

## Slice 8: spatial relation ownership

- Added the closed-class seed entry `"on": "contact"` to `topology_surfaces`
  (a data entry in the vocabulary database, not code).
- `spatial_complement` now accommodates a definite reference in statements
  (`allow_new=not query`), matching the dedicated `in` branch. Without this the
  statement never introduced the reference the question needed.
- `The cat is on the box.` -> `Is the cat on the box?` is **supported**, as is
  `under the box`.
- `The cup is on the table.` parses the question but stays unknown: `table` is
  not an attested kind. That is vocabulary coverage, not composition.
- Attempted and reverted: a disjunctive `where` query over `in`,
  `spatial_topology` and `spatial_order`. It regressed the working `in`
  location answer, so the where-query remains a measured blocker.
- `python -m unittest tests.test_partial_meaning -v`: 18 tests pass.

## Slice 9: wh-location across native spatial relations

- The answer path now tries the existing topology and signed-order native
  queries only after literal containment is unknown. It adopts a result only
  when exactly one alternative has supported bindings.
- `Where is the cat?` now answers `box` for `in`, `on` and `under` relations;
  internal relation/direction variables are not rendered.
- Relation-valued binding rows no longer collide with the renderer's metadata
  field: the metadata prefix is applied only to a string relation marker.
- Unknown participant types remain open. `The cup is on the table.` composes
  the relation, but `table` is only a provisional entity and the relation
  requires independently evidenced `spatial participant`; no category is
  inferred from that requirement.
- `python -m unittest tests.test_partial_meaning -v`: 20 tests pass.

## Slice 10: past-copula action questions

- `was`/`were` inversion now applies the same native `past` wrapper to
  non-stative action frames that `did` questions already used.
- `I was born in Berlin.` -> `Was I born in Berlin?` is **supported**.
- Controls remain supported: past state (`The door was open.`), past location
  (`Dana was in Berlin.`) and past spatial relation (`The cat was on the box.`).
- `python -m unittest tests.test_partial_meaning -v`: 22 tests pass.
- The original 17-probe matrix still differs only for the intended login probe;
  all other source-coverage outcomes are unchanged.
