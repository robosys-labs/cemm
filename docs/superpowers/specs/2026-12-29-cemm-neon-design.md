# CEMM-Neon design

Date: 2026-12-29
Status: approved for implementation (N0/N1 first)
Related: `docs/superpowers/specs/2026-12-28-unified-native-frontier-design.md`,
`docs/superpowers/plans/2026-12-28-grounded-comprehension-frontier.md`

## Thesis

CEMM's bottleneck is not a missing capability. It is that grounding is a late,
event-shaped byproduct of interpretation, and each mechanism owns a private
fragment of meaning. CEMM-Neon inverts this: atomic grounding is the first-class,
continuously updated, bidirectional substrate, and every other mechanism is a
view over that substrate.

Three layers share one substrate:

```
L2  meaning representation <-> execution
L1  bidirectional interpretation
L0  atomic grounding lattice

one graph - one evidence ledger - one solver - one learning loop
```

The bidirectionality is a square:

| Direction | Operation | Observed | Queried |
|---|---|---|---|
| F -> M | interpret | form occurrence | meaning distribution |
| M -> F | realize | meaning | form distribution |
| M -> A | execute | meaning + world | answer / effect / proof |
| A -> M | explain / infer | observation + goal | revised meaning |

Every arrow is the same solver on the same graph with different variables
observed.

## Evidence motivating the design

- The current tree has two parallel nuclei: `cemm_sapiens` (the reader) and
  `cemm_core` (a minimal canonical graph). `cemm_sapiens` never imports
  `cemm_core`; only `evaluation/matched.py` consumes it.
- `nucleus.py` defines ~25 independent semantic record types, each with its own
  evidence, episode and confidence, plus separate `GrammarMemory`,
  `FactorRanker` and `LearningController`.
- Funnel-240: `plan_no_execution` dominates (166/240); gold `?answer`
  partial-binding recall is 4.58%; 16 of 21 `supported` answers are wrong yet
  pass replay.
- M5 gate report: measured ceiling ~0.19 F1 against a pre-registered 0.62.
- Across M99-M118, authored controls rose sharply while the frozen ordinary
  prose corpus moved 6/25 -> 9/25 graded answers and lexical graph candidates
  11/40 -> 14/42 units.
- `evaluation/STEP32_FAILURE_TRACE.md`: 90% construction failures; 18/40 gold
  absent from graph, 8/40 wrong port, 8/40 no question proposal.
- Ultra a24 confirms the same loss classes at acquisition, binding and
  retrieval, and states that one occurrence must use the same binding in every
  code path.

## Invariants

1. One address space. Every node, factor and evidence record carries an
   immutable occurrence address `(document, revision, unit, span, scope_path,
   role_path)`.
2. One meaning algebra. There is one `Term` datatype; every other record is a
   view, index or derived projection.
3. One evidence currency. All support, contradiction, teaching and observation
   are typed evidence with provenance, independence groups and dependencies.
   The only combination rule is the factor-graph product.
4. Atoms before events. An event is a proposition whose predicate is a grounded
   concept with a relational signature, whose roles bind grounded participants,
   under a force and a scope.
5. Bidirectional factors. Every factor is a relation over variables; any subset
   may be observed. No factor exists only for parsing or only for querying.
6. Continuous and defeasible. No sentence-level certification gate.
   Certification gates answers, effects and admission only.
7. Participation is not certification. Hypotheses compute; only hard-kernel
   satisfying, fully covered, identity-stable results are `supported`.
8. Native-only. No code branches on surface forms. Language data carries forms,
   paradigms, constructions, roles, rules and converses. Every new cue is
   proved teachable in a custom language.
9. Exact where bounded, explicit residual elsewhere. The solver is any-time and
   always reports unexplored mass. A normalized beam is never a posterior.
10. No self-teaching. A hypothesis cannot authenticate its own premises or
    lower its own loss.

## Substrate

### Terms

```python
Term(identity, kind, address, labels, types, features, evidence)
```

`TermKind`: FORM, CONCEPT, INDIVIDUAL, OCCURRENCE, VALUE, CONTEXT, COLLECTION,
PROPOSITION, GOAL. Roles are typed edges. Contexts are nodes; every proposition
is explicitly `in_context`. Terms are immutable and hashable.

### Factors

```python
Factor(kind, variables, potential, evidence, dependencies, status)
```

`Potential` is a sparse table from assignments (values in variable order) to log
weights; `-inf` is a hard mask. Mechanisms may only propose factors; they never
write meaning directly. Chart parsing, construction matching, reference
resolution, inference, query compilation, template filling and realization are
all factor generators.

### Evidence

```python
Evidence(identity, source, channel, reliability, parents, independence,
         addresses, active)
```

Reliability is a per-source channel parameter, never folded into every mass.
Independence groups prevent repeated sources from adding votes. Retraction is
transitive through parents.

### Solver

```python
solve(graph, observed, budget) -> Solution
Solution(cores, marginals, coverage, residual, proofs, status, trace)
```

