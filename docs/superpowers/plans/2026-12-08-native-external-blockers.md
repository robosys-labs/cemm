# Native External Blockers Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Preserve ordinary external prose as connected native meaning and make that meaning addressable by questions without sentence-specific handlers or fabricated evidence.

**Architecture:** Repair the existing source-to-question pipeline in dependency order: discourse envelopes and native operands, addressed open-action exposure, facet/query construction, guarded conditionals and evidence models, then speculative-state performance. Keep the journal, active World, attention queue and native reasoner; do not add a parallel parser or support-intent engine.

**Tech Stack:** Python 3.13 standard library, `unittest`, SQLite, JSON receipts, SubQ implementation agents with sequential spec and quality reviews.

---

## Global constraints

- No git commits or other git mutations.
- No sentence-specific predicates, aliases, canned support replies, or benchmark-only vocabulary. “Answer template” here means a fixed English support answer, not grammatical realization.
- Every new lexical class is general seed data and has a native consumer; no word is added only to make a probe pass.
- Decoding maps English to source-owned native meaning. Answering selects a native proof or guarded partial. Rendering maps that selected meaning back to grammar using the same native predicates, roles, labels, polarity and scope. Do not hardcode expected English answer strings in the nucleus or use them as external success criteria.
- Full interpretation is tried before recovery. Failed branches are transactional.
- Negation, modality, quotation, attribution, alternatives, conditionals and binders remain closed to unguarded projection.
- No role expectation becomes a type or relation fact. No customer, method, place, group member, payment or speaker identity is inferred merely to answer a question.
- Current 139 tests and the frozen external manifest are regression controls. Valid unknowns remain unknown.
- Tests specify native invariants, not expected English answers: exact role ownership, scope, polarity, dependencies, no invented participants, and no unguarded assertions. Each recovery rule also needs structural variants with different content words and negative controls that must remain unresolved.
- Reviewers independently probe additional variants not supplied to the implementer. An implementation that special-cases the visible examples, rather than the structural contract, is rejected even if the visible tests pass.
- After each task run focused tests, `python -m unittest discover -s tests -v`, and `python -m nucleus.prose_evaluation evaluation/external_prose/manifest.json`.

### Task 1: Preserve matrix clauses after vocatives and address envelopes

**Status: complete.** 12 focused tests and 151 total tests pass; spec and quality reviews approved after a guarded-by-default redesign. Vocative charge/login matrices are retained as open roots, while evidential/attributive prefixes cannot produce bare-fact answers. Only independently attested addresses can export a matrix.

**Files:**
- Modify: `nucleus/language.py` (discourse-prefix/decode boundary)
- Create: `tests/test_discourse_envelopes.py`

- [ ] **Step 1: Add failing controls**
  - `Hi, I was charged twice for order 1234.` and `Hi I was charged twice for order 1234.` retain the same open charge core.
  - `Hi support, I cannot log in to my account.` retains the same modal login core as the sentence without the vocative.
  - A sentence-initial constituent that is not a vocative does not get silently discarded; competing successful readings remain ambiguous.
  - `Dana` in a closing signature does not become the speaker or prove that Dana was charged.

- [ ] **Step 2: Confirm the current root loss**
  The two vocative cases have zero retained roots while the matrix-only controls have one.

- [ ] **Step 3: Implement general envelope candidates**
  At the existing discourse-prefix boundary, when a clause-initial span is followed by a comma and contains no finite predicate, offer the ordinary whole-clause decode and a second decode with that span retained as a discourse/address envelope. Do not require a greeting word list. Select the envelope reading only when the ordinary decode fails or both produce the same meaning; distinct successful meanings remain ambiguous. The envelope owns its exact source span and never enters a nominal role or proves speaker identity.

- [ ] **Step 4: Verify**
  Run the new tests, full discovery and the external receipt. The billing charge unit and email login unit must become retained without claiming a billing/charge answer.

### Task 2: Compose event frequency and typed identifiers without destroying actions

**Status: complete.** 5 focused tests and 156 total tests pass; spec and quality reviews approved, including independent structural variants. Reset/possession survives frequency, and `order 1234` becomes a known head with a typed identifier. Minor follow-ups: temporal-adverb positions, identifier spelling gate, and stronger modifier-linkage assertions.

