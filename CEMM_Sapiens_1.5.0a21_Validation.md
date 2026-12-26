# CEMM Sapiens 1.5.0a21 — semantic reconstruction validation

**Date:** 23 December 2026  
**Status:** source-sealed; final fresh panel executed once; no post-panel semantic changes

## Verdict

1.5.0a21 fixes the event-continuity defect exposed by the sealed a20 transfer
without adding a sentence fixture or a strict parser switch. It also retains the
larger a19–a20 reconstruction work for nominal compounds, aspectual content,
fronted boundaries, result states, recursively qualified paths, quantities,
ordinals, intentions, perspectives and coordinated groups.

The result is a substantial transfer improvement, but not completion of general
question-side reconstruction:

| Evidence layer | Result |
|---|---:|
| Core checks | 189/189 |
| Acceptance tests | 58/58 |
| Semantic and integration tests | 252/252 |
| Combined regression stack | **499/499** |
| Sealed age-5 oral diagnostic | **100/100** |
| Earlier fresh panels a14–a20 replayed on a21 | **280/280; 56/56 stories complete** |
| Final sealed a21 ordinary-prose panel | **38/40; 6/8 stories complete; 0 wrong** |

The two fresh failures are abstentions, not confidently wrong answers. That is
important epistemically, but 38/40 is not 40/40 and 6/8 complete stories is not
the target. The remaining defect is now narrow and observable: the inverse
question reconstruction does not always reuse the topology already built by the
forward reader.

## What was changed

### Open probabilistic reconstruction, never a strict parse mode

There is no strict/non-strict switch. Surface forms propose weighted lexical and
constructional meanings into one lattice. Incomplete candidates retain residual
mass; only a materially covered, executable and identity-stable graph can carry
a proof. A low-coverage interpretation can therefore remain available for later
sentences without becoming a fact.

Reversible morphology supplies probable operator roots rather than one forced
stem. Source-owned identity domains preserve competing referents. Ambiguity is
resolved only by compatible semantic evidence or remains unresolved.

### Native aspect-event continuity

`discourse_joint._aspect_patient` now searches the source-ordered event graph,
including ongoing children of onset frames. It no longer depends on a fixed
recent-focus window. A cessation such as “He stopped washing” can continue the
patient of “He began washing a cup” even though the onset child is not a
completed focus event.

The operation is deliberately conservative:

- it runs after the controller's discourse identity is available;
- the operator and controller must match;
- all compatible earlier readings must agree on one patient;
- competing patients leave the role open rather than selecting the latest one;
- the inherited port retains the source occurrence for proof replay.

### Shared typed temporal boundaries

A fronted time adjunct is attached to every coordinated aspect host and content
event that it semantically scopes over. The attachment is licensed by the typed
temporal cue and clause topology, not by a list of story phrases. A contrast
control confirms that a time-looking word inside a nominal—“the breakfast
cook”—does not become an event boundary.

### Nominal, result and path reconstruction retained from a19–a20

- A definite nominal head resumes one unique source-owned qualified compound;
  multiple compatible compounds stay as a binding domain.
- Open copular complements propose typed attributes/kinds without requiring the
  complement spelling to be pre-authored.
- Participial modifiers remain inside nominals rather than becoming spurious
  finite events.
- Route edges are recursive, preserving each marker and qualified landmark:
  source, destination, `across`, `through`, `over`, and nested modifiers.
- Causal links and result-state ports are executable kernel objects, not answer
  text copied from a sentence.

## Atomic evidence

The relevant atomic controls test semantic invariants and their opposites:

| Capability | Positive atom | Required negative atom | Result |
|---|---|---|---:|
| Aspect patient continuity | unique prior event patient is inherited | two prior patients do not force a choice | pass |
| Pronoun/event identity | bound pronoun continues the same controller's event | an unresolved controller cannot license inheritance | pass |
| Onset → cessation continuity | onset child supplies the later cessation patient | competing onset children remain unresolved | pass |
| Coordinated boundaries | fronted time scopes over both aspect frames | time-like nominal modifier is not a boundary | pass |
| Qualified nominal identity | unique definite head re-enters its compound | ambiguous heads remain a domain | pass |
| Multi-qualifier path | every path marker retains its own landmark | participial landmark does not become a matrix event | pass |

The new controls are in `tests/test_semantic_evidence_reconstruction.py` and run
inside the 252-test semantic/integration layer.

## Sealed evaluation protocol

The a21 implementation was frozen before the final panel was authored.

1. All semantic source, curricula and tests were hashed.
2. The 499-test result, a20 replay, a14–a19 replays and age-5 result were recorded
   in `evaluation/a21_source.seal.json`.
3. Only then was `evaluation/schema_fresh_a21.txt` authored and hashed.
4. The panel was executed exactly once.
5. No semantic source, curriculum, test, panel or key was changed afterward.

