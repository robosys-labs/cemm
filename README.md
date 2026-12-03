# M121 — Native dependencies and qualified external prose

M121 repairs the observed nominal, clause, reference-domain, query-construction,
and acquisition bottlenecks through the existing native layer. Source-owned
uncertainty now survives more complete constructions, with conditional readout,
exact-span clarification, and journaled form learning.

**350 tests pass; all 305 existing tests are unchanged.** On the original external
corpus, literal grades move from 9 correct / 3 partial / 12 missed / 1 incorrect to
9 / 4 / 11 / 1. The six proof-verified supported answers remain six. Separate
form-only learning recovers two partial Rabbit answers; the NOAA measurement
question gains a conditional partial answer. Broad comprehension remains limited,
and measured ingestion cost increases.

Read [VALIDATION_M121.md](VALIDATION_M121.md) for implemented behavior, actual
before/after examples, performance, scope controls, and remaining bottlenecks.
The complete source/query evidence is in
[evaluation/bottlenecks121.json](evaluation/bottlenecks121.json).

```bash
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/run_m120.py evaluation/replay121.json --suite legacy
PYTHONPATH=. python evaluation/intervention_m121.py evaluation/rabbit_forms_replay121.json
```

---

# M120 — Native prose dependency continuity

M120 retains qualified nested material descriptions, exact named bearers with
unresolved modifiers, scoped possessive collections, and unknown nominal list
members through the existing native World and source journal. Personal reference
uses the same living-participant domain throughout parsing, convergence,
questions, and learned conditional role refinement. Explicit lexical markers
constrain known role allocation; uncertainty remains attached to its source.

The unchanged original corpus gains one **qualified partial description** for
the Moon's material sentence; verified support remains **6 of 25** positive
targets. The six new development passages move from **15 verified, 2 probable,
and 3 missed** to **15 verified, 4 probable, and 1 matching partial**. The full
Rabbit identity chain and complex Dog event narrative remain incomplete.

Start with [VALIDATION_M120.md](VALIDATION_M120.md) for implementation, final
tests, evidence levels, controls, limitations, and replay commands.
[RELEASE_M120.json](RELEASE_M120.json) records the frozen runtime and evidence
hashes. The archive includes complete before/after receipts and
[independent findings](evaluation/PROSE120_FINDINGS.md).

---

# M119 — Continuous native prose understanding

M119 connects shared lexical and operand construction, source-owned semantic
dependencies, explicit participant continuity, qualified partial answering,
reviewed morphology, relational interaction models, and bounded existential
questions through the existing native World and source journal.

Development transfer improves from **18 to 26 verified answers out of 35**, with
two additional useful partial answers. On the unchanged original external
passages, verified support remains **6 of 25** and one previously missed question
gains a qualified partial description. These results establish bounded gains;
the remaining external-prose bottlenecks are documented explicitly.

Start with [VALIDATION_M119.md](VALIDATION_M119.md) for implemented behavior,
examples, all test results, performance observations, limitations, and replay
commands. [RELEASE_M119.json](RELEASE_M119.json) records runtime and evidence
hashes. The complete archive includes the before/after answer receipts and
[independent evaluation findings](evaluation/PROSE119_FINDINGS.md).

The public reader entry points remain `ContinuousMeaning.append`, `describe`,
`learning_needs`, `converse`, and strict `ask`. Interpret native proofs, probable
answers, qualified descriptions, and unknown results as separate evidence levels.

---

# M113 — Broader native source and question comprehension

Source reading and English questions now share more of the existing native
clause, identity, scope and value construction. The reader retains unfamiliar
compound participants, punctuated names, active/passive roles, explicitly past
descriptions, independent coordinated clauses, explicit examples, typed
quantified states and supplied measurements. Unknown meanings remain local
dependencies and can produce explicitly conditional source descriptions.

```python
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning

with Engine(diagnostics=False) as engine:
    reader = ContinuousMeaning(engine, situated=True, incremental=True)
    reader.append("A child frints a box. The box is blue.")
    print(reader.converse("What does the child frint?"))  # partial_description
    print(reader.converse("Is the box blue?"))           # supported source meaning
    print(reader.ask("What does the child frint?"))      # unknown in strict mode
```

The authored paired diagnostic improves from **12/29 to 24/29 English answers**
and **12/27 to 22/27 native answers**, preserving **29/29 unsupported-answer
controls**. It was used during repair and is not a blind benchmark. The original
unchanged broader corpus improves from **7/25 to 9/25 automatically graded
answers**; both additions are partial source descriptions. These results do not
establish unrestricted English comprehension.

See [VALIDATION_M113.md](VALIDATION_M113.md) for root causes, scope controls,
evidence tiers, performance and the remaining failures. See the
[reader guide](CONTINUOUS_MEANING_README.md) for answer interpretation and use.
The existing native terms, World, source journal and learning lifecycle remain
the shared foundation; the seed vocabulary and dependencies are unchanged.

Run active checks with `PYTHONPATH=. python -m unittest discover -s tests -v`.
Replay the paired diagnostic with
`PYTHONPATH=. python evaluation/composition113.py evaluation/composition113_replay.json`.

---

# M112 — Continuous semantic dependencies

Source identities now survive partial meanings, learning, correction and saved-reader
reopen. The continuous reader exposes identity-specific native roles, unresolved
dependencies, source history, learning needs and questions through the existing
World and journal. Learned interaction models participate in reference competition
and hypothetical consequence reuse without becoming lexical definitions or actual events.

See [VALIDATION_M112.md](VALIDATION_M112.md) for the investigation, before/after
traces, scope controls, measured results and remaining limits. The authored dependency
diagnostic improves from 11/17 to 17/17 answerable checks; the frozen broader prose
score remains unchanged. This release does not establish unrestricted prose comprehension.

```python
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning

with Engine("knowledge.sqlite", diagnostics=False) as engine:
    reader = ContinuousMeaning(
        engine, situated=True, incremental=True, source_id="case-001"
    )
    # A saved source is restored automatically when its Engine reopens.
    if not reader.text:
        reader.append("A child opens a box and daxes the box. The box is blue.")
    print(reader.converse("Is the box blue?"))
    print(reader.describe("box"))
    print(reader.learning_needs("box"))
    print(reader.clarifications("box", final=True))
```

`source_id` opts into durable source retention in the existing episode journal.
The default reader remains transient. `replace(text)` revises a source;
`withdraw()` removes its active text; stale replacements and invalid source budgets
are rejected. These operations do not assert the source's interpretations as facts.
`at=0` on questions or descriptions reads through source unit zero using current
learned knowledge, without later source text.

Run all active semantic checks with `PYTHONPATH=. python -m unittest discover -s tests -v`.
Replay the independent diagnostic with
`PYTHONPATH=. python evaluation/dependency112.py evaluation/dependency112_replay.json`.

---

# M111 — Source-local perspective activation

Explicitly named speakers and recipients can become opaque source-local identities before category grounding. Independent attributed utterances survive earlier unresolved utterances; adjacent reciprocal turns can generate an unasserted recipient hypothesis. Frozen external comprehension remains 7/25. See [VALIDATION_M111.md](VALIDATION_M111.md).

---

# M110 — Continuous conversational perspective

The situated reader reuses native scoped composition across complete, source-owned quote spans. Independently delimited utterances share exact perspective while retaining force; unresolved later utterances no longer erase an attributed prefix. Frozen external comprehension remains 7/25. See [VALIDATION_M110.md](VALIDATION_M110.md).

---

# M109 — Source-owned dialogue and conversational scope

