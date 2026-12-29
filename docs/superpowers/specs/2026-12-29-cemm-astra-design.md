# CEMM-Astra design

Date: 2026-12-29
Status: approved design; implementation plan pending
Related: `docs/superpowers/specs/2026-12-29-cemm-neon-design.md` (independent
comparator, not a dependency)

## Purpose

CEMM-Astra is a new nucleus built around one bidirectional constructional
meaning graph. A construction links a form pattern to a typed schema, so
interpretation and realization are opposite observations over the same
relation. Schemas carry roles, guards, scope, force, aspect, and optional
effects. Reading, question answering, summarization, planning, execution, and
explanation all operate over that graph.

Astra is intentionally separate from `cemm_neon`, `cemm_sapiens`, and
`cemm_core`. It has its own package, algebra, solver, evidence ledger, learning
loop, tests, and specification. It may learn from their findings, but it does
not import them, inherit their data model, share mutable state, or depend on
their internals. Neon is a peer implementation that can later be compared
through external scenarios.

The central bet is not "a parser plus a grounding store." It is that grounded
composition, structural learning, and execution are views over one owned
semantic structure:

```text
source form <-> construction/schema <-> contextual meaning <-> situation
              one graph, one ledger, one solver, one learning loop
```

## Goals

- Make partial, revisable meaning available before any whole-unit
  certification. Unknown local material stays attached to the smallest
  affected dependency.
- Unify lexical, morphological, constructional, aspectual, referential, and
  discourse meaning in one typed representation.
- Make interpretation, realization, satisfaction, execution, and explanation
  share one constraint solver, with different variables observed and queried.
- Learn continuously from independent evidence, including structural
  hypotheses, while keeping self-generated interpretations out of their own
  teaching evidence.
- Preserve source ownership, exact dependency revision, and reversible
  contributions so withdrawal restores prior knowledge.
- Provide a path to ordinary reading, grounded question answering, and
  faithful summarization without building separate benchmark-specific
  pipelines.

The first executable proof is deliberately much smaller than these goals; its
scope is defined below.

## Core invariants

1. **Meaning is structured and persistent before it is certified.** A partial
   construction instance with explicit holes and unresolved bindings is useful
   native meaning. It is not discarded because a sibling or enclosing unit is
   unresolved.
2. **One authority for meaning.** Mechanisms propose constraints, factor
   values, or constructions; they do not write answers, facts, identities, or
   effects into private stores. Committed state changes go through the graph's
   single transaction boundary.
3. **Every meaning is contextual and owned.** Assertions, interpretations,
   schemas, and proposals carry exact occurrence addresses, source revision,
   scope, force, and dependency records. Source-reported content is not
   automatically live-world fact.
4. **Hard boundaries never become soft preferences.** Scope, force, explicit
   type incompatibility, chronology, authorization, identity within a chosen
   branch, and proof/effect preconditions cannot be outweighed by descriptive
   evidence or a numerical score.
5. **Bidirectionality is observed-variable symmetry.** Interpret, realize,
   satisfy, execute, and invert all solve constraints over the same native
   graph. They differ in which variables are observed, which are queried, and
   whether an actual-world commit is permitted.
6. **No language-surface semantics in code.** Surface forms, ordering,
   morphology, and lexical mappings belong to construction data loaded into
   memory. Executable code may inspect only native structure and declared
   cues. Swapping the language data must change behavior without code changes.
7. **Only independent observation licenses learning.** A model's preferred
   interpretation, proposed form, or predicted outcome is never evidence for
   itself. Learning records identify the independent evidence used and the
   target view that was excluded.
8. **Uncertainty is explicit and local.** Missing evidence is not
   contradiction. A proper referent with no possible owner remains blocked;
   an unknown common modifier or role filler degrades locally. Incomplete
   search reports incomplete exploration rather than manufacturing certainty.
9. **Everything materialized is reversible.** Statistical facets, indexes,
   similarity spaces, and caches are disposable projections derived from the
   ledger. Every projection can be rebuilt, and withdrawal restores the exact
   prior state.

## Package and module boundaries