| Artifact | SHA-256 |
|---|---|
| Semantic source scope | `b3b6c7caab91772844c197995ae0166159cf6e51f2430aa48b891f0df690e650` |
| Source seal | `d098f8bb6da7887402d8842b524ede6554acca61d32e73d159c472c67f9cc93c` |
| Final panel | `0eff9bf09ec8a353a3ea92bf6bc4656675d9d6f6ae1ce753e416fdd7739a4639` |
| Panel seal | `fedbc20c0725e131cabdd5d068f4f4353c526b40ad8b442c553babcd0bff94d6` |
| Final JSON result | `cb17912a20e297da2cad7f4035664d28980133cbb772c94b0714d21d42c4fe34` |
| Final CSV result | `5a24a8f399f0e60a3d74e07bf153c378d1c7202f0284ed5b7b51a945ec8b3689` |

### Transfer history

| Sealed build | Fresh result | Complete stories | Wrong | What the next build learned from it |
|---|---:|---:|---:|---|
| a14 | 28/40 | 4/8 | 0 | broad schema acquisition gaps |
| a15 | 23/40 | 1/8 | 5 | candidate topology and role errors |
| a16 | 35/40 | 4/8 | 1 | remaining inverse and identity seams |
| a17 | 34/40 | 4/8 | 2 | coordination, morphology and path recursion |
| a18 | 35/40 | 5/8 | 0 | nominal re-entry and aspect reason |
| a19 | 38/40 | 7/8 | 1 | late controller binding and shared boundary |
| a20 | 39/40 | 7/8 | 0 | onset-child continuity beyond focus |
| **a21** | **38/40** | **6/8** | **0** | final inverse topology seam exposed, not tuned |

Different fresh panels are not directly interchangeable, so this table is a
transfer history rather than a single monotonic benchmark. On a21, every exposed
a14–a20 panel replays at 40/40.

## Final-panel capability accounting

| Fresh story | Material construction | Result |
|---|---|---:|
| Wooden Box | onset, cessation, pronoun identity, two temporal boundaries | 4/5 |
| Market Basket | `from`, `to`, `across`, `through`, `over`, qualified landmarks | 5/5 |
| Cracked Bowl | cause, result state, aspect reason, final location | 4/5 |
| Chalk Carton | nominal complement, possessive beneficiary, size, location | 5/5 |
| Bean Tin | quantity continuity across source, owner and container | 5/5 |
| Eight Children | ordinal sequence, coordinated group NP, group destination | 5/5 |
| Church Bell | nested perspective, intention, aspect time, final state | 5/5 |
| Bird Beliefs | contrasting individual/group perspectives and actual outcome | 5/5 |

This matters more than an aggregate score: the multi-qualifier path, nominal
complement, quantity, ordinal, intention and group-perspective stories transfer
completely. Both misses isolate the same architectural boundary.

## Root cause of the two remaining misses

### 1. Fronted relational boundary over an aspect host

Source:

> Before lunch, Mira began painting a wooden box.

Question:

> When did Mira begin painting the box?

The forward graph is sufficient:

- `begin(actor=Mira, time=lunch, before=lunch)`
- `paint(actor=Mira, item=box, before=lunch)` as its ongoing content

The inverse plan instead asks for a `paint` event with actor, item and time while
creating a detached `denotes(..., begin)` term. It can find the correct box on
the content child and the correct time on the host, but it cannot prove that the
two belong to one aspect frame. The missing item is reported as `begin` even
though `begin` is already represented.

### 2. Result-state question with a subordinate event qualifier

Source:

> A falling stone struck a glass bowl, so the bowl became cracked.

Question:

> What did the bowl become after the stone struck it?

The forward graph contains the strike event, the bowl identity, the `become`
event, the `cracked` result port, and a source-owned causal link from the strike
candidate to the result event. The inverse plan nevertheless:

- flattens “stone struck it” into an unresolved nominal label;
- fails to bridge definite `stone` back to source `falling stone` inside that
  subordinate question clause;
- requests the answer through an `item` port instead of the represented
  `result`/`attribute` port; and
- asks for an `after` role on the event rather than traversing the represented
  causal/temporal edge.

These are not missing commonsense facts and not a failed world execution. They
are a graph-address mismatch between forward and inverse reconstruction.

## What other successful systems suggest

No surface pattern is 100% reliable for unrestricted ordinary language because
the input can be genuinely ambiguous. The reliable unit is instead a typed,
underspecified graph whose alternatives can be constrained by later evidence.
The four strongest complementary approaches are:

### 1. Packed underspecified semantics

DELPH-IN MRS represents meaning as elementary predications connected by shared
variables and handle constraints; RMRS can additionally leave argument roles
underspecified. This is the right model for preserving incomplete alternatives
without enumerating complete worlds or selecting a parser mode.

**CEMM implication:** one packed assertion/question graph, shared anchors for
host/content frames, and re-entrant identity ports. A question is a graph with a
free variable, not a second role grammar.

