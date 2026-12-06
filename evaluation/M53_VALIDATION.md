# M53 — native action feasibility and goal-relative sufficiency

## Release and architecture

Based on M52, profile `grounded-episode/53`; older journals require replay. Python runtime 14,138 → 14,276 lines (+138, +0.98%). Two reusable native relational contracts, `count_bound` and `sufficient_count`, no new entity kinds, interaction frames, dependencies, or LLM calls. No inherited tests or frozen benchmark expectations changed. The English adapter composes `at least`, `at most`, and bounded `enough` inquiries; no domain-specific action defaults were added.

## 1. Action feasibility and modal uncertainty

Native action frames already specify guards. `native_action_guards` now reads and independently verifies the required signed state via the existing proof pathway. Satisfied, violated, disputed and unknown conditions remain distinct. Both conditional single-step support options and ordered procedure progress consume these guards before returning a candidate. They do not execute a step or count it as an occurrence.

`Engine.assess_action(meaning, bindings=None)` returns a read-only native simulation, current guard evidence, applicable resource requirements, and separate source-relative modal evidence (`capable`, `permitted`, `possible`). Its overall status is modeled feasibility/resource status, not a guarantee of ability, permission, or success. `authorizes_action`, `actual_occurrence`, and `committed` are false. The API currently evaluates current state, not a historical assessment. Explicit permission denials are exposed by the assessment, not used as a universal policy enforcement mechanism by the planner.

An unresolved modal over an existing guarded action receives current guard proof context in its clarification. For example, a locked door is a native obstruction to `open`; a customer reporting that they cannot open it can be asked whether they mean that obstacle or a permission restriction. The question does not settle the intended modal sense. Resource obstructions supply equivalent evidence. Clarification response shape and source-local modal choice remain unchanged. Guard compatibility alone never creates a `capable` or `permitted` assertion. A later unlocked state removes the modeled lock obstruction without proving general capability. The same logic supports both named and pronoun-referenced door operands.

## 2. Resource association

The existing meaning-valued prerequisite planner now discovers a unique resource of the required native type from independently verified local `has` or `owner` relationships. Explicit mappings remain supported. No resource, multiple positively associated resources, or an unrelated owner's resource does not license an arbitrary binding. A mapped resource must have verified association before its availability can count as satisfied or obstructed; an unavailable item belonging to another actor is not evidence that this actor lacks a required resource. Contradictory possession/availability evidence remains disputed. A unique associated available resource satisfies the modeled resource requirement, not the complete action. Source withdrawal removes the requirement. Actual credential values are never requested, read, or needed.

## 3. Count bounds and sufficiency

`count_bound(subject, object, count, order)` has a positive integral unitless threshold with `minimum`/`maximum` order. `I need at least three messages` admits a goal with a minimum threshold, not actual possession. `Do I have at least three messages?` and `Do I have at most three messages?` use exact attested counts through the same computation evaluator as prior more/fewer comparisons. Inclusive comparison uses `ge`/`le`. `Do I have enough messages?` queries `sufficient_count(subject, object)` and requires a unique explicit minimum-count goal for that actor and kind, plus an independently attested nonconflicting count. The proof carries both source inputs. No threshold is invented; multiple distinct goals, missing data, or contradictory data leave the conclusion open. Contradictory direct bound observations suspend further computed comparisons; a query for the exact disputed bound exposes the opposing computed proof when the count is otherwise unique. Historical cutoff, withdrawal, journal reopen and tampered-receipt checks are covered.

This is bounded to count queries, not arbitrary quantity/unit expressions, dynamic inventory or resource consumption. A declarative `I have enough messages` remains an open contextual construction rather than an unscoped assertion; bare `I need three messages` and arbitrary unit-bearing sufficiency are not newly supported. Counts are not updated by assuming newer unqualified count claims supersede older ones. The threshold comparison is native; no shortfall planning or arithmetic goal pursuit is claimed.

## 4. Matched development diagnostic

The same `evaluation/feasibility53.py` script ran on M52 and M53 using the preexisting clarification, support-progress, support-option and query interfaces. It scores 11 new positive/decision obligations plus three safety controls (no unsupported permission, no fabricated occurrence, no invented threshold). It does not score mere existence of the new `assess_action` API.

| Measurement | M52 | M53 |
|---|---:|---:|
| Total matched obligations | 3/14 | 14/14 |
| Positive/decision obligations | 0/11 | 11/11 |
| Negative controls | 3/3 | 3/3 |
| Frozen support comprehension | 38/57 | 38/57 |
| Published support subset | 1/9 | 1/9 |
| Raw flagged missed turns | 14/16 | 14/16 |
| Supported false-answer foils in frozen corpus | 0 | 0 |

These are authored development examples and a previously exposed frozen support corpus, not a blind generalization estimate. No new external transcript was obtained. The frozen evaluator SHA-256 remains `1d9945247075ba4d8048212c0636e66dcf630518cc0ee4082b952df3d43dd884`. M51's two richer scope/quantity probe mismatches are still not counted as successes.

## 5. Regression and reproduction

- First complete release suite: 368/368 (359 inherited, nine new) in 162.287s. See `evaluation/test_results53_release.txt`.
- Second complete suite: 369/369 (359 inherited, ten new) in 171.291s (`evaluation/test_results53_final.txt`). This run began before the last narrow exact-bound conflict projection refinement. The final runtime was rechecked with the focused tests and the matched feasibility, M52 modal/quantity and frozen support diagnostics; a third complete suite was not run.
- The final focused suite includes ten tests and passes 10/10, including direct bound conflict, withdrawal, source isolation, guard-aware planning, exact query proof and missing/ambiguous resource. See `evaluation/test_results53_focused.txt`.
- Previous diagnostics rechecked: M52 modal/quantity 14/14 with no supported foils; continuity 9/9; situation integration 3/3; scoped roots 7/7; native roots 7/7; open continuity 5/5 and five negative controls; M51 scope diagnostic 6/6 and resource-planning stages 4/4; expected M40 goal procedure sequence preserved.
- Run `python -m unittest discover -s tests` at release root; run `PYTHONPATH=. python evaluation/feasibility53.py output.json` for the matched diagnostic and `PYTHONPATH=. python evaluation/support_assessment36.py output.json` for the frozen assessment. Run the same diagnostic with M52 on PYTHONPATH for its baseline.
- `M53.patch` contains source, focused tests and new diagnostic changes. `evaluation/runtime53.sha256` identifies final runtime files. Prior benchmark receipts remain included.

## 6. Outstanding limits

The native model now grounds the physical/resource interpretation of a modal but does not autonomously decide the intended sense from arbitrary context. Prerequisite inference is bounded to positive atomic generic requirements and a uniquely verified local association. The simulator still has a limited set of explicit guards; absence of a guard or obstruction does not mean full feasibility. Authority, policy, capacity, time and arbitrary learned causal constraints are not yet jointly closed. Current action assessment does not infer generic skill from isolated past occurrences or execute actions. Cross-episode empirical learning and general incremental dependency-local persistence remain incomplete. Published natural-language support comprehension remains weak; the next work should evaluate complete external transcripts and use context for necessity, repetition and sufficiency rather than add isolated language rules.
