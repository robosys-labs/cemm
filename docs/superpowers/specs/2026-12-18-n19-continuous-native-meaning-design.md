# One continuous native meaning substrate for CEMM N19

**Architecture proposal · 18 December 2026 · Experimental N19 build**

## Decision

Keep one source journal per world. Give every observation, interpretation and consequence an address in that journal. Let every capability read and refine the same native meanings at the same revision. **An entity’s state machine is the history and possible transitions of those meanings as they concern that entity. An operator is the reusable relationship between participants, conditions and changes across those same histories.**

A transfer is one occurrence. Looking from the item reveals changes in custody. Looking from either participant reveals the same transfer. Looking from the operator reveals an example with those participants and whatever before and after evidence actually exists. These views share the occurrence, interpretation choices and reasons. Withdrawal follows those reasons in every direction.

The selected approach preserves N19’s acquisition path and migrates one capability at a time. Replacing it wholesale with the bundled chronological reader would lose capabilities such as prose recognition of breakage and repair. Reconciling separate answers at query time would leave learning and later reading dependent on inconsistent earlier decisions.

The same world resumes automatically. **Cross-world learning requires an explicit link and carries only abstract models.** The repository default and the supplied release remain unchanged. The final section identifies the measured baseline and separates it from proposed behavior.

## 1. System boundary and ownership

~~~mermaid
flowchart TB
    S["Prose · dialogue · observations · corrections"] --> J["World journal<br/>source units, observations, choices and revisions"]
    J --> F["One native meaning graph<br/>terms, occurrence addresses, scope and support"]
    A["Language, neural and retrieval evidence"] -->|"propose alternatives"| F
    F --> Q["Dependency queue<br/>changed addresses and pending work"]
    Q --> B["Resolve identities, roles and contracts"]
    Q --> T["Evaluate relations, guards and effects"]
    Q --> L["Acquire patterns and track grounding gaps"]
    B -->|"bindings and requirements"| F
    T -->|"signed consequences"| F
    L -->|"conditional models and questions"| F
    F --> V["One revision-consistent view"]
    V --> H["Entity histories and possible transitions"]
    V --> P["Answers, explanations and simulations"]
    V --> C["Independent proof and authorization checks"]
    C --> X["Authenticated knowledge or authorized effect"]
    M["Explicitly linked world"] -->|"revocable abstract model"| F
~~~

There is one durable history of inputs and decisions and one logical graph of meanings. SQLite tables, indexes, snapshots and in-memory forks are physical representations of that graph. They may optimize different reads. None can settle identity, truth or state using a separate rule. A derived row must be reproducible from visible evidence and versioned contracts.

| Owner | Responsible for | Forbidden shortcut |
|---|---|---|
| Existing SQLite journal | World, source versions, observations, source order, amendments, withdrawals, reviewed definitions and link changes | Overwriting an earlier source to reflect a later interpretation |
| Existing native term algebra and occurrence graph | Scoped descriptions, identities, roles, alternatives, contracts and derivations | Binding by equal spelling or merging mutually exclusive premises |
| Shared native evaluator | Type compatibility, signed reasoning, temporal reduction, guard and effect calculation | Having the English adapter or a learned scorer assert an effect independently |
| Reading session | Current cut, working choices, pending refinements, checkpoints and clarification ownership | Treating a preferred interpretation as an admission |
| Existing proof and execution boundaries | Verification, authority, executable preconditions and actual effects | Treating a forecast, three captures or a successful simulation as authorization |

### The unit of agreement

Every public answer, history entry, prediction and learning sample must resolve to the same tuple of **world, revision, story position, scope, occurrence, operand path and interpretation assumptions**. An API may request fewer details. Its underlying dependencies must remain inspectable.

A world has a durable ID independent of its path, book title or conversation label. Within it, distinguish five things.