Astra is a top-level `cemm_astra` package with `checks/test_astra_*.py` tests.
It depends only on the Python standard library for its initial implementation.
Its modules depend downward; no lower layer imports a higher layer, and no
module imports another CEMM package.

| Module | Responsibility | Depends on |
|---|---|---|
| `source.py` | Source identifiers, revisions, occurrence addresses, evidence records, independence families, and provenance closure | — |
| `algebra.py` | Immutable native terms, typed roles, contexts, force, constructions, schemas, eventuality/aspect structure, guards, effects, and holes | `source` |
| `graph.py` | The single graph/journal and transaction boundary; active terms and constructions; retrieval by owned path; revision and withdrawal; rebuildable projection registry and dependency index | `source`, `algebra` |
| `solve.py` | Constraint and factor classes, declared domains, query definitions, bounded solver, query-scoped support, coverage, work accounting, and certification receipts | `algebra` |
| `engine.py` | Construction activation and composition for interpretation and realization; construction-generated constraints; retained partial interpretations and alternatives | `graph`, `solve` |
| `situation.py` | Actual and hypothetical situation views, satisfaction, declarative effect semantics, authorization, atomic execution, outcome observation, inversion, and explanation | `graph`, `solve` |
| `learning.py` | Evidence-eligibility checks, independent observation comparison, solver-computed responsibility attribution, parameter updates, structural proposals, similarity proposals, and projection rebuilders | `graph`, `solve` |
| `facade.py` | Small public API for ingest, interpret, realize, query, execute, invert, learn, clarify, and withdraw | all inward modules |

`engine` and `situation` both use method-specific factor-generation contracts
owned by their modules, but all resulting constraints enter the same solver
and graph. There is no separate parser, lexicon, grammar, question compiler,
aspect engine, summarizer, or grounding store.

## Native semantic model

### Terms, roles, contexts, and authority

The graph contains immutable typed terms and typed edges between them. The
minimum term families are:

- **kind**: a concept, category, predicate, relation, or schema kind;
- **individual**: a situation-scoped entity, witness, or referent;
- **value**: a typed scalar, quantity, interval, or structured literal;
- **eventuality**: a state, event, process, or habit with structured temporal
  and participant content;
- **proposition**: a contextualized schema instance or relation;
- **schema** and **construction**: learnable semantic/formatter structures;
- **context**: a scope frame carrying force, polarity, modality, attribution,
  hypothetical status, and authority.

Eventualities and propositions are not bare links. An assertion owns a head
schema, typed role edges, a context, a force, and provenance. Role edges are
addressed by owner and role occurrence so repeated roles and nested operands
never collide. A hole or query variable is distinct from every referent and
never becomes a witness.

Every assertion belongs to a context. Contexts form a tree or DAG of typed
frames such as quoted, denied, conditional, modal, attributed, hypothetical, or
actual. The actual-world root accepts only independently admitted facts or
committed effects. A declarative sentence read from a source is retained under
that source's attributed context; it is source-relative content, not by itself
an admitted live-world fact. Questions, requests, definitions, and commands are
represented by their own force rather than flattened into declarative content.

### Constructions and schemas

A **construction** is the single reusable unit for lexical, morphological,
syntactic, discourse, and task-pattern meaning. It contains:

- a structured **form pattern** over ordered or graph-positioned slots, with
  declared cues and constraints;
- a **schema pattern** over typed roles, holes, guards, force/scope
  requirements, eventuality/aspect structure, and an optional effect;
- an explicit correspondence between form slots and schema roles or holes;
- provenance, scope, and source-owner dependencies.

Arity-one constructions cover lexical and morphemic meaning. Larger arities
cover morphology, phrases, argument structure, question forms, definitions,
discourse relations, and summary constraints. A fixed phrase and a
compositional analysis may compete for the same span; both remain available.
Interpretation runs the correspondence from form slots to schema roles.
Realization runs the same correspondence from a schema or partial schema to
candidate form structures. Realization never executes an effect or admits a
fact.

