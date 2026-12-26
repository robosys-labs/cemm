# CEMM engineering instructions

## Non-negotiable architectural invariant: understanding is continuous and defeasible

**Never require sentence-wide, paragraph-wide, or whole-interpretation certification before a meaning can participate in native computation.** This applies to lexical decoding, reference resolution, native constraints, conceptual composition, simulation, learning, discourse, and every new provider. An unknown word, modifier, role, attachment, sense, or unrelated source gap must not erase an independently usable meaning or stop reading. No exact language-form match, fully grounded nominal, explicit correspondence, or independently proved interpretation is a prerequisite for *hypothetical* computation. The same rule applies recursively to subexpressions and cross-sentence dependencies.

- Keep one evolving native semantic frontier: entity/concept identity, intention/scope, relationships, operations, state, and explicit unresolved dependencies. Lexical parsing and vectors supply evidence, not permission to reason. Do not build parallel linguistic reasoning engines or make one provider's success exclude another provider's hypotheses.
- Retain plausible alternative interpretations, including incomplete ones. Permit tentative/probable meanings and their native mathematical, spatial, temporal, causal and relational consequences to participate in subsequent computation. Preserve shared conclusions, but do not require unanimity or a unique winner for useful hypothetical reasoning. A native score is a ranking signal, not a calibrated probability or a proof. Missing evidence is not refutation.
- Attach uncertainty to the smallest affected semantic dependency, not the entire sentence. Keep source ownership, bindings, scope, alternatives, unresolved operands, provenance and premise dependencies. A consequence derived under a hypothesis remains conditional on it; revision/retraction must invalidate the dependent computation, not unrelated meanings. Preserve incompatible branches separately; never join premises from mutually exclusive interpretations.
- Distinguish verified source-relative proof, shared/working interpretation, preferred but revisable hypothesis, and unresolved possibility. **Strict certification belongs at verified answer/admission, actual effects, promotion to authenticated persistent knowledge, and external execution boundaries—not at comprehension or speculative composition boundaries.** Do not weaken native type incompatibility, scope, authorization, chronology or proof-integrity checks. In particular, never treat an unknown modifier as automatically intersective, project scoped/negated content as fact, infer causation from association, or turn a hypothesis into live knowledge. Hard resource limits report incomplete exploration and retain prior useful results; they never manufacture certainty.
- Reuse the native meaning algebra, world, proof, transition and learning mechanisms. Prefer shared evidence/context and dependency-local refinement; do not fix benchmarks by adding example-specific vocabulary, rewrites, special cases or isolated grammar handlers. Seek implicit grounding through accumulated meaning; explicit definitions are optional evidence.

## Flexible by default: incomplete information is the normal condition

**The brain never waits for complete information.** Incomplete, ambiguous, and partially wrong input is not an exception path — it is the only input there ever is. A child's first reading of a hard sentence is partial, often wrong in detail, and still *usable*: it supports guesses, questions, and revision. CEMM must behave the same way by default, at every stage:

- An unknown word, modifier, head noun, role filler, or sense **degrades only the smallest affected dependency** (a free/unresolved variable, a `denotes` obligation with an empty-or-soft domain, a missing-role marker). It must never zero an entire interpretation branch, sentence, or question route when independently grounded siblings remain. Compilation therefore emits partial plans for every interpretation family that grounds *partially*; completeness is judged later by execution ranking and audit, never by a product over per-surface resolution at compile time.
- **Abstention is the last resort, not the default.** When no certified reading exists, return the best graded candidate with its honest status (`hypothesis`/`tentative`/`unresolved` with alternatives) rather than erasing the value. `unknown` is reserved for "no executable candidate at all." Certification labels warrant — it must never suppress availability at presentation or composition boundaries.
- Proper-name surfaces are the hard exception: an unresolvable proper referent has an empty domain by identity, not by incompleteness, and must stay blocked (a guess there invents a person). Common-noun surfaces with no candidate degrade softly.
- Measure the funnel on ordinary prose (no-plan / no-execution / audit-demotion / supported rates) whenever touching decoding, compilation, or decision. A change that only improves authored panels while the funnel on unseen prose stagnates is a **regression suspect**, however green the gate: authored expectations cloned back as tests are not comprehension evidence. The standing harness is `evaluation/funnel.py` (seed-frozen SQuAD sample + `evaluation/role_accuracy.json` decode sample); run it before and after any compiler/decision change and report the stage delta.
- Replay/proof verification establishes provenance consistency, not correctness of decoding. Never describe a replay-verified answer as thereby understood; a garbled reading certifies garbled. Report decode quality (role accuracy) separately from proof status.
- **Query plans are defeasible by construction.** A plan is a set of typed constraints of four classes, and planning must always succeed (return the best partial assignments) whenever any hard-kernel-grounded reading exists: (1) *hard kernel terms* — episode/world, scope, sign, epistemic mode, chronology, type incompatibility — are never relaxed; (2) *structural terms* (operator identity) relax only through curriculum-declared equivalences/converses; (3) *referential terms* (role fillers) are soft — an unresolved common surface becomes a free variable with a computed domain and a ranking penalty, while an unresolvable proper referent is a provably empty domain (hard); (4) *descriptive terms* (modifiers) are soft and three-valued — satisfied / contradicted / unknown. Unknown degrades by penalty; **contradicted demotes below every unknown-only plan** and is never counted as support. Ranking is lexicographic over (contradictions, satisfied, penalty, probability) using existing domain/proposal masses — do not introduce tuned penalty constants. Execution reports per-term coverage (satisfied/violated/unknown) on every result; `supported` remains reserved for zero-contradiction, full-coverage, stable executions, and incomplete relations stay uncommitted in `decide()` (value withheld, estimate/alternatives retained) — flexibility must never become permission to invent referents or erase distinctions.

## Never hardcode language-surface semantics

**No code may key behavior on a specific language's surface forms** — not on words, spellings, word lists, capitalisation patterns, or any other form that belongs to one language's description. Mechanisms consult only the native algebra (roles, relations, operations, phases, scopes, bindings) and language data loaded as memory: curriculum/lexicon inventory tags, declared roles and relations, constructions, semantic rules and compositions, converses, paradigms and morphology, and runtime lessons. Swapping the language data (or teaching the same cues through lessons in a custom language) must change behavior without any code change; if a distinction only works for the starter language's vocabulary, it is a hack, not a mechanism.

- Express every new semantic distinction through teachable/learnable cues the nucleus already supports: tags and forms a lesson can declare, constructions, semantic rules/compositions, converses, paradigm slots, role/relation declarations. Do **not** invent new tag vocabulary, word lists, or code-level special cases whose purpose is to patch specific items, words, or benchmark cases. If a distinction is not expressible with existing mechanisms, stop and either extend the mechanism itself (in the data/mechanism layer, with tests showing a custom language can teach the same cue) or leave the gap honestly reported as an abstention.
- Surface forms belong only in language-description data (curricula, lexicon lessons), never in executable code. Presentation strings for the conversational skill layer likewise live in data and are labeled skill behavior, never native proof. Canonical internal identifiers of the native algebra (role, relation, operation, phase and port names) are not surface forms and may appear in code; matching on them is matching on computed structure.
- Comments and examples must not smuggle surface-keyed logic back in: describe cues by tag, role, relation or construction when adding code paths. Before committing, audit the diff for quoted surface words in code; any hit must be data, an internal identifier, or removed. A regression that reintroduces a surface-keyed branch is a blocking defect, however small the gain.
- **All code speaks only the native meaning substrate — a functional lingua, not any natural language.** The same nucleus code must run unchanged for every language; adding a language means adding data (curriculum, lexicon lessons, paradigms, constructions taught through the existing lesson mechanisms), never code. Code paths may branch only on computed native structure: claimed roles and relations, scopes, phases, bindings, and curriculum-declared cues (tags the language itself declares and lessons can teach). If a needed distinction exists in no declared cue, the work is to extend the *mechanism or the declared data* through the supported lesson/construction/semantic-rule channels — with a custom-language control proving the cue is teachable — not to add a code branch, a word list, or a new special-case tag checked in code. When in doubt, abstain honestly and report the gap.

Tentative learning and remembered partial interpretations need not be verified to persist, but must retain their uncertainty and dependencies. A preferred native situation is available for comprehension and speculation independently of consensus; neither reference preference nor local simulation establishes fact.

## Acceptance and regression gates

The primary objective is reliable comprehension and autonomous acquisition/reuse from ordinary unseen multi-paragraph prose. Measure candidate coverage, conditional native computability, working agreement, closed meanings, unsupported/incorrect assertions, unmapped targets, source coverage and resource cost separately. Conditional proof is not comprehension accuracy. Never count hypotheses as verified answers or omit unmapped targets. Freeze the source/probe manifest before testing; disclose development-set and holdout distinctions. Test both successful reuse and retraction, scope safety, reference ambiguity, independence from unrelated gaps, and preservation of live knowledge. Prefer bounded testable changes and existing native mechanisms. Report incomplete runs and regressions explicitly; no source-specific hacks or inflated scores.

## Experiential mistakes and autonomous correction