| Record | Required information |
|---|---|
| Source unit | Immutable owner and version, source digest, unit ID, original range, speaker, addressee, source order, knowledge revision. Keep the exact source under the existing access policy. |
| Native occurrence | Source unit, root and local predicate or fragment ID, exact role or argument path, span, original scoped term, operation or sense candidates, missing operands. Two identical phrases at different addresses remain distinct. |
| Binding | Mention address, candidate native reference, reference kind, validity, applicable scope, evidence paths, competing choices. Give entities, kinds, scoped witnesses and variables distinct identities. |
| Derivation | Signed native conclusion, rule or contract version, premise addresses, assumptions, temporal applicability, alternatives, unresolved obligations, origin and status. Keep each sufficient justification separately. |
| Materialized view | Query cut, contributing derivations, contract and policy versions, completeness, remaining work. Recoverable from the journal. Never a fresh teaching root. |

Preserve the existing record and predicate coordinates. Extend them with world, version, root and recursive operand path. Keep the original spans even after a correction or preferred reattachment. A shared controller and its repeated occurrence inside a restriction retain both paths and one binding dependency. Use semantic equality to retrieve candidates. Use occurrence addresses to identify evidence.

**Time has three coordinates.** Source order determines what was available as discourse context. Story time determines when an event or relation holds. Knowledge revision determines what the reader knew. Keep explicit dates, intervals and partial ordering when given. A chapter or sequence is a fallback order with recorded basis. It never manufactures a duration. A present reconstruction of an earlier state may use a later clarification that explicitly applies to that time. A replay of what was known then must exclude it. Neither view can supply a later pronoun antecedent or retroactively execute an action.

## 2. Common representation and computation

Use `recovered.model` as the canonical description language and extend the current `meaning13` occurrence storage. Its references, variables, exact numbers, atoms and nested forms already express role bindings, scope and open descriptions. Retain `frame11` and `worlds12` evidence around those terms, including original argument order, repeated roles, speaker, negative force, conditions, modifiers and source positions. Never rely on encoded predicate text alone to recover these details.

Adopt one stable native reference per provisional identity within its world. A mention points to candidate identities through defeasible bindings. An alias provides a supported path between references in a particular scope. It does not destructively combine histories. If a second person is also called Red, keep both possible owners and their original observations. An observation may be shared across compatible branches through one reference to its support. It cannot be counted twice.

**One contract for each operator sense.** The contract points to existing type, relation, event and computation definitions. It specifies roles and cardinality, required and optional types, admissible nested terms, guard reads, definite writes, possible writes, relation changes, duration, units, invariants, exceptions and source basis where known. A missing clause is an explicit unknown. An occurrence may participate with a partial contract and some unbound roles. An action, a resulting property and an expectation of that property have distinct identities.

Keep the existing calculation engines as evaluators of an addressed part of this graph.

* Delegate supported signed proofs to existing native reasoning and `semantic_math.truth`. Lower compatible material into its designation, type, relation, state and event shapes. Preserve origin, sign, scope, generation, time and proof parents. Where a target requires ground terms, leave the open operands in the native graph and evaluate any supported subterms. A failed conversion has an explicit reason.
* Use the existing quantity, spatial, event, program and simulation implementations for typed computations. A typed value that cannot fit directly in a recovered atom is referenced by an immutable typed value ID with units, coordinate frame, uncertainty and origin. Require a lossless mapping for each supported conversion. Never align two implementations by equal integer handles.
* Share one adapter for contract evaluation across reading, simulation, learning and preflight. Return proposed writes, missing reads, disputed guards and dependency traces without mutating live state. Keep `execution_plan` and authenticated admission authoritative for real effects.
* Language and neural components propose spans, identities, roles, scopes, senses and rankings. Retain competing proposals and missing modifiers. Scores schedule work. They neither establish type nor create an independent observation.

### Evidence is multidimensional

Do not compress everything into a confidence number. Every result retains the following distinctions.

| Dimension | Values or examples |
|---|---|
| Origin | Direct source, observed measurement, user clarification, reviewed lesson, derived consequence, learned forecast, simulation |
| Force and owner | Factual description, attributed report, quotation, plan, possibility, permission, denial, conditional branch |
| Support within that context | Supported, denied, both disputed, neither known |
| Interpretation | Shared, preferred and revisable, competing, unresolved |
| Work | Current, pending revalidation, incomplete with a continuation |
| Authority | Descriptive, conditionally proved, verified relative to a named source, authorized for a specific effect |

