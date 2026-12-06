# M44 — integrate recovered meanings with the existing native situation lifecycle

## Reproducibility and scope

Based on the actual M43 archive, preserving its seed and existing native graph, proof, event and transition architecture. Profile `grounded-episode/44` requires replay of older journals. No new seed entries, dependencies, LLM calls, networking, or separate asserted knowledge store. Python runtime 13,265 → 13,383 lines (+118, +0.89%).

- Full release suite: **294/294** (288 existing + 6 new), 108.384 seconds, `evaluation/test_results44_release.txt`.
- Existing continuity diagnostic: **9/9** (`evaluation/continuous_m44.json`).
- New matched integration diagnostic: M43 **0/3**, M44 **3/3** (`evaluation/integration_m43.json`, `evaluation/integration_m44.json`).
- Frozen support diagnostic: 30/57 verified obligations; 24/24 turns with unmet obligations have questions; 0 supported false controls. `evaluation/support_assessment_m44.json`.
- Earlier published procedures: 0/3 fully acquired, all remain without unsupported situated effects (`evaluation/procedures_m44.json`).

```sh
python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/situation_integration44.py /tmp/integration44.json
PYTHONPATH=. python evaluation/continuous43.py /tmp/continuous44.json
PYTHONPATH=. python evaluation/support_assessment36.py /tmp/support44.json
PYTHONPATH=. python evaluation/procedures40.py /tmp/procedures44.json
sha256sum -c evaluation/runtime44.sha256
```

Run the new integration evaluator with the M43 runtime on PYTHONPATH from a directory outside the M44 package for baseline results. Both versions use the same proof obligations. The persistent-source test uses the new explicit source-scope option on M44 and ordinary two-call acquisition on M43; M43 has no equivalent retained collection. All new cases are authored development diagnostics, not a blind or representative external prose benchmark.

## Three corrected integration boundaries

1. `situations.py`, `world.py`: already validated finite native binding recoveries now supply the original situation identity to the existing situation projection and demonstrative reference mechanism. Availability is determined by the latest required evidence step, not merely the original unresolved source. A later designation requires the original situation plus the resolving evidence. `World.projected` suppresses a direct dependent assertion if the referenced retained root is no longer recovered and includes all current resolving trace dependencies. Historical recovery uses the historical type graph and native role shape rather than current type compatibility for the supported bounded atomic-frame profile; frame/relation overlaps are conservatively excluded from that historical path. No occurrence, state write or arbitrary scoped child is promoted. Existing replay and transition audits remain in place. Only explicitly licensed demonstrative designation of a unique just-resolved atomic situation is covered, not general situation reference or recursive dependency propagation.
2. `situations.py`, `acquisition.py`, `world.py`: consolidate the existing source-only step predicate previously used for observational windows. A validated documentation admission is not an intervening customer turn. Pronoun resolution can retain the last situated discourse anchor across these steps, but all original compatibility/competing-reference checks remain. Real situated claims, introductions, events, state writes, invalidations and unaccounted gaps block that transparency. This addresses a concrete loss of context caused by reading documentation mid-conversation. It does not remove the general last-clause boundary across arbitrary actual utterances.
3. `session.py`: explicit durable `source_scope` option to `acquire_support`. A named approved collection retains raw documents and topics in the existing SQLite journal, allowing later acquired definitions to resolve previously blocked passages without resupplying the original document. Scope is opt-in and bounded: up to eight scopes, normal document count/size/unit budgets, and 32 topic names per collection. Changed contents under the same ID are rejected. No implicit reuse of another collection or extension of `seek_support` approval lists. Unadmitted documents are not exported as shared knowledge. `drop_support_scope` ends resumability of the collection but does not erase earlier append-only journal rows or retract already admitted knowledge. Resuming a collection re-authorizes processing of its retained documents; previously withdrawn claims could be reacquired if their documents remain approved. Full source revision/revocation propagation is not implemented. This retains raw inputs, not a durable universal native open-meaning graph; pending units still need decoding on resume.

### Integrated proofs