A mistake a child could reasonably make is excusable for CEMM when it is an
experiential error that further learning or autonomous self-training can
correct. Preserve the original observation, competing interpretations and
dependencies so that new experience can revise the guess and its consequences.
Keep the initial error visible. Distinguish demonstrated autonomous correction,
recovery after clarification, a plausible learning path awaiting evidence and
a structural limitation. Explain which additional experience would resolve
the mistake and test that path when possible. A missing representation or
revision mechanism requires engineering work. Repeating a model's own guess
does not supply independent evidence. These distinctions never relax scope,
proof, authorization or live-effect boundaries.

## Ownership and provisional object identity

For an object such as a ball or a car, keep its identity unresolved until
claimed. Within one reading session assume repeated compatible descriptions
refer to the same working object unless the source distinguishes them. Retain
competing identities across sessions. Ownership evidence can anchor or revise
a binding. A custodian, a reported claim or an assumed binding alone cannot
prove ownership. Preserve explicit distinctions and the history of transfers.

## Clarification is a valid comprehension path

For the 50% grounding requirement, a system-generated relevant question followed
by correct use of the ordinary answer is successful comprehension. An initial
unknown answer is not a failure when clarification can resolve it. A pending
answerable question is unfinished interaction, not demonstrated inability; merely
emitting a generic question is also not proof of successful recovery. Record
immediate partial use, recovery after clarification, pending interaction and
demonstrated structural/computational blockers separately. Direct category or
property teaching can resolve the user's task; do not impose disjoint transfer,
inferential novelty, source certification or zero questions as extra success gates.

Measure independent prior grounding before target ingestion and before answers,
with a partly grounded subject OR predicate in the same proposition and scope.
Do not treat target-component grounding as whole-prose coverage. Keep unknown
coverage and unsupported evaluation forms explicit; neither establishes failure
of an eligible input. Use actual generated question receipts and native answer
use in interaction checks. Distinguish ordinary clarification from an evaluator
manually replacing the input, supplying an AST or implementing missing machinery.

At this checkpoint (`README_CLARIFICATION_LEARNING.md`), a natural question may
reuse a unique current native inflection interpretation with both the exact
source owner and identity-hypothesis guard retained in the returned query. Do
not turn that adapter into bare identity proof, global plural rewriting or
automatic scope projection. The literal `ask_meaning` contract remains exact;
withdrawal, denial, ambiguity and bounded incomplete search remain visible.
Legacy metadata enrichment preserves the verified original raw-turn source
digest, while real text revision changes it. Historical ownership reconstruction
shares the native unit allowance and never guesses missing provenance.

The conversational-composition continuation is documented in
`README_CONVERSATIONAL_COMPOSITION.md`. Reuse the native spatial constructor
under owned binders without introducing witnesses. Ordinary known-frame role
questions must retain their complete source context, unresolved operands and
current dependencies. Learned morphology must respect both exact-surface and
base-sense evidence, including denial, ambiguity and scope. Editing a scoped
reply body is distinct from projecting that body as truth: preserve its exact
validated question owner and reject an implicit change of outer context.

The property-learning continuation is documented in `README_PROPERTY_LEARNING.md`.
Ordinary property equivalences reuse the reviewed native binding contract in the
source-owned lexical view; one-way consequences use the existing conditional
model and attention lifecycle. Keep property and action identities distinct,
retain exact participant/result ownership, and preserve explicit unknown type
requirements as usable conditional partials. An antecedent `something` has a
native binder and entity domain, never a new witness or discourse topic. Learning
a property definition must preserve valid earlier consequences while keeping
failed fresh-result ownership unresolved, including at native source admission.
Scoped overlay invalidation follows the compiled interpretation basis, not raw
discovery metadata. Accepted declarations need no missing-tree clarification;
unresolved targets, contradictions and genuinely open dependencies still do.
Source-owned learning does not silently import private reviewed lessons, promote
reading evidence into live knowledge, or make later transfer a prerequisite for
successful clarification of the original question.

The conversational-inference continuation is documented in
`README_CONVERSATIONAL_INFERENCE.md`. Signed property guards use the existing
native literal and conditional indices; nested implications retain every outer
premise. Scoped and existential consequences remain complete native forms, not
bare assertions or chosen witnesses. Check the dependencies of actual native
proofs even when no operational projection supplied the selected derivation;
disputes inside a description are checked inside that exact owner.

Private source reading receives an explicit, revalidated snapshot of reviewed
property lessons, with original lesson IDs and dependency chains in a separate
reviewed-knowledge registry. This is a lexical view, not a copy of live state or
portable authority. Source redefinitions remain local, and cannot authenticate
reviewed dependencies. Preserve correction, withdrawal, restart and export
isolation. General reviewed action/kind/modifier integration remains separate.

New conditional participants use the native binder/nominal machinery with
independent identities and domains. Keep fixed category roles literal, preserve
negation/modality order and ambiguous references, and keep existing generic
operational rules usable. A valid existential partial can contain a known
predicate without asserting it for any particular participant.

Global lexical replay retains only the completed prefix before the earliest
possibly affected use. Include previously open uses and productive morphology,
replace the full compiled lexical view atomically, and revoke affected answers
before bounded continuation returns. This is document-suffix replay, not a
general noncontiguous or operand-level scheduler. Preserve historical tests;
the selected gate documents obsolete expectations and their outcome replacements.

Exact whole-source corrections may replace closed conditional/quantified units
through existing journal revision. Compare native binders by alpha equivalence,
never merge free references. Later reply units may use their already validated
outer owner for editing without borrowing the first unit's reference topic.
Install the current lexical view when a correction preview forks an earlier
checkpoint; keep source-position, attribution and context-change checks intact.

## Contextual activation before extension

Before adding a lexical binding, inference rule, or grammar handler, trace a failing external sentence through: (1) source ownership and native operand identities, (2) native contracts already available, (3) actually activated candidates and their missing roles, (4) compatibility in the evolving source-owned context, (5) convergence and proof/admission. Diagnose missing knowledge separately from missing activation, wrong attachment, scope, and missing inter-provider data flow. Native role addresses, marked arguments, known properties, and already activated conceptual structures must be able to retrieve compatible native contracts even without a matching lexical action form or a previously closed subtree. Retain an owned unresolved role tree and its referents for subsequent computation; a bare uncertainty is not a reason to invent a participant or erase the tree. Keep compatible unknown senses conditional, preserve scope and competing owners, and do not turn a role expectation into type proof or treat native compatibility as lexical equivalence. Reuse existing native contracts and conditional proof mechanisms; validate on the unchanged real source as well as controlled counterfactual diagnostics. Report where activation is still only post-read/query-time instead of claiming a fully unified online activation system.

### Independent activation of native operands
An owned conceptual identity must remain usable even when its intrinsic type or modifiers are unresolved. Activate known native classifications, property states, and relation contracts on that identity independently; preserve unknown modifier scope and competing interpretations. Reuse native frame patterns as role addresses, not a separate lexical registry. Do not turn a role expectation into evidence: an unknown role type may be an explicit, retractable premise in a hypothetical proof only, never an independently asserted type. Test later negative evidence against the same identity without stripping negation. Distinguish collection coordination from property disjunction, and distinguish a recovered native relation from any normalized benchmark target whose identity equivalence is not yet proved.

### Contextual relevance is not semantic certainty
Activate meaning from the same source-owned native path, not the union of mutually exclusive interpretations. Propagate relevance through native identities, taxonomy, role addresses, state and actual prior relations. A generic role match or richly grounded type must not automatically outrank the conceptual subject of the current situation. Contextual focus and native relational usage are independent ranking signals; neither proves lexical equivalence or licenses admission. Preserve alternatives and explicit source/role ownership. Do not introduce another scoring layer when a failing source has no retained native operand tree: investigate the upstream loss first. Evaluate on unchanged external prose, disclose zero gains and negative experiments, and do not count a better relevance ranking as recovered understanding. A bounded or truncated activation search must report incomplete exploration rather than silently claim a unique winner.

### Native operand continuity before sentence closure
A failed compound or restricted operand must not erase its independently licensed native head or already recognizable child operands. Preserve exact source spans, owned roles, competing attachments, scope and unresolved dependencies. Distinguish an owned possessive apostrophe from quotation without rewriting source text. Reuse native nominal and role composition on bounded subexpressions; do not introduce source-specific replacements. An unresolved restriction may support a conditional head projection only with the full dependency retained, never automatic head equivalence or an independent assertion of the child inventory. Use the same owned identity for later discourse and test retraction. Diagnose why each retained child fails to participate in native relational composition, rather than adding more isolated chart/scoring mechanisms. Report incomplete chart exploration, and distinguish a retained operand tree from a fully understood relationship.

### Teachable recursive relational models
Do not introduce a separate neural attention/message-passing network as a substitute for native meaning acquisition. Learn how native meanings interact, not just individual categories, lexical bindings or relevance scores. A reusable situation model must be representable in the same native term algebra, including nested relations/operations, shared participant variables, role restrictions, source scope, observations, invariants and consequences. Learn from supported native examples or observations; explicit lexical correspondences are not required. Retain incomplete domains and alternative structures as hypotheses. Never turn co-occurrence, type compatibility, a successful proof of an opaque predicate, or two supporting examples into a universal fact or causal law. Hypothetical generalizations may guide composition and recursive computation, but must retain their example and type dependencies, and remain distinct from reviewed facts and executable effects. Corrections must expose disputed intermediate dependencies and preserve unrelated meanings; do not erase evidence of exceptions. Reuse native typed unification, proof, computation and transition machinery before introducing additional engines. Test separately: representation, structural reuse, recursive consequence calculation, actual operational understanding, correction/replay and end-to-end external-prose interpretation. A successful authored teaching diagnostic is not grounds for promoting a milestone without meaningful improvement on ordinary external text.