The experimental `situated=True` profile now reuses native scoped composition on existing exact instance identities. Addressed quotations retain their speaker, recipient and scoped content; requests, questions and permissions are not executed actions. See [VALIDATION_M109.md](VALIDATION_M109.md) for paired diagnostics, unchanged realistic benchmark and limitations.

---

# M105 — Recursive native ownership and state-conditioned attention

The experimental `situated=True` profile composes bounded positive coordinated matrix operations with shared native source addresses and competing definite references. Prior-state observations can activate guarded native transitions as hypotheses, without asserting or learning them. Frozen graded comprehension 6/25; lexical adaptive learning 6/6; 92 unique integrity tests passed across split execution. See [VALIDATION_M105.md](VALIDATION_M105.md) for scope, paired receipts and limitations.

---

# M104 — Source-addressed native composition

Current validation: [VALIDATION_M104.md](VALIDATION_M104.md). Experimental situated profile: 6/25 frozen graded, 5/25 agreement-based, 1/4 additional naturalistic passages; 86 active integrity tests passed. Source-owned native role composition precedes the serial search for a bounded class of matrix relations. No seed or dependency changes.

---

# M99 — Joint contextual activation

See [VALIDATION_M99.md](VALIDATION_M99.md). Frozen realistic graded 6/25; strict 4/25; 63 active integrity tests passed. The shared-controller role search consumes M98 activation records and reuses native role closure. Open references and coordinated attachments remain provisional. No seed or dependency changes.

---

# M98 — Source-owned contextual activation

Current entrypoint: [VALIDATION_M98.md](VALIDATION_M98.md) and [continuous reader guide](CONTINUOUS_MEANING_README.md). Frozen graded external comprehension 5/25 (M97 4/25); 61/61 active integrity tests passed. No seed changes. Source activation is provisional, not a complete role-composition solver. Run `PYTHONPATH=. python -m unittest discover -s tests -v`; paired diagnostic: `PYTHONPATH=. python evaluation/activation98.py evaluation/activation98_replay.json`.

---

# M97 — Persistent contextual meaning

Current entrypoint: [VALIDATION_M97.md](VALIDATION_M97.md) and [continuous reader guide](CONTINUOUS_MEANING_README.md).

Run active integrity tests: `PYTHONPATH=. python -m unittest discover -s tests`. Paired contextual diagnostics: `PYTHONPATH=. python evaluation/context97.py evaluation/context97_replay.json`. M97 recovers 4/4 contextual targets (M96 0/4), with no unsupported positives among 15 controls. Frozen realistic comprehension remains 4/25. Prior learning results retained. No historical gates reinstated.

---

# M96 — Narrative continuity and temporal meaning

Current entrypoint: [VALIDATION_M96.md](VALIDATION_M96.md) and [continuous reader guide](CONTINUOUS_MEANING_README.md).

Run active integrity tests: `PYTHONPATH=. python -m unittest discover -s tests`. Narrative evaluation: `PYTHONPATH=. python evaluation/narrative96.py evaluation/narrative96_replay.json`. Frozen realistic comprehension remains 4/25; narrative diagnostics improve 3/7 to 7/7 and one target definition is acquired in all three wording variants. No historical benchmark gates reinstated.

---

# M94 — Meaning-first source composition

**Current entrypoint:** [VALIDATION_M94.md](VALIDATION_M94.md) and the [continuous reader guide](CONTINUOUS_MEANING_README.md).

The realistic benchmark is observational, not a release gate. Its frozen 25 answerable questions improve from 1 to 4; all 10 unanswerable controls remain unknown. The active semantic-integrity suite has 42 passing tests. Existing adaptive learning and explanation-learning evaluations retain their 5/6 and 4/4 results.

Run the suite: `PYTHONPATH=. python -m unittest discover -s tests -v`. Replay: `PYTHONPATH=. python evaluation/realistic91.py evaluation/replay94.json`. Paired diagnostic trace: `PYTHONPATH=. python evaluation/foundation94.py evaluation/trace94.json`.

---

# M93 — Learning from explanations

**Current entrypoint:** see [VALIDATION_M93.md](VALIDATION_M93.md) and [continuous reader guide](CONTINUOUS_MEANING_README.md).

Run the active integrity suite: `PYTHONPATH=.:tests python -m unittest discover -s tests -v`.
Run adaptive explanation evaluation: `PYTHONPATH=. python -m evaluation.adaptive93 evaluation/replay93.json`. Earlier lexical evaluation: `PYTHONPATH=. python -m evaluation.adaptive92 evaluation/replay92.json`.
Run the observational realistic-prose corpus: `PYTHONPATH=. python -m evaluation.realistic91 evaluation/realistic_replay.json`.

Historic milestone material below is retained for architecture context; its old scripts/tests are archived in M91, not active gates. See `RETIRED_M92.txt`.

---

# CEMM Grounded Nucleus — Milestone 64

Native Boolean tree shaking, symmetric independent operand recovery and shared source admission. 450/450 regression tests; authored stress diagnostics 20/34 → 34/34. Matched external targets unchanged at 4/10 verified and one conditional. Runtime +104 Python lines (0.68%); no seed or dependency changes. Profile 63 requires source replay. See `VALIDATION.md`, `VALIDATION_M62.md`, and matched evaluation receipts.

# CEMM Grounded Nucleus — Milestone 62

Bounded recursive nominal candidates and query-local, verified conditional reasoning. Matched external targets 3/11 → 6/11, plus two conditional-only targets; fresh positives 1/4 → 2/4. 441/441 regression tests. No seed or dependency changes. Runtime +194 Python lines (1.28%). Profile 62 requires source replay. See `VALIDATION.md` and `VALIDATION_M61.md`.

# CEMM Grounded Nucleus — Milestone 61

Focus: bounded recursive nominal composition, explicit category alternatives, and delayed subtype grounding of restricted quantities. Matched external support 0/7 → 2/7; four post-freeze targets remain 0/4. Controlled supplemental acquisition enables previously unsupported account lower bound and withdrawal retracts it. Regression 433/433; runtime +115 Python lines (0.76%); no seed or dependency changes. Profile 61 requires replay of older source journals. See `VALIDATION.md` for results, limitations and reproduction. Previous release validation: `VALIDATION_M60.md`.

# CEMM Grounded Nucleus — Milestone 60

Focus: explicit semantic skeletons involving ungrounded category labels, deferred attachment ownership, and positive fact projection within reported observations. Matched external target support 1/8 → 5/8; post-freeze unchanged 1/3; complete verified 0/8. Final regression 425/425; runtime +71 Python lines (0.47%). One native content-valued observation frame, three manual modifier bindings, no new native categories. Profile 60 requires replay of older journals. See `VALIDATION.md` for exact scope, evidence and limitations.

Previous release validation: `VALIDATION_M59.md`. Older release documentation follows.

# CEMM Grounded Nucleus — Milestone 58 (selective comprehension)

Focus: independently grounded count and possession heads, source-relative opaque nominal mentions, and query-local deferral of explicitly independent attachments. Matched authored development diagnostic 0/6 → 6/6. Original M57 first-post external input matches SHA-256: partial units 0 → 1; verified support for at least two accounts, but the unrestricted exact count remains unknown. No new seed, native category, frame, relation contract, dependency or LLM. Runtime +167 Python lines (1.13%). Profile 58 requires replay of older journals. See `VALIDATION.md` for exact limits and receipts; `VALIDATION_M57.md` preserves the preceding release.

