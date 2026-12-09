# Native External-Prose Comprehension Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Recover connected, source-owned native meanings and answerable questions on the unchanged external FAQ/email probes without sentence-specific handlers, benchmark vocabulary, or weaker proof/scope checks.

**Architecture:** Keep the existing journal, isolated active `World`, `Grounder`, attention queue and native reasoner. Repair argument boundaries before frame binding, reuse active reference evidence in queries, compile ordinary questions into native goal/method selections, and preserve epistemic/temporal force. A small harness reports source retention, query decoding, native proof, rendering and runtime separately.

**Tech Stack:** Python 3.13 standard library, `unittest`, SQLite, JSON. No new packages or external services.

---

## Evidence and acceptance policy

Current external-probe results are recorded in the preceding diagnosis: only the account-state and modal-login answers are supported/denied; the FAQ, billing and realistic-email questions remain unresolved. The 22 tests in `tests/test_partial_meaning.py` are developmental controls, not an external accuracy score.

The following are valid outcomes and must not be “fixed” into affirmative answers:

- `Was Dana charged twice?` remains unknown without reliable Dana attribution.
- `How do I reset my password?` after the login email remains unknown because that email describes an attempt, not a method.
- `What should I do?` remains unknown without a retained goal or taught policy.
- `probably locked` may support possibility, never a bare locked fact.
- Unknown participant categories remain unknown; a role expectation is not type evidence.

Global constraints:

- No git commits, worktree mutations or other git mutations.
- No sentence-specific predicates, aliases, rewrites or seed additions intended only to make a probe pass.
- No new parser or reasoner. Reuse `event_marked_arguments`, `open_attachment`, `active_concept_reference`, `selection`, `Form('possible')`, `qualified`, and the existing proof lifecycle.
- Full operand decoding is always tried before recovery. Queries and chronological/live execution stay strict.
- No unwrapping negation, modality, quotation, attribution, alternatives or binders into facts.
- After every task run `python -m unittest discover -s tests -v` and the external harness. Report unchanged and negative results.

### Task 0: Freeze a small external-prose receipt harness

**Status: complete.** 36 harness tests pass; spec and quality reviews approved. After the Task 5 native change the manifest was re-baselined: 15 probes, 4 pass, 11 known gaps, 0 fail, exit 0. The bare `Is the account locked?` probe is honestly unknown; a separate native `possible(state(locked))` probe is preferred-supported. Manifest digest `4623bfd3cc07fdf8af9233a29cdc37ccb58d3a9287a5cc1ca4ec909a2968c798`.

**Files:**
- Create: `nucleus/prose_evaluation.py`
- Create: `evaluation/external_prose/manifest.json`
- Create: `evaluation/external_prose/README.md`
- Create: `tests/test_prose_evaluation.py`

- [ ] **Step 1: Write failing harness controls**

Use `unittest` to cover these exact behaviors:

```python
def test_duplicate_case_id_rejected(self):
    manifest = {'schema':'cemm.external_prose_manifest/1','frozen':True,
                'cases':[{'id':'same','split':'development','mode':'chat','turns':[],'probes':[]},
                         {'id':'same','split':'development','mode':'chat','turns':[],'probes':[]}]}
    with self.assertRaises(ValueError):
        validate_manifest(manifest)

def test_preferred_is_not_certified(self):
    answer = {'status':'preferred_supported','native_status':'supported',
              'premise_derivation_valid':True,'proof_verified':False,
              'complete':False,'native_complete':True}
    stage = proof_stage(answer)
    self.assertEqual(stage['claim_tier'], 'preferred')
    self.assertFalse(stage['certified'])

def test_known_gap_is_not_pass(self):
    self.assertEqual(verdict({'known_gap':{'id':'g','why':'unimplemented'}}), 'known_gap')
```

Also test that a stable outcome view excludes `runtime_ns`, host paths and timestamps, and that pending source work yields `pending`, not `pass`.

- [ ] **Step 2: Run the controls and confirm the module is absent**

Run: `python -m unittest tests.test_prose_evaluation -v`
Expected: import failure for `nucleus.prose_evaluation`.