## Native cognition loop: provisional acquisition and exact-path reuse

- Learning may use independently supported descriptive roots of an isolated source-owned interpretation path, including independently computable positive subtrees of incomplete source units. Never require journal admission before hypothesis formation. Neither a learned lexical guess, a hypothetical role requirement, nor a predicted consequence is an independent teaching example. No provisional source trace or rule becomes persistent knowledge merely because its native proof verifies in that branch.
- Keep acquired structural models and generalized rules in the existing native graph/proof lifecycle. Every use must retain exact source-unit/root requirements and the independently supported teaching/type premises (including authenticated earlier examples). Reject uses on paths that do not contain those requirements. Validate the teaching roots before admitting the dependent hypothesis and after subsequent evidence; never let a learned hypothesis authenticate its own premises. Do not merge exclusive interpretation paths.
- Source-boundary recovery must use native role addresses and native operand composition; it must retain the full restricted/located operand and the exact original source span. Any simpler head computation is explicitly conditional on the original operand and its role requirements, not a factual projection of the modifier, location, or unknown lexical form. Scope, chronology, authorization and live-world integrity remain hard boundaries.
- Treat episode revision as dependency invalidation. Retain the unchanged exact prefix; recompute changed suffix evidence and dependent hypotheses. Cached source snapshots must be isolated and keyed by exact roots and source ownership. Disputed intermediate native proofs must remain disputed rather than becoming undisputed predictions. Never claim fully dependency-local scheduling or general operational induction solely from prefix replay and query-time rule closure.
- Keep authored acquisition/transfer controls distinct from frozen external prose metrics. Measure conditional-only recovery and conditional foils as well as working/closed agreement, unmapped targets, exhausted work and live-world nonmutation. Enable experimental cognition changes explicitly until broad independent comprehension and cost evidence justifies promotion.

### Native attention scheduling and later evidence

- A source-owned unresolved description must remain eligible for reconsideration as new independent native evidence arrives. A later descriptive source may conditionally clarify an earlier description, but never rewrite an authenticated past effect, supply a future pronoun antecedent, or prove the hypothesis that made it available. Retain the original open tree and exact competing branches. When revisiting a target, exclude its own source from teaching and role-fit evidence if necessary to avoid self-licensing.
- Use the same graph and native proof frontier for retrospective interpretations. Every earlier/later teaching requirement must be an actual independently sourced root on the selected path. A missing or incompatible future root invalidates that interpretation; another speculative learned root cannot satisfy it. Check teaching dependencies before hypothesis admission and after all later evidence. Source revision invalidates dependent earlier choices as well as later choices. Retain independent positive siblings of a nested open action; learning a conditional child does not make the surrounding source wholly understood or erase its other known meanings. Never unwrap negative, modal, quoted, alternative or attributed scope for this purpose.
- Keep resource exhaustion visible across unchanged-prefix reuse. M95's opt-in queue schedules earlier open action units on new descriptive evidence, retains alternative choices, and uses a bounded per-inspection acquisition/composition allowance; this is not yet a fully shared native operand-level work budget or a general resumable fixed-point scheduler. Measure it as such. Do not promote the architecture by authored diagnostics alone; rerun the frozen external source and foil manifest, preserve unmapped targets, and distinguish semantic-tree representations from normalized probe aliases.

### Native address-local compositional closure

- Preserve immutable source-owned native occurrence addresses (role/argument paths), not merely semantic equality, when refining a partially understood tree. Multiple hypotheses for different addresses may participate in one native computation, with exact local fragments, source spans, role mappings, and independent teaching dependencies. Distinct addresses do not license incompatible teaching paths. Do not combine alternatives at the same address or project hypothetical content from a negative, modal, quoted, attributed, disjunctive, or unexecuted scope.
- Keep each supported local interpretation independently usable when joint composition fails, is contradicted, or exhausts its allowance. Recompute dependent conclusions on evidence changes; retain unrelated positive roots. A learned predicate candidate is not a lexical definition, persistent teaching example, or proof of the full source. Never replace the source tree by a guessed tree or require all its operands to close.
- Charge address matching and compatible assignment joins to the inspection allowance; retain and report incomplete exploration. Prefer dependency-indexed factorized alternatives and resumable work over Cartesian enumeration. M96 is an opt-in bounded composition step for retained positive unresolved actions with known role values, not general operand refinement or a fully shared native work scheduler. Diagnose missing native contracts and missing operand attachment separately. Do not introduce probe-specific senses, aliases, or lexical bindings to conceal those gaps. Report actual external-prose outcomes and runtime costs separately from authored controls.

### Compact native factors and independent grounding

- Factorized positive descriptive hypotheses must retain their exact native occurrence addresses, source spans, common source guards and teaching bases. A compact bundle is a storage/scheduling optimization, never evidence that all members are true. M97 packs only deterministic (one retained alternative per address), kind-level, effect/guard/possible-write-free frames with identical dependency sets. Ambiguity, different teaching guards and operational effects require the existing bounded alternative path; do not collapse mutually exclusive senses. Preserve the original source tree.
- A contradicted factor must not discard independently supported siblings. Project compatible members through the existing conditional native proof context; retain singleton branches and exact dependencies. A compact bundle is not exhaustive subset search: if the combined native view fails, report incomplete exploration, and do not infer a uniquely correct interpretation from that failure. Do not count saved graph attempts as external comprehension gains. Track addressed work, graph work and proof work separately; only the first is charged to the addressed allowance.
- Distinguish structural interpretation agreement from independently grounded native roles. The existing simulator can report underdetermined roles even when a lexical parse has closed agreement. Unknown role membership is neither an established type nor disproof of a literal proposition. Never promote a role expectation to a taxonomy fact or let a frame authenticate its own role fit. Reuse native role evidence and exact dependencies for future contextual reactivation; do not require whole-sentence certification or add a hand-picked synonym for every weakly grounded sense. Diagnose scope/attachment loss separately from contract availability. M97 does not yet resolve known-surface ambiguity or arbitrary nominal attachment.

### Independently grounded familiar-sense reconsideration

- Independently compute native role obligations against the evidence view that excludes the target source. Keep structural agreement and native role compatibility distinct. Unknown role membership is not contradiction, and role fit must not be converted into an asserted classification. Do not require a sentence to close before retaining independently understood operands.
- Reopen an insufficiently grounded familiar frame only using actual acquired native structures and exact source-owned occurrence addresses. M98's narrow experimental path uses two independent positive paired descriptions of the same participant roles, requires independently grounded alternate roles, retains the immutable literal choice, and never treats co-description as universal equivalence. Neither a compatible signature alone nor the inferred alternate itself is teaching evidence. Do not invent lexical synonyms or ignore scope. A model based on a compound source must check its independently supported positive constituents as well as the root; disputes and source withdrawal invalidate dependent support.
- A learned alternate is conditional even if its literal competitor is pruned. Working consensus may retain only unchanged independently supported components of the original source. Validate exact source ownership and teaching dependencies before and after use. M98 is an opt-in bounded post-pass, not a general fixed-point attention scheduler, operational sense learner, or nominal attachment solution. Keep reporting external holdout gaps and costs, and prioritize recovering connected native operand structure before adding further specialized recovery paths.

### Entity-first continuous working situation (M99)
- Establish provisional native identities and maintain reference continuity even when a type or action is unknown. Distinguish concept/kind handles, scoped witnesses and particular entities. Never use a role expectation as a classification.
- `active_understanding=True` is a descriptive, opt-in replacement read path using the existing native World and Grounder, not an additional recovery provider. Its returned world is a disposable preferred hypothesis, not an admission or authenticated learning receipt. Retain native source roots, gaps and explored alternatives, reuse unchanged source prefixes, and resume bounded source work.
- M99 is not yet a generalized dependency-local scheduler, scoped quotation interpreter, or persistent tentative learner. Preserve legacy evidence and learning APIs until their capabilities can be incorporated without verification gates. Test streaming, amendment, isolation, ambiguity, scope and actual external prose separately.

### Continuous native construction (M100)
- Retain explicit native role owners while decoding attached descriptions. Use exact role/argument occurrence addresses and existing recursive relational contracts; preserve open spans and alternative attachments locally. Do not flatten a restriction to its head, manufacture a type from role fit, or promote a relative description to an independent assertion.
- The active view can compute with a source-owned partially resolved native frame and its scoped descriptions, with its complete retained operand tree and source trace. No proof/admission upgrade follows from a successful query. This is not a license for unbound participants, effects, or unwrapping negation, modality, quoted or attributed content.
- A fronted context of unresolved force remains an explicit envelope in this opt-in reading episode. Carry that envelope into later source units with source dependencies until replaced; do not silently treat it as global truth. This conservative continuation is not a complete scope interpreter or scoped world simulator. Preserve independently identifiable entities and concepts even when their context is uncertain.
- M100 covers bounded descriptive relative attachment and selected context/comparison boundaries in the existing decoder. It does not implement arbitrary recursive attachment, a continuous native dependency scheduler, persistent tentative acquisition, or full role/evidence repair. Report external results on frozen targets separately from partial-tree diagnostics; do not count partial-tree availability as verified full comprehension.

