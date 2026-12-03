# CEMM Grounded M116 — recursive local comprehension

## Scope and baseline

This iteration starts from the exact delivered `CEMM_Grounded_Milestone_115.zip`. The objective is dependency-local composition using the existing unified native meaning layer, not a new parser or a larger seed vocabulary. The source-relative reader, World, native terms, proof checker, dependency graph, acquisition and journal remain the authorities. Six runtime modules changed; seed JSON and runtime dependencies did not change.

## Investigation: exact failure boundaries

1. **`Grounder.clause`, situated definite inside a subordinate.** The descriptive-scope test compared `the box` to the stored label `box`. It could set `is_kind=True` even though the current passage had already addressed that entity. The outer reference and the subordinate property bearer then differed. M116 checks the article-free nominal surface against the existing registry before choosing the category interpretation. It still refuses ambiguous definite references; it does not pick the latest one arbitrarily.
2. **`situations.grounded_subtrees` and `transitions.frame_projections`.** The existing positive composition path exposed conjuncts under AND but not under narrated PAST. A complete historical conjunction was readable as a partial description rather than yielding a native component proof; an incomplete conjunction could lose its independently understood properties. M116 distributes the existing past wrapper over positive conjuncts, retaining the exact signed children. It does not distribute through OR, NOT or nonfactive modality. The same frame-projection mechanism is used by native proof construction and the independent proof auditor.
3. **`meaning_graph.complete_native_island` and `composition.compose`.** A whole-island pronoun exclusion prevented a fully explicit past temporal subordinate from contributing any candidate when the matrix contained a dependent reference. For bounded initial factive temporal subordinates, the existing composer now retains the independent past root and an exact opaque matrix span; the native temporal attachment stays in the candidate. No guessed pronoun binding enters this fallback. Eligibility also recognizes independently owned open descriptions beneath positive siblings rather than requiring every sibling to be an owned operation. An entirely open candidate remains nonlexical. This is not arbitrary discourse-clause splitting or complete joint resolution.
4. **`Grounder.pred`, open copular coordination.** The coordinated state path required at least one recognized state adjective. Two unknown explicitly delimited descriptors consequently fell into unresolved nominal classification. The continuous-partial provider now retains unresolved property labels, owned by the subject and under the original scope, as a candidate. The original decoder's alternative remains available. No dimension, taxonomy or meaning is learned from this alone.
5. **`reading.marked_operands`, nested attachment.** In `... glents from the top of the old cabinet to the bottom of the blue shelf`, the preceding version flattened all four markers into independent roles. M116 preserves that candidate and all bounded combinations of folding `of` into its preceding nominal span. Each fold first tries the production nominal constructor. If the relation is unavailable, the existing `restricted` and `unresolved_fragment` terms retain the owner, complement, original span and marker, not an inferred part-of relationship. All branches stay under the unresolved attachment. The four-marker cap makes the fold search at most eight combinations, with reuse of decoded subspans. This does not cover every possible marker or more deeply coordinated grammar.

## Paired local diagnostic

`evaluation/local_composition116.py` is an authored, development-used diagnostic, run unchanged against the extracted M115 and final M116. It is not a blind benchmark. It supplies 31 questions over 13 passages, including fresh vocabulary and alternative temporal connectors. Raw answer objects, source alternatives, timing and engine event/record counts are in `evaluation/local116_m115.json` and `evaluation/local116_m116.json`.

| Target | M115 | M116 |
|---|---|---|
| 8 locally known historical properties | 0 supported, 4 matching partial descriptions, 4 misses | 8 supported, native proofs verified |
| 5 unfamiliar descriptors | 1 matching partial description, 4 misses | 5 matching partial descriptions |
| 1 explicitly opposing historical description | retained | retained |
| 17 unsupported/ambiguous/scope controls | 17 abstentions | 17 abstentions |
| Native attachment layouts for two independent `of` dependencies | 1 flat layout | 4 layouts (flat, either fold, both folds) |
| Durable executed events / durable world records in probe | 0 / 0 | 0 / 0 |

An unknown descriptor answer remains `partial_description` with `conditional_on_interpretation=true`, `support_verified=false`, and `committed=false`; strict readout abstains. A supported local native proof establishes agreement within the source interpretation, not independent real-world verification. The negative past example is kept as an opposing description rather than interpreting an observed negative at one past time as proof that the positive proposition never held.