```python
from cemm_grounded import Engine
with Engine(chronological=True, diagnostics=False) as e:
    e.read('Dubai is a city and has printers, computers, and valhackirs.')
    result = e.assess('Is Dubai a city?')
    assert result['state'] == 'complete' and not result['clarifications']
    city = next(r for r, v in e.w.entities.items() if v.label == 'dubai')
    mentions = e.association_mentions(city)
    assert mentions[0]['surface'] == 'valhackirs'
    assert mentions[0]['status'] == 'source_mention_only'
```

Previous release documentation follows.

# CEMM Grounded Nucleus — Milestone 57

Focus: native contextual quantification and identity comparison without fabricated witnesses or timeless rules over changing possessions. Matched 1/10 → 10/10; final-runtime regression 405/405. Frozen support 38/57, published 1/9, zero supported frozen foils. Same exposed Mozilla thread improves partial units 2/15 → 4/15; strict probes remain 0/3. Separate post-freeze thread 0/2 strict probes on both versions. Runtime +114 Python lines (+0.78%); no seed or dependency changes. Profile 57 requires replay of older journals. See `VALIDATION.md` for exact implementation, diagnostics, reproduction and limitations.

Previous release documentation follows.

# CEMM Grounded Nucleus — Milestone 56

Focus: preserve independently supplied discourse identities after failed decoding, retain typed partial meanings and prevent false grounding of negative quantifiers. Final regression 395/395; eight new tests. Frozen support 38/57, published 1/9, zero supported false foils. On the same exposed Mozilla thread, 13/15 units remain unresolved and two are partial, with 0/3 complete native probes. Speaker retention and partial possession now work; the fabricated Nothing identity is removed. Runtime +69 Python lines (+0.47%), no seed or dependency changes. Profile 56 requires replay of older journals. See `VALIDATION.md` for exact scope, evidence and limitations.

Previous release documentation follows.

# CEMM Grounded Nucleus — Milestone 55

Focus: native effect-to-guard goal discovery using existing typed transition contracts and the sequence simulator. Matched 8/16 → 16/16, complete final-runtime suite 387/387, no supported frozen foils. Frozen support remains 38/57; a fresh real three-post Mozilla thread leaves 14/15 units unresolved. Runtime +143 Python lines; one existing taxonomy correction, no new kinds, frames, relations, adapter entries, dependencies or LLM calls. Profile 55 requires replay of older journals. See `VALIDATION.md` for scope, evidence and limitations.

```python
from cemm_grounded import Engine, atom
from cemm_grounded.model import decode
with Engine(chronological=True, diagnostics=False) as e:
    e.read('My door is locked. My door is closed. I want my door to be open.', speaker='customer', addressee='helper')
    door = next(r for r, v in e.w.entities.items() if v.kind == 'door')
    goal = atom('state', subject=door, dimension='open', value=True)
    result = e.plan_goal(goal)
    assert result['status'] == 'routes_found'
    assert [a.predicate for a in decode(result['routes'][0]['actions'])] == ['unlock', 'open']
    assert not result['authorizes_action'] and not e.w.events
```

Previous release documentation follows.

# CEMM Grounded Nucleus — Milestone 54

Focus: source-backed contextual necessity, explicit action-goal requirement assessment, and native occurrence-relative repetition. Matched development diagnostic 7/15 → 15/15. Frozen support 38/57, published 1/9, zero supported foils. Inherited full suite 369/369 before final scope refinements; final-runtime seven new and 54 targeted inherited tests passed. Runtime +115 Python lines, one native relational contract, no new entity kinds, frames, dependencies or LLM calls. Profile 54 requires replay of older journals. See `VALIDATION.md` for measured scope and limitations.

```python
from cemm_grounded import Engine, atom
with Engine(chronological=True, diagnostics=False) as e:
    e.read('My account is locked. I want to access my account.', speaker='customer', addressee='helper')
    e.acquire_support([{'id': 'manual', 'text': 'A password is required to access an account.'}], topics=['account', 'password'])
    answer = e.ask('Do I need a password to access my account?')
    assert answer['status'] == 'supported' and e.verify(answer)
    account = next(r for r, v in e.w.entities.items() if v.kind == 'account')
    needs = e.assess_goal_action(atom('access', subject=e.w.speaker, object=account))
    assert needs['status'] == 'needs_resource_binding'
    assert not needs['authorizes_action']
```

Previous release documentation follows.

# CEMM Grounded Nucleus — Milestone 53

Focus: computational grounding of modality and quantity sufficiency. Existing native guard proofs and acquired prerequisites constrain action candidates; unique locally associated resources are discovered without caller binding. Count thresholds and enough inquiries reuse native arithmetic and explicit goals. Matched development diagnostic 3/14 → 14/14. Frozen support 38/57, published 1/9, zero supported foils. No new native kinds, frames, dependencies or LLM calls; two reusable relational contracts. Profile 53 requires replay of older journals. See `VALIDATION.md` for measured scope, verification and limits.

```python
from cemm_grounded import Engine, atom
with Engine(chronological=True, diagnostics=False) as e:
    e.read('My door is locked. I cannot open it.', speaker='customer', addressee='helper')
    door = next(r for r, v in e.w.entities.items() if v.kind == 'door')
    result = e.assess_action(atom('open', subject=e.w.speaker, object=door))
    assert result['status'] == 'action_obstructed'
    assert not result['authorizes_action']
    e.read('I have three messages. I need at least three messages.', speaker='customer', addressee='helper')
    answer = e.ask('Do I have enough messages?')
    assert answer['status'] == 'supported' and e.verify(answer)
```

Previous release documentation follows.

# CEMM Grounded Nucleus — Milestone 52

Focus: native modality selection from matching explicit contextual evidence, shared modal dependencies, relative count/mass quantities and arithmetic comparison of attested counts. Matched development diagnostic 1/14 → 14/14; frozen support 38/57, published 1/9, zero sound false-answer foils. Full regression 359/359. Runtime +190 Python lines; one reusable relation (`measured_group`), no new native kind, frame, dependency or LLM call. Profile 52 requires replay of older journals. See `VALIDATION.md` for scope and limitations.

Previous release documentation follows.

# CEMM Grounded Nucleus — Milestone 51

Focus: scope-preserving method inquiries, additional-quantity requests, generic exceptions and verified prerequisite evidence in native planning. Matched semantic diagnostic 0/6 → 6/6; resource-planning stages 0/4 → 4/4. Unchanged frozen support benchmark 38/57, published subset 1/9, zero sound false-answer foils. Two missed frozen probes now have richer independently verified meanings, and the raw missed-turn detection rate is 14/16. The existing 339 tests and eight new focused tests passed in separate runs. Runtime +78 Python lines; one new native kind (`detail`), no new frame, relation, dependency or LLM call. Profile 51 requires replay of older journals; native `unless` now uses condition-first order. See `VALIDATION.md` for limits, evaluation receipts and migration.

Previous release documentation follows.

# CEMM Grounded Nucleus — Milestone 50

Focus: scoped meaning-valued prerequisites, shared modal clarification and typed contextual attachments. Frozen support comprehension 36/57 → 38/57; published subset 0/9 → 1/9. All 16 remaining problematic turns detected, no supported false-answer foils. Full regression suite 339/339; eight new focused tests. Native prerequisite contract now uses resource → action; the old entity → resource frame is named `requires_resource`. Profile 50 requires replay of older journals. See `VALIDATION.md` for migration, scope and reproducibility.

```python
from cemm_grounded import Engine, Ref, atom
K = lambda n: Ref(n, 'kind')
with Engine(diagnostics=False) as e:
    e.read('A password is required to access an account.')
    action = atom('access', subject=K('person'), object=K('account'))
    requirement = atom('prerequisite', subject=K('password'), object=action)
    assert e.verify(e.ask_meaning(requirement))
    assert not e.w.events
```