### Dependency-local active refinement (M101)
- The preferred descriptive situation must retain original native roots independently of the currently preferred local interpretations. Use exact role/argument addresses, native identity, and independent evidence. Do not append speculative attachment selections to source claims, or infer type from a frame's role expectation. A deterministic ranking tie is an unresolved preference, not a proof of intended meaning.
- Reuse the native signed taxonomy invalidation and nominal settlement. Recompose resolved nominal occurrences independently of still-open siblings and preserve all source scopes. If native construction duplicated the same source-owned nominal in a restricted operand and its controller, update those copies atomically. No flattening to a head, no new witnesses, no retrospective execution. Withdrawal or contradiction must reopen the affected address and withdraw its preferred projections.
- Reading is a flow: notify pending work as evidence arrives, retain the queue when its allowance is exhausted, and continue reading without waiting for closure. Do not replay an unchanged source to refine its local native operands. Unrelated evidence must not force repeated checks. Pending revalidation must not expose the previous choice as current. Keep the exact source and later supporting traces in preferred projections. Keep live admission and verification unchanged.
- M101 indexes explicit retained positive attachment alternatives and unresolved nominal occurrences in the opt-in active reader. It is not yet generalized activation of arbitrary relationships, action acquisition, or full dependency-local budgeting: type graph snapshots, world forks, projection construction and native checks still have separate costs; retrospective refinements are current-view only. Do not claim comprehensive convergence, persistent learning, or external comprehension improvement from these authored controls. Report ties, unvisited operands and unchanged external results.

### Active native operational relationships (M102)
- An unresolved action with explicit native participants can remain a symbolic operand and acquire explicitly described consequences without a complete lexical definition, independently certified participant types, or a second matching example. Preserve the source-owned role addresses, participant bindings, original source tree, open obligations and independent descriptions. Unknown is not false, and similarity is not identity.
- Route active conditional models through the existing consequence extraction, participant matching, substitution and signed reasoner. Retain tentative symbolic results even when their actions or properties are unresolved. Use an independently grounded subtype or exact role identity; never derive a category or executable alias from a frame's requirements. Directly disputed trigger reports cannot license positive expectation projections. Preserve competing model consequences and report conflicts in the returned derivation. Do not unwrap scoped descriptions, purpose, negation, attribution, quotation or modality into triggering occurrences. No unbound result participant, actual state write or authentication may follow from the tentative view.
- Continue native refinement when relevant role evidence, conditional descriptions or trigger denials arrive. Source withdrawal and pending revalidation must not leave stale expectations exposed. Reuse earlier retained descriptions without importing an old episode's provisional focus. Current-view projections cannot rewrite past occurrences. Reviewed execution and portable evidence APIs retain their stricter contracts.
- M102 is opt-in and limited to explicit conditionals with one directly owned open-action guard and supported single consequences; recursive exact symbolic rule closure is not generalized causal induction. Type snapshots, model scans, model matching and proof closure are not all charged to the queue allowance. The dependency audit examines a returned proof rather than all alternative justifications. Distinguish conditional computation from independent comprehension accuracy; do not claim durable tentative memory, fully resolved scope, or generalized operational learning from these controls.

### Active descriptive observation (M103)
- Connect explicitly owned native state reports and reported interactions through the existing observational model families. Preserve distinct before and after source traces, exact participants, units, competing values and intervening interactions. Treat source-order windows as tentative associations; even an explicit temporal link is not a causal proof. Direct denials dispute matching reports without claiming an exact event identity.
- Learn from original source descriptions, never from forecasts, inferred outcomes, hypothetical branches with lost scope, or simulated consequences treated as observations. No lexical alias, role expectation, execution permission, verified proposition or historical state write may follow from a tentative forecast. Source-reported histories in the disposable active world remain separate from forecasts.
- Retain one-example alternative families. Apply models to exact participant identities or independently evidenced compatible types; no known frame identity substitution by surface similarity. Incomplete/ambiguous observations must remain visible. Reuse native exact arithmetic, state normalization and the existing queue, not a new observation-specific parser. Source amendments must invalidate dependent forecasts.
- M103 is opt-in, limited to direct positive individual state reports and owned interactions, plus a supported native `after` link and direct denials. It does not yet decode arbitrary descriptions of change, infer causality, perform full event-time resolution, persist tentative models, or integrate observational forecasts as hypothetical premises of later composition. State windows, sample indexing and model fitting incur costs beyond the existing refinement allowance. Do not count authored transfer probes as external comprehension accuracy. Prioritize preserving property owners and ordered state endpoints in real external descriptions.

### Exact owned property changes and local scope (M104)
- Use the shared bounded exact-number and quantity path. Retain original source spelling and offsets, signed/scientific magnitudes, longest licensed unit suffixes and local unknown operands. An unknown unit is an open dimensional obligation; a known incompatible unit, impossible physical endpoint or direction conflict remains a visible contradiction. Neither outcome may erase an independently retained owner or endpoint. Counts must be nonnegative integers; the integer-second episode clock must reject lossy or negative durations before mutation.
- Distinguish an absolute temperature from a temperature difference in native arithmetic. Apply affine offsets only to absolute readings. Keep an ordered `property_transition` separate from a range, a state assignment and an actual event. Check known endpoints independently, even when another endpoint is unresolved. Conditional computation need not wait for a complete owner type, but does not certify the owner's classification or the transition as a bare fact.
- Preserve definite identity across positive clauses and retain a property owner through unknown predicates. Bare and scoped generic owners remain generic. A preferred local possessor is revisable reference evidence, never an invented type or a universally valid reference rule. Retain restricted operands and known nominal heads through unresolved modifiers without projecting their restrictions as unqualified assertions.
- Decode independent alternatives and attributed complements transactionally with native scoped witnesses. Preserve source-derived binder domains; never derive domains from role expectations. Restore provisional entities, focus, seed changes, history and learning state on every branch exit. A new witness in one branch is unavailable to another. Distinguish a nominal alternative from a sentence-level alternative using the owned clause structure, not the availability of a fallback fragment.
- Feed explicitly ordered source endpoints into the existing observational families with exact participant, source, address and time dependencies. Snapshot an action's forecast input when the action is read; later descriptions must not rewrite that earlier input. Both endpoints used for teaching must precede the target under the supported ordering. Forecasts remain tentative decision data, cannot teach themselves, cannot write historical state, and are not yet premises for subsequent composition.
- M104 fixes the three exposed quantitative passages and improves the refrigerator's retained structure, but the two fresh-source ordered-transition targets remain unrecovered. Keep the initial blind receipt separate from post-unblinding results. The original external corpus is unchanged. The four inherited full-suite failures arise from default fact-cap exhaustion and remain unresolved; do not hide incomplete reasoning as semantic absence or silently raise limits to claim a green suite. Report query completeness, valid proof presence and missing model results separately. See `VALIDATION_M104.md` and `evaluation/entity104_remaining_work.md`.

### Source-owned quantitative continuity and relevant evidence (M105)
- An unfamiliar action with an explicitly bounded nominal controller and scalar argument must retain its controller, original surface, quantity and local unresolved operation. Do not infer a property assignment, category, synonym, state write, event or causal law from a scalar or an expected role. A known frame that cannot bind a quantity may retain the quantity as an unresolved argument of that frame, not an assertion of a successful operation. Use existing pending nominal, measured-material and ordered transition contracts; do not add source-specific lexical rewrites.
- Keep the owner of a property across an explicitly owned condition or controlled purpose, including when its source controller is a pending nominal. Preserve direct source participant alternatives for local possessives; a preferred controller is not an independently verified reference. Restore local context after its source scope ends. Explicit transitive property targets may retain an ordered change within the unresolved operation, not assert that the change occurred. Direction/unit conflicts remain open contradictions, and unknown energy-unit spelling remains an unresolved dimensional obligation.
- Native model discovery must distinguish incomplete evidence search from a negative finding. The conservative relevance selector scans all source roots before claiming local completion, includes both signs of exact grounded literals, Boolean source projections and transitive Horn-rule dependencies. Wildcard rule-body roles select by predicate; unsupported/open quantified query forms use the existing full reasoner. Keep proof roots and authority unchanged. A query outside the selected goal set cannot inherit its completeness. Do not silently enlarge a fact cap to hide failures. Keep valid partial derivations inspectable separately from admitted functional models; public diagnostics report incomplete discovery explicitly. This does not repair the independent projected-proof ancestry defect.
- M105's relevance scan is bounded but not resumable. Source projection, type discovery, model-candidate enumeration, proof verification, repeated selection across candidates and some AST operations remain outside a single shared work allowance. Current observational forecasts are decision data, not source premises; do not project their possible states as current facts or as observations for learning. Preserve separate hypothetical state/time branches and explicit prediction dependencies in any subsequent integration. See `VALIDATION_M105.md` and the frozen evaluation receipts. The two previously withheld M104 passages are now exposed development cases, not a fresh blind holdout.