For example, a prediction can have a valid conditional proof and an unknown factual outcome. A report can be verified as a report while its contents remain disputed. A tie does not authorize a unique answer. A valid answer retains the actual supporting proof and separates positive premises, counterevidence and excluded alternatives.

### How consumers agree

Resolve every request against a pinned cut. Each derivation requires **all** its listed premises on one compatible path. Several independent derivations of the same conclusion are alternatives. Retraction removes only proofs that use the lost premise. Positive and negative proofs remain independently inspectable. A conclusion shared by competing paths can be shown as shared without combining their incompatible reasons. If search is unfinished, mark the extent of agreement as incomplete.

The existing APIs should return compatible projections of the following receipt. Preserve their existing simple answer fields for callers.

| Consumer | Common evidence returned | Additional detail |
|---|---|---|
| `ask`, `track`, `state` | Native goal, subject binding, signed result, scope, story and revision cuts, supporting and opposing proofs | Answer wording, state axis, last observed value, forecast or reason unresolved |
| `contexts`, `history18`, relationship lookup | The same occurrence and dependency IDs | Roles, intervals, changes, transition phases and excluded alternatives |
| `project`, learning and simulation | The same bindings, model version, evidence and assumptions | Pre-state, calculated effects, guards, exceptions, unknown outcomes and affected roles |
| Grounding and clarification | The same observation roots and unresolved operand paths | Counted captures, excluded duplicates, remaining gaps and active question owner |

An answer renderer may read source excerpts only when permitted. Proof reconstruction and inference must work from structured provenance alone. Replace broad record reads such as `archive12.receipt` selecting every column with explicit metadata reads so that `ask` cannot disable later numerical projections.

## 3. Reading is a continuing computation

The trigger is a new or revised piece of evidence, including a meaning recovered from earlier text. A question can raise the priority of relevant work. It must not be the first opportunity for that evidence to affect the situation.

1. **Retain immediately.** Journal the arriving source. Allocate provisional references and occurrence addresses as soon as a fragment is identifiable. Preserve the original tree and uncertain outer scope. Tentative child meanings can compute within that envelope while the enclosing source is unfinished.
2. **Activate in both directions.** Use native identity, previous relations, taxonomy, addressed roles, state and nearby operator structures to retrieve contracts. A known operand can activate a candidate operation before its verb is understood. A candidate role can request evidence about its occupant. It cannot prove the occupant’s type.
3. **Bind locally.** Reuse `Choice`, `OperandHypothesis` and `ActiveAttention` for unresolved roles and attachments. Each choice carries its exact owner, basis, dependencies and incompatible alternatives. Join only compatible assignments. Preserve independent siblings when a joint interpretation is impossible or expensive.
4. **Apply the available semantics.** Evaluate each compatible interpretation on a disposable, time-addressed pre-state. Publish supported relational consequences and conditional state changes with their dependencies. Keep symbolic outcomes when inputs are missing. No sentence-wide certification step occurs.
5. **Observe and learn.** Offer independently sourced observations to the existing learners. Attach candidate models to native contracts and pending uses. Register dependencies on the precise examples, type evidence, bindings and exceptions. Notify earlier open operands as well as later ones.
6. **Continue or suspend locally.** Revisit affected addresses until no new supported changes remain or the allowance runs out. Commit current results, invalidations and resumable work together. Start the next source with unresolved work still present.

The scheduler needs both reverse dependencies and **subscriptions for evidence that is missing**. A price with no unit subscribes to its quantity and context. An unresolved pronoun subscribes to eligible preceding referents. An unrecognized action subscribes to its participants, compatible roles, contracts and subsequent observations. A new competing alias must reopen a formerly unique binding even if the new alias was absent from its original proof.

Bound operand matching, joins, branch expansion, world forks, acquisition scans, proof closure and replay. Record work by category. Reserve progress for new input and give deferred work a fair share. Store a continuation with its cut and basis. If the basis changes, invalidate the stale result before resuming. Compact only compatible independent factors. Cycles without independent support remain open. Truncated exploration preserves partial results and cannot establish uniqueness.

## 4. Constructing an entity’s state machine

For entity *e* at a chosen cut, derive its state from active properties, quantities, relationships, commitments, activity and outstanding disputes on the selected interpretation path. Derive outgoing transitions from contracts that can bind *e* in any role. Store changes and their supporting evidence sparsely. Generate relevant combinations on demand.