Previous release documentation follows.

# CEMM Grounded Nucleus — Milestone 49

Focus: actual frozen support failures caused by missing composition between known meanings. M48 33/57 → M49 36/57; all 18 remaining problematic turns detected, zero sound false-answer foils. Complete regression suite 331/331, seven new focused tests. Native seed unchanged. Bounded endpoint relationships, explicit operational cessation and temporal anchors, and generic conditional participants reuse the existing native proof, state-transition and situation substrate. Strict published subset remains 0/9. Profile 49 requires replay of older journals. See `VALIDATION.md` for exact limits and reproduction.

```python
from cemm_grounded import Engine, atom
with Engine(chronological=True, diagnostics=False) as e:
    e.read('The application stopped working after the update.',
           speaker='customer', addressee='helper')
    app = next(r for r, v in e.w.entities.items() if v.label == 'application')
    answer = e.ask_meaning(atom('state', subject=app, dimension='working', value=False))
    assert e.verify(answer)
    assert len(e.w.events) == 1
```

Previous release documentation follows.

# CEMM Grounded Nucleus — Milestone 48

Focus: correcting recoverable meaning loss on the frozen support assessment. M47 30/57 → M48 33/57; all 21 remaining problematic turns are detected, zero supported foils. Published excerpts remain 0/9 strict; partial modal and attachment recovery is independently tested. Complete release suite 324/324. No native seed or domain vocabulary additions; three English temporal qualifier bindings. See `VALIDATION.md` for limitations and reproducible evaluation. Profile 48 requires journal replay.

```python
from cemm_grounded import Engine, Form, Ref, atom
with Engine(chronological=True, diagnostics=False) as e:
    e.read('I can receive emails but not send them.',
           speaker='customer', addressee='helper')
    assessment = e.assess_turn()
    # Both modal actions are retained. Ask for actual intended modality.
    print(assessment['questions'])
    assert not e.w.events
```

Previous release documentation follows.

# CEMM Grounded Nucleus — Milestone 47

Existing native situation identities can now be referenced before complete grounding in the bounded finite atomic-description profile. Naming is retained but its proof, including derived situation views, remains blocked until the source converges. Already understood participants survive supported unknown-action/property and finite binding gaps. The open-clause surface boundary recognizes possessive determiners and uses the existing possession decoder. Matched diagnostic 1/5 → 5/5; all five negative controls pass. No seed changes or runtime dependencies. See `VALIDATION.md` for the exact limits.

```python
from cemm_grounded import Engine, Ref, atom
with Engine(diagnostics=False) as e:
    e.read('Alex is an entity. Sam is an entity. Target is a door. '
           'The entity opens the Target.')
    identity = e.w.gaps[-1]['detail']['retained_trace']
    q = atom('designation', subject=Ref(identity, 'situation'), label='process')
    e.read('This is called a process.')
    assert e.ask_meaning(q)['status'] == 'unknown'
    e.read('Alex is a door. Sam is a person.')
    assert e.verify(e.ask_meaning(q))
    assert not e.w.events
```

Profile 47 requires replay of earlier journals. This is an integration correction, not arbitrary anaphora or general external comprehension. See the reproducible validation and previous reports in `evaluation/`.

## Previous documentation

# CEMM Grounded Nucleus — Milestone 46

Native finite reference operands now remain open through supported recursive English source composition. The root is resolved before admission; original typed variables and their domains are retained using the existing binding-frontier receipt. Multiple simultaneous identities can converge under later type evidence; direct roots need no source re-decoding per alternative. The matched diagnostic retains 7/7 full roots (M45 5/7) and recovers five effect-free roots (M45 three); questions and reported occurrences remain nonasserting. No new seed or dependency. See `VALIDATION.md` for the measured boundaries.

```python
from cemm_grounded import Engine
from cemm_grounded.concepts import recovered_bindings
with Engine(diagnostics=False) as e:
    e.read('Alex is an entity. Sam is an entity. Target is a door. '
           'The entity opens the Target before the entity closes the Target.')
    assert len(e.w.gaps[-1]['detail']['domains']) == 2
    assert not e.w.events
    e.read('Alex is a door. Sam is a person.')
    root = next(recovered_bindings(e.w, e.w.step))[1]
    assert e.verify(e.ask_meaning(root))
    assert not e.w.events
```

Profile 46 requires replay of earlier journals. This is not general continuous comprehension: unknown relationships, attachment and force alternatives, document-local native graph persistence and general dependency scheduling remain open.

## Previous documentation

# CEMM Grounded Nucleus — Milestone 45

Preserves complete finite native reference alternatives, including conditional, temporal, negative, interrogative, modal and past-occurrence scope. Later type evidence can resolve licensed effect-free roots or narrow a clarification without fabricating an occurrence. Reverse taxonomy dependencies skip unchanged role path computation. Matched scope diagnostic 7/7 (M44: 0/7; three whole-root proofs, four nonasserting retention obligations). See `VALIDATION.md` for complete release results and limitations.

```python
from cemm_grounded import Engine
with Engine(chronological=True) as e:
    e.read('Alex is an entity. Sam is an entity. Target is a door. '
           'The entity opened the Target.')
    e.read('Alex is a door. Sam is a person.')
    q = next(q for q in e.clarifications() if q['kind'] == 'reference')
    assert not q['converged_root']['asserted']
    assert not e.w.events
    # After actual confirmation of the intended participant:
    e.clarify(q['targets'][0], q['converged_root']['bindings'])
    assert len(e.w.events) == 1
```

Profile 45 requires replay of earlier journals. General open-root composition, durable source-local native graphs, complete reverse-dependency scheduling and persistent semantic checkpoints remain incomplete. No new seed knowledge or dependencies.

## Previous documentation

# CEMM Grounded Nucleus — Milestone 44

Reintegrates recovered native interaction identities into interpretation, preserves situated discourse across source-only learning, and continues explicit approved source collections across acquisition calls and reopen. Adds dependency-local role-evidence reuse in the existing recovery path. 294/294 tests passed; 3/3 new integration obligations (M43: 0/3). See `VALIDATION.md` for measured results, boundaries and limitations.

```python
from cemm_grounded import Engine
with Engine(chronological=True) as e:
    e.read('My printer is offline.', speaker='customer', addressee='helper')
    r = e.acquire_support([{'id': 'manual', 'text':
        'Restart your printer. Then check your zindle.'}],
        topics=['printer'], source_scope='manuals')
    assert r['document_targets']
    r = e.acquire_support([{'id': 'definition', 'text':
        'A zindle is a device.'}], source_scope='manuals')
    assert len(r['descriptions']) == 1 and not r['document_gaps']
```

`source_scope` is explicit permission to resume the named collection, not global retention of all retrieved documents. `drop_support_scope` ends resumability but does not erase journal history or revoke admitted knowledge. Profile 44 requires replay of older journals. Native graph-driven long-range interpretation, general dependency-local updates and durable native checkpoints remain incomplete.

## Previous documentation

# CEMM Grounded Nucleus — Milestone 42

Source-backed acquisition of incomplete action/consequence models, hypothetical simulation, and discrepancy-driven clarification. Reuses the existing native retained meaning, audit, temporal observation and learning lifecycle. No new seed bindings, dependencies or LLM calls. 278/278 regression tests passed. See `VALIDATION.md` for measured results and scope.