### Event-local hypothetical continuity (M106)
- The existing source-owned observation queue may link successive interactions with exactly the same participant set when there is no intervening source-state report, denial, opaque or unmodeled interaction touching that set. A forecast predecessor is not an observed state, history entry, effect, or sample. Do not carry unmodeled properties through a hypothetical action as if preserved.
- Materialize one event-local branch from a single applicable observational profile and one family per owned state address. Preserve the exact action, model and input traces, branch ancestry and family selections across repeated/interleaved modeled interactions. Joint family choices are hypotheses rather than independently established joint laws. Never union competing predictions into a single current state. Reuse the native observational evaluator, quantity validator, signed reasoner and owned-property computation. Native proof roots for predicted states must have assumption authority, accessible only in their respective hypothetical branch.
- Source revision, denial, pending refinement and independent type evidence can invalidate dependent branches. A later source measurement starts a separate direct input and may be compared with a prior expectation; it cannot rewrite the original forecast, or cause a forecast to become evidence for itself. Report model and query budget exhaustion; do not label partial branch search as exhaustive.
- M106 schedules lineage during reading but lazily materializes branch states through `query_forecast`; it does not yet feed them into general language decoding, arbitrary native rule activation or persistent tentative memory. It is restricted to the opt-in active reader and source-owned observational profiles. No changes to live-world admission, seed or lexical bindings. See `VALIDATION_M106.md`.

### Anticipatory contextual understanding (M107)
- An event-local forecast is contextual evidence for a reference preference, not independent identity evidence. Compare typed, canonically normalized owned state rows against coherent branches; missing modeled properties are not contradictions. Do not union competing trajectories. Use a bounded native comparison to break retrieval ties; retain all enumerated alternatives in a source-owned unresolved fragment, not a factual disjunction or an observed state. Do not train from an anticipatory reference choice or its predicted value.
- Compare independent state reports to the preceding event hypothesis before updating its source-observation window. Keep historical comparisons and source dependencies; expose an anticipatory preference as non-current when any required model revision becomes dirty or changes. A descriptive rule is not an intervening executed action.
- Forecast queries may reuse explicit current source-owned closed conditional descriptions with assumption authority in the same native reasoner, without importing current-state facts or scoped bodies. Preserve exact rule source trace IDs. This is hypothetical consequence evaluation, not model confirmation or state execution. M107 does not yet propagate preferred bindings through later decoding, automatically rerank a stale reference, or unify branch and interpretation budgets. Evaluate ordinary unseen narratives separately from authored capability controls.

### M108: source-owned conceptual identity continuity
- Retain a native concept even when neither its compound nor its candidate head is grounded. The retained nominal receipt must survive independently of taxonomy completion; never let a missing gap receipt poison unrelated active queries.
- Reuse attested conceptual identities across ordinary inflection, definite/demonstrative description and explicitly plural anaphora. Prefer independently supported identity evidence; a head spelling is only a hypothesis, not a subtype assertion. Do not fabricate a group from multiple candidate concepts.
- Uncertain references must remain source-owned, dependency-addressable and revisable. Their preferred projections cannot be admitted as independent teaching assertions, observations, event occurrences or authenticated facts. Keep contextual scopes outside reference preferences; a later denial must withdraw dependent preferred projections while preserving independent siblings.
- Preserve the complete explicitly named category in a scoped nominal classification even when its internal head or attachment is unknown. Do not infer the head or resolve the attachment by spelling alone.
- Measure retained native structures and supported queries separately. Re-run the frozen external and quantitative evaluations; authored continuity controls are developmental tests, not estimates of general comprehension. The bounded recent-source retrieval policy is not yet a general identity graph or automatic reranking scheduler.

### M109: preserve recursively owned native relationships
- At an independently bounded descriptive subject or operand, retain known relational heads and recursive child operands before falling back to disconnected candidate spans. Use the existing native head contracts and nominal constructor. An unknown attachment marker or unclear controller is a source-owned local obligation, never a new material, spatial, ownership, or subtype assertion. Preserve its exact source surface. Do not weaken the surrounding relation to an unrelated bare head.
- A property word at the end of an unknown compound does not establish the modifier as its owner. Require independent owner evidence or retain the existing unresolved nominal. Keep explicit positive integral counts inside the native measured-group operand, not in the entity's name; do not create counted witnesses or current-state observations.
- Keep this recovery conceptual and non-executing. Do not reinterpret known individual references as generic concepts, cross quotation, disjunction, or other unsupported scope boundaries, or admit guessed attachments as independent learning facts. Retain complete preferred structures for query without upgrading their status. Bound recursion and report blocking exhaustion rather than replacing it with a guessed fact.
- M109 is a transitional repair in the existing active owned-operand recovery and matrix subject construction. It does not establish all possible attachment choices, automatic attachment revision or a general nominal identity index. The older fallback remains for cases not covered by the bounded recursive construction. Evaluate exact native ownership, source and scope separately from external mapped accuracy. See VALIDATION_M109.md.

### M110: activate source-owned nested concepts
- Index native reference occurrences, not asserted meanings. Use exact paths in immutable source roots and reuse the existing attention queue. Traverse native owned entity-valued roles, explicit restrictions and M109's locally owned unresolved attachments; do not treat a relational head, guessed nominal head, role requirement, bound witness, modal/conditional/alternative body, or counted group as an independently established referent.
- A definite or demonstrative preference drawn from a nested source remains revisable, with the source trace, occurrence path, alternatives and inherited reference dependencies. An independently explicit full nominal may supply new evidence without asserting its earlier uncertain attachments. Keep existing actual-reference resolution and source/admission boundaries. Do not promote the selected reference to an independent teaching observation. Validate the source address and current dependencies before exposing a preferred projection.
- Exact-label retrieval can resume older retained source identities outside the recent window; index retrieval is not an exhaustive type, pronoun or group resolution algorithm. Rebuild it through the existing prefix checkpoints on source replacement. Maintain bounded traversal and older-source retrieval; do not describe those bounds as a complete semantic work budget.
- Apply nominal settlement atomically to all source-identical copies within M109's explicitly owned attachment operands/candidates. This revises the named concept, not the attachment's truth or sense. A preferred reference wrapper must not block computation over its explicit, partially understood native frame; preserve the reference dependencies on all resulting projections and withdraw them when the reference becomes disputed. No naked location, model training from a guess, actual occurrence or live-world admission follows.
- M110 does not resolve general unknown existential domains, nested reference ranking, group identity, arbitrary attachment reconsideration, or persistent tentative knowledge. The 15 same-input developmental targets are separate from unchanged external scores. Prioritize upstream loss of native identities and ordinary clause structure in longer prose. See VALIDATION_M110.md.

### M111: one source-owned descriptive view for answering and operational learning
- Construction, answering and tentative action-model computation must use the same native positive occurrence addresses. A `concept_reference_open` wrapper is an identity preference, not a semantic force operator. Its contents may participate in the active hypothesis only while its source address, antecedent and inherited reference dependencies remain current. Never unwrap quoted, modal, conditional, alternative or unresolved contextual scope into independent claims or occurrences.
- Retain independently named conceptual identity evidence when a later explicit full label has an independently attested source occurrence. Do not make a new explicit classification hostage to the most recent uncertain anaphor of the same concept. Never authenticate the earlier anaphor with its own guessed relationships.
- Register source-owned unfamiliar interactions through the shared active descriptive view. Guard triggers, model sources and denials against reference invalidation; requeue affected action computations when guards change and do not expose stale results while pending. Preserve independent siblings even if another child is wrapped in an occurrence-free qualifier. Return exact native projection addresses and relevant model addresses for the new action projections, plus source dependencies and coverage. Existing synthesized/aggregate projections may only supply parent ownership; do not misrepresent these as precise descendant paths.
- A hypothesis used in answering or operational computation is not independent observational training evidence or an authenticated lexical definition. Keep the source-observation admission guard; no effects, no state history writes, no durable admission. The active view is still opt-in. M111 does not yet solve source-root loss under ambiguous predicate boundaries, group/quantifier domain construction, deeply nested clause loss, full retrospective reranking, or persistent learning. It is a shared lifecycle repair, not a general external-comprehension gain; do not add benchmark-specific language bindings to conceal those gaps. See VALIDATION_M111.md.

### M112: retain revisable native construction choices
- A fully supplied descriptive conceptual clause may retain distinct native open-action alternatives at exact source-owned paths without committing speculative trial worlds. Do not convert alternatives into an asserted logical disjunction, execute them, admit them as independent evidence, or infer category membership from an expected role. A tie can retain all alternatives without choosing one; bounded incomplete search is not proof of uniqueness.
- The existing attention queue ranks eligible alternatives using independently grounded participant evidence, and schedules affected choices before dependent action computations. The preferred branch, its native address and source dependencies must be consumed by the same active descriptive view, reference index, answering and action-model computation. Keep the source tree immutable. While a choice is dirty, suppress dependent stale projections. Later independent classification can revise a preferred branch; explicit full nominal labels must not depend circularly on the preference. Withdraw dependent reference and model results on invalidation, preserving independent evidence. The ranking heuristic is not calibrated probability or a guarantee of linguistic correctness; general rebinding is not yet implemented.
- Reuse existing qualitative-domain construction and native nominal-chart activation when their bounded scope and operand requirements are met. A preferred nominal matrix is not a new independent claim, witness, attachment fact, observed state or training observation. Keep unresolved modifiers and additional relationship candidates source-owned; do not project guessed attachments. Do not infer ungrounded heads merely to increase coverage. No scope leakage from quotes, denials, conditions or modal bodies.
- M112 is a bounded active-reader integration, not a general replacement for candidate search or a new grammar. Known-action alternatives, branch-local witnesses, scoped/nested ambiguity, arbitrary quantified domains, automatic re-binding and durable tentative learning remain incomplete. Distinguish authored diagnostic improvements and exposed external-development gains from generalization. Reuse frozen benchmarks; no vocabulary or seed changes to fit passages. See VALIDATION_M112.md.

