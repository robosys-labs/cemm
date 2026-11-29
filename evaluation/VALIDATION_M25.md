# Milestone 25 validation — uncertainty and self-learning

## Findings and changes

- **Concept identity:** M24's final failed constituent-dependency case treated a word previously encountered inside a compound as a concrete instance. M25 consults retained, authenticated nominal provenance to recognize the conceptual reading of a later explicit classification. The attestation is contextual identity evidence only, not a type proof. Actual existing references are not replaced. The earlier classification still requires source-backed recovery; withdrawing the definition removes the derived support.
- **Supported fragment versus complete answer:** `verify_support` independently reconstructs the answer at its journal revision, checks audit and native proofs, and rejects changed receipts, provisional references, tentative interpretations and unresolved query references/modalities. `verify` still requires complete coverage. `assess` separates supported partial answers, disputes, tentative answers and unresolved requests. Natural route/function/affordance selection can return supported incomplete queries, not pretend full coverage. Questions are budgeted and ranked by direct native reference/predicate overlap and shared dependencies, with a conservative relevance filter for partial answers. This is a heuristic, not mathematically optimal question selection.
- **Transition algebra:** extracted atomic slot-write validation to the existing transitions module. Real world writes and speculative writes use the same typed state, exact arithmetic, reference and cycle checks. Added standard mL unit alias to the existing unit table. Effects use a pre-state read function. The independent transition audit is retained. Hypothetical guard evaluation distinguishes satisfied/violated/unknown/disputed. Observation-based action candidates now use these guards and the same atomic write validator; candidate rankings remain hypotheses, not observed causation. A source-reported occurrence remains distinct from a predicted attempt and can have unmodeled prerequisites.
- **Sequence rehearsal:** finite isolated overlay; explicit participant kinds can come from source-acquired concepts. Source state is used only where complete source-relative coverage supports it; old state after an unresolved event is not assumed current. Missing quantities are not zero; impossible effects are rejected atomically; unspecified possible effects invalidate the corresponding hypothetical slots. No actual world entity, event, history, claim or journal record is created. This is a bounded deterministic transition profile; no branching search, full physics, energy balance or autonomous construction of arbitrary new effect programs. Sequence rehearsal conservatively refuses any active tentative source assumption.
- **Logical rehearsal:** existing signed proof engine accepts explicit hypothetical authority only in a dedicated opt-in mode. Ordinary verification excludes that authority. Rehearsal uses audited source projections, excludes tentative/provisional source roots, records explicit assumptions used and source traces, and identifies contradictions. The caller supplies propositions to assume and questions to test; general automatic hypothesis discovery and linking all learned rules to arbitrary physical trajectories are not implemented.

## Executed regression and learning results

| Test | M24 | M25 |
|---|---:|---:|
| Unit/invariant tests | 115/115 | 127/127 |
| Controlled vocabulary recovery | 21/21 | 21/21 |
| Vocabulary holdout | 17/21 | 17/21 |
| Directional controls | 20/20 | 20/20 |
| Native lexical controls | 60/60 | 60/60 |
| Constructed conceptual convergence | 22/24 | 24/24 |
| Constructed sessions passing all obligations | 11/12 | 12/12 |
| Constructed actual events / concrete entities | 0 / 1 | 0 / 0 |
| Older 12-sentence exposed external corpus | 3/14 | 3/14 |
| M24 five-sentence exposed external corpus | 0/11 | 0/11 |

The constructed convergence sample was selected in M24 and is now development evidence. No explicit vocabulary teaching was provided. First-sentence lexical availability was 44/64 (68.75%), nonfunction availability 20/40 (50%). Across the 28 sentences, prior availability was 84/124 (67.74%), nonfunction 40/80 (50%). Initial obligations 4/24; final obligations 24/24; supported mapped foils 0/24. Scores are unchanged strict source-supported complete proof checks, not partial-answer credit. The old 12-sentence sample has 71/126 (56.35%) all-word and 30/85 (35.29%) nonfunction availability. M24's five-sentence corpus has 39/60 (65%) and 13/34 (38.24%) respectively. Unmapped obligations remain failures. See complete receipts, not just summaries.

## Constructed demonstrations

`demonstration_m25.json` preserves exact inputs, before-read coverage, proof traces and scenario state. The invented rule-chain device has first-sentence 80% word availability; following two rules have 100%. A hypothetical activation supports connectivity through two source rules; it is not actual connectivity. Reading the activation observation licenses source-relative support. In the native scenario, 2 L of volume is transferred in two steps (500 mL then 1.5 L); attempting a further 1 L is incompatible, and the final valid hypothetical state remains 0 L / 2 L. The scenario supplies initial quantities and requested actions; text supplies the new container category. No physical event is recorded. The partial-answer demonstration returns space as the supported route of radiation despite an unrelated unknown action, without asserting exhaustive coverage or requesting its definition.

## Fresh purposive external diagnostic (both M24 and M25)

The runtime fingerprint was recorded before the diagnostic was executed. Six previously unused educational sentences from five public pages were chosen purposively for definitions, functions, group composition, comparison and cross-sentence reference. This small set is not representative or a statistical estimate. No source-specific runtime tuning or additional lessons followed the test. Both M24 and M25 were run with the same evaluator and obligations. One print-only field-name error was corrected in the evaluator (no scoring/runtime changes).

| Text topic | All words available before reading | Nonfunction words available | Verified obligations (both) |
|---|---:|---:|---:|
| NIST thermometer | 88.89% | 80% | 3/3 |
| NASA light bank | 81.82% | 60% | 0/2 |
| NASA gasoline classification | 50% | 0% | 0/1 |
| NASA urban heat island | 64.71% | 50% | 0/2 |
| USGS water storage | 78.57% | 57.14% | 0/1 |
| USGS water phases | 100% | 100% | 0/1 |

51/65 total words (78.46%), 21/35 nonfunction (60%). One grounded sentence, one partial, four unresolved. Three of ten obligations verified in both versions, four mapped, six unmapped; zero of three mapped foils supported. Only the NIST case passes all its obligations: classification, measurement function and measured temperature. Its lexical gap is the word thermometer. The 100% available sentence still lacks the resolved reference in context; lexical availability is not comprehension. No new unrestricted generalization improvement is claimed. Source URLs, exact excerpts, obligation mapping and traces are preserved in `evaluation/fresh_prose_m25.json` and `evaluation/fresh_prose_m24_comparable.json`.

## Footprint, performance and remaining priorities

Runtime: 25 modules in both versions; 9,769 -> 10,076 Python source lines (+307, +3.14%). Both core and English seed JSON are byte-identical. No runtime dependency additions or removed previous tests. Twelve new invariant tests verify source identity, partial proof integrity, bounded clarification, signed hypotheses, source-acquired rules, quantitative conservation and atomic failures, guards, state invalidation, containment and stale-state handling. Performance timings in regression receipts include parallel contention and must not be treated as a controlled speed comparison. New simulations and proof reconstruction perform additional work. No full simulation scalability benchmark has been established. Journal profile 25 requires replay; automatic migration not implemented.

Next priorities: compose explicitly source-learned functional/causal models into reusable native interaction contracts, use incomplete meaning graphs to drive evidence-seeking hypotheses, support branch comparison and bounded search without promoting predictions to facts, resolve nominal/role/reference defects in naturally worded high-coverage text, and evaluate retention/reuse on longer passages with query-local clarification costs. Do not target arbitrary zero-clarification comprehension as the acceptance criterion; measure truthful grounded acquisitions, partial support, incorrect support, questions required, and subsequent reuse.