A **schema** is a typed pattern, not a function. Its holes have explicit type,
cardinality, identity, and context constraints. Its guards are declarative
requirements. Its effect, when present, is a declarative transition over
native terms and state, referenced through a registered native operation
contract. Source text or learned data may define new relations and
constructions, but it cannot inject arbitrary executable code or create a new
effect capability. Authorization requirements belong to the operation
contract and cannot be erased by realization or interpretation.

Partially instantiated constructions and schemas are first-class. They preserve
unresolved slots, remaining obligations, source spans, and alternatives.
Instantiation never fills a missing participant with an invented witness.

### Eventuality, aspect, and effects

Aspect is structured eventuality meaning, not a label attached after decoding.
An eventuality schema records its stages and endpoints, reference interval,
bounded or unbounded structure, repeatability or habituality where relevant,
participant roles across stages, and an optional result state or participant
change. The same structure supports interpretation of temporal marking,
realization of temporal forms, satisfaction of an event description, and
execution of an effect.

Surface markers, tense forms, and morphology map to this structure through
constructions. Statistically learned aspect labels may appear as projections
over construction evidence, but they do not replace the eventuality schema.
Likewise, categories and parts of speech are learned kind structures and
constraints, not hidden string lists in code.

### Partial meaning, identity, and alternatives

Every interpreted term has an owner path in a source occurrence and an exact
address. Competing interpretations are separate branches with their own
bindings and dependencies. They are never merged into an unqualified
disjunction or unioned into one preferred situation. A preference is a derived
ranking on a view, not an assertion and not a proof.

Repeated compatible descriptions within one source session may establish a
provisional shared identity; across sessions or sources identities remain
distinct hypotheses until evidence connects them. Ownership and custody are
relations with evidence, never assumptions derived from a role expectation. A
schema's expected participant type is a requirement, not evidence that the
filler has that type.

## One graph, one ledger, and projections

The graph's append-only journal records observations, evidence, transactions,
interpretations, structural proposals, learning receipts, and actual state
commits. The active graph is the current materialized view at a single
monotonic revision. All mutations, including learning and projection updates,
occur in one transaction and either all take effect or none do.

Projections include construction and slot evidence summaries, category/sense
and relational-signature statistics, aspect/force/morphology statistics,
similarity indexes, and retrieval indexes. They are keyed by evidence and
source contribution identifiers and are always rebuildable from the ledger.
They are never independent sources of truth. A withdrawal removes the source's
contributions, dependent factors and interpretations, derived preferences, and
proposal records, while preserving independent siblings. Revision invalidation
follows exact dependency edges; it does not match surface strings or clear
unrelated knowledge.

A source revision has a stable source identity plus content revision. New
source content receives new addresses; prior source records remain immutable.
Caching across revisions is allowed only when keyed by exact unchanged source
content and exact semantic inputs, and must still honor all dependency guards.
Actual effects are committed internally in the same transaction discipline.
External effects, when added later, require a separate prepared/committed
adapter receipt and authorization check; internal atomicity must not be
reported as rollback of an external world.

## Bidirectional operations

All five operations use the same graph and solver. The direction is defined by
what is observed, what is queried, and whether a commit boundary is crossed.

| Operation | Observed | Queried | Output boundary |
|---|---|---|---|
| Interpret (F -> M) | Source form structure and context | Construction, schema, role bindings, scope, aspect, and unresolved obligations | Retained source-owned interpretation; never automatic admission |
| Realize (M -> F) | Schema instance, bindings, constraints, and target context | Form pattern, slot order, cues, and morphology | Candidate form structures with provenance; no effect |
| Satisfy/evaluate (M <-> situation) | Meaning under a branch and a situation view | Consistency, truth relative to admitted premises, role suitability, coverage | Conditional proof, contradiction, or partial report |
| Execute (meaning -> world) | Certified action schema and actual state | Guards, participant binding, authorization, and resulting transition | Only a certified transaction may atomically commit an actual state change |
| Invert/explain (world -> meaning) | Observed outcome, state transition, or independent report | Schema, parameter bindings, preconditions, and alternatives | Explanation or hypothesis with exact preconditions and evidence; not proof of a unique cause |