### Shared native constituent lifecycle (M113)
- Bind reference uncertainty at the native construction point to the exact consumed occurrence, including shared controllers. Validate structural ownership against the immutable source tree; if a later transformation invalidates a path, conservatively keep the dependency open rather than lose it. Answering, conceptual retrieval and tentative operational acquisition must use that same guard, not whole-source validity. Preserve independent siblings and their evidence through challenge and restoration. Never infer reference ownership merely because two terms are equal.
- A continuing unresolved context is a source-identified native envelope. Join related meanings and apply operational descriptions within that same context, not across unrelated scopes or in unconditional facts. Keep attribution, disjunction, negation, modality and bound witnesses closed to positive projection. Preserve the existing scope and verification boundaries.
- Keep the already constructed matrix when an unresolved relative description has a provisional controller; retain the unresolved attachment at its source span. Use the existing native domain and supplemental identity constructors for bounded quantified descriptions, without creating witnesses or asserting an unresolved member ranking. A salient supplemental antecedent is a revisable preference, not established membership. Preserve positive contrast constituents and the actual connective.
- An undecoded intervening source is an unresolved interference dependency on observation windows, not confirmation and not a blanket reset. Known participant interference still closes affected windows. No predicted state may become teaching evidence. A complete prior observation window and an underdetermined association are distinct.
- Make retained native symbolic action roles and attested surface forms available to natural-language questions through the existing morphology relation, not a second lexical registry. Preserve strict exact native queries and reject ambiguous or exhausted question searches. In active descriptive candidate selection, retain a single already available transaction-free candidate when a competing search exhausts, explicitly marking incomplete exploration. Never weaken ambiguity, effects, strict query verification or admission constraints.
- A candidate nominal head may be queried in its explicit native hypothesis context; it is not a bare type or independent learning evidence. Independent supporting/negative evidence settles or withdraws the corresponding hypothesis. M113 does not implement fully general incremental parsing, generalized rebinding, all-branch proof ancestry, complete scoped simulation, resumable candidate search or durable tentative memory. Report structural retention separately from mapped comprehension and do not claim a blind external improvement from exposed controls.

### M114: Scope-owned evidence, not another knowledge store
- Use the exact native occurrence and context identity when matching or settling a partial operand. Scope-local signed classifications can refine and compose the same situation, but cannot settle another context or become unqualified assertions.
- A reference-independent preferred type relationship may guide a tentative operation match with its actual source trace. It cannot independently settle its own nominal head, authorize execution, or become training observation. Open direct denials naming a retained compound identity must block dependent speculative transfer even when the compound's head is not settled. Keep the unmodified denial source and the incomplete nominal obligation.
- Explicit category-first selection and ordinary member-first classification must use the same classifier. Preserve unknown rank, restrictions and annotations; do not turn the selector expression into an entity or learn a new synonym from it.
- Compare ordinary external prose and inspect all outputs, including scope and dependency status. A candidate returned by the active view is not proof of the author's intended meaning. Keep unresolved proof/answer/learning disagreements visible rather than scoring them as completed understanding.

## M115 ordinary reading requirement

Treat ordinary additional reading, not only hand-designed lessons, as a first-class experiment in experiential native comprehension. Distinguish source ingestion, retained knowledge, contextual retrieval, new relationship construction and correct answers. Include exposure-dose controls with disjoint target texts, record running words and meaningful retained relationships independently, and do not count answers already supported by exposure as new comprehension. Do not fix failures by adding benchmark vocabulary or bindings. Retain source identity, polarity, force and exact dependencies; narrative witnesses do not become global facts, and preferred descriptive evidence is not authenticated observation. Keep partially known concepts available to native attention without requiring global sentence certification, and make unresolved dependency revision and retrieval incremental before scaling to large real-text corpora. Report negatives and unmapped meaning alongside positive probes; never infer a human-equivalent experience budget from a small exposure run.


## M116 continuous ordinary-reading memory

- Raw native source roots and source evidence are immutable. Keep local uncertainty,
  force, exact addresses and provenance while retaining a usable partial. A source
  with an individual-bearing sibling may keep independent generic positive addresses
  through `portable_addresses`; this is an ownership restriction, not a closedness or
  sentence-certification gate. All consumers (projection, concept retrieval, reference
  validation and attention registration) must obey the same restriction. Never let
  archived whole-root gap graphs bypass it.
- Active partial identity attestation uses owned native occurrences and real source
  traces. Scoped or preferred gap content cannot become an unguarded lexical fallback.
  A new independent full-label classification may supply evidence about a named
  alternative without certifying that earlier alternative. End pronoun and descriptive
  salience at document boundaries; retain guarded exact-name retrieval.
- Later independent evidence must schedule the existing unresolved source addresses.
  Preserve signed unknown-action constraints. A direct pending nominal denial challenges
  its exact named identity in preferred answering as well as model matching; it never
  authenticates a guessed head. Preserve context for explicit delimited bodies with
  annotations or multiple subjects, and keep binders from creating named witnesses.
- Named reading caches are disposable, keyed by the exact raw-document prefix and
  portable knowledge basis. Revisions rebuild the changed suffix; earlier reader
  snapshots remain isolated. Persist raw sources in the journal, never cached truth.
  Frozen source records may be shared, but mutable decisions, queues and maps may not.
- Measure decoded/reused units and residual work independently of retained roots,
  selected answers and elapsed time. A no-op decode saving is not a general scaling
  result. Collection caps and cold-rebuild budgets remain explicit. Authentic short
  excerpts, authored mechanism controls and unseen evaluation are different evidence.
  Preserve source-disjoint controls, prior-support baselines, negative results and
  unmapped meanings; do not infer a required human-like reading dose from this corpus.

## M117 native composition and semantic convergence

- Project an unrestricted, positive source-owned universal classification through the existing preferred active view with its binder and exact occurrence provenance. Never promote an existential, restricted domain, conditional, denied or quoted classification to a bare class. A bound member is not an observed individual; projected classifications are not independent evidence or proof.
- Prefer generic identity for a bounded descriptive definite classification only when no established individual antecedent supplies the reference. Preserve uncertainty and original source. Do not add article-based synonyms, benchmark-specific entity labels or language-form facts.
- Activate usable local nominal heads, cardinal constraints and explicitly marked part operands before rejecting unresolved modifiers. Preserve unknown feature names, relation operands and bindings; a guessed compound head is not a taxonomy fact. A counted part need not become a witness or an asserted bare property.
- Explicit type domains and their named examples use the existing native classification relation. Do not equate arbitrary illustration with class membership, promote unknown ranks, infer an enclosing failed action, or escape scoped content. Keep unresolved attachments and full source roots.
- Treat M117 as bounded native integration, not general syntax acquisition or general external comprehension. Report the unchanged no-root failures and unmapped relationships, and keep active preferred answers distinct from independently verified proofs. Do not optimize solely for the mapped classification probes.

### Source-owned interaction cores (M118)

- Do not discard a native frame solely because an explicitly delimited attachment remains unresolved. Retain the original full predicate span, the compatible core and each unresolved attachment at its own native address. A candidate marked argument does not establish its native role; an unfamiliar passive retains a patient without inventing an agent, and a repeated time unit is not an action duration.
- A recovered known frame is usable only inside its exact unresolved interaction context (`described_part`); do not promote it to a naked generic assertion or an occurrence. Do not unwrap a majority, modal, denial, temporal envelope, or alternative to obtain an unqualified event. Preserve exhaustion and ambiguity rather than settling them by an invented identity. No seed additions or source-specific rewrites.
- Continue to distinguish retained trees and independently composable meanings from supported answers and physical consequence models. The M118 recovery path does not settle unknown action senses, quantified transformation roles, shared nominal heads, or general temporal/causal composition. The next implementation must reuse the existing addressed attention and native model lifecycle to settle and revise these local role hypotheses using independent evidence, rather than accumulating more raw wrappers or raising the exposure budget alone.


## M118 partial-use repair contract (5 December 2026)

This checkpoint extends the earlier retained-reading contracts above. Source-owned individuals/events are now retained in isolated reading Worlds, and a prose-unit budget is a resumable work allowance rather than a reason to reject an otherwise valid raw source.