```python
from cemm_grounded import Engine
with Engine(chronological=True) as e:
    for text in ('I have a computer.', 'My computer is offline.', 'I zorked it.'):
        e.read(text, speaker='customer', addressee='helper')
    e.acquire_support([{'id':'authored:manual','text':
        'If a person zorks a computer, the computer becomes online.'}],
        topics=['computer'])
    assert e.assess_behavior('zorked')[0]['status'] == 'needs_observation'
    e.read('It is offline.', speaker='customer', addressee='helper')
    assert e.assess_behavior('zorked')[0]['status'] == 'discrepancy'
```

`action_models(surface)` exposes source-backed consequences for an unresolved action. `assess_behavior(surface, at=None)` compares a retained report with a bounded observation window; candidate inflections are not aliases. `acquire_support` returns `action_models` for newly acquired open-action source records; these are distinct from complete descriptions and may subsequently become grounded through a separately sourced lexical lesson. The original model survives replay, source-only transfer, and withdrawal of that lesson. No verified occurrence or universal causal law is inferred. Profile 42 requires replay of older journals. Live crawling, unrestricted procedure comprehension, and cross-customer empirical generalization remain outstanding.

## Previous milestone documentation (M41)

# CEMM Grounded Nucleus — Milestone 41

Source-backed learning of unfamiliar actions, scoped participant constraints, retrospective grounding, and bounded information seeking for verified unmet goals. See `VALIDATION.md` for reproducible evidence and limits. 263/263 regression tests passed. No new seed entries or runtime dependencies.

```python
from cemm_grounded import Engine
with Engine(chronological=True) as e:
    e.read('My computer is offline.', speaker='customer', addressee='helper')
    e.read('I rebooted it.', speaker='customer', addressee='helper')
    docs = {'computer': [{'id':'manual','text':'Reboot your computer'}],
            'reboot': [{'id':'dictionary','text':'To reboot means to restart a computer.'}]}
    e.seek_support(lambda topic: docs.get(topic, []),
                   approved_ids=['manual','dictionary'], topics=['computer'])
    assert e.w.events[0].meaning.predicate == 'restart'
    assert e.assess_turn(from_step=2)['status'] == 'needs_observation'
```

`seek_goal(retrieve, bindings, approved_ids=..., after_step=...)` seeks alternatives for a verified unmet local state goal when no viable existing step or pending observation blocks it. The host provides retrieval, bindings, approval and case scope; the engine does not execute actions. Profile 41 requires replay of earlier journals.

## Previous milestone documentation (M40)

# CEMM Grounded Nucleus — Milestone 40

Goal-directed, proof-backed procedural reasoning over the existing native meaning and event substrate. Ordered generic requests, conditional continuation, explicit desired-state goals and read-only case progress. 249/249 regression tests passed; prior support comprehension remains 30/57 with 24/24 detected gap turns and zero supported foils. Three fresh published procedures remain unadmitted. See `VALIDATION.md` for limitations and evidence.

```python
from cemm_grounded import Engine
with Engine(chronological=True) as e:
    e.read('My printer is offline.', speaker='customer', addressee='helper')
    e.read('I want my printer to be online.', speaker='customer', addressee='helper')
    e.acquire_support([{'id':'approved:manual','text':
        'If your printer is offline, restart it, then if it is offline, check it.'}])
    printer = next(r for r,v in e.w.entities.items() if v.kind == 'printer')
    bindings = {'person':e.w.speaker,'printer':printer}
    assert e.support_progress(bindings)['plans'][0]['status'] == 'candidate'
    e.read('I restarted it.', speaker='customer', addressee='helper')
    assert e.support_progress(bindings)['plans'][0]['status'] == 'needs_observation'
    e.read('It is online.', speaker='customer', addressee='helper')
    assert e.support_progress(bindings)['plans'][0]['status'] == 'goal_met'
```

`support_progress` is a read-only projection of actual audited occurrences and current state proofs; it never performs a candidate action or guarantees success. `after_step` isolates a case; use it for sessions containing multiple cases. M40 requires replay of older journals. Cross-episode source knowledge transfer is supported, but cross-episode empirical generalization and whole-manual procedure acquisition remain outstanding.

## Previous milestone documentation (M39)

# CEMM Grounded Nucleus — Milestone 39

Generic instructional recipients, conditional requests, Boolean applicability, verified local possession, and autonomous category targets discovered in external procedural descriptions. 239/239 regression tests passed; new published instruction diagnostic improves from 0/5 to 2/5 complete admitted passages (two exact native proofs), while the previous three harder excerpts remain unresolved. No new seed bindings, dependencies or LLM calls. See `VALIDATION.md` for limitations and receipts.

```python
from cemm_grounded import Engine
with Engine(chronological=True) as e:
    e.read('My printer is offline.', speaker='customer', addressee='helper')
    result = e.acquire_support([{'id':'approved:manual',
        'text':'If your printer is offline, restart it.'}])
    printer = next(r for r,v in e.w.entities.items() if v.kind == 'printer')
    options = e.support_options({'person':e.w.speaker,'printer':printer})
    assert options['options'][0]['status'] == 'candidate'
    assert not options['authorizes_action']
```

`acquire_support` exposes document-level `document_targets` and `document_gaps`. `seek_support` can retrieve approved prerequisite categories identified by the document, then retry the original description. The adapter is supplied by the host; no live crawling or ordered multi-step execution is implemented. Profile 39 requires replay of older journals.

## Previous milestone documentation (M38)

# CEMM Grounded Nucleus — Milestone 38

Bounded autonomous acquisition of functional and conditional support descriptions, source-only knowledge transfer across episodes, conditional troubleshooting candidates, and competing empirical outcomes for known reported actions. Extends M37 without new seed bindings or dependencies. 231/231 tests passed; previous support diagnostic remains 30/57, with 24/24 detected gaps and zero supported foils. The new authored fixture works end-to-end; three fresh published procedure excerpts could not be admitted. See `VALIDATION.md` for the distinction between implemented mechanisms and general support competence.

```python
from cemm_grounded import Engine
manual = [{'id': 'authored:demo', 'text': (
    'A modem is a device used to connect a computer to a network. '
    'If a modem is offline, a person restarts the modem.') }]
with Engine(chronological=True) as a:
    a.read('My modem is offline.', speaker='customer', addressee='helper')
    result = a.acquire_support(manual)
    bundle = a.export_knowledge()
with Engine(source='second', chronological=True) as b:
    b.import_knowledge(bundle)
    b.read('My modem is offline.', speaker='new-customer', addressee='helper')
    modem = next(r for r,e in b.w.entities.items() if e.kind == 'modem')
    options = b.support_options({'modem': modem, 'person': b.w.speaker})
    assert options['options'][0]['status'] == 'candidate'
    assert not options['authorizes_action']
```

`seek_support` takes a caller-provided retrieval function and an exact approved-document allowlist. `observed_outcomes` returns conditional empirical associations from known actions, not causal guarantees. Knowledge export is a source-only snapshot, not an automatically synchronized shared store. See the report for constraints and example reproduction commands. Profile 38 requires replay of earlier journals.

## Previous milestone documentation (M37)

# CEMM Grounded Nucleus — Milestone 37

Bounded autonomous conceptual learning from a caller-approved corpus. The native clarification queue selects a conceptual gap, retrieves candidate prose, validates exact positive conceptual classifications, resolves unknown parents, journals provenance and resumes conversation. No answer selection by a human per supported category. No new seed knowledge or dependencies. 4/8 classifications acquired from the same mixed published-excerpt corpus; all four reused in a later turn. 222/222 regression tests passed. See `VALIDATION.md` for scope and limitations.

