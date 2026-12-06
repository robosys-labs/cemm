# Milestone 41 — action learning and unmet-goal retrieval

## Scope and reproduction

M41 extends M40's lexical-definition journal, source-only knowledge bundle, native proof system and procedural progress view. Profile `grounded-episode/41` requires replay of earlier journals; no cross-profile migration is supplied.

```sh
python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/action_learning41.py /tmp/action_learning41.json
PYTHONPATH=. python evaluation/procedures40.py /tmp/procedures41.json
PYTHONPATH=. python evaluation/support_assessment36.py /tmp/support41.json
sha256sum -c evaluation/runtime41.sha256
```

- Full regression suite: 263/263 passed (249 previous + 14 new), 85.030 seconds after the final conflict-handling fix. See `evaluation/test_results41_release.txt`.
- Runtime Python: 12,613 → 12,878 lines (+265; 2.10%). Both seed JSON files byte-identical to M40. No new runtime dependencies or LLM calls.
- Frozen support diagnostic: 30/57 verified obligations, 24/24 problematic turns flagged, zero supported test foils. This is not a general accuracy guarantee. See `evaluation/support_assessment_m41.json`.
- The prior three difficult published procedures remain 0/3 admitted; see `evaluation/procedures_m41.json`.
- Fourteen new focused tests exercise acquisition, proof, restrictions, recursion, retrieval, conflicting evidence, source-only transfer, atomic import, privacy boundary, withdrawal and goal gating.

## Native implementation

1. Explicit positive action definitions (including infinitive forms) are parsed through the existing lexical-definition lifecycle. An independently decoded native action supplies the meaning; a single explicitly grounded object kind can specialize its participant domain. This is bounded alias acquisition, not arbitrary action-schema discovery. Regular single-word inflections and bounded base phrasal aliases are supported; irregular inflections, arbitrary verb phrases, and full multi-participant constraints are not.
2. Lexical participant-domain checks require native type evidence; a failed or missing proof does not extend the concept's domain. Previously incomplete experiences are revisited by journal replay. An observed occurrence does not establish its outcome. Unknown definitions can depend on other unknown definitions and resolve through the existing bounded acquisition loop.
3. `acquire_support` and `seek_support` connect native action gaps and document-derived unknown-action hints to approved source retrieval. A narrowly grounded `verb your object` fragment can trigger investigation, not assertion. New knowledge is validated using a clean source-only world, so a private customer lesson cannot authorize shared acquisition. A definition is not an instruction or occurrence. Source-only bundles carry the raw source definition and provenance; import revalidates and stages the definition and source rows atomically. Replay and withdrawal of prerequisites invalidate dependent interpretations. Source digests check consistency, not authenticity. Competing positive or negated definitions in a candidate batch block admission. A later contradiction of an already admitted alias flags review and leaves prior knowledge active until withdrawal; there is no general automated contradiction adjudicator.
4. `seek_goal` uses `support_progress` and verified local state goals. It stops on supported goals, asks for evidence when the state is unknown, and does not search when a relevant existing action candidate or pending observation remains. For a denied goal with appropriate participant bindings and no such blocker, it constructs an unmet-state learning objective, searches by bound generic topic through the existing retrieval adapter and reevaluates progress. The adapter gets topic labels, not local event or goal proofs. This is not a production privacy guarantee. The host supplies retrieval, approval, bindings and case boundaries. No causal inference from topical participant overlap, success prediction, action execution, automatic planning across arbitrary procedures or natural-language response realization is claimed.

## Targeted published source experiment

The two excerpts were purposively selected, not a blind holdout. Retrieval is a local adapter over two source fragments. The Google Cast fragment omits step numbering and is not an entire procedure. Exact sources and original inputs are preserved in the receipts:

- Linux Information Project, https://www.linfo.org/boot.html — `To reboot means to restart a computer.`
- Google Cast Help, https://support.google.com/googlecast/answer/3249268?hl=en-NG — `Reboot your computer`.

| Check | M40 | M41 |
|---|---|---|
| Adapter topics | computer | computer, reboot |
| Verified native instruction | No | Yes |
| Verified subsequently reported restart event | No | Yes |
| Retrospective occurrence grounding | No | Yes |

M41 admits no situated event from the source instructions alone. The object domain is retained as `computer`; an ungrounded printer occurrence is rejected rather than generalized. A later observed state is still needed to establish success. Proof and native audit receipts: `evaluation/action_learning_m40_baseline.json` and `evaluation/action_learning_m41.json`.

## Authored goal experiment

The initial document describes restarting an offline printer and then checking it if it remains offline. A customer reports the desired online state, both occurrences, and the continued offline state. The adapter receives a `printer` query and returns a second document describing a check followed by connecting the printer to the computer. CEMM recognizes the earlier check and exposes the connect candidate, with the original goal still denied and no new event inserted. This is an example of alternative information seeking, not proof that connecting will achieve the goal. Source content is fictional for testing, not product-specific technical guidance.

## Remaining priorities

- Generalize action acquisition from state transitions and functional definitions, not only explicit aliases of known actions. Ground digital login/session/access lifecycles and phrasal variants.
- Acquire cross-sentence and cross-document procedures, scoped conditions, UI paths and termination criteria; continue testing unmodified support prose.
- Generalize independent episode outcomes with privacy-safe, counterexample-sensitive empirical learning. Cross-customer source knowledge reuse is already supported; empirical generalization is not.
- Integrate a real approved knowledge base and evaluate held-out transcripts, including question utility, outcome correctness and unsupported claims. No live crawling, production-ready isolation or source authenticity guarantee.