- At least 50% independently prior-grounded native semantic obligations, with a partly grounded subject OR predicate in the relevant proposition and scope, is the evaluation premise. Useful partial answers do not require certification, a resolved unknown predicate or a unique whole-source interpretation. Quote/modal wrappers cannot manufacture the missing central anchor.
- Preserve intact signed/modal/quotation envelopes and compose children inside their owner. Select fixed roles through the owned description; never turn a quoted, denied or modal body into an unqualified fact or physical effect.
- Open action and property descriptions share participant-use and typed inquiry contracts. A participant binding is useful partial computation; echoing an opaque source is not meaning acquisition. Pending unread units are work, not evidence of missing vocabulary.
- Explicit conditional results distinguish source-bound participants, stable grounded kind constants and fresh indefinite participants by exact native operand ownership. A name match alone cannot identify two witnesses. Recursive consequence work uses the existing bounded queue and cycle guard; do not discard a queued continuation at an unrelated ancestry threshold.
- Named collections preserve completed prefix checkpoints and resume a partially decoded document with its own discourse. Changed raw sources invalidate the affected suffix. Queries report pending reconstruction and incomplete dependency coverage. An inquiry round must compute its answer, needs and work receipt from the same reading snapshot.
- Source episodes keep exact source-owned entity introductions, events and state history. Document decoding cannot silently borrow another document's individual or pronoun focus; generic knowledge remains reusable. Reading must not mutate the live Engine. Revision, withdrawal and restart retain these boundaries.
- Structural acquisition may use independent positive active premises with valid premise-relative derivations without requiring source certification. Learned candidates remain explicit, revisable hypotheses with example/type/target dependencies. They do not enter lexical forms or teach themselves, and scoped or disputed evidence must not be silently treated as positive teaching.
- Compute each retained interpretation in a separate coherent native fork with exact addressed assumptions. Do not union incompatible branches. Common support is relative to the explicitly completed retained frontier; incomplete global enumeration remains visible. Preserve unfinished branch refinement in the existing reader cache and invalidate it with its source view.
- Validate expected capabilities and directly affected ownership, force, dependency, lifecycle and cost boundaries. Preserve old tests as historical evidence, but do not impose obsolete assertions that reading episodes must be empty or bounded work must fail atomically. The release evidence names exclusions and frozen inputs. Bounded repairs do not establish arbitrary-prose reliability, unrestricted definition/syntax induction, cross-document entity resolution or exhaustive interpretation search.


## M118 bounded continuity repair contract

The current checkpoint is described in `README_CONTINUITY_REPAIRS.md`. Preserve the existing independent-prior-grounding contract: at least half of native semantic obligations, with partly grounded subject OR predicate in the relevant proposition/scope. Useful native/conditional partial answers do not wait for source certification or a unique lexical interpretation.

Keep quotation contents, interrupted source spans, condition-local participants and whole IF alternatives under their original owners. Interpretation traversal resumes from an exact native snapshot; do not replace continuation with a larger fixed branch cap. Native common bindings may aggregate actual undisputed branch answers only after the explicit retained frontier completes. Learned assumptions cannot establish native agreement.

Ordinary lexical definitions belong to their collection, raw source version and actual decoder-owned context. Recognized declarations must not self-decode into action episodes under an alias they teach. Contextual declarations cannot escape their owner. Discovery, owner acquisition, dependent replay and final native reconstruction remain bounded and expose pending work. Revision/withdrawal removes stale aliases before a source answer can reuse them.

Search scheduling may journal metadata while leaving live semantic state unchanged. Retain fair unresolved-need attempts and bounded approved deferred bodies; source correction or changed goal/approval context invalidates that progress. An explicitly retained document is authoritative over an older unadmitted copy with the same ID.

Structural hypotheses remain separate from learned lexical equivalence. Preserve enclosing force and exact parser assumptions; only compatible owned occurrences can join. Rehearsal continuation retains useful receipts without weakening native proof/dependency checks or silently exhausting later candidate combinations. Pure non-occurrence IF guard qualification can be viewed through an attributed projection; negation, modality, binders, extra qualifiers and actual occurrences remain opaque.

Use the frozen capability gate in `continuity_repairs_evidence/validation/manifest.json` and unchanged external controls when validating this checkpoint. Historical tests remain intact. Avoid reinstating old expectations of permanently exhausted search, discarded source episodes, or unchanged journal revision after intentionally persisted scheduling metadata. Tests must preserve source ownership, withdrawal, useful partial outcomes and live-world isolation rather than incidental diagnostics or fixed decoder event IDs.


## M118 learning progress repair contract (6 December 2026)

Start with `README_LEARNING_PROGRESS.md`. Preserve independently prior-grounded input eligibility and the same-proposition/scope subject-or-predicate condition. Do not equate exact canonical identity completion, source certification or successful retained-root queries with the whole input's partial comprehension.

Context-local lexical views belong to the original native owner source/version and root. Ordinary decoding supplies that owner before overlay application; a new opener cannot borrow the predecessor's lexicon. Conflicts and corrections revoke stale answers before bounded replay returns. Keep original definition IDs, scope-qualified use markers and chain dependencies. Reuse safe completed document prefixes without claiming a general operand-level replay scheduler.

Candidate discovery and compatible subset traversal resume against the exact native semantic snapshot. Independent source requirements, signed role evidence, non-overlapping occurrence ownership and complete force envelopes remain mandatory. Keep candidate/model/operand discovery, the existing 16-assumption native frontier and proof completion separate. Retain bounded useful receipts; no materialized power set, hypothetical source teaching or automatic sense admission. The expanded subset search can delay later parser batches; fair interleaving and native proof-context continuation remain explicit work.

Known methods may use an explicitly owned subject while the main predicate is unknown. Preserve the complete open matrix and its force; do not treat a passive patient as an actor or collapse competing postposed attachments. Query validation must carry enclosing typed binders while keeping unsupported genuinely free quantified selections blocked. Acquired noun morphology consults independent native kind evidence and keeps exact/ambiguous identities distinct; later evidence schedules only the existing guarded inflection lifecycle.

The companion `learning_progress_evidence/validation/manifest.json` freezes the selected outcome methods and project hashes. Preserve historical tests and seed/source/evaluator inputs. Re-run the unchanged external controls and the separately frozen input-conditioned panel; report exact negative results, development exposure and whole-input-unassessed cases. A small successful panel is not a universal 50%-grounding guarantee.

Generic exact counts can use the existing contradiction-aware same-owner count-bound computation without inventing individual witnesses. Preserve original counted identities, signed evidence and source scope. This does not broaden goal-relative sufficiency or subtype arithmetic. Completed candidate work remains reusable under a smaller later allowance; do not reinstate the obsolete expectation that such a no-work reuse must report exhaustion.


## M118 relational continuation contract (6 December 2026)

Start with `README_RELATIONAL_CONTINUATION.md`. Keep the independent prior-grounding threshold and same-scope partly grounded subject OR predicate. Unknown action senses and nominal modifiers remain usable owned obligations, not admission failures or permission to assert guessed relations.

An explicit unfamiliar passive owns its patient and complete marked operand. Preserve progressive, copular, past, negative, modal and quotation boundaries. Conditional reuse must account for every explicit competing referent; an attachment is not an actor, and dropping it cannot make a pronoun unambiguous. Preserve exact conditional operand receipts and every original interaction guard.

Valid pending nominal comparison may ignore source offsets only inside guarded model matching. It must retain exact whole identity, surface, candidate head, expected category and conceptual status, reject malformed shapes, and never infer subtype evidence from pending metadata. Keep global source trees/equality and all provenance unchanged.

A context opener's original ordinary native owner may be retained separately as `context_owner` while a local lesson improves its content. Validate that owner before applying the overlay. Corrected, withdrawn or conflicting lessons revoke stale opener support before a bounded return. Count ordinary opener preflights separately from logical source work.

Interleave parser assignments and acquired rehearsals fairly without raising World, query, discovery or proof bounds. Park compact exact-snapshot cursors, not Worlds; retain useful receipts and expose deterministic replay cost after eviction. Do not confuse completed parser enumeration, completed acquired subsets, or exhausted native proof work. Hypotheses remain source-bound and cannot teach themselves.

Use the new selected gate and original unchanged external panel described in this checkpoint. Preserve historical tests; add only concrete outcome/lifecycle and discovered-boundary controls. Disclose reconstruction and unrecovered historical evidence instead of claiming an unperformed rerun. The self-contained archive and patch must reproduce the frozen delivered project exactly.

## Task-neutral nucleus and trainable skills

The bounded implementation and evidence are documented in
`README_NATIVE_GOAL_CONTINUITY.md`.

Prioritize reusable foundations for learning and carrying out new tasks. Tutoring,
customer support workflows, curriculum progression and handoff policies belong in
skills/application layers. Do not hardcode those interactions into the nucleus to
make a product demonstration pass. The nucleus supplies owned meanings, questions,
requests, typed computation, dependency tracking, clarification and correction.

Construction, role selection, inquiry and conditional learning must agree on the
types of owned operands. A numeric argument is a typed value, never an invented
entity or metadata; a controller still needs its appropriate participant type.
Unknown dimensional meaning stays local and cannot authenticate a rate or effect.
Keep the legacy observational/execution contract distinct from hypothetical use.

A useful partial and its prior-grounding qualification do not imply that all
inquiry about the current goal should stop. Retain the partial while exposing
explicitly related open dependencies at their native occurrence addresses. Do not
replace this distinction with whole-source completeness or blanket relevance for
every unknown sibling. Answering, dialogue and approved evidence seeking must
consult the same dependency receipt.

Pure computation goals reuse the native typed expression algebra and exact kernel.
They must not admit source-authored answers as computations, write state, execute
external effects or count as facts learned from a document. Language mappings for
new operations remain explicit, reviewable and retractable; no sample-specific
operator aliases or hidden seed expansion.

An existing language form must not become permanently unteachable solely because
it has a default meaning. Explicit source-local definitions can establish their
own reading view with exact source/context dependencies. Preserve the original
native contracts and defaults outside that view, ambiguity between competing
current declarations, denial, withdrawal and cold reconstruction. Do not globally
overwrite a familiar word or infer an alternative solely from role compatibility.

## Audit and recover native capabilities before extending the nucleus