- [ ] **Step 3: Implement the bounded harness**

Expose only this interface and return contract:

- `MANIFEST_SCHEMA = 'cemm.external_prose_manifest/1'` and `RECEIPT_SCHEMA = 'cemm.external_prose_receipt/1'`.
- `load_manifest(path)` returns the parsed dictionary and rejects non-object JSON.
- `validate_manifest(manifest)` returns `None` or raises `ValueError` with the invalid field.
- `manifest_sha256(manifest)` returns the canonical 64-character source digest.
- `proof_stage(answer)` returns native status, claim tier, certification/completeness flags, bindings and dependency receipts.
- `decode_stage(answer)` returns `decoded`, `query_open` and `query_gap` without consulting proof status.
- `outcome_view(receipt)` returns only deterministic semantic outcomes, excluding runtime and host metadata.
- `verdict(probe_receipt)` returns `pass`, `fail`, `known_gap`, `pending`, `unmapped` or `skipped`.
- `run_case(case)` returns one complete case receipt in a fresh in-memory `Engine`.
- `run_manifest(manifest, *, split=None)` returns the schema-valid receipt and summary.
- `main(argv=None)` writes the selected receipt and returns 0 for no failing probes, 1 for failures, 2 for invalid input, or 3 for pending work.

Use `Engine`, not `ChatLab`, so no UUIDs enter the receipt. For every case record: source-unit count, retained/rootless/open units, work/exhaustion, query gap/open status, native status/completeness/proof flags, bindings, rendered text and per-operation nanoseconds. `claim_tier` is `certified` only when `proof_verified and complete`, `preferred` when premise derivation is valid, otherwise `unknown`, `query_open` or `pending`. Do not add semantic instrumentation; timing is `read_ns`, `ask_ns`, `render_ns` and explicitly combined where decoding/proof cannot be separated.

The manifest freezes the unchanged account-state, modal-login, two-sentence FAQ, short billing email and realistic login email. Keep the original questions for comparison. Add only separately identified semantic-target probes, including `Was I charged twice?` and `What is the customer asking for?`; do not replace original questions. Expected outcomes may be `supported`, `denied`, `unknown`, `qualified`, `pending` or `known_gap`, with a rationale. A known gap never counts as a pass.

- [ ] **Step 4: Freeze and run the baseline**

Run: `python -m unittest tests.test_prose_evaluation -v`
Expected: all harness controls pass.

Run: `python -m nucleus.prose_evaluation evaluation/external_prose/manifest.json`
Expected: valid JSON receipt preserving the currently unresolved FAQ/billing/email outcomes without calling them successes.

### Task 1: Add a bounded native constituent frontier before final-role binding

**Status: complete.** 35 partial-meaning tests and 69 total tests pass; spec and quality reviews approved. External receipt unchanged in answers (only `realistic-email` retention: rootless units 2→1). A plural-possessive frontier edge remains a documented minor limitation.

**Files:**
- Modify: `nucleus/language.py` (`Grounder.frame_arguments`, operand helpers)
- Modify: `nucleus/reading.py` (passive event recovery)
- Test: `tests/test_partial_meaning.py`

- [ ] **Step 1: Add failing native-root controls**

Add controls for all of these:

- `Please help me get back into my account.` retains one `help` atom and an open suffix; it does not manufacture a `get back` kind.
- `I opened the door with the key.` retains `open(subject, object)` with exactly the declared roles and no invented `instrument` role.
- `I opened the door with the flux capacitor.` retains the `open` core and an open marked operand.
- `I was charged twice for order 1234.` retains a past open passive action with patient, an open frequency modifier and a `for` marked argument; it does not assert the physics `charge` frame or create entity `1234`.
- `Customers can reset their password from the security page.` retains `reset(customer, ...)` with the `from` span outside the password object; the plural possessor stays open until Task 2.
- Negation/modality and quotation controls prove no core escapes its owner.
- `I opened the door.` remains an ordinary `open` atom.

Example assertion:

```python
engine, _, row = self.open_reader('Please help me get back into my account.')
root = decode(row['refined_root'])
self.assertEqual(sum(a.predicate == 'help' for a in atoms(root)), 1)
self.assertTrue(any(a.predicate == 'unresolved_fragment' and
                    'get back into my account' in dict(a.roles).get('surface','')
                    for a in atoms(root)))
self.assertFalse(any(a.predicate == 'isa' and
                     dict(a.roles).get('kind') == Ref('get back','kind')
                     for a in atoms(root)))
```

- [ ] **Step 2: Run the new controls and confirm failure**

Run: `python -m unittest tests.test_partial_meaning -v`
Expected: the new help/open/passive controls fail at the diagnosed boundaries; the original 22 controls pass.

- [ ] **Step 3: Implement `constituent_frontier` and `frontier_operand`**

Add these methods to `Grounder`:

```python
def constituent_frontier(self, words, *, limit=12, max_cuts=6):
    """Return ascending (cut, structural_evidence) hypotheses, never roles."""

def frontier_operand(self, words, text, *, validate=None, **options):
    """Return (value, consumed_count); full operand wins before any split."""
```

Frontier evidence comes only from the existing attachment markers, known predicate/finite forms and pronoun boundaries. Reuse the marker inventory used by `event_marked_arguments`; do not create a second divergent vocabulary table. Do not split at `of`, coordination, relative markers, inside parentheses, or directly after an article/possessive.

`frontier_operand` rules:

- Active, non-query, non-chronological reading only.
- Try the full operand in a fork first and commit it if successful.
- After a non-blocking `Gap`, try at most six evidenced cuts in the first twelve words.
- Each prefix must decode through the normal operand path or the existing pending-nominal constructor; constraints and `validate(branch, value)` must hold.
- Distinct successful semantic keys raise `constituent_frontier_ambiguous`; never choose by recency.
- Return the successful branch and consumed count. The caller owns the suffix.

In `frame_arguments`, use this only for the final pattern part and only if `argument_markers` did not rewrite token identities. Validate a candidate with `world.check_frame(atom(frame, **{**roles, part: value}))`. Advance by the consumed count so the existing remainder block owns the suffix. Do not add roles to a frame.

In `reading.recover_event_predicate`, add a bounded BE + known participle frontier. It may retain `unresolved_action(surface, patient, modifier=open_attachment(...), attachment=marked_argument(...))` under the existing voice guard. It must not convert the open action into the seed `charge` frame, and must not fire for ordinary adjectives.

- [ ] **Step 4: Run focused and full regression tests**

Run: `python -m unittest tests.test_partial_meaning -v`
Expected: all controls pass, including quotation/negation and plain-open controls.

Run: `python -m unittest discover -s tests -v`
Expected: no regressions.

Run the external harness and record the recovered roots separately from answer status. A retained open help/charge action is not itself a correct customer answer.

### Task 2: Bind generic plural possession without witnesses

**Status: complete.** 53 partial-meaning tests and 87 total tests pass; spec and quality reviews approved. FAQ possession root recovered (`their password` → possessed by the customer kind); external outcomes unchanged. Minor follow-ups: attribution controls could pin retention, and the `its`-vs-resolved-`it` preference needs a product decision.

**Files:**
- Modify: `nucleus/language.py` (`Grounder.operand`, `Grounder.possessive`)
- Test: `tests/test_partial_meaning.py`

- [ ] **Step 1: Add failing possession controls**

Cover:

- `Customers can reset their password.` retains `possessed(subject=password(kind), owner=customer(kind))` inside the existing modal.
- `A customer can reset their password.` uses the same generic pattern.
- `Customers reset their passwords.` retains generic possession without a modal.
- `Customers cannot reset their password.` preserves outer negation.
- No new entity and no `has` assertion is created by these generic binds.
- `Their password is wrong.` remains unresolved with no owner.
- `Dana can reset their password.` does not coerce Dana into a kind.
- Two generic antecedents produce an ambiguity, not a recency choice.

- [ ] **Step 2: Run and confirm the plural-possessor failure**

