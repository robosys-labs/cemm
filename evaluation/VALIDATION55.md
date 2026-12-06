# M55 — native effect-to-guard goal discovery

## 1. Release and architecture

Based on the exact M54 archive. Profile `grounded-episode/55`; older journals require replay because the native key classification has changed. Python runtime 14,391 → 14,534 lines (+143, +0.99%). No new entity kinds, interaction frames, relational contracts, English mappings, dependencies or LLM calls. One taxonomy correction: the existing physical `key` kind is grounded as a `tool` (which inherits physical/inanimate instrument semantics). No inherited test or frozen evaluator was edited.

The existing `World.plans()` effect lookup, `Engine.assess_goal_action()`, native guard proofs, `_prerequisite_evidence()`, and `simulate_sequence()` supply the semantics. The new `Engine.plan_goal(meaning, owner=None, bindings=None, max_steps=4, max_simulations=64)` orchestrates these existing components; it is not a second world model, truth store, executor or domain-specific procedure. For a verified explicit local state goal (single Boolean state) or a concrete deterministic action goal, discover producers of the required effect and recursively expand only guards with verified *negative* evidence. Missing/disputed guards are open constraints, not permission to manufacture an initial state. Use existing typed participant matching and existing simulator to validate sequences. The search is increasing-length, bounded (1–8 steps, 1–128 simulations, 32 candidates/guard targets); no repeated action in this profile. It preserves available shortest alternatives within the explored profile. `search_complete` refers to this restricted search, not completeness over the universe of possible plans. If the budget stops the search, shared intermediate steps are not certified. `shared_intermediate_actions` is an intersection of intermediates in discovered shortest routes, not proof of universal necessity. The planner produces no new facts, occurrences, permission, general ability or guaranteed success. A state already supported ends the state goal; an action goal requires a matching observed occurrence after the latest positive intention. Each candidate carries source-backed resource and modal evidence. Explicit denied/disputed modalities block consideration. Unknown permission is not approval. The modeled profile excludes arbitrary quantified/composite actions, quantity/reference/availability changes, additional unbound participants, non-deterministic effects and uncovered possible-effect footprints. Native domain contracts are limited, not comprehensive descriptions of actual human activities.

In the existing `seek_goal()` pathway, after verified unmet local goal, existing documented viable steps and their observation/resource blockers are respected; when no such candidate is available and an inferred explicit case intention exists, try native routes before external retrieval. Unknown native guards prompt observation instead of needless source searches. Where this profile cannot find a route, the existing approved-source alternative acquisition path remains available. This does not automatically apply a newly acquired rule to arbitrary learned causal models or run an ongoing autonomous loop.

## 2. Matched native behavior

`evaluation/native_goal_routes55.py` exercises shared M54/M55 APIs (`seek_goal`, exact native query, `assess_action`, `simulate_sequence`); each reported route is independently rehearsed and compared to its returned simulation. It does not award a point merely for the new method existing. 8/16 → 16/16; eight baseline controls already passed; the remaining eight decision/proof obligations now pass. Receipts: `evaluation/native_goal_routes55_m54.json` and `evaluation/native_goal_routes55_m55.json`. Authored development scenarios, not blind external comprehension.

| Situation | M55 |
|---|---|
| Known closed, locked door and stated open goal | `unlock → open`, three simulator calls; no retrieval |
| Same goal, unlocked observation | `open`, one simulator call |
| Lock state unknown | `needs_observation`; no invented lock/unlock |
| Explicitly forbidden unlocking | No route admitted |
| Observed open state | `goal_met`; no retrieval |
| Account locked; desired unlocked state | `unlock` under the existing native contract |
| Acquired source requirement for that account action | Unassociated required password blocks route; uniquely associated available resource permits hypothetical candidate; withdrawal removes constraint |
| Additional equivalent release frame supplied in a test-only seed | Two shortest routes; no single common unlocking action inferred as necessary |

No native occurrence, actual state mutation or authorization is produced. In the door example, the second step consumes the first step's *predicted* unlock effect, not an invented observation. The native source ledger is unchanged by planning. Source withdrawal and reopening the current journal are tested. A previously completed action is not a later action goal's completion. The native guard/effect lookup is deliberately narrow, not a universal planner. Whole-prefix rehearsal is still repeated, so no general latency/scaling improvement is claimed.

## 3. Resource scope correction

M54's seed classified a key only as physical, which was insufficient to exclude an agent reading. In M55 the existing physical key is categorized as a tool; the ordinary resource-necessity statement now yields a scoped native prerequisite. Its action operand contains an existential door variable, as in M50's already-supported fronted requirement. We do not treat this as a universal statement about every door.

The shared prerequisite assessor previously silently skipped all non-atomic requirement targets. It now recognizes a bounded existential atom with an explicit grounded kind domain as potentially relevant to a concrete matching action. The domain is used only for relevance; `needs_requirement_scope` retains the verified original scope and the still-unestablished concrete prerequisite proof, blocking a premature candidate. No quantified source is strengthened into a universal or actual occurrence. A separate existing atomic generic requirement can still specialize using the ordinary M54 proof path. General nested quantified prerequisites, exceptions, negative scoped sources, and exact applicability inference remain incomplete; some relevant scopes conservatively block rather than resolve. No credential value is requested or stored by these examples.