The entity view must answer four different questions.

| Question | Native result |
|---|---|
| What happened to or through this entity? | Every retained occurrence in any participant role, including open, denied and hypothetical occurrences with their original scopes |
| What held then, and what holds now? | Signed values, validity, last observation, persistence assumptions, relations, conflicts and source support for each axis |
| What changed and why? | Before and after values, triggering occurrence, contract version, read dependencies, joint writes and still-open outcomes |
| What could happen next? | Applicable, blocked, disputed or conditionally possible operations, required counterparties, missing roles, alternate effects and forecast basis |

**Transition evaluation.** Read all guards and input values from the same pre-state. Calculate the subset of consequences whose dependencies are available. A set of mutually dependent writes forms one atomic effect. For example, a volume transfer cannot debit a source without the matching credit. Keep a computable quantity or independently known participant available even if that transfer cannot complete. Validate dimensions, distinctness, containment cycles and other native invariants before publishing the corresponding transition. A single occurrence links the histories of all affected participants and relations.

**Persistence.** Distinguish a maintained state, a bounded interval, an instantaneous observation and an episode. Carry a maintained value forward only under an explicit persistence assumption. Keep the age and basis of the last evidence. If an event may change a dimension and the result is unknown, invalidate unconditional persistence for that dimension on that path. Retain its last known value separately. An operation with no known footprint stays visible as an unresolved influence on its participants. It neither erases every other state nor proves noninterference.

**Negative and competing evidence.** A later denial of the current value ends that positive projection and preserves an exclusion. It supplies no replacement. A denial of a different value leaves the supported value available. Opposing claims at the same effective time remain disputed. Repeated equal values retain distinct receipts even if a history view compresses them. For unordered operations, compute compatible independent effects and preserve competing orderings only where they matter.

**Relationships are stateful too.** Lift the useful phases of `world16` into native relation contracts. A commitment may be pending, cancelled, realized or unresolved. A forecast from anonymous completion stays conditional on its unique candidate and supporting premises. Ending a relationship closes its current interval without deleting the earlier event. Inverse edges reference the same relationship occurrence. Ownership, custody and physical location remain separate.

### Worked trace from the N19 door control

| Input | Retained meaning | Consequence under the proposed design |
|---|---|---|
| The door was closed. The door was unlocked. | One provisional door and two state observations | Access closed and lock unlocked |
| Ada locked the door. | Actor Ada, patient door, lock contract | Lock becomes locked. Access remains closed under its persistence rule. |
| Ada might open the door. | Possible opening in its modal scope | The fork can inspect the locked condition. No current opening follows. |
| Ada opened the door. | Source describes an opening. The known contract requires unlocked. | Preserve the occurrence, surface the violated guard and retain a conditional open outcome. Closed is the last uncontested pre-state. Do not invent an unlock or authorize execution. |
| Later evidence establishes an unlock before the opening | New evidence has a later knowledge revision and an earlier story time | Re-evaluate the affected lock interval, guard and dependent outcome. The earlier knowledge cut still shows the dispute. |
| The unlock evidence is withdrawn | Its supporting path disappears | Reopen the guard dispute. Preserve unrelated door properties and Ada’s other actions. |

If the source independently says the door is now open, retain that state observation even while the mechanism is disputed. A failed explanation cannot erase an observed outcome.

## 5. Autonomous grounding

### A capture is a property of the evidence

The proposed counting unit is **one distinct, independently supported observation of an aspect**, traceable to its original observation or episode. Three is the required depth per applicable aspect for both entities and operator senses. Distinct values and distinct owners are useful diagnostics. Neither proves independence.

Determine applicability from native kinds, current contracts and demonstrated uses. Keep an open list of unknown applicability, absent aspects and unvisited work. Specialized aspects follow their native domain. A material object may need position and physical state, while a procedure needs input, output and transition semantics. A missing type cannot shrink the denominator into apparent completeness.

