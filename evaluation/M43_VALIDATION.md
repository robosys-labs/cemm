# Milestone 43 — continuous source meaning and delayed native reference grounding

## Release and reproducibility

Based on the locally available M42 archive, preserving M42's consequence-based behavior acquisition. Profile `grounded-episode/43` requires replay of earlier journals. No new seed bindings, dependencies, LLM calls or external services. Python runtime: 13,063 → 13,265 lines (+202; +1.55%). Both seed JSON files are byte-identical to M42.

- Full release regression: 288/288, 103.892 seconds (278 existing + 10 new). See `evaluation/test_results43_release.txt`.
- Focused regression: 10/10, 8.776 seconds. See `evaluation/test_results43_focused.txt`.
- Identical development evaluator: M42 1/9, M43 9/9 complete native obligations. See `evaluation/continuous_m42.json` and `evaluation/continuous_m43.json`.
- Integrated ten-turn authored support episode: M42 admits no modem function and no ordered plan; M43 acquires one function and one complete ordered plan, and transfers both into an independent episode. See `evaluation/episode_m42.json` and `evaluation/episode_m43.json`.
- Frozen general support diagnostic: 30/57 verified obligations, 24/24 problematic turns flagged with clarification questions, zero supported false controls. See `evaluation/support_assessment_m43.json`.
- Earlier published troubleshooting diagnostic: 0/3 fully acquired; all three maintain no situated effect. See `evaluation/procedures_m43.json`. M42's three fresh published behavior examples remain prior-version results, not newly rerun here.

```sh
python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/continuous43.py /tmp/continuous43.json
PYTHONPATH=. python evaluation/continuous_episode43.py /tmp/episode43.json
PYTHONPATH=. python evaluation/support_assessment36.py /tmp/support43.json
PYTHONPATH=. python evaluation/procedures40.py /tmp/procedures43.json
sha256sum -c evaluation/runtime43.sha256
```

Run the same evaluation scripts with the M42 working directory and M42 runtime on `PYTHONPATH` for baseline comparison. The new corpora are authored development diagnostics, not statistically representative or blind. During development two test assertions initially confused the currently reached `steps` in a plan with total plan length; they were corrected to observe preceding actions and assert native full-graph equivalence, then the whole suite was rerun. The initial comparative evaluator also missed a function nested within `qualified` atoms; both versions were rerun with the same corrected evaluator.

## Architectural changes

1. `external_learning.py`: select relevant documents, not isolated topic-matching sentences. Decode adjacent units in a source-local view of the existing native substrate, with instructional participant kinds and discourse focus retained. No customer identity, history, state or occurrences are authorized by a generic source. Context spans are replayable raw evidence; admission independently validates meaning in a clean portable-evidence world and in the receiving episode. Source identity, source-unit ordinal and digest remain attached. Import revalidates the graph; altered context that changes the graph is rejected. Digests are consistency checks, not external authentication.
2. `composition.py`: reuse `ordered_request()` for both inline and cross-unit explicit temporal continuations. The native `before` composition stays inside the request; conditional steps retain their guards. Do not publish every prefix of an explicit continuation as a separate completed plan. Unknown attachment scope, unresolved context or missing anchor remain gaps; do not widen a leading conditional by guess. Explicit source-candidate exhaustion generates diagnostics instead of silently omitting units.
3. `session.py`, `grounding.py`, `concepts.py`: keep a finite native role-binding frontier only for verified, nonchronological, unattributed ordinary descriptions, with original source and exact operand domains. Re-decode the whole original source under each exact binding before retaining it; reject scope erasure, occurrence, fresh witness, incomplete enumeration and nested source failure. The existing recovered-source projection can then use explicit positive type evidence and positive disjoint type witnesses to narrow alternatives. A unique positively grounded survivor is required, not just the absence of other candidates. Original and later evidence are included in native proof receipts. No event, state write or historical assertion is manufactured. Ambiguity remains if more than one candidate is viable or evidence is absent. Withdrawal and historical queries are checked.
4. `relational.py`: support reuse of the existing type graph for role checks. Within a recovery pass cache native type paths and type evidence by operand and expected role, without re-decoding historical sentences. This is bounded local recomputation, not a complete persistent dependency index.