- Original: Alex and Sam are unclassified entities; Target is a door; an ambiguous entity opens Target. Later Alex is classified as a door, Sam as a person. M43 supports the recovered interaction but cannot understand the subsequent designation “This is called a process.” M44 verifies the designation of the original retained interaction, including the original and both resolving sources, with no event/effect. A later contradictory classification removes present support, while a prior historical proof remains valid. Withdrawing the resolving source also removes support through replay. A two-person ambiguity remains unresolved.
- Customer has an offline printer and computer, then reports checking the printer. Two unrelated source-only procedures are acquired; the customer reports “It is online.” M43 records an ambiguous reference. M44 binds to the printer, verifies its online state, leaves the computer offline, and records no gap. If an actual customer turn changes the context to the computer, the computer is updated instead. No source asserts the actual online outcome.
- First call supplies “Restart your printer. Then check your zindle.” and leaves a category target. A second call provides only “A zindle is a device.” With the explicit persistent scope, the complete ordered procedure is acquired, including after closing/reopening the database. An unrelated source scope cannot access the earlier pending manual. This is retained source continuity, not unrestricted autonomous browsing.

## P1: local role evidence reuse

`concepts.py:recovered_bindings` now retains a derived per-operand/expected-role cache keyed by exact positive reachable taxonomy paths, expected type ancestry, entity provenance/provisional status, disjointness contract and relevant negative classification evidence. Changes in reachable evidence invalidate the affected role; unrelated new assertions do not. The cached result contains native role evidence and a disjointness witness, not a fact, execution permission or selected interpretation. The source frontier is revalidated and final shape/compatibility still checked. Cache snapshots are replaced rather than mutated, may be shared by internal speculative forks, and are excluded from semantic branch-equivalence comparisons. Independent reconstruction recomputes the evidence. `World.fork` also shares recursively immutable native assertion/claim nodes and immutable occurrence records in internal branches; mutable collections/entities are still independent and ordinary public deepcopy semantics are unchanged.

Role-check call counts with one fixed, three-role frontier (same instrumented evaluator, 15 passes per unrelated-history size):

| Unrelated assertions | M43 checks/pass | M44 first pass | M44 subsequent passes | M43 median ms | M44 median ms |
|---:|---:|---:|---:|---:|---:|
| 0 | 3 | 3 | 0 | 2.477 | 2.401 |
| 8 | 3 | 0 | 0 | 2.714 | 2.498 |
| 32 | 3 | 0 | 0 | 3.334 | 2.868 |
| 64 | 3 | 0 | 0 | 3.802 | 3.291 |

After a relevant contradiction M44 rechecks one operand and reuses two; subsequent passes check none and recovery remains blocked. The focused tests also show two checks after two relevant type additions, one reused role, cache/cold equivalence, isolated forks, restart and withdrawal. Timings are single local diagnostics including Python mock overhead and global graph scans (release test process may have overlapped; not rigorous wall-clock benchmark). They show reduced expensive role-evidence evaluation, not constant-time inference or a complete dependency-index implementation.

## Remaining P0/P1 gaps

- Active situation integration is bounded: recovered atomic interactions now have stable situation identities and participate in demonstrative resolution, and source-only reads no longer break situated references. The general decoder still has separate clause-local context and no complete native graph-driven long-range interpretation mechanism.
- Existing retained fragments and finite binding frontiers survive source replay, but unresolved force, attachment, causal/temporal scope and arbitrary alternatives are not universally first-class persistent graphs. No full unified convergence lifecycle yet.
- Source-local persistence stores raw documents and topics. Reprocessing a named collection can reread previously seen source spans; it does not durably store universal pending native graphs. Source revision and permission revocation need further work. Avoid treating retained raw data as an asserted source fact.
- Derived role cache still scans retained gaps, rebuilds a type graph and calculates dependency signatures. It is not a reverse-dependency index, does not cover general predicates or transitive dependent meanings, and is not a validated persistent semantic checkpoint. Whole-world copy and historical journal replay remain for numerous operations.
- Maintain separate scope for comprehension, assertion and effects. The reported protections cover the supported native profiles, not all forms of prose. Broader published support comprehension is unchanged.

The next foundational work should extend the existing retained native graph lifecycle to general unresolved root/operand/scope constraints, then index their reverse dependencies and validate incremental updates against full replay. It should not add a new situation store or separate parser.