| Entity aspect | Operator counterpart |
|---|---|
| Identity, designation, kind and reference continuity | Sense identity, examples distinguishing competing senses and equivalent constructions |
| Properties, capabilities and limitations | Role domains, optional participants, constraints and blocked uses |
| Current state, quantities and frame of reference | Pre-state reads, guards, units and valid domains |
| State history and changes | Before/action/after evidence, affected dimensions, invariants and exceptions |
| Interactions and relationships | Direction, counterparties, inverse roles, composition and conditional consequences |
| Time, duration, context and provenance | Ordering, applicability intervals, duration, scope and transfer conditions |

Each aspect exposes its support roots, independent count, equivalent or copied observations, negative and disputed evidence, conditional observations, uncovered dependencies and work status. Retain sub-aspects at the native dimension or role. Three color descriptions cannot fill a missing temperature or a missing recipient contract. A single episode may support different aspects once each. A derived inverse, replay, translation, duplicated row or imported model cannot supply another observation of that same aspect.

Use the originating observation as the counting key. For a learned transition, group the before, event and after records of the same trial into one example. Group copies and paraphrases with their known origin. A common units definition or alias is a validation dependency and does not by itself make two different trials copies. Preserve unknown provenance as unconfirmed. Recompute the groups when identity, event boundaries or provenance change.

Count compatible evidence separately for each interpretation. Distinct direct observations of different times can support history. Only evidence applicable to the current interval can corroborate its current value. A genuine negative observation can support a negative proposition or a limitation. It cannot count toward a conflicting positive claim. Unknown independence stays visible outside the confirmed count.

**Coverage rule.** An aspect meets depth when it has at least three eligible captures. An entity or operator meets the requested coverage only when every applicable aspect meets depth and applicability has been evaluated for the declared contract version. Report unresolved applicability, disputed values and incomplete exploration alongside coverage. An empty aspect set cannot pass. The component-wise prior-grounding measure used for prose evaluation remains separate and is taken before target ingestion and answers.

### How missing grounding is acquired

* Start from every available independently supported positive subtree, including those inside unfinished descriptive units. Respect every enclosing scope. An attributed claim can teach what was reported within that context. It cannot become evidence that the event happened outside it.
* Index open episodes by participant, role, possible operator sense, time and context. Track intervening actions and possible confounders. N19's eight-record window can prioritize inexpensive matches. It must not discard a relevant older episode. Bridge owners only when identity, continuity, chronology, scope and source permissions support it.
* Distinguish labeled consequences of an explicit conditional, observed correlations, before/action/after contrasts, recursive structural generalizations and reviewed rules. Reuse existing typed unification, substitution and quantitative learners. Preserve alternatives when an assignment, increment or rate fits the same evidence. Missing pre-state leaves a usable observation, not a causal rule.
* A hypothesis may assist interpretation immediately. Its own prediction, an assumed role type, a generated answer or a simulated endpoint cannot teach it. Exclude the target’s dependent evidence when evaluating a proposed explanation. Preserve genuine counterexamples and disputed intermediate results. Existing learner-specific prediction thresholds remain separate from capture depth.
* If a missing operand materially changes a conclusion, formulate a focused question from its native address. Bind an ordinary reply to that exact question, world and outer context. Record immediate partial use, successful clarification, pending interaction and demonstrated blockers separately. Direct teaching can resolve the task without a transfer test. A repeated answer derived from one source is still one capture.
* Where an authorized sensor or explicitly offered trial exists, use existing experiment selection to distinguish remaining hypotheses. Simulation may select an informative test. Only an independently observed result can count. Reading alone grants no permission to act.

For the audited numerical example, the two observed changes 3 → 5 and 7 → 9 support a tentative increment of 2. A later vase with 10 points supplies a pre-state. The ordinary prospective question and direct projection must both compute **12 conditional on that model**. The last observed count remains 10. If an actual later operation may have changed it, show that the current count is unresolved or predicted. Neither the projected 12 nor the target operation supplies a third observed outcome.

## 6. Revision, persistence and sharing

**Automatic resumption.** On opening a world, restore its latest committed revision, discourse focus, unresolved references, tentative models, pending questions, source order, dependency indexes and remaining work. Validate the checkpoint against the exact journal prefix, interpretation basis, contract versions, link set and model versions. If a checkpoint is incompatible, recover from the latest valid earlier one and replay the affected suffix. A crash can expose a prior committed revision or a new revision with explicit pending work. It cannot expose new evidence with old answers presented as current.