**Files:**
- Modify: `nucleus/language_en.json` (general frequency/identifier data if needed)
- Modify: `nucleus/language.py`, `nucleus/reading.py`
- Create: `tests/test_event_modifiers.py`

- [ ] **Step 1: Add failing controls**
  - `I tried to reset my password twice.` preserves the reset action and possessed password.
  - `I was charged twice for order 1234.` preserves the open charge patient, an event-frequency description and a `for` marked operand with a typed identifier.
  - `order 1234` retains the known order head and a numeric identifier value, never an entity named `1234`.
  - `twice as large` and `twice the price` do not become occurrence counts.
  - No event is duplicated and no identifier witness is created.

- [ ] **Step 2: Reproduce the operand loss**
  Show that adding `twice` changes a valid reset/possession root into an unresolved nominal.

- [ ] **Step 3: Implement the native modifier/identifier contracts**
  Recognize multiplicative frequency expressions as event modifiers before nominal decoding consumes them. Reuse the existing event/repetition description if it can carry the exact count; otherwise use one source-owned open action modifier with a typed count. Keep the exact surface and frequency separate from nominal participants. Compose a known nominal head followed by a number as head plus an owned identifier value using existing number/identifier machinery.

- [ ] **Step 4: Verify**
  Confirm the reset and passive action cores survive with exact modifier/identifier provenance, while unrelated comparative uses remain outside this rule.

### Task 3: Expose addressed passive actions and repair inquiry-scope possession

**Status: complete.** 10 focused tests and 173 total tests pass; spec and quality reviews approved. Passive wh-questions bind the retained patient with marker/tense guards, without inventing an agent or a commercial charge sense. `How do I reset my password?` now decodes through possession description with no password witness; the method answer stays unknown. Yes/no passive past scope remains a documented answerability limitation.

**Files:**
- Modify: `nucleus/situations.py` (`descriptive_addresses`)
- Modify: `nucleus/concepts.py` (`active_passive_question` and guarded action view)
- Modify: `nucleus/session.py` (reading query inquiry scope)
- Create: `tests/test_passive_queries.py`

- [ ] **Step 1: Add failing controls**
  - A retained `past(event_voice_open(unresolved_action(...)))` produces an addressed attention target with its guard intact.
  - `Who was helped?` selects the patient, not an invented agent; `Was I helped?` preserves past scope.
  - `Who was charged twice?` keeps frequency and marked arguments as guards; a commercial charge sense is still not asserted.
  - Two possible patients remain ambiguous.
  - `How do I reset my password?` decodes through `possession_description` without creating a password witness or `has` fact; the email method answer stays unknown.

- [ ] **Step 2: Confirm zero passive attention targets and the inquiry-scope failure**

- [ ] **Step 3: Implement shared exposure and query scope**
  Traverse `past` and `event_voice_open.content` in the shared address walk, preserving addresses and guards. Extend passive question selection to `who/what + BE + participle`, selecting the retained patient with modifier/attachment guards. Set `inquiry_scope` during reading query decode exactly as in the live query path.

- [ ] **Step 4: Verify**
  Confirm passive actions are addressable without making their open sense factual, and that possession queries never create witnesses.

### Task 4: Unify facet and fallback query construction

**Status: complete.** 15 focused tests and 181 total tests pass; spec and quality reviews approved after modal-placement and past-containment fixes. `Where can …?` forms a place-qualifier query, `what + BE` falls back safely to clause decoding, and inversion preserves gerund nouns, modal ownership and temporal scope. No place or request content is synthesized.

**Files:**
- Modify: `nucleus/composition.py` (`wh` and bounded modal options)
- Modify: `nucleus/language.py` (`what + BE` fallback and inversion options)
- Create: `tests/test_query_facets.py`

- [ ] **Step 1: Add failing controls**
  - `Where can a customer reset a password?` forms a modal action situation plus `qualifier(kind='place', value=answer)`.
  - `Where is the security page?` keeps its existing containment query.
  - `What is the customer asking for?` falls through from nominal classification to clause decoding instead of raising `unresolved_nominal:customer asking for`.
  - Inversion never inserts an auxiliary after a participle that already owns the predicate.
  - Modal candidate search remains explicitly bounded.
  - No place or request content is synthesized when absent.