Run the new controls. Expected: `plural_possessor_unresolved` on the generic cases.

- [ ] **Step 3: Reuse the existing generic-possession constructor**

In `operand`, immediately after the existing `their own` generic-kind case, accept plain `their`/`our` when the supplied matrix owner is a `Ref(..., 'kind')` and reading is non-chronological. Decode the possessed nominal with `np(..., allow_new=False, as_kind=True, concept=True)` and return `atom('possessed', subject=item, owner=owner)`. Append the existing interpretation evidence marker; do not introduce an entity or assert `has`.

In `possessive`, replace the unconditional plural rejection only for a unique current generic antecedent. Reuse the same `generic_antecedents` and relational `bind` path already used for `its`. Zero antecedents remains `plural_possessor_unresolved`; multiple antecedents is ambiguous. Entity owners never enter this generic branch.

- [ ] **Step 4: Verify scope and regression controls**

Run focused and full tests. Confirm negative, quoted and unrelated-owner cases do not inherit the customer. Run the external harness; report the FAQ root change independently of whether a method answer is yet available.

### Task 3: Let query references use retained positive classifications

**Status: complete.** 71 partial-meaning tests and 105 total tests pass; spec and quality reviews approved. The adapter reuses guarded positive classifications only, with exact classification provenance and reselection propagation. External receipt unchanged: the frozen email retains no addressable customer classification, so the problem probe honestly remains `missing_reference:customer`; no problem/goal model is claimed.

**Files:**
- Modify: `nucleus/concepts.py` (`active_concept_reference`)
- Modify: `nucleus/language.py` (the active-reference call gate)
- Test: `tests/test_partial_meaning.py`

- [ ] **Step 1: Add a failing realistic-email reference control**

Read the unchanged realistic login email. Assert that the retained source has `isa(speaker, customer)` and that asking `What is the customer's problem?` currently returns `query_gap == 'missing_reference:customer'`.

The target after implementation is **not** a supported problem answer. The target is `query_gap == 'missing_possession'` (or a native query receipt with no problem evidence), with no new `has(customer, problem)` assertion.

Add negative controls for negated, quoted, conditional and two-customer classifications. Conditional/attributed content must not become an unguarded reference. Source withdrawal must invalidate the preference.

- [ ] **Step 2: Run and confirm the current reference failure**

Expected: the source classification exists while query decoding fails before native proof.

- [ ] **Step 3: Repair the existing active-reference adapter**

In `active_concept_reference`, when an owned occurrence is the `kind` role of a positive `isa(subject, kind)` matching the queried label, consider the classified **subject**, not the category itself. Require a visible current `Ref` subject, expected-sort compatibility, no current denial and current occurrence guards. Normalize a pending subject only through its existing identity. Record the exact `subject` address, source trace and `reference_open=True` dependencies in the existing decision.

Allow this adapter in query mode by removing only the `not query` gate. Keep `active_reading` and non-chronological gates. Ordinary admitted candidates still win. Do not extend `preferred_taxonomy_rows` to individual `isa` rows and do not install a taxonomy edge from a preferred reference.

- [ ] **Step 4: Verify that only the reference blocker closes**

Run focused and full tests. The realistic-email question must progress beyond `missing_reference:customer`, while the problem/goal model remains open. Ambiguous or scoped classifications must not resolve unconditionally.

### Task 4: Compile method and goal questions into existing native selections

**Status: complete.** 85 partial-meaning tests and 119 total tests pass; spec and quality reviews approved. `How can …?` / `How do …?` / `How did …?` now form native method selections, and `What should … do?` selects an existing goal. External decoding improved for `faq:how-reset` and `billing:what-should`; their native answers remain unknown because no method or policy evidence exists. The how-modal search is capped at four clause trials with an explicit work-budget gap.

**Files:**
- Modify: `nucleus/composition.py` (`wh`)
- Test: `tests/test_partial_meaning.py`

- [ ] **Step 1: Add failing query-formation controls**