Examples:

- `A child had a box. While the box was blue and warm, she frinted a bag.` Both historical properties now have local native proofs, while the identity of `she` and meaning of `frinted` remain open. Current-state questions remain unknown.
- `A box was blue and driff.` Blue is supported; `driff` is a matching partial description only. No present blue state follows.
- `The water was still and clear.` Both source descriptors are retained even though their dimensions and native semantics are not known.
- A conditional or counterfactual `If ...` or `As if ...`, a generic present temporal subordinate, a disjunction, a possibility, and an ambiguous definite all retain their uncertainty.

## Frozen broader prose, unchanged manifest and grader

| Metric | M115 | M116 |
|---|---:|---:|
| Fully correct automatic grades | 9/25 | 9/25 |
| Partial grades | 0/25 | 1/25 |
| Missed | 15/25 | 14/25 |
| Incorrect according to frozen grader | 1/25 | 1/25 |
| Appropriate abstentions | 10/10 | 10/10 |
| Units with any native graph candidate | 17/42 | 18/42 |
| Units with lexical native graph candidate | 14/42 | 14/42 |

The newly retained graph is the dog-fable sentence `As the water was still and clear, he stopped to take a look at it.` The question `Was the water clear?` changes from unknown to matching `partial_description`. The unknown adjective is not seeded or claimed to be grounded. The existing grader counts this as partial, appropriately. The earlier beaver-purpose grader defect still applies equally to both versions; the frozen automatic grade is not changed. There is no improvement in fully correct external-prose comprehension. This is a local retention/semantic projection repair, not broad language mastery.

Existing diagnostic comparison: all 44 narrative question status/outcome pairs match M115 (31/34 positive, 10/10 controls under its unchanged review rubric). English composition remains 26/29, direct native composition 24/27, 29/29 controls per interface. Continuous dependency remains 17/17 answerable, eight abstentions, one conflict; its learning protocol completes. The raw receipts are included.

## Regression tests and performance

The pre-existing suite originally reported a single exact-tier failure: `test_nested_past_states_are_not_current_and_remain_locally_readable` expected a known historical property to return only `partial_description`; the new native projection correctly produces `closed_agreement` with `proof_verified=true`. The old expectation was intentionally updated to require the stronger proof while retaining the historical-scope, opposing-description, and no-commit checks. No behavioral test was removed. Seven additional behavioral tests check independent known/open siblings, temporal identity continuity across three connectors, unfamiliar descriptors, nonfactive scopes, direct native signed scope projections, exact nested attachment choices and revision/reopen. See `tests/test_recursive_local_m116.py`.

The final complete suite passes **226/226 tests** (124.089 seconds). Its log is `evaluation/tests_m116.log`.

The paired local diagnostic measured total read times of 989.20 ms (M115) and 1,104.08 ms (M116), and total question times of 2,365.67 ms and 2,471.95 ms respectively. These were single local runs under shared execution, not controlled performance benchmarks. Retaining alternatives does add computation; no latency or throughput improvement is claimed. The existing reading episode and work-unit limits remain.

## Next confirmed foundational issue: source/query operand identity

A fresh trace is included in `evaluation/remaining_operand_mismatch_m116.json`. For `A child had a cup of water. The child went home.`, the source graph already contains `past(has(subject=child-address, object=filled(subject=cup-kind, content=water-kind)))`. Asking this exact native term succeeds with verified proof. But `Did the child have a cup of water?` becomes `exists(@possessed : kind("cup of water"), past(has(child-address,@possessed)))`, i.e. a flat category and an existential over instances. The two operands are not equivalent. The English question fails despite successful reading. This requires a shared recursive operand interpretation for both reading and questioning, distinguishing a descriptive relation from an actual instance existential, while maintaining alternatives and source-addressed participants. Do not address it by adding a literal alias or treating all containers as their contents.

Other remaining failures: irregular inflections without acquisition evidence (`took`, `bought`); unresolved nominal material/part and purpose structures; location ownership of `near`; nonfactive dialogue/permission; long-form causal and meaning-valued operands; generalized joint dependency resolution across arbitrary embedded clauses. The independent-subordinate repair is limited to the existing bounded native temporal composer; the general candidate-generation and semantic-activation bottleneck remains visible in 24/42 frozen units without graph candidates. No new seed entries were introduced to target these passages.