Reference: [DELPH-IN formalisms](https://delph-in.github.io/docs/howto/DelphinTutorial_Formalisms/).

### 2. Frame roles plus marker construal

VerbNet separates thematic roles, selectional restrictions, syntactic frames
and event phases. SNACS separately represents the lexical contribution of a
preposition/possessive and its role in the surrounding scene. Together they
avoid treating `from`, `to`, `for`, `of`, `after` or a possessive as a fixed
surface-to-role lookup.

**CEMM implication:** learn a canonical event/frame signature, then learn the
probability that a surface marker construes each port in context. `from` and
`to` remain inverse path roles because their endpoints are typed, not because a
question compiler remaps strings.

References: [VerbNet](https://verbs.colorado.edu/verbnet/) and
[SNACS](https://aclanthology.org/P18-1018/).

### 3. Interval/fluent boundary algebra

TimeML and Allen-style interval relations represent temporal objects and
relations such as before, after, overlap, start and finish independently of a
sentence's word order. Constraint propagation can retain a set of possible
relations and sharpen it as evidence arrives.

**CEMM implication:** onset and cessation are boundaries over the same event
fluent. Fronted, trailing and cross-sentence time expressions all constrain that
event interval; they are not copied into unrelated role strings.

References: [TimeML](https://timeml.github.io/) and
[Allen interval reasoning](https://ijcai.org/proceedings/1989/207).

### 4. Execution-guided abductive induction

Denotation-supervised semantic parsers generate typed logical candidates and
execute them; cross-situational learners retain and update candidate meanings
across exposures. Child verb-learning evidence likewise shows that sentence
structure narrows possible role structures while recurring event evidence
refines the lexical content.

**CEMM implication:** anti-unify assertion and question graphs into reversible
schemas, execute every candidate against the world model, and update posterior
mass from independent episodes. Failed execution is evidence, not an instruction
to delete an incomplete candidate. Only contradictions eliminate a candidate;
missing evidence preserves it.

References: [SEMPRE-style weak supervision](https://www-nlp.stanford.edu/pubs/semparseEMNLP13.pdf)
and [cross-situational verb learning](https://pmc.ncbi.nlm.nih.gov/articles/PMC3246112/).

These approaches are complementary, not competing. Packed graphs control the
search space; frames type the ports; interval algebra handles boundaries; and
execution/cross-situational evidence learns and ranks mappings.

## Exact foundational design still required

The next implementation should remove the inverse compiler as an independent
semantic authority. It should not add rules for the two failed sentences.

1. **Interrogative graph construction:** run assertions and questions through
   the same semantic constructor. Replace the questioned constituent with a
   typed free variable while retaining every other node and edge.
2. **Frame normalization:** normalize aspect host/content, causal/result and
   path endpoint structures into reversible frame signatures. Surface order
   must not decide which node owns the answer port.
3. **Graph homomorphism over domains:** match the question graph to the source
   graph, including identity domains, compound aliases, temporal edges and
   causal links. A match may span host and content nodes when their frame anchor
   is shared.
4. **Posterior-preserving schema acquisition:** anti-unify repeated successful
   graph alignments. Store distributions over port mappings and marker
   construals with provenance. Never promote an answer-derived mapping unless
   it transfers across independent source episodes.
5. **Equivalence-aware proof:** answer only when all materially complete live
   mappings yield the same denotation. Contradicted mappings are removed;
   incomplete mappings retain residual mass.

The key invariant is:

> If a declarative and an interrogative utterance denote isomorphic semantic
> material, both must reconstruct to the same canonical graph apart from one
> free answer port.

Until that invariant holds for host/content frames, subordinate event clauses
and result ports, new question-side schemas will remain less general than new
statement-side schemas.

## Scale constraints and safeguards

- **Candidate explosion:** share subgraphs and role domains; do not materialize
  every complete parse/world combination.
- **Uncalibrated scores:** current probabilities are relative ranking weights,
  not calibrated truth probabilities. Calibration needs held-out episodes.
- **Circular learning:** self-consistency alone cannot certify truth. Promotion
  needs independent episodes, contrast/correction, executable consequences or
  external grounding.
- **Projection cost:** rebuilding a complete situation after every revision is
  still unsuitable for long documents; incremental dependency invalidation is
  required.
- **Document identity:** current identities are mainly document-scoped. Durable
  cross-document identity needs explicit provenance and collision handling.
- **Open retelling:** factual QA and graph execution have improved much further
  than general summarization/free retelling. A story salience and realization
  layer remains a separate unproven capability.

## Reproduction

From the extracted package root:

```sh
python -B -m unittest discover -s checks -q
python -B -m unittest discover -s acceptance -q
python -B -m unittest discover -s tests -q
python -B evaluation/age5_general_comprehension.py
```

Do not reclassify the stored a21 panel run as a new unseen result. Its immutable
one-shot output is already in `evaluation/schema_fresh_a21_results.json` and
`evaluation/schema_fresh_a21_results.csv`.

## Claim boundary

The evidence supports saying that a21 has robust native execution for the
tested nominal, path, quantity, ordinal, perspective and event-continuity
constructions, with conservative ambiguity handling and strong regression
transfer. It does **not** support saying that ordinary-language comprehension is
complete, that the system is equivalent to a five-year-old, or that question
schema acquisition is fully general. The chief remaining issue is the
forward/inverse graph-address seam demonstrated above.
