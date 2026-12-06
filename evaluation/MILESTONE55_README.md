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