Questions are a combination of these operations: a question construction
interprets a form into a goal schema with query forces; evaluation solves that
query against the appropriate owned context; realization can generate an
answer or a clarification question from unresolved obligations. Summaries are
constrained realization over a selected, source-owned meaning subgraph. They
retain attribution, force, uncertainty, and proof links rather than becoming a
new free-standing factual store.

## Constraints, solving, and certification

Constraints are emitted over declared native domains. The solver receives an
explicit query scope: observed variables, queried variables, required
obligations, and the context/branch set. It decomposes the constraint graph
where possible, solves exactly within bounded work where complete, and
otherwise explores a bounded frontier and reports incomplete exploration. One
shared work budget covers all components and refinement steps in the call.

Constraint classes have different logical force:

| Class | Examples | Behavior |
|---|---|---|
| Hard kernel | Scope/force/polarity, explicit type incompatibility, branch identity constraints, chronology, authorization, proof integrity, effect preconditions | Cannot be relaxed or outweighed; unknown is an open obligation, not a violation |
| Structural | Construction, schema, operator, attachment, or sense selection | Alternatives are retained; relaxation requires an explicitly taught or learned compatible structure |
| Referential | Role fillers, anaphora, co-reference, and participant identity hypotheses | Soft with explicit candidate domains; unresolved common fillers become holes, while an unresolvable proper referent has an empty domain and is blocked |
| Descriptive | Modifiers, qualities, selectional preferences, and graded compatibility | Three-valued evidence: satisfied, contradicted, or unknown; unknown stays local and contradicted is not counted as support |
| Grounding/statistical | Learned construction compatibility, frequency, and similarity proposals | Ranking only; may propose candidates and never satisfy a hard requirement or certify an answer |

Ranking compares semantic classes before numerical scores: hard validity,
absence of contradiction and surprising conflicts, satisfied obligations,
unresolved obligations, and only then learned compatibility. Soft evidence
cannot compensate for a hard violation, and no tuned penalty constant is
inserted to hide a missing dependency. Numerical model masses, where a complete
finite model is available, are relative rankings over retained assumptions; they
are not automatically calibrated probabilities of truth.

Query support is query-scoped. Status for a variable or obligation is computed
from complete support when the relevant search is complete, or from an explicit
proof/obligation check where symbolic derivation applies. Top-k models are for
display only and can never establish agreement or support. A varying nuisance
variable does not prevent support for an unrelated queried variable. Finite
default weights do not add values to a domain; every domain is explicit.

Result statuses are separate from preferred values: satisfied, contradicted,
open/partial, unresolved, and incomplete exploration. A preferred hypothesis may
be returned alongside alternatives and work receipts. Certification is a
separate check against required query obligations, source authority, scope,
and completeness. A source-relative verified answer is still distinct from
admission into actual-world knowledge. A successful solve is still distinct
from authorization to commit an actual effect.

## Grounding and learning

Grounding is continuous at the smallest owned construction, slot, and
dependency. Source use, explicit teaching, clarification, independent
demonstration, and observed outcomes all enter the same ledger. Evidence can
be linguistic, structural, or situated; grounding is not reduced to vector
similarity. Statistical grounding projections summarize evidence for
construction/schema choices, categorizations, senses, signatures, aspect,
force, and morphology, but the structured constructions and schemas remain
authoritative.

The learning loop has a fixed contract:

1. **Predict or interpret without training.** A query produces a prior view,
   candidate interpretation, realization, or predicted outcome. This view is
   recorded only as inference, never as a teaching observation.
2. **Record independent evidence.** A new observation, explicit definition,
   clarification, correction, demonstration, or outcome receives its own
   source address, evidence ID, and independence family.
3. **Check eligibility.** The learner verifies that the evidence is an
   observation rather than a model output, that target and evidence are not
   in the same self-licensing dependency path, and that the target view did
   not generate the evidence used to judge it.
4. **Attribute responsibility through the solver.** Responsibilities for latent
   choices are computed by the solver conditional on the independent evidence
   and the excluded target path. Callers do not supply arbitrary posterior
   responsibilities as teaching data.
5. **Propose local updates.** The result is a receipt containing prior view,
   independent observation, posterior proposal, affected exact paths, and
   contribution by evidence/source. Semantic, structural, and statistical
   changes are distinguishable.