- `How can a customer reset a password?` produces a native how/method selection with no `missing_reference:how` gap and no method answer when none exists.
- `How do I reset my password?` produces the corresponding native how/method selection; no method is invented.
- `How did I reset my password?` retains native past scope.
- `What should I do?` after `I want to reset my password.` returns the retained goal content as a preferred answer, without execution or authorization.
- `What should I do?` with no goal is unknown, not a fabricated action.
- Negated, quoted, attributed or generic-owner goals do not become answer facts.
- Existing `How are you?` and `How many ...?` paths are unchanged.

- [ ] **Step 2: Run and confirm the current WH gaps**

Expected: `missing_reference:how`, `wh_meaning_unresolved` or `modal_wh_meaning_unresolved` before native proof.

- [ ] **Step 3: Reuse `selection` and the native `goal` contract**

For `how` followed by a modal or `do`/`does`/`did`, extend the existing option construction rather than adding a second how-query engine. `do`/`does`/`did` already decode the remaining clause and call `selection(n, 'how', mode=...)`; add modal forms to those options and preserve `modal_unspecified(form, content)` in the selected content. Factor the existing inversion helper into `completed_query(world, node)` and use it from both `language._decode_words` and `composition.wh`, so `did` wraps only non-stative action frames in `Form('past', ...)` and leaves state/stative content unchanged. Reuse the same selection call for modal and auxiliary forms. Multiple distinct successful semantic keys remain ambiguous. No method, participant or occurrence is supplied by the adapter; the selected related situation must be independent of the action being asked about.

For `what should <owner> do`, resolve the owner with `np(..., query=True, allow_new=False)` and return `atom('goal', owner=owner, content=Var('answer','meaning'))`, with a query-interpretation receipt identifying normative selection over an existing goal. Do not equate `should` with desire as a source fact; the query merely selects any already retained goal. No execution, authorization or advice generation follows.

- [ ] **Step 4: Verify query formation independently of source coverage**

Run focused and full tests. A well-formed query with no evidence must remain unknown. The email how-to question must not inherit a method from the unrelated FAQ unless that source is explicitly in the same collection.

### Task 5: Preserve epistemic possibility and temporal qualification

**Status: complete.** 18 focused epistemic tests and 139 total tests pass; spec and quality reviews approved. `probably locked now` is retained as a possible present state, never a bare fact; the bare locked query stays unknown while the possibility is preferred-supported. The external baseline is 4 pass / 11 known gaps / 0 fail.

**Files:**
- Modify: `nucleus/language_en.json` (general closed-class epistemic-adverb table)
- Modify: `nucleus/language.py` (copular epistemic scope and temporal-state guard)
- Create: `tests/test_epistemic_qualification.py`

- [ ] **Step 1: Add failing epistemic controls**

The principal target is:

```text
qualified(
    content=possible(state(account, locked=true)),
    occurrence=False,
    time=Ref(...:present, 'relative_time'))
```

Test all of the following:

- `My account is probably locked now.` has that retained shape and no `relative_state_scope_unresolved` gap.
- A bare `state(locked)` query remains unknown; the only matching state atom is under `possible`.
- `possible(state)` is `preferred_supported` with valid premise derivation, `proof_verified=False` and `complete=False`.
- The existing time qualifier is projected.
- Explicit denial remains denied; possibility and denial are not treated as a contradiction.
- Withdrawal removes the possibility; revision to `My account is locked now.` replaces it with the plain state and leaves no stale possibility.
- Plain state, plain denial and live chronological behavior are unchanged.
- Unknown qualifier attributes remain rejected.

- [ ] **Step 2: Run and confirm the two-stage failure**

Expected: `probably` falls into nominal classification, then the suffix-`now` guard raises `relative_state_scope_unresolved`.

- [ ] **Step 3: Reuse `Form('possible')` and `qualified(time=...)`**

Add a general `epistemic_adverbs` table to `language_en.json`, mapping ordinary epistemic adverbs to the existing `possible` operator and adding those surfaces to `non_head_modifiers`. Do not add them to finite `modal_forms`; do not add strong certainty adverbs. The table is general lexical data, not an English-answer template.