A reading stream has one ordered lineage across a whole book, individual chapter calls, a resumed session and a continuing conversation. Explicitly mark unrelated documents as new discourse contexts. Preserve that lineage across ingestion APIs. Cross-chapter focus requires declared continuity and exact antecedent support. Same world alone is insufficient.

**Corrections.** Append a superseding source version or withdrawal. Find reverse dependents of changed roots and watchers of the affected identity, chronology, role, absence, scope and uniqueness conditions. Invalidate the affected justifications in the same commit as the change. Preserve any independent surviving proof. Re-evaluate affected earlier interpretations, later states, examples, models and answers. If locality cannot be established, fall back to replay from the earliest affected position and report that cost. Publish no stale conclusion while revalidation is pending. Never replay an external action.

**Cross-world links.** Use explicit directed grants from a teaching world to a receiving world. Default to no grants, no transitive forwarding and no pooling based on a shared database. A grant identifies the allowed model families, versions, constraints and revocation policy. A model may contain abstract types, role variables, equations, scope limitations, uncertainty, exceptions and an opaque validation receipt. It cannot expose raw passages, private names, entity IDs, episodic state, source text or execution authority. Reject models that encode private constants or cannot be safely abstracted.

The teaching world retains the source proof. The receiving world depends on the grant, model version and opaque support receipt. The receiver must validate them before use. If validation is unavailable, mark the imported derivation pending. Teaching-source withdrawal, a counterexample, supersession or unlinking revokes dependent current uses before they can be served. Keep independent local observations. Apply present access permission even to historical queries. A receipt cannot bypass revoked access, count as a local capture or certify its descendants. Circular reimport cannot create new evidence.

## 7. Migration without competing authorities

Start with the existing SQLite journal and add versioning to `meaning13`. Preserve source text restrictions. Retain existing APIs as projections during migration. In a candidate build, switch all consumers of one capability together. The old path may run read-only for differential measurement with isolated caches. It may neither supply extra votes nor silently rescue a missing answer. Rollback selects the prior consistent read path and replays its compatible journal. Keep the released N19 ZIP immutable.

| Order | Reuse from the N19 ZIP under `runtime/` | What changes and what demonstrates completion |
|---|---|---|
| 1. Identity and provenance | `history10`, `archive11/12`, `frames11`, `native13`, `recovered.model` | Persist exact occurrence paths, binding proofs and source cuts. Make history, frames, direct questions and episode learning consume the same identity decision. Run Joe/Red and competing aliases. |
| 2. Continuous reading | `discourse14`, `adapter19`, `recovered.continuous_meaning`, `meaning_graph`, `attention_queue.ActiveAttention`, `prose_memory` | Reuse local choices and resumable dependencies. Equal results for the same declared discourse across chapter streaming, restart and batch ingestion. No closed-unit prerequisite. |
| 3. Changes and relationships | `states18.effects`, `chronicle18`, `world16`, `recovered.transitions`, `native_extensions`, `semantic_math.events` | Convert existing change extractors into addressed evidence and contract proposals. Share signed reduction, relationship phases, pre-state reads and effect validation. Retire independent current-value rules after the corresponding tests pass. |
| 4. Learning and grounding | `autonomy12`, `archive13/14`, `episodes19`, `recovered.acquisition`, `grounding_contracts`, `clarification` | Use one admissible example view for model families, identity binding, exception handling and per-aspect counts. Eliminate implicit cross-scope pooling. Verify linked-world revocation. |
| 5. All consumers | `narrative17/18/19`, `binding17`, `compare19`, `license19`, native proof, spatial, program and simulation modules | Questions, explanations, tracking, planning and simulation reference identical roots and model versions. Assisted candidates stay explicitly tentative. Remove remaining independent answer fallbacks for migrated meanings. |

Rows give the order of responsibility transfer. Each slice includes every reader and learner affected by its capability. World isolation, nonmutation and revocation apply from the first slice. Do not enable cross-world model reuse before grant validation is available.

### First end-to-end acceptance case