6. **Commit under the evidence policy.** Supported local parameter updates may
   commit within their exact dependencies. Structural generalizations and
   ambiguous changes remain tentative or require independent confirmation or
   explicit clarification before promotion. Withdrawal reverses the recorded
   contribution exactly.

Evidence from one independence family is not multiplied into repeated
independent votes. Multiple constraints produced by one observation are
combined as one evidence contribution or evaluated jointly. Reliability is
provenance metadata and may weight a soft evidence family only where its
meaning is declared; it never relaxes a hard constraint and is not silently
converted into probability. Reliability metadata without a declared use has no
effect.

Statistical similarity and frequency may propose a construction or schema for
a previously unseen form using the current occurrence's context, partial
structure, and learned morphological/construction features. Similarity is
source-owned, reversible, and proposal-only. It does not create a fact,
participant, or learned definition by itself.

### Structural induction and identifiability

Structural learning handles residual coverage failures, contradictions,
unresolved slots, and unexpected independent outcomes by aligning independently
observed fragments and proposing new structure: a sense, fixed phrase,
construction pattern, role or alternation, kind, or aspect/effect template.
Alignment and anti-unification produce explicit patterns with holes and exact
example dependencies; they do not rewrite the source graph.

A structure may be proposed from one independently grounded episode when its
constituents have independent support, but that proposal remains a hypothesis
tied to those examples. It may participate in hypothetical interpretation. It
does not authenticate itself, does not become an admitted construction merely
because it explains its own examples, and does not overwrite an existing sense.
Promotion or durable reuse requires independent confirmation such as a held-out
outcome, an explicit lesson, or a valid clarification answer. If several
structures explain the evidence equally and no independent evidence separates
them, all remain visible as unresolved alternatives. The system may realize a
discriminating clarification question from the learned form and schema
machinery; asking the question is not evidence, and the answer is admitted only
when it arrives as an independent observation.

Definitions and corrections are source- and context-scoped constructions or
facts. They do not mutate a global seed or overwrite familiar meanings outside
their owner. Conflicting active definitions remain alternatives until evidence
resolves them. A declaration cannot decode itself into an execution or use its
own generated reading as confirmation.

## Situation, scope, and effect safety

The graph contains an actual situation branch and any number of hypothetical,
source-attributed, conditional, denied, quoted, or planning branches. Branch
creation is explicit, and branches never leak bindings or assertions into one
another. A forecast, question, definition body, conditional consequence, or
quoted statement is not unwrapped into an actual occurrence or effect.

An effect operation requires a registered native operation contract, complete
participant binding, hard guard satisfaction, authorization in the actual
context, and a solver receipt establishing the required obligations. If any
precondition is unknown or contradicted, the action remains a plan or refusal;
it is not partially executed. On success, the state transition and its
execution receipt commit atomically. Outcome observation is independent
evidence and can later teach parameters or support an explanation, but it does
not rewrite the original forecast or authorization record.

Inversion from an observed outcome produces schema/parameter hypotheses with
their preconditions and competing explanations. It cannot assert a unique
cause merely because one model ranks highest.

## Path to reading, questions, and summaries

Ordinary reading constructs source-owned partial meanings as new units arrive.
It does not wait for sentence-wide certification: an unresolved modifier or
role leaves that dependency open while independent operands remain available
for later composition, reference, and learning. Revision and withdrawal reuse
only exact valid dependencies and invalidate the affected suffix or dependency
closure.

Questions are constructed tasks over these meanings. Answering returns the
grounded answer with its scope and evidence, or a partial/hypothesis result with
explicit unresolved obligations. Missing prerequisite knowledge can become a
clarification question generated through construction realization; the pending
question is not counted as success until an independent answer permits useful
computation.

Summarization is not a separate generative subsystem. A summary schema selects
and relates source-owned propositions, participants, and discourse structure
under explicit compression and salience constraints, then realization produces
form. Every retained summary proposition preserves source attribution, scope,
and uncertainty; unsupported additions, scope-flattened denials, and invented
relations are failures, not style. Coverage, compression, and faithfulness are
measured separately from open-ended prose quality.

