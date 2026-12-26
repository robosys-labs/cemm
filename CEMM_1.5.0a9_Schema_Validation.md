# CEMM Sapiens 1.5.0a9 — compositional-schema validation

Date: 2026-12-23

## Verdict

1.5.0a9 is an a8-based release. The 1.8 branch was not used: on the same neutral panels it was materially worse and introduced wrong answers. The a9 candidate improves all three neutral panels over stock a8, has no wrong answers there, and passes all 421 repository checks.

The requested eight schema families now exist and execute as native, source-owned, probabilistic structures. Their atomic tests all pass. The sealed ordinary-prose result is **27/40, with 10 abstentions, 3 wrong answers, and 2/8 complete stories**. Therefore the native schema substrate is demonstrated, but general child-level comprehension is not yet demonstrated.

The remaining bottleneck is now more precise: ordinary-language composition does not reliably map nested event content, coordinated ordinal descriptions, inventory continuity, and inverse path roles into and out of the native schemas. It is no longer accurate to describe the defect as an absence of native attributes, causes, goals, perspectives, paths, quantities, ordinals, or result states.

## Base selection evidence

Scores are pass/miss/wrong; “complete” is the number of stories with every question correct.

| Build | Literal (64) | Complete | Fresh (60) | Complete | Prior (64) | Complete |
|---|---:|---:|---:|---:|---:|---:|
| 1.5.0a7 | 34/30/0 | 3 | 46/14/0 | 2 | 56/8/0 | 9 |
| 1.5.0a8 | 35/29/0 | 3 | 43/17/0 | 1 | 56/8/0 | 9 |
| 1.6.0a1 | 25/36/3 | 0 | 39/21/0 | 0 | 27/31/6 | 0 |
| 1.8.0a1 | 15/48/1 | 1 | 31/28/1 | 0 | 28/30/6 | 0 |
| **1.5.0a9** | **36/28/0** | **3** | **47/13/0** | **4** | **57/7/0** | **10** |

This is why a8, rather than 1.8, was the implementation base.

On the same fresh/prior panels, the earlier external-reader replay was:

| Reader route | Fresh pass/wrong/miss | Complete | Prior pass/wrong/miss | Complete |
|---|---:|---:|---:|---:|
| **Sapiens a9 decide** | **47/0/13** | **4** | **57/0/7** | **10** |
| U10 native | 36/12/12 | 0 | 39/11/14 | 2 |
| N21 ask | 26/3/31 | 0 | 25/1/38 | 0 |
| N21 estimate | 44/14/2 | 2 | 47/16/1 | 3 |
| Hombre | 19/5/36 | 0 | 13/3/48 | 0 |

N21’s estimate route answers more often than its committed route, but does so with many more wrong answers. A9’s improvement comes from executable committed reconstructions, not an unrestricted guess route.

## Native implementation

- `schema_algebra.py` defines language-neutral schema terms, atoms, trials, estimates, and projections. Evidence mass, residual uncertainty, provenance, retraction, and checkpoint restoration are first-class.
- `nucleus.py` contains native perspective links, ordered path steps, ordinal constraints, quantity worlds, causal links, goals, states, and executable projections.
- `schema_execution.py` projects attributes, intentions, perspectives, paths, quantities, ordinals, and learned result effects into the same kernel used by questions.
- `acquired.py` learns role-relative result schemas across grounded episodes. One example remains an unresolved projection; repeated independent evidence makes the effect executable. Retraction removes its support.
- Statement and question reconstruction now share open participant domains. Pronouns and possessives remain probabilistic until agreement, role, or later context constrains them.
- A clause can retain an unresolved participant and revisit it after the complete document is available. This supports cataphora and later identity evidence without a strict parse on/off switch.
- A referent introduced by a partial clause can support a later proof without turning the incomplete clause into a factual proposition.
- Dative role movement carries the complete nominal constraint, including its owner, so `give [his sister] [a ribbon]` remains one constituent during inverse reconstruction.
- Modal clauses can export licensed nominal referents such as `her gloves` while their events and effects remain nonfactual.

No sealed-story names or phrases occur in the runtime. The implementation adds no answer fixture, story lookup, or panel-specific branch.

## Atomic and integration proof

| Capability | Atomic invariant proved |
|---|---|
| Attributes | Attribute becomes a typed state and is queried through the state executor. |
| Causes | Direction, cause kind, probability, and provenance survive round-trip. |
| Intentions | A goal is created without actualizing its content. |
| Group perspectives | Member viewpoints are linked bidirectionally without merging identities. |
| Paths | Origin, waypoint, and destination retain order and qualifiers. |
| Quantities | Ambiguous identity worlds remain correlated; an unknown opening balance is never invented. |
| Ordinals | Index, scope, role, event, confidence, and provenance remain executable. |
| Result states | Partial evidence stays open; independently repeated role-relative effects execute, persist, and retract. |

Results:

- Native schema atoms/acquisition: **12/12 passed**.
- Ordinary-prose schema integration: **15/15 passed**.
- Core tests: **174/174 passed**.
- Semantic, continuity, proof, and source checks: **189/189 passed**.
- Acceptance tests: **58/58 passed**.
- Total repository regression: **421/421 passed**.

The prose integration tests include open pronoun domains, cross-sentence result states, intentional search locations, possessive reconstruction, partial-clause referents, checkpoint restoration, retraction, and learned consequences.

## Neutral-panel changes from a8

The final a9 public `read`/`decide` route changes the neutral totals as follows:

- Fresh: 43 → **47** correct; complete stories 1 → **4**.
- Prior: 56 → **57** correct; complete stories 9 → **10**.
- Literal: 35 → **36** correct; complete stories unchanged at 3.
- Wrong answers remain **0** on all three panels.

Recovered examples include causal reconstruction (`Why did the roof leak?`), cross-sentence object identity (`What did she tie?`), low-confidence but usable incomplete parses, intentional search location, and a composed quantity result. A hypothesis remains explicitly labelled and retains its probability; it is not upgraded to proof-certified support.

## Sealed unseen ordinary prose

The panel and nucleus were frozen before execution.

- Panel: `evaluation/schema_unseen_a9.txt`
- Panel SHA-256: `61976e2d4ef1db3e3973f111ee82c59923dc92ae15c91d24b328f5bcec3423ed`
- Frozen Python nucleus tree SHA-256: `823e2b513f1b2d6dd04f7a55d34ec6a72595268308c39adee9ed14ab6cbe96f3`
- Stories/questions: 8/40
- Result: **27 pass, 10 miss, 3 wrong; 2 complete stories**
- No nucleus changes were made after observing the result.

| Fresh story | Correct | Wrong | Abstained | Complete |
|---|---:|---:|---:|---:|
| Attic Box | 5 | 0 | 0 | yes |
| Overflow | 4 | 0 | 1 | no |
| Bread Plan | 2 | 0 | 3 | no |
| Two Views | 2 | 0 | 3 | no |
| Market Walk | 5 | 0 | 0 | yes |
| Orange Basket | 4 | 0 | 1 | no |
| At the Sink | 1 | 2 | 2 | no |
| Silver Coin | 4 | 1 | 0 | no |

Question-tag evidence from the sealed panel:

- Attributes: 2/2.
- Causes: 2/2.
- Explicit intention questions: 0/2, despite the correct native goal existing.
- Group/perspective questions: 1/4.
- Ordered path components: 6/7; the failure is inverse `from` orientation, not missing stored path data.
- Quantities: 4/5; direct transitions execute, but the cross-owner/container result does not compose.
- Ordinals: 1/5.
- Questions tagged as cross-sentence result: 3/4.

## Root causes exposed by the seal

1. **Nested semantic ownership is not yet reconstructed bidirectionally.** The Bread story creates a native goal whose content is the attempted `bake` frame, but the question compiler asks for an `item` on `want` instead of traversing the goal-content frame. Likewise, the perspective story stores `think`/`believe` events but does not attach their complete subordinate event content, so perspective questions cannot execute.

2. **Coordination still corrupts ordinal copular lists.** `Kofi was first, Lila was second, and Sani was third` produces incorrect identity/class rows before the native ordinal executor sees it. The executor then faithfully preserves the wrong statement roles. Definite descriptions such as `the second child` also create a generic `child` instead of resolving the indexed member.

3. **Inventory ownership and container state are not one compositional quantity domain.** Mina’s 9→6→4 transitions execute correctly. The son’s `add one ... to the basket` is attached to the son rather than to Mina’s orange inventory/container, and the temporal quantity question is separately malformed by the inverse compiler.

4. **Path storage and inverse path questioning are not fully symmetric.** The move event correctly stores `origin=desk` and `destination=cupboard`; the `from` question nevertheless selects the destination port and returns `cupboard`.

5. **Aspectual embedding can still promote a lexical auxiliary into an actor.** `Zara began mixing the flour` stores `mix(actor=began, item=flour)`, so a query grounded on Zara cannot join it.

6. **Coordinated group NPs are not uniformly accepted on the question side.** The statement `Ruth and Malik ... saw a duck` is stored with the group actor, but the matching coordinated-subject question receives no grounded construction.

These failures share one foundational theme: **schema-bearing event graphs exist, but the ordinary-language adapter still loses or misorients edges at clause composition and inverse reconstruction boundaries.** The next pass should target a single native clause graph used in both directions, with typed parent/content edges, shared coordination scope, and role-preserving transformations. Adding more schema primitives or lexical fixtures would not address the sealed failures.

## Honest release boundary

1.5.0a9 is the strongest tested Sapiens build on the neutral panels and is structurally safer than the supplied 1.8 branch. It demonstrates native schema capability and measurable transfer, but it does **not** yet meet the exact five-year-old general-comprehension target: only 2/8 sealed stories were entirely correct, and ordinals, nested intentions/perspectives, and composed quantity outcomes remain materially below target.