```python
from cemm_grounded import Engine
with Engine(chronological=True) as e:
    e.read('My workstation is offline.', speaker='customer', addressee='helper')
    result = e.acquire_from([{'id': 'approved:doc', 'text': 'A workstation is a computer.'}])
    assert result['committed']
    e.read('It is online.', speaker='customer', addressee='helper')
```

`acquire_from` supports category learning only; other open questions are returned. It does not fetch URLs or certify source truth. `grounding_report` marks projected document passages partial; `assess_turn` remains about dialogue input, not the external acquisition records. Profile 37 requires replay of older journals.

## Previous milestone documentation (M36)

# CEMM Grounded Nucleus — Milestone 36

Native semantic self-checking, focused clarification, conservative tense ambiguity and conversational concept acquisition. In the exposed 54-turn support assessment, M36 flags 24/24 turns with unmet semantic obligations (M35: 22/24) while maintaining 30/57 verified obligations and removing the previously supported foil. This does not establish unrestricted comprehension. See `VALIDATION.md` for limitations and reproducible receipts.

```python
from cemm_grounded import Engine
with Engine(chronological=True) as e:
    e.read('I received a passcode.', speaker='customer', addressee='helper')
    r = e.assess_turn()
    e.respond(r['questions'][0], 'A passcode is a password.')
    assert e.assess_turn(from_step=1)['status'] == 'no_detected_gap'
    e.read('It is invalid.', speaker='customer', addressee='helper')
```

`assess_turn` reports detected blockers, never certifies truth or authorizes actions. `respond` admits a validated exact category definition and reuses earlier native concept identity. Profile 36 requires replay of earlier journals.

## Previous milestone documentation (M35)

# CEMM Grounded Nucleus — Milestone 35

Recursive quantitative meaning, explicit property ownership and temporal progression. Corrected NASA development probes: M34 0/6 -> M35 3/6. Prior documentation 10/10, USGS 6/6, 205/205 regression tests. New published-text diagnostic: 0/3, preserved without tuning. See `VALIDATION.md` for methodology, reproduction commands, source evidence and limitations. Profile 35 requires replay of older journals.

`Engine.rehearse_proportion(meaning, reference=..., scenario=...)` compares two explicit hypothetical assignments to a verified acquired proportional relationship, with exact units and noncommitted output. A later source definition can ground a previously unknown quantitative property. See `tests/test_numeric_grounding35.py` for executable examples; see `evaluation/VALIDATION34.md` for the preceding milestone report.

# Previous milestone documentation (M34)

## Fresh external prose and reusable acquired process definitions (M34)

The M33 runtime was first tested with five previously unused USGS sentences and six fixed source-supported obligations. M33 verified 3/6; M34 verifies 6/6, with zero supported foil queries. Seven elementary world kinds, typed motion roles and native formation interactions repair the exposed omissions. The English adapter distinguishes directional motion from scalar change, retains unresolved abstract concept identities and preserves coordinated causal participants. The additional NASA excerpts selected after the initial runtime freeze expose further gaps (0/6 complete; only three obligations mapped; some mappings require correction). These small purposive samples do not establish unrestricted comprehension.

A source-acquired process definition can now be rehearsed as an explicitly hypothetical, same-bearer phase transition. This uses verified projected source meanings, the native physical-form representation and existing phase validation. Unknown concept labels do not need an alias or predefined model. Missing state, missing definition, conflicting outcomes and measured/predicted discrepancies generate structured questions. These questions are not automatically dispatched to an external search service.

```python
from cemm_grounded import Engine, Ref
from cemm_grounded.model import decode
K = lambda name: Ref(name, 'kind')
P = lambda name: Ref(name, 'phase')
with Engine() as e:
    e.read('Condensation causes clouds to form.')
    r = e.rehearse_process('condensation', participant=K('water'), initial=P('gas'))
    assert r['questions'][0]['reason'] == 'definition_missing'
    e.read('Condensation is the process of water vapor turning back into liquid water.')
    r = e.rehearse_process('condensation', participant=K('water'), initial=P('gas'))
    assert decode(r['final']) == P('liquid') and not r['committed']
    r = e.rehearse_process('condensation', participant=K('water'), initial=P('gas'), observed=P('solid'))
    assert r['status'] == 'discrepancy'
```

The physical change is described, not a proof of its sufficient physical conditions. No cloud formation, occurrence, temperature, energy cost or rate is inferred from the phase transition alone. See `VALIDATION.md` for reproducibility, limitations and follow-up priorities. Profile 34 requires replay of older journals; no automatic migration is supplied.

## Native interaction grounding and elapsed-time learning (M33)

M33 grounds three previously incomplete documentation descriptions through shared native interaction contracts and typed nominal composition. Exchange, electric charging and management have bounded participant roles and possible change footprints, not deterministic effects. The electric charging sense licenses locating its patient without projecting that rule onto unrelated actions. Source-scoped participants and disjunctions remain scoped. The same external corpus evaluator maps all ten obligations in both M32 and M33.

Explicit descriptive rates, such as “The volume of a container increases by 1 L every 2 seconds,” become native `rate_change(property, delta, duration)` relationships. `Engine.rehearse_rate` evaluates a verified source relation for complete intervals without committing a state or claiming a causal law. Chronological unknown actions can retain an explicit duration, and the observation learner compares time-dependent rates with the earlier assignment, inversion, addition and scalar-multiplication candidates. Multiple role effects share the initial state and atomic validation. A timed hypothesis is not a known action or a confirmed causal mechanism.

```python
from cemm_grounded import Engine, Ref, Number, atom
from cemm_grounded.model import decode
K = lambda name: Ref(name, 'kind')
with Engine() as e:
    e.read('The volume of a container increases by 1 L every 2 seconds.')
    q = atom('rate_change', property=atom('property_of', property=K('volume'),
             subject=K('container')), delta=Number(1,'L'), duration=Number(2,'s'))
    assert e.verify(e.ask_meaning(q))
    result = e.rehearse_rate(q, initial=Number(4,'L'), elapsed=Number(6,'s'))
    assert decode(result['final']) == Number(7,'L') and not result['committed']
```

See `VALIDATION.md` for M33 executed comparisons and limits. Profile 33 requires replay of earlier journals. Previous milestones below are historical descriptions, not claims about the current seed or validation status.

## Observation-driven mathematical model acquisition (M32)

In an explicitly chronological episode, a direct report of an unfamiliar action can retain its existing participant identities without admitting an actual event. Adjacent, explicit before/after state observations supply evidence. `action_models(surface)` projects competing assignment, Boolean inversion, additive and proportional models from these contrasts. Exact role categories and independent participants are required for rehearsal readiness. Contradictions, incomplete state blocks or multiple fitted relationships block selection. Source withdrawal changes the model identity or removes its eligibility. The result is an observational hypothesis, never causal proof or a reviewed lexical alias.

```python
from cemm_grounded import Engine, Ref, Number, atom
with Engine(chronological=True) as e:
    e.read('Alpha is a container. Beta is a container. Alpha has a volume of 2 L. Beta has a volume of 0 L. Alpha zorked Beta. Alpha has a volume of 1500 mL. Beta has a volume of 500 mL.')
    e.read('Gamma is a container. Delta is a container. Gamma has a volume of 3 L. Delta has a volume of 1 L. Gamma zorked Delta. Gamma has a volume of 2500 mL. Delta has a volume of 1500 mL.')
    m = next(p for p in e.action_models('zorked') if p['mode']=='observational_hypothesis')
    assert m['rehearsal_ready']
    r = e.simulate_sequence([atom('unresolved_action', surface='zorked', subject=Ref('a'), object=Ref('b'))],
        participants={'a':'container', 'b':'container'},
        initial=[(Ref('a'),'volume',Number(4,'L')), (Ref('b'),'volume',Number(1,'L'))],
        observed_model=m['id'])
    assert r['steps'][0]['modeled_status']=='compatible'
    assert r['status']=='underdetermined' and r['completed_steps']==0 and not r['committed']
```