- [ ] **Step 2: Reproduce the current gaps**
  `missing_reference:where`, `unresolved_nominal:customer asking for`, and `question_inversion_unresolved` as appropriate.

- [ ] **Step 3: Generalize existing selection and fallback paths**
  Route `where + modal` through the same bounded option/selection mechanism as `how`, using the existing place-qualifier contract. Try `what + BE` nominal classification first, then continue to clause decoding after a non-blocking nominal failure. Suppress auxiliary insertions after completed/participle forms. Reuse one work allowance across all modal facet candidates.

- [ ] **Step 4: Verify**
  A well-formed query with no evidence remains unknown. The FAQ location still needs independent place evidence, and request content still needs the native relation in Task 6.

### Task 5: Preserve conditional participants, directives and fronted epistemics

**Status: complete.** 15 focused tests and 196 total tests pass; spec and quality reviews approved after binder-leak, epistemic-occurrence, unrelated-consequent and quotation fixes. Conditional goals and directives stay guarded, fronted `probably` is `possible`, and unrelated later units remain independently usable. The FAQ conditional goal now decodes but has no proven advice answer.

**Files:**
- Modify: `nucleus/composition.py` (conditional question/source composition)
- Modify: `nucleus/language.py` (guard participants, directive consequents, clause-initial epistemics)
- Create: `tests/test_conditional_scope.py`

- [ ] **Step 1: Add failing controls**
  - `What should I do if the reset page shows an error?` decodes matrix and condition separately and retains a guarded goal query.
  - `If the account is probably locked, reset the password.` retains `if(possible(state), request(reset))` without a witness or bare locked fact.
  - `Probably the account is locked.` and `Probably, the account is locked.` retain `possible(state(locked))` with the bare locked query unknown.
  - `if` inside quotation, negation, attribution or a modal body is not split.

- [ ] **Step 2: Reproduce the current scoped-witness and modal-WH failures**

- [ ] **Step 3: Reuse conditional binders and directive contracts**
  Decode matrix and condition separately before modal-WH selection; retain the goal under its condition using the existing guarded-context contract. Bind definite guard participants through the existing conditional binder/domain path rather than requiring witnesses. Compose clause-initial seeded epistemic adverbs before subject decoding, wrapping the complete following clause in `possible`. Retain imperative consequents under the same guard using the existing request/directive constructor.

- [ ] **Step 4: Verify**
  No condition becomes fact and no directive executes. Unknown action models such as `clear`/`try` remain open rather than fabricated answers.

### Task 6: Add only evidence-backed native relations and alternative senses

**Status: complete.** 10 focused tests and 206 total tests pass; spec and quality reviews approved after request-ownership and sense-scoring fixes. `request_content` selects only the current speaker's directive, place/method require independent evidence, competing senses stay ambiguous, and `our` has unresolved group membership. External outcomes remain unchanged where evidence is missing.

**Files:**
- Modify: `nucleus/language_en.json`, `nucleus/core_seed.json` only for general native contracts with consumers
- Modify: `nucleus/language.py`, `nucleus/situations.py`, `nucleus/relational.py` as required by those contracts
- Create: `tests/test_native_relations.py`

- [ ] **Step 1: Add controls that distinguish relation from surface**
  - An explicit `means` construction produces a method link; `from the security page` alone does not.
  - A compatible independently grounded place may support a place qualifier; `from Dana`, `for the customer`, `by the agent` and `in five minutes` may not.
  - `Please refund me.` has queryable request content but is not `goal(owner=Learner)`.
  - Electrical `charge(energy, device)` is preserved; a commercial charge sense is used only with independently supported participant evidence. Competing senses remain open.
  - `our` uses a group owner with explicit or unresolved membership; it never aliases `my` or invents the addressee.

- [ ] **Step 2: Implement general native contracts, not benchmark answers**
  Add request-content selection to the native algebra. Expose location only through independently compatible adjunct evidence. Keep `means` limited to explicit method evidence. Support alternative senses per surface using the existing alternative-frame mechanism and role compatibility; no global surface overwrite. Use existing collection/member algebra for first-person plural ownership with unresolved membership.