Before declaring a capability absent, locate its existing representation, evaluator,
learning path and historical tests, run those tests on the current and original
release, and trace ordinary input to the actual native consumer. In particular,
M32/M35 numerical induction, M103/M104 observational forecasts, M106 branch
computation and M107 anticipation already exist. Do not create a parallel
numeric effect learner to compensate for failed activation. Independent model
role parameters may share a category without sharing identity; preserve real
co-reference constraints in the shared structural matcher.

An explicitly descriptive context can retain useful positive type and role
information. Access it through the existing owned scoped projection and proof
path, return any contextual result separately from the unanswered literal goal,
and preserve the exact context and bindings. Do not unconditionally export
negated, modal, quoted, hypothetical or restricted facts; do not count scoped
partial receipts as fully resolved unqualified targets. Keep cardinal bound
selection separate. Verify correction, withdrawal, restart and same-scope
opposition. A direct-query miss that an ordinary generated clarification resolves
is not an unavoidable MVP comprehension failure. Freeze evaluation inputs and
report grounding eligibility independently of success.

### Native relational prerequisite activation

A useful preferred classification or a generally grounded operand does not
necessarily satisfy a specific native relational type contract. Do not suppress
a current exact goal-dependent inquiry on that basis. Reuse the existing
three-valued relation report, exact owned operand path and current candidate
registration when selecting a missing prerequisite. Candidate relevance is
not confirmation of the candidate; no proposed relation or preferred type
may be admitted merely to close the goal. Preserve independently usable
partial consequences, and keep explicit unresolved goal dependencies ahead
of unrelated unknown vocabulary.

### Guarded relationship and exact compound access

Expose existing current, singly guarded native relation projections as separate
partial consequences of matching closed goals. Keep the exact source occurrence,
proof and hypothesis envelope; never admit its proposed relation or type as an
unconditional fact. Ask about the exact interpretation using that proof's owned
address. Competing branches and nested scopes must retain their complete guards;
this bounded access path does not resolve them. A question's duplicated whole
nominal label and pending operand can expose the existing whole-label contextual
classification as a separate partial, not erase its unresolved modifier or
weaken a genuine conjunction. Same-context opposing nominal pairs must block that
partial despite differing source offsets. Independent contexts must not merge.

### Owned property names and grammatical number

Keep an exact measured-property name accessible separately from its unresolved
restriction, using the native measurement frame, property-dimension evidence
and source ownership. Do not erase the restriction, generalize the name to its
head, or treat an opposing ambiguous same-surface parse as positive evidence.
Reuse M84's bounded grammatical number evidence in the active preferred view
only with independently owned plural agreement or reciprocal evidence. Retain
the raw nominal, both source dependencies and the open identity hypothesis;
never turn that preferred projection into an independent lexical definition,
count, or verified fact. Conflicting labels, scope, denial, and withdrawal must
block or revoke dependent use. Keep independently taught exact inflections
separate from provisional grammatical interpretations.

### Contextual prevalence and explicit category examples

Reuse native example-frequency and classification-example contracts, rather
than guessing that every modifier is intersective or every analogy shares a
category. Explicitly owned example annotations may license the bounded
positive kind classification, but plain resemblance, modality, scope and
negative matrices do not. A contextual prevalence refinement stays inside
its exact context opener and carries the original occurrence and unresolved
qualifier. Do not flatten a subject-matter context to improve a benchmark;
separately establish whether a context is restrictive before discharge.

### Contextual corroboration of an open nominal

An explicit whole-label classification and its existing open nominal-head
hypothesis can be contextually preferred, without closing the hypothesis,
when a separately owned native property-role description agrees with
independently established earlier examples of that head. This bounded
preference requires distinct example owners and property dimensions, retains
all dependencies and the complete unresolved nominal, and is not a learned
implication from an operation to a category. One example, operation alone,
uncertain scope, negative evidence, and blocked modifiers are not sufficient.
Do not install independent taxonomy edges or certified facts from this
heuristic; keep the preference revisable and do not treat the example count
as a calibrated probability. Test transfer and absence of corroboration as
well as the exposed external target.

For contextual corroboration, a retained earlier reading root is not by itself
circular or speculative evidence. Check the exact literal assertion, native
source address, non-occurring scope, preceding step, absence of unresolved
identity guards and its premise dependencies. Do not use a projected preferred
classification as an independent example. Revalidated portable knowledge may
supply independently owned category evidence through its original raw-source
receipt; do not import arbitrary live assertions, situated events, or other
reading collections. Contextual preference remains revisable, not certified.

For source-owned relational connector learning, reuse the existing lexical
record, native relation constructor, replay and exact attachment ownership.
Do not turn an ordinary definition into a global seed edit, infer a relation
from the shape of an unknown connector, or allow a scoped relation alias to
escape its owner. An explicit known relation at a participant boundary can
exclude an unattested fabricated nominal in question inversion; preserve a
real competing label if independently attested. Report guarded consequences
and actual ordinary clarification separately from unchanged literal panel
results. The spatial connector compiler is bounded to single-word direct
bindings; its existence is not proof of general relation induction.

## Required conversational delivery and isolation gate

Every subsequent runnable milestone must preserve the optional local web chat
(`python -m cemm_grounded.webchat`) and its attributed native journal, actual
native question/answer, teaching, clarification, correction, retraction,
restart, and source receipt inspection. The conversational skill is an adapter,
not a second reasoner. Do not hardcode factual sample answers or import a chat
archive wholesale over newer reasoning paths. Runtime identity, installed
capabilities and social conventions are explicitly labeled skill behavior.

Before optimizing another exposed sentence, compare the same frozen targets
with direct native questions, current guarded partials, independently supplied
type evidence and diagnostic correct native construction. Never count an oracle
AST, supplied type lesson, guarded possibility, or changed input as a new
unassisted frozen-panel success. Do not conflate incomplete literal proof with
absence of usable meaning. When a current native conditional proof is useful,
render its guard and preserve its original native status; use its current
source owner to ask a goal-local question. Preserve competing scopes and
hypotheses. Do not automatically discharge an unresolved descriptive context,
including by importing a clarification reply as unqualified evidence. Scope
closure and independent conversational assertions require explicit evidence.
Keep pending dependencies of supported as well as unknown answers available to
inquiry. Rerun focused chat and native lifecycle tests and the frozen panel;
report unsupported forms, remaining blockers, resource bounds and any
incomplete tests honestly.

## Guarded relation prerequisites and category reply identity

For a source-owned guarded native relation, expose compatible descriptive
projections only within the same branch and original guard. Role selection and
numeric range description do not promote the hypothesis, discharge uncertainty,
or authorize exact arithmetic. Traverse the existing recursive result and
member contracts for missing type evidence: report the smallest addressed leaf
and its inherited required category, rather than an aggregate collection or a
generic entity obligation. A selected category clarification may name the exact
retained kind in an ordinary positive classification; do not reconstruct that
label into a different nominal or introduce a named individual. Preserve normal
resolution for independent text, ambiguous names and nonasserting scope. Closing
a type prerequisite must not automatically close an attachment ambiguity.

## Attachment reconstruction and closed conditional questions

Use the same native attachment constructor for initial decoding and later
attention. A nominal head licenses its contract; the matrix bearer owns the
actual participant. Reconstruct against the refined owned operand and the
original lexical scope, without mutating the source guard. Reconsider dependent
parent relations when a child settlement changes; track its current evidence.
Compatible and fully grounded role contracts are not necessarily confirmed
attachments. Evidence withdrawal must reverse the resulting interpretation
changes. Expose a uniquely retained guarded numeric interval for an exact
owner/property question only, never as an exact scalar or arithmetic input.
An empty binding list on a closed question is not absence of conditional proof.
Render a current goal-matching native conditional proof with its unresolved
participant, retaining native status and clarification; do not select an
unverified controller merely because its answer is conversationally useful.

### Standard visual diagnosis for CEMM

Begin comprehension investigations with an unchanged-source visual trace.
Follow the U9 reference workflow in ../CEMM_U9/DEBUGGING.md and TRACES.html.
For other runtimes trace their actual native objects and dependencies.
Show source ownership, atomic representation, competing role bindings,
observed versus required meaning, first divergent code location, alternative
ranks and answer support. Separate measured evidence from analyst hypotheses.
Test withdrawal and prior-cut restoration, then replay the unchanged case after
any repair. Preserve unresolved, contradicted, disputed and pending states.
Keep edited controls separate from independent external evaluation.

### N19.8 reading and failure records

Keep one active source journal for reading, role hypotheses, signed relationships,
state, learning and revision. An unclaimed object has provisional identity.
Within a session, continue a compatible referent unless the source distinguishes
it. Across sessions retain competing identities and their ownership evidence.

An ordinary child-like mistake is excusable as an experiential gap when further
reading or autonomous learning can correct it. Record the initial error and
the evidence that changed it. Separate demonstrated recovery from an unsupported
hope of recovery. A missing representational or revision mechanism is an
engineering gap. No guess can serve as its own independent teaching example.

Every failure report and diagnostic trace must include the affected nucleus
components, source ownership, revision, native addresses, alternatives, ranks
and unresolved dependencies when available. Pair the measured gap with a
commented snapshot of the actual relevant functions, including module, source
line range and hash. Distinguish the first observed divergence from a proposed
cause. Omit private frame locals and unrelated source text. Verify revision,
withdrawal and historical cuts on the unchanged passage.