1. Decompose by shared variables into connected components.
2. Propagate the hard kernel: typed unification, scope containment, identity,
   chronology, authorization.
3. Exact variable elimination/enumeration when a component is small.
4. Bounded deterministic beam otherwise, with explicit residual mass.
5. Agreement is question-specific: `P(a | q, E) = sum_h P(h | E) 1[A(q,h)=a]`.
   A value is supported only if all compatible states agree, coverage is
   complete, identity is stable and the hard kernel is clean.

## L0: atomic grounding lattice

For every form occurrence (token or phrase span, including morphology):

```python
Atom(form, address, facets)
facets: category, concept, signature, representation, aspect, force, morph
```

- `category`: native composition type, not an English POS tag.
- `signature`: relational affordances (role slots, arity, direction,
  selectional preferences).
- `concept`: latent sense identity. Forms are evidence for concepts.
- `representation`: entity, predicate, modifier, connective, operator, marker,
  quantity, collection, context, quoted, discourse.
- `aspect`: native predicate shape used by temporal composition.
- `force`: polarity, modality, attribution compatibility.
- `morph`: inflection and paradigm evidence.

Similarity is a deterministic sparse vector over learned context features; it is
never a variable and never evidence by itself.

Concept memory stores facet counts, relational signature statistics, context
features and per-source contributions so retraction restores exact prior counts.
Learning uses posterior responsibilities from the solver; a hypothesis never
teaches itself.

## L1: bidirectional interpretation

Factor families over the same graph: lexical, constructional, identity,
selectional (both directions in one factor), scope/force, question, discourse.
The question contributes the same atom and role factors as the statement plus a
goal factor on the answer port. There is no separate question grammar.
Bottom-up form evidence and top-down goal/structure expectations are messages on
one graph. A top-down message is a prior on possible fillers, never a
classification of a filler.

## L2: meaning representation and execution

A `Meaning` is a subgraph rooted at a proposition or goal with typed open ports,
not a separately compiled query plan.

- Execute (M -> A): unify against the world ledger under its scope and force
  envelope, solve, return answer with status, coverage, residual, alternatives
  and proofs.
- Infer/explain (A -> M): given an observation and goal, compute the posterior
  over meanings that could have produced it. Clarification and correction reuse
  this.
- World: one ledger of source-owned propositions with contexts, time, state
  history and evidence. Facts, reports, beliefs, predictions and hypotheticals
  are the same terms with different context and status.

## Realization and summarization

`realize(meaning)` queries the same factors with meaning observed and form
unobserved. Summarization is: build the meaning graph, select salient content
under a compression budget, realize it. A summary is verified when
re-interpreting it recovers a subgraph of the original with matching addresses
and scope.

## Continuous learning loop

One loop, one ledger, three memory tiers (working, tentative, admitted).

```python
observe(evidence) -> Transaction
attribute(transaction) -> Responsibilities
update(responsibilities) -> LearningTransaction(prior, observation, posterior, credit)
revise(transaction) -> tuple[Address, ...]
admit(transaction) -> Receipt | Pending
```

1. Predict before observing.
2. Append source-owned evidence.
3. Attribute latent causes, respecting independence and excluding the target's
   own source from its teaching evidence.
4. Apply bounded sufficient-statistic updates weighted by responsibility.
5. Invalidate dependent interpretations; schedule local revalidation.
6. Admit only independently supported, reproducible, non-circular evidence.

## Package layout

```
cemm_neon/
  substrate/   address.py terms.py evidence.py factors.py graph.py
  solve/       solution.py exact.py solver.py
  ground/      distribution.py atom.py concept.py similarity.py lattice.py
  learn/       transaction.py loop.py
  language.py  # language description as data
  world.py     # source-owned proposition ledger
  reader.py
```

## Evaluation

Keep all frozen panels. Add:

| Level | Metric |
|---|---|
| Candidate | candidate recall@k before ranking (gold meaning present in graph) |
| Atom | facet accuracy, concept purity, signature precision/recall, representation accuracy, similarity transfer |
| Interpretation | role accuracy, attachment accuracy, identity/reference accuracy, scope safety |
| Meaning/execution | SQuAD EM/F1 graded and certified, MC160 open answer, fresh prose, foil rate |
| Realization | round-trip meaning equality, summary content-unit F1, verify by reinterpretation |
| Learning | sample efficiency, retention after retraction, dependency invalidation exactness, zero self-teaching |
| Cost | addressed/solver/proof work per 1k tokens and per query |

No slice is promoted on authored diagnostics alone. A slice must move a frozen
external metric or a measured loss stage.

## Migration

Build `cemm_neon` alongside a frozen Sapiens 1.5.0a22 baseline. Port one factor
family at a time with differential tests. N0: substrate and solver. N1: atomic
grounding. N2: shared statement/question ports. N3: execution and realization.
N4: one learning loop. N5: coverage. N6: external gates.