The architecture therefore addresses comprehension and summarization by
strengthening the same owned meaning and construction path, not by adding
SQuAD or summary-specific answer rules.

## First executable proof

The first implementation slice proves the contracts above on a custom language
and an internal toy situation. It does not begin with English vocabulary or
SQuAD evaluation. Language data supplies forms, slot patterns, and
constructions through the same public data path a later language uses; code
contains no checks on those surface strings.

The proof includes:

- an isolated `cemm_astra` package and an import-boundary test;
- one typed graph and ledger with exact addresses, contexts, evidence
  families, revisions, and rebuildable projections;
- a shared constraint solver with hard/structural/referential/descriptive
  classes, query-scoped support, explicit domains, a shared work budget, and
  honest incomplete results;
- a small custom language with a lexical construction, one argument-structure
  construction, one question construction, and a bounded event schema with
  structured aspect, pre-state, result state, and one internal effect;
- interpretation, realization, satisfaction, atomic execution, outcome
  observation, and inversion/explanation over that schema;
- independent-evidence learning of one local statistical grounding update and
  one reversible contribution, plus refusal of a self-generated interpretation
  supplied as teaching evidence;
- competing interpretations, a local unknown dependency that leaves
  independent meaning usable, a hard-blocked unresolved proper referent, and
  exact withdrawal restoring the prior view.

The slice does not include open-ended structural induction, broad grammar,
quantifier scope, multi-document identity resolution, real external effects,
persistent storage, large-scale approximation, English seeding, or benchmark
claims. The structural-induction and similarity contracts remain required
architecture; their first complete implementation follows after the core
evidence/solver/graph contracts are proven by this slice.

### Acceptance controls

The first slice is accepted only if all of the following hold:

- A second language dataset with different surface forms, order, and
  morphology but the same native schemas produces the same normalized native
  results with no code change.
- Omitted low-weight alternatives are never hidden by top-k truncation, and
  query status is unaffected by unrelated nuisance variables.
- Finite default values cannot invent domain elements; budget exhaustion and
  incomplete search remain visible and never certify.
- Repeated factors from one evidence family do not count as independent votes;
  rows from a source can be withdrawn exactly, with projections rebuilt and
  compared to the ledger-derived result.
- An interpretation produced by the solver is rejected as evidence for its own
  semantic update; an independent outcome or clarification is accepted and
  its withdrawal reverses the update.
- Scope, force, denial, quotation, conditionality, and hypothetical branches do
  not leak into actual assertions or effects; unauthorized or open-precondition
  actions cannot commit.
- No source-level proper name with no candidate referent becomes a guess,
  while unknown common material degrades only its local dependency and leaves
  usable siblings intact.
- Competing analyses remain separately inspectable, and a tie is reported
  rather than silently resolved into a fact.
- No code branches on a surface word, spelling, or language-specific
  category list; the custom-language control remains decisive.

## Evaluation stance

Authored vertical-slice controls validate mechanisms, not general
comprehension. Later evaluations must report separately:

- construction/schema candidate recall before ranking;
- retained partial structure and conditional native computability;
- query status, answer support, contradictions, unresolved obligations, and
  incomplete work;
- correspondence between form, meaning, and situation across directions;
- fidelity of execution/explanation receipts and withdrawal/revision behavior;
- unsupported or unmapped meaning, source coverage, and resource cost;
- summary faithfulness and coverage separately from fluency.

Frozen external prose is evaluated only after the custom-language proof, with
authored controls and external targets kept distinct. A small authored success
is never reported as general comprehension or as evidence that English
language data is unnecessary.

## Deferred boundaries

The design fixes the contracts needed to grow without rebuilding the nucleus,
but deliberately leaves these to later plans: scalable approximate inference
with preserved residual accounting, general morphological and syntactic
induction, broad quantifier and scope reasoning, multi-document identity,
durable storage and migration, external effect adapters, and large-corpus
reading/summarization. None of these may be added by creating a parallel
meaning store, a surface-keyed handler, or a module that bypasses the shared
ledger, solver, and certification boundaries.