1. In world A, retain “Joe is also known as Red.” Retain “Joe glided to Lima. Red was in Lima.” under another owner. The alias, action and location have distinct roots.
2. At the current cut, asking for Joe’s location, tracking Joe, traversing Red’s alias and inspecting the outcome example all use the same binding path. Red’s location depends on its own observation. Joe’s answer also depends on the alias. The action plus the observation supply **one** candidate episode with the alias premise. No general rule is established.
3. Withdraw the alias. Red’s location and Joe’s action remain available. Joe’s location loses that justification. The joined episode and its dependent hypotheses disappear unless independently supported. Replay the earlier revision and compare status, values, assumptions and premise addresses.
4. Repeat with two people called Red. A contested link cannot teach an unqualified outcome. Keep the compatible hypotheses available separately. Check interruption and restart during revalidation.
5. Repeat using a linked world B. It receives no identity or location. Only a separately eligible abstract model may cross the grant. Revoke the link and verify that B’s dependent prediction disappears while B’s own observations remain.

## 8. Verification and release criteria

These are acceptance tests for a future candidate. They are not results of this design exercise.

| Case | Required observable behavior |
|---|---|
| Unrelated unknown word or modifier | Retain identifiable operands and licensed siblings, exact open span and original envelope. Never strip the modifier to prove equivalence. |
| Door, coin and ball | Guard dispute visible, no invented unlock. Sale distinguishes custody, ownership evidence and authority. Movement of the holder alone does not prove continued carriage. A motion calculation needs typed operands, frame and units. Keep the ball’s color even on a motion gap. |
| Paris denial and conflicting cities | A later denial withdraws unqualified Paris without inventing a destination. Opposing simultaneous evidence stays disputed. Revisions restore the prior state. |
| Ena, Rae and the novel wedding | Continuous ingestion preserves Ena’s supported antecedent. Rae’s alias reaches intention and location consistently. Novel records 1967, 1969 and 2275 support a provisional Charlotte prediction. Withdrawing chapter 22 or 26 removes it. Removing chapter 1 preserves it. |
| Learned outcomes | Preserve N19’s three-example color prediction, counterexample suspension and restoration. Allow the two-example numerical hypothesis to answer the corresponding conditional question. Repeated projection after `ask` works with raw text and search reads blocked. |
| Capture depth | For entity and operator, test zero through three independent observations, duplicates, multiple views of one event, missing applicability, opposing evidence and three-to-two retraction. Preserve useful computation at every depth. |
| Clarification | Generate a relevant question for an actual open operand, ingest the ordinary answer and show its effect on the original task. Separate pending questions, recovered meanings and demonstrated limitations. |
| Resource exhaustion | Interrupt during discovery, assignment, proof, learning and repair. Keep prior independent results, expose pending work and verify resumption against an uninterrupted run on the same cut. |
| Isolation | No unauthorized cross-world reuse. Denied, quoted, reported, hypothetical or mutually exclusive premises cannot enter a factual teaching path. Verify no authenticated state changes during reading. |

**Baseline for comparison.** The supplied archive’s SHA-256 is `9ba9c9e6b5093d49e09234eb3e22000ebd2bd6b4f588397cdebf7911de48780c`. Its previously inspected 61-chapter novel contains 16,383 event frames, 51 state rows across 32 subject–axis series, 581 participant steps and 52 episode pairs. Four series had at least three raw rows. None of those counts measures independent grounding. The original runtime passed 712 tests in the prior audit.

Freeze source IDs, probe definitions, expected statuses, permitted learning links and resource budgets before candidate testing. Keep the novel and authored diagnostics separate from an independent unseen multi-paragraph panel. Measure role and candidate availability, conditional computability, working agreement, closed meanings, source coverage, wrong or unsupported assertions, unmapped targets, retraction correctness and cost separately. Report cold ingest, resident memory, per-change work, queue depth, replayed units and remaining unvisited work. Compare checkpoints before target ingestion, before clarification and after the reply.

Do not promote the candidate on increased row counts or authored controls. Require regression accounting, verified scope and revision behavior, and meaningful external evidence with disclosed costs. A successful migration means that the same grounded operand and its dependencies survive the path from ordinary reading to computation, learning, explanation, correction and reuse.