## 4. Actual external comprehension — unchanged frozen evaluator and fresh published thread

Frozen support assessment: 42 cases / 54 turns / 57 obligations. M54 and M55 both **38/57**; published excerpts **1/9**; zero supported false-answer foils; raw flagged missed turns 14/16 (two richer scope/quantity probe mismatches from M51). Evaluator SHA-256 `1d9945247075ba4d8048212c0636e66dcf630518cc0ee4082b952df3d43dd884`. M55 receipt `evaluation/support_assessment_m55.json`. No claim of increased overall comprehension.

Fresh published source: Mozilla Support forum, “Suddenly cannot send emails,” https://support.mozilla.org/en-US/questions/1471452 (October 26–27, 2024). This thread consists of a first customer's report, a separate customer's report and the original customer's eventual resolution report. Read the three textual posts in order; keep their original text and version information, excluding navigation, duplicated web-rendered content, timestamps, profile data and screenshots. Speakers relabeled `customer_a`, `customer_b`, `forum`; no lessons, vocabulary preparation or clarifications. The diagnostic reports *source-grounding classifications* (internal self-diagnostics), not an independent accuracy score. Raw source bodies are not redistributed; the evaluator accepts separately supplied input JSON, and the receipts provide per-post SHA-256 and source locator. This is a purposively selected post-freeze example, not a statistically representative holdout. No support instructions from the forum are endorsed as general remedies.

| Source post | Native units | M54 unresolved | M55 unresolved |
|---|---:|---:|---:|
| Initial report | 8 | 8 | 8 |
| Separate customer's follow-up | 5 | 4 | 4 |
| Original customer's solution report | 2 | 2 | 2 |
| Total | 15 | 14 | 14 |

All three turns request clarification. Neither version independently verifies the three selected exploratory semantic probes (reported email-receiving capability, computer possession, reported issue resolution); all three have unmapped identities, as does the receiving-occurrence foil, so do not count that foil as a passed negative control. The remaining unit is internally marked grounded, not independently verified as complete comprehension. The original customer's first post leaves zero registered entities and `world.speaker=None`, despite the explicit `customer_a` journal speaker label. The failures reveal rollback of source-provided discourse identity, unresolved configuration scope, idiomatic expressions, attachments, unfamiliar actions, and ungrounded product/interface vocabulary. This does not imply all complex-prose understanding is impossible; it does disprove reliable comprehension on this real thread. Next highest-value external-comprehension repair: preserve supplied speaker/addressee identities and independently grounded operands even when all clauses in a turn fail, without fabricating claims or merging independent customers. Use this exact source as a development diagnostic and add a separate unseen support conversation. Avoid merely tuning the existing 38/57 corpus.

Reproduce the fresh diagnostic using `evaluation/external_thread55.py`: supply JSON list of the three posts (`text`, `speaker`, `addressee`) from the source URL in the specified order. Match the recorded hashes for exact text equivalence. Receipt files `evaluation/external_thread55_m54.json`, `evaluation/external_thread55_m55.json` include gap reasons and selected probes.

## 5. Final-runtime validation

- Complete suite **387/387** passed (180.108 s), on the exact final runtime, including all eleven new tests. No inherited tests changed. `evaluation/test_results55_full.txt`.
- Focused 11/11 passed (11.342 s). `evaluation/test_results55_focused.txt`.
- Matched development 16/16 (8/16 M54); frozen support 38/57, published 1/9, zero supported frozen foils.
- Prior continuity 9/9, situation integration 3/3, native root retention 7/7, open meaning continuity 5/5, necessity/temporal 15/15; rerun on final source. Receipts named `*_m55.json` in evaluation/.
- Reproduce from package root: `python -m unittest discover -s tests`; `PYTHONPATH=. python evaluation/native_goal_routes55.py result.json`; `PYTHONPATH=. python evaluation/support_assessment36.py support.json`; `sha256sum -c evaluation/runtime55.sha256`. Set PYTHONPATH to exact M54 package root for baseline diagnostic; run from outside the M55 package or invoke its evaluation script with absolute path. `M55.patch` records runtime, test and diagnostic source changes.

## 6. Remaining priorities

General necessity across competing causal models, non-Boolean and learned-model planning, temporal expectations (still/already/yet), explicit preferences/recommendations and policy-aware feasibility remain incomplete. The source scope correction only resolves relevance, not universally valid quantified requirements. The fresh external thread is the decisive immediate development target: preserve explicit discourse identities, recover grounded operands across clause failures, and compose everyday idiomatic modality/attachment meanings through existing native constraints. General dependency-local computation and persistence remain outstanding. Native planning is valuable but does not replace the need to demonstrate real external conversation comprehension.