The explicit selection of an observational model is an assumption, not confirmation. Predicted quantities are 3.5 L and 1.5 L, respectively; the rest of the action footprint remains unknown. The shared numerical evaluator and atomic state validator reject invalid values, incompatible units and negative volumes. No real event or lexical lesson is installed. The older reviewed assignment acquisition uses the same observation extraction. The English adapter recognizes explicit owned quantitative properties using the existing native dimension declarations. No seed expansion is needed.

See `VALIDATION.md` for test results, source coverage, comparison and limits. Profile 32 requires replay of earlier journals.

## Acquiring action consequences before lexical closure (M31)

An unfamiliar action can retain a scoped conditional description of its effects before its label has a complete meaning. Source-acquired participant classifications may ground an earlier model. `action_models(surface)` reports exact participant roles, stated consequences, provenance and possible native effect contracts without installing an alias. The unknown action remains an explicit learning target. For an assumed occurrence in a hypothetical scenario, `simulate_sequence` can verify and apply explicitly described state changes using the existing proof engine and native write constraints. The result remains underdetermined because its full effect footprint is unknown; no actual event or state is committed. A plain state conclusion is retained separately and does not become a physical write.

```python
from cemm_grounded import Engine, Ref, atom
with Engine() as e:
    e.read('If a narl zorks a velt, the velt becomes cold.')
    assert not e.action_models('zorks')
    e.read('A narl is a device. A velt is a container.')
    assert e.action_models('zorks')
    result = e.simulate_sequence([
        atom('unresolved_action', surface='zorks', subject=Ref('a'), object=Ref('b'))
    ], participants={'a': 'narl', 'b': 'velt'})
    assert result['steps'][0]['modeled_status'] == 'compatible'
    assert result['status'] == 'underdetermined' and not result['committed']
```

The supported profile is deliberately bounded: direct positive `if` clauses with one open action, exact distinct conceptual role categories, one explicitly bound state/result consequence, and an explicit hypothetical occurrence. Matching source descriptions are applied under a shared-sense assumption. A bare indefinite noun is not a participant identity; ambiguous pronouns, temporal association, modality and unrelated roles cannot authorize a transition. Clarification can append further source evidence rather than force a lexical definition. No arbitrary action semantics, physical-law induction or complete action execution is claimed. See `VALIDATION.md`. Profile 31 requires replay.

## Owned relational descriptions (M30)

An unknown participant may be retained as an open conceptual identity inside a native origin, production or location description. Later prose can supply its type evidence and enable verification of the original source relationship. Descriptions stay scoped to their bearer and original context; unknown surrounding actions are not asserted. `Engine.verify_support(answer)` can verify a partial scoped fragment while `Engine.verify(answer)` still rejects incomplete understanding. `Engine.simulate_interaction` rehearses only the compatible native meaning, with no committed event.

See `VALIDATION.md` for the executed participant transfer experiment, exposed external comprehension, regression suite and remaining limitations. Profile 30 requires journal replay.


## Proof-backed category composition and functional reuse (M29)

```python
from cemm_grounded import Engine, Ref, Number
with Engine() as e:
    e.read('A narl is a container. A velt is a container. A narl uses electricity to transfer 500 mL to a velt. A glorp is a narl.')
    m = e.functional_models('glorp')[0]
    assert m['applicability'] == 'hypothesis'
    r = e.rehearse_function('glorp', m['id'],
        participants={'a':'glorp','b':'velt'},
        bindings={'source':'a','destination':'b'},
        initial=[(Ref('a'),'volume',Number(2,'L')),(Ref('b'),'volume',Number(0,'L'))],
        assume_execution=True, assume_applicability=True)
    assert r['status'] == 'compatible' and not r['committed']
```

Category enumeration and intersective owned resource modifiers now use shared native classification. Subtype operations are proposed using replay-verified taxonomy and source proofs, never asserted as guaranteed behaviour. Applicability is a separate hypothesis from execution. See `VALIDATION.md` for 164 passing tests, 12 new constructed model-reuse sessions, the exposed external-prose comparison and outstanding failures. Journal profile 29 requires replay.

## Source-acquired functional models (M28)

```python
from cemm_grounded import Engine, Ref, Number
with Engine() as e:
    e.read('A narl is a container. A velt is a container. A narl uses electricity to transfer 500 mL to a velt.')
    model = e.functional_models('narl')[0]
    r = e.rehearse_function('narl', model['id'],
        participants={'a':'narl','b':'velt'},
        bindings={'source':'a','destination':'b'},
        initial=[(Ref('a'),'volume',Number(2,'L')),(Ref('b'),'volume',Number(0,'L'))],
        assume_execution=True)
    assert r['status']=='compatible'
    assert not r['actual_occurrence'] and not r['committed']
    print(r['simulation']['state'])
```

The learned description authenticates the operation, not its inevitability. Role identity is explicit; multiple same-kind roles may bind distinct participants. Resource availability is not assumed. Without explicit hypothetical execution, or when a required role/effect is missing, the model asks for information. Models are recomputed from source evidence, including at historical steps. See `VALIDATION.md` for 156 tests, source-backed documentation results and limitations. Journal profile 28 requires replay; older receipts retained.

## Role-bound learned interaction models (M27)

Multi-participant conditional models acquired from prose now use the existing source proof pipeline and native state/effect algebra. Distinct category handles become role identities in a selected hypothetical scenario. One participant per category can bind automatically. When multiple participants have the same category, provide `model_groups` to specify which are related; CEMM does not form all pairwise combinations. Single-bearer models continue to apply to each participant independently.

```python
from cemm_grounded import Engine, Ref, Number
with Engine() as e:
    e.read('A narl is a container. A velt is a container. If a narl is active, it transfers 500 mL to a velt.')
    a,b = Ref('a'),Ref('b')
    result = e.simulate_sequence([], learned=True,
        participants={'a':'narl','b':'velt'},
        initial=[(a,'active',True),(a,'volume',Number(2,'L')),
                 (b,'volume',Number(0,'L'))])
    assert result['status'] == 'compatible'
    assert not e.w.entities and not e.w.events
    print(result['state'])  # a: 3/2 L; b: 1/2 L
```

`model_groups=[{'narl':'a','velt':'b'}, {'narl':'c','velt':'d'}]` selects two independent pairs if the four hypothetical participant names are declared in `participants`. Missing roles/pairings and native effect inputs appear in the learned model receipt; `question_budget` limits recommended questions. A direct state consequent remains logical support, not a physical write. Explicit result assignments may span multiple bearers. A modeled native action under a supported conditional is rehearsed at most once per distinct bound action per scenario; this is an explicit simulation policy, not a learned physical rate or proof of recurrence. Simultaneous overlapping action effects are conservatively disputed, not summed or silently coalesced. This is a bounded scenario model, not arbitrary causal law induction or full physics.

The quantitative adapter adds a role mapping and exact unit-aware operand decoding for an existing native transfer contract; it does not add a second decoder or a special case for the example concept. No runtime dependencies. See VALIDATION.md for the complete results, limitations, and reproducibility.

Run `PYTHONPATH=. python -m unittest discover -s tests -v`, `PYTHONPATH=. python evaluation/relational_transfer27.py evaluation/relational_transfer_m27.json`, and `PYTHONPATH=. python evaluation/documentation27.py evaluation/documentation_m27.json`.