In the copula branch of `pred`, before nominal classification, an active descriptive non-query reading of an epistemic adverb recursively decodes the remaining copular complement with `scoped=True` and wraps the complete result in `Form(operator, (inner,))`. Keep chronological/live behavior unchanged. Record seed provenance.

In `anchored`, replace the strict bare-state-only temporal guard with a bounded helper that accepts a state or unresolved-property atom beneath explicit unary `not`, `possible`, `capable`, `permitted`, `obligatory` or `necessary` envelopes, at depth at most four. Return the complete original node under the existing temporal qualifier. Do not unwrap `past` or arbitrary forms.

Do not add a probability operator or epistemic score. `probably` is retained only as the weaker native possibility; its exact surface remains in the source and provenance.

- [ ] **Step 4: Verify no fact admission and dependency invalidation**

Run `python -m unittest tests.test_epistemic_qualification -v`, then all tests and the harness. Confirm no unscoped locked fact, no stale answer after withdrawal/revision, and no claim that preferred possibility is certified or calibrated probability.

### Task 6: Integrated verification and honest residual-gap report

**Status: complete.** Verified 2026-12-08:

- `python -m unittest discover -s tests`: **139 tests, OK**; `compileall` clean.
- External receipt (twice): 15 probes, **4 pass, 11 known gaps, 0 fail**, 0 pending/unmapped/skipped; `outcome_view` identical (20 KB compared), only timings differ.
- Shipped HTTP chat: account state → supported “Yes”; modal login → denied “No”; spatial where → supported “box”.

Remaining external known gaps (not passes): how/where/who query forms, inverted `was I`, and `customer` nominal decoding; missing method, problem and goal-policy evidence; the frozen email retains no addressable customer classification. The billing `charge` sense remains the physics frame, numeric order identifiers are unmodeled, `our` has no group model, the conditional epistemic guard and fronted epistemic adverbs remain unhandled, and the plural-possessive frontier edge is a minor limitation. Long-input cost and the email/web deployment shell are outside this plan.

**Files:**
- Modify: `docs/superpowers/plans/2026-12-07-native-external-prose-comprehension.md` (actual results only)
- Create: `evaluation/external_prose/current-receipt.json`

- [ ] **Step 1: Run every control**

Run:

```powershell
python -m unittest discover -s tests -v
python -m compileall -q nucleus tests
python -m nucleus.prose_evaluation evaluation/external_prose/manifest.json
```

Expected: all developmental controls pass and compilation succeeds. The external receipt must retain any remaining known gaps explicitly.

- [ ] **Step 2: Repeat the external receipt**

Run the harness twice. Compare `outcome_view` results, excluding runtime and host fields. Any changed result without a source/code change is reported as nondeterminism, not averaged away.

- [ ] **Step 3: Exercise the shipped HTTP chat**

Start `python -m nucleus.webchat --db :memory: --port 0`. Verify the account-state control, modal-login denial, and one newly recovered native partial through `/api/new` and `/api/message`. Stop the server cleanly.

- [ ] **Step 4: Record actual outcomes and remaining blockers**

Update the plan with exact before/after statuses and root changes. Separate:

- source retained vs rootless;
- query decoded vs query gap;
- preferred native answer vs certified answer;
- valid unknowns vs demonstrated structural blockers;
- runtime and pending/exhausted work.

Do not claim general external comprehension, a complete billing model, email triage, arbitrary method learning, or calibrated probability. The physics/billing `charge` sense, numeric order identifiers, general email parsing, arbitrary controlled complements, and long-input performance require separate evidence-driven milestones unless the external receipt proves otherwise.

## Self-review

- Every reported external failure has either a bounded implementation task or an explicit residual limitation.
- No task requires a benchmark-specific word, frame, synonym or expected answer template.
- No task treats retained structure as proof, a preferred answer as certified, or a role expectation as type evidence.
- Task order respects dependencies: harness → argument frontier → generic reference → active query reference → native question formation → force preservation → integrated evidence.
- Implementation is sequential because Tasks 1–5 touch shared native files; no concurrent writers are permitted.