- [ ] **Step 3: Verify**
  A method is never inferred from `from`, a payment event never inferred from the physics frame, and a group is never populated by guesswork. Report which external answers remain unknown for lack of evidence.

### Task 7: Profile and reduce speculative-state cost without changing outcomes

**Status: complete.** Measured on the 2.68 KB / 50-unit input (the frozen support paragraph repeated ten times), same script and machine, three runs each: median 4.84 s before and 2.33 s after (best 4.77 s -> 2.29 s). `cProfile` attributed 10.95 s to `World.fork`/deepcopy and 2.66 s to replay-dependency `_stable` before; 5.17 s and 1.45 s after. The deterministic outcome view (work counts, partial sources, retained rows, documents, definition view and audit) is byte-identical before and after (`sha256=35050f9e6c6ad60a1e06d87d6610dbce1c92478a057bb1da71e934aa71ab810b`), and the frozen external manifest keeps an identical `outcome_view` (5 cases, 15 probes: 4 pass, 11 known-gap, 0 fail/unmapped/pending). The earlier 92 s figure was not reproducible on this checkout and is not claimed.

Reproduction (the digest includes source ids, so keep the same id and scope):

    text = ("Hi support, I cannot log in to my account. I tried to reset my "
            "password from the security page, but the page shows an error after "
            "I enter my email address. My account is probably locked now. "
            "Please help me get back into my account. I am using the browser on "
            "my phone. ") * 10
    engine = Engine(diagnostics=False)
    reading = engine.read_prose([{'id': 'transaction-profile', 'text': text}],
                                source_scope='probe:transaction-profile',
                                unit_budget=128)
    # outcome = json-normalized {work, partial_sources, retained, units_read,
    # words_read, committed, authorizes_action, certifies_truth, source_mode,
    # documents, definition_view, audit}; compare its sha256 across revisions.

The unit tests pin semantic controls (failed-branch isolation, native receipts, withdrawal invalidation, determinism, live-world admission); they are not a timing benchmark.

**Files:**
- Modify: `nucleus/world.py`, `nucleus/reading_replay_dependencies.py`, `nucleus/model.py` (exact immutable term sharing), and only proven hot call sites
- Create: `tests/test_transaction_performance.py`

- [ ] **Step 1: Record the baseline**
  Reproduce the 2.68 KB/50-unit profile and save timings. Current evidence: 92 s, dominated by `World.fork()`/deepcopy and replay-dependency tracking; pristine HEAD is 6.06 s for 25 units versus 7.46 s current.

- [ ] **Step 2: Add semantic/determinism controls before optimization**
  Pin failed-branch isolation, unchanged native receipts, source withdrawal invalidation and deterministic outcomes across two runs.

- [ ] **Step 3: Implement measured copy-on-write/delta sharing**
  Share immutable seeds, native terms and replay baselines; use delta overlays for speculative trials instead of repeated full-world deepcopies. Cache candidate evaluation only by exact world revision, source span and expected role. Preserve explicit work budgets and dependency-local invalidation.

- [ ] **Step 4: Verify and report**
  Compare before/after profiles and identical `outcome_view` receipts. Do not claim a scaling improvement unless the same inputs get faster with unchanged meanings.

### Final acceptance

**Status: complete (2026-12-09).** `python -m unittest discover -s tests` → **221 tests, OK**; `compileall` clean. Two external runs are identical under `outcome_view`: 15 probes, **4 pass, 11 known gaps, 0 fail**, 0 pending/unmapped/skipped. Shipped HTTP chat: account state → supported “Yes”, modal login → denied “No”, spatial where → supported “box”.

Remaining external known gaps are evidence or decoding limitations, not fabricated successes: FAQ has no proven method/place; billing lacks a resolved customer/charge participant and signature attribution; the realistic email offers no working reset method. Conditional advice is represented as a guarded goal but its condition/consequence remain open. `our` has unresolved group membership, yes/no passive past scope remains limited, and fronted/conditional scope cases outside the new controls remain open. The deployment shell and general arbitrary-prose reliability are not claimed.

The original instruction remains: run the full test suite, compilation, external harness twice, and the shipped HTTP chat after subsequent changes; update this plan with exact native statuses, retained roots and runtime; separate supported, denied, qualified, valid unknown, structural gap, pending and unmapped.