## Self-learning with explicit uncertainty

A missing word is not a missing world. Retain conceptual handles and source-backed fragments; accumulate evidence and resolve dependencies. Distinguish supported knowledge, partial coverage, competing interpretations and conditional predictions. Clarifications are an evidence-acquisition mechanism, not automatically failures. Do not equate lexical availability with contextual comprehension.

M25 extends the existing concept recovery, proof engine and native transition contracts. It does not add a second reasoning engine, another parser, a language seed expansion or external runtime dependencies. A previously encountered constituent may receive a category from a later explicit source classification. The new proof-replay path can verify a supported fragment independently of coverage. Logical rehearsal uses the existing rule engine with explicit hypothetical roots; multi-step physical rehearsal uses the exact native effect programs and an isolated state overlay. Source assumptions and predicted effects cannot enter ordinary proof verification as facts. Missing/disputed state or an incompatible transition stops rehearsal. Existing source state is not used as a certain initial condition if unresolved events make it unreliable.

### API examples

```python
from cemm_grounded import Engine, Ref, Number, atom
K = lambda s: Ref(s, 'kind')
state = lambda d: atom('state', subject=K('narl'), dimension=d, value=True)
with Engine() as e:
    e.read('A narl is a device. If a narl is active, it is online. If a narl is online, it is connected.')
    assert e.ask_meaning(state('connected'))['status'] == 'unknown'
    result = e.rehearse([state('active')], [state('connected')])
    assert result['status'] == 'conditional_support'
    # No actual assertion has been added.
    e.read('A narl is active.')
    assert e.verify(e.ask_meaning(state('connected')))

with Engine() as e:
    e.read('A narl is a container.')
    a, b = Ref('a'), Ref('b')
    transfer = lambda q: atom('transfer_volume', source=a, destination=b, quantity=q)
    scenario = e.simulate_sequence(
        [transfer(Number(500, 'mL')), transfer(Number('3/2', 'L')), transfer(Number(1, 'L'))],
        participants={'a':'narl', 'b':'container'},
        initial=[(a,'volume',Number(2,'L')), (b,'volume',Number(0,'L'))])
    assert scenario['completed_steps'] == 2
    assert scenario['status'] == 'incompatible'  # third transfer exceeds available volume
    assert not e.w.entities and not e.w.events

with Engine() as e:
    e.read('Radiation is heat energy that travels through space. A machine glazzes a door.')
    report = e.assess('Where does radiation travel?', question_budget=2)
    assert report['state'] == 'partial' and report['support_verified']
    assert not e.verify(report['answer'])  # legacy complete-proof boundary stays strict
```

`verify_support` is source-relative replay support, not certification of exhaustive answers or current-world truth; read the coverage blockers. `rehearse` accepts explicit typed propositions, not arbitrary executable source. `simulate_sequence` accepts native frames and caller-supplied hypothetical participant categories and state. It is a bounded deterministic rehearsal of existing models, not a numerical physics engine. Its steps stop at the first incompatible or underdetermined action; it does not invent values for unresolved outcomes. It does not imply all members of a kind can perform every type-compatible interaction. Open tentative source assumptions currently block sequence simulation conservatively. `assess` is a query-level relevance heuristic, not optimal information gain or autonomous web retrieval. Source-relative concepts and rule composition are not equivalent to unconstrained verb induction.

### Reproduce

```sh
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/demonstrate25.py evaluation/demonstration_m25.json
PYTHONPATH=. python evaluation/convergence24.py evaluation/convergence_m25.json
PYTHONPATH=. python evaluation/diagnose22.py evaluation/diagnostic_m25_development.json
PYTHONPATH=. python evaluation/rehearsal25.py evaluation/fresh_prose_m25.json
PYTHONPATH=. python evaluation/benchmark.py evaluation/milestone25_results.json
PYTHONPATH=. python evaluation/run_holdout.py evaluation/holdout25_results.json
PYTHONPATH=. python evaluation/generalization18.py evaluation/generalization_m25_directional.json
PYTHONPATH=. python evaluation/generalization19.py evaluation/generalization_m25_lexical.json native
sha256sum -c evaluation/runtime25.sha256
```

See VALIDATION.md. The new profile `grounded-episode/25` requires replay of older journals; no automatic migration. Previous milestone reports and evaluation receipts are retained under evaluation/.

## M43 — continuous source meaning

M43 preserves contextual source spans across supported adjacent statements, reuses native ordered-request composition, and permits narrowly verified late reference discrimination through the existing recovered-source projection. See `VALIDATION.md` for exact P0/P1 status, reproducible M42/M43 comparison, the ten-turn episode, and limitations. Profile 43 requires replay of previous journals. No seed changes or runtime dependencies.

M58 final-runtime verification: inherited regression **405/405**, plus new focused diagnostics **6/6** in separate completed runs. See `VALIDATION.md`.

## Milestone 59 — dependency-local selective comprehension

Preserve independently licensed nominal categories, lower-bound counts and explicit class assignments while retaining unresolved attachments. Coverage and clarification now identify individual unresolved dependencies, not merely source units. Supported atomic native goals can defer unrelated learning without marking the wider passage complete. This is intentionally bounded: unknown and nonintersective modifiers are not automatically treated as transparent, and classification attachments use conservative surface constraints. See `VALIDATION.md`, the matched external development receipts in `evaluation/selective_external59_m*.json`, and `M59.patch`.


## Milestone 64

Shared owned-operand transactions, recursive nominal projection, and variable-independent consensus from retained binding frontiers. See VALIDATION.md for matched structural and external evaluations, scope controls and limitations.

## M67 experimental branch

M67 uses unchanged M65 as its foundation and adds an optional native-sense
hypothesis search, instead of carrying over M66's trained dependency parser.
See [MEANING_SEARCH_README.md](MEANING_SEARCH_README.md) and [VALIDATION.md](VALIDATION.md).
The historical default reader is unchanged.

## M68 experimental connected meaning search

See `MEANING_GRAPH_README.md` and `VALIDATION.md`. Default ingestion remains unchanged.

### Milestone 100 — continuous active attention

A source-owned, path-local attention state is now part of native graph
selection and conversational focus. Source fragments can reactivate earlier
context through incomplete units. Native constraints precede attention;
preference does not imply proof. See `VALIDATION_M100.md` for the paired
selection experiments, unchanged realistic prose score, and learning results.

### M101
Bounded attention-driven native operation hypotheses, source-owned open-scope retention, and context-aware clarification targets. No new seed vocabulary. See [validation](VALIDATION_M101.md) for the unchanged frozen answer score and measured learning/repair behaviour.

### M102
Retain source-owned incomplete native role terms and feed independently addressed roles into continuous attention and the existing learning interface. See [validation](VALIDATION_M102.md) for the unchanged external answer score, coverage gains, successful category-learning/withdrawal example, and failed action-query experiment.

### M103
Experimental `ContinuousMeaning(engine, situated=True, incremental=True)` profile uses the existing native World for independently owned source-local entity instances, instance-aware questions, bounded local matrix retention, and backward state-based hypotheses. The prior descriptive profile remains the default. See [M103 validation](VALIDATION_M103.md) for limits and paired evaluation: the adaptive lexical score improves from 5/6 to 6/6; the frozen external score remains 6/25.

### Milestone 108

Source-owned named collective membership, exact named-entity activation, and scoped member references in the experimental situated reader. See `VALIDATION_M108.md` for paired diagnostics, frozen external replay and the full adaptive-learning rerun.