## Comparative continuity diagnostic

| Case | M42 | M43 |
|---|---|---|
| Inline ordered request | 1 | 1 |
| Split ordered request | 0 | 1 |
| Explicit continuation across paragraphs | 0 | 1 |
| Three-step chain | 0 | 1 |
| Explicit conditional continuation | 0 | 1 |
| Unknown action, then definition | 0 | 1 |
| Unknown kind, then definition | 0 | 1 |
| Classification plus pronoun-referenced function | 0 | 1 |
| Late native reference discrimination | 0 | 1 |
| Total | 1/9 | 9/9 |

Full graph equality and native proof verification are required, with the modem function additionally requiring verified category. No actual occurrence is created by source admission. The retrospective reference test rejects the alternative, refuses a proof at the earlier time, and includes later evidence in the verified proof.

## Integrated example

Authored two-paragraph document:

> A modem is a device. It is used to connect a computer to a network.
>
> Restart your modem. Then if it is offline, check it. Then restart it.

A customer reports ownership, offline state, and desired online state (turns 1–3). M43 learns the two dependent descriptions and the category without creating a customer state or occurrence. Across turns 4–10 it tracks restart, offline observation, check, offline observation, second restart, online observation and an unrelated computer. The progress status sequence is `candidate`, `needs_observation`, `candidate`, `candidate`, `candidate`, `needs_observation`, `goal_met`, `goal_met` (including the state immediately after source acquisition). M42 creates no complete plan and does not acquire the function; its empty document-gap result is a silent omission, not successful comprehension. Independent import starts with no episode entities, events or history. M43 recognizes the same procedure in the independent episode. The scenario tests continuity and goal evaluation, not autonomous language realization, product-domain correctness, or proof of causal efficacy.

## Exact P0/P1 status and remaining architecture

| Priority | Status |
|---|---|
| Unified reading/document/dialogue context | Partial: same native decoder/terms and temporal composition; source admission still has a separate bounded projection; no single fully unified open situation lifecycle |
| Source-local sentence and paragraph context | Demonstrated on contiguous supported spans, explicit continuations, up to eight preceding units and 16,384 combined characters |
| First-class unresolved meaning | Partial: existing concept fragments plus newly retained finite atomic role alternatives; unresolved scope/verb and failed decoder graphs not universally computational operands |
| Retrospective native convergence | Demonstrated for finite non-occurring role bindings and category/action learning in the same acquisition run; unrestricted temporal/causal/chronological resolution remains outstanding |
| Proposition scope and identity | Improved for explicit sequences, conditional guards, possession and historical/proof boundary controls; arbitrary cross-sentence quantifiers, implicit ordering, branching, exceptions and modal scopes remain unproven |
| Comprehension vs assertion/effect | Bounded source validation and recovered-source projection preserve this distinction; no general proof for all meanings |
| P1 dependency-local recomputation | Partial: reuses native graph and operand caches within a recovery pass, retries blocked document units; source spans and existing journal replay can still re-decode earlier inputs. Recovery scans open gaps. No durable reverse-dependency index, complete invalidation, or asymptotic speedup benchmark |

Remaining work should remove the boundary between source-span decoding and a persistent open situation, not add more special-purpose syntax handlers. Persist all document units and their open native graphs, including unresolved scopes and candidates; allow later learning to revisit relevant pending source regions across calls without resupplying the original corpus. Current document-gap receipts are returned to the host, not durably registered as a document working set. Context is bounded and stops at an unresolved chain, with no full long-range active situation memory. The explicit `Then` composition is a deliberately narrow language adapter and not a general discourse model. Standalone and contextual competing meanings are rejected rather than jointly resolved. Category and behavioral model source admission remain single-unit in their existing paths. Extend the existing retained meaning and proof lifecycle with a reverse dependency index over entity identities, roles, kinds, scope and evidence; propagate invalidation on addition, retraction or contradiction and preserve verified history. Measure affected nodes, semantic work units, and latency as unrelated context grows, while holding the dependent graph fixed. Only then claim P1 completion. General support comprehension remains 30/57; the earlier published procedures remain 0/3. No claim of unrestricted comprehension, generalized autonomous source acquisition or production-grade isolation.
