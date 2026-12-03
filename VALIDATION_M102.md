# M102 — continuous attention over incomplete native role terms

## Scope and implementation
M101 required an admitted relationship or a recognized unresolved action to activate important role addresses. M102 retains a bounded native role frontier before clause decoding. It is not a replacement parser or a complete joint inference engine.

- `meaning_search.py`: source-addressed opaque nominal recognition from native operand patterns; role-domain prioritization with contextual attention; bounded native term construction using role compatibility, local attachment, nonoverlap, and native constraints. Missing roles remain variables with separately recorded native requirements. Adjacent coordinated frames can share a local controller. Explicit matrix modal terms retain the native modal wrapper. Every frontier record is scope-open, not asserted; truncated domains cannot supply independent role evidence.
- `meaning_graph.py`: weak independent attention at role addresses shared by retained frame alternatives, with scope and source-ownership restrictions; prior bare nominal familiarity from those addresses; role-prioritized composition; a complete explicit modal term may enter the existing open-scope graph path. No role term establishes existence, action occurrence or category membership.
- `language.py`: share the native modal constructor between the ordinary decoder and frontier.
- `continuous_meaning.py`: use the existing work limit and learning-needs/journal interface, including source addresses for role-owned unresolved categories.

Four existing runtime files, net +161 lines (line counts 840→853, 2281→2285, 1786→1809, 747→868). No new seed vocabulary, runtime modules, dependencies, or language data. The existing serial providers remain; this is an early integration boundary, not full unification.

## Frozen external evaluation
Manifest SHA256: `3d7e90e303695f100af63de12ba2af8e8883c174882c3f0920a929ed182c5dea`.

| Metric | M101 | M102 |
|---|---:|---:|
| Graded correct answers | 6/25 | 6/25 |
| Strict correct answers | 4/25 | 4/25 |
| Appropriate abstentions | 10/10 | 10/10 |
| Units with lexical graph candidates | 12/40 | 13/40 |
| Units with open native contracts and no graph candidate | 15 | 14 |
| Active integrity tests | 72/72 | 76/76 |

15/40 source units now carry one or more native role frontier terms. Among the 15 previously uncomposed operation-bearing units, 10 now have such terms (final implementation; preliminary count was 11). This is coverage, not an accuracy count. The corpus consumed 23 role-assignment checks; no role frontier reported exhaustion. New scope-open candidate from the beaver passage: “One family can build multiple lodges in a single territory.” Native modal_unspecified wrapping create(family, multiple lodges); count and territorial attachment unresolved, plurality opaque, no new verified answer. Existing frozen phrase scorer still rejects the structured purpose answer; no scoring changes. The frontier can retain spurious nominal attachments (e.g. mr as a place in quoted narrative and monthly basis as an operand of help), so improved frontier coverage must not be confused with improved comprehension. Fourteen units still fail to produce a graph candidate despite active contracts. The financial passage remains uncomposed.

Receipts: `evaluation/realistic102_m102.json`, `evaluation/activation102_m102.json` and their logs. M101 comparison receipts remain in the distribution.

## Paired authored diagnostics
Run `PYTHONPATH=/path/to/M101 python evaluation/role_attention102.py evaluation/role_attention102_m101.json` and `PYTHONPATH=. python evaluation/role_attention102.py evaluation/role_attention102_m102.json`.

1. “A child opens a box under a table. A child daxes a box.” Neither version decodes the first entire clause into a graph candidate. M101 predicts open (0.2); M102 retains the open(child, box) role term and predicts open (0.5) and close (0.1) through the existing native effect-dimension activation mechanism. Scores are uncalibrated activation values. Both retain an unresolved action and do not assert either interpretation. The explicit lesson “daxes means closes.” advances the knowledge revision, but the subsequent existential natural-language query “Does a child close a box?” stays unknown in BOTH versions (no_native_proof, one scene claim after teaching). This is an unresolved end-to-end retrieval/composition failure, not a successful correction demonstration. No events were executed.
2. “A person can build norvel in a territory. A child had norvel.” M101 possession query before teaching unknown; M102 partial agreement. One approved-source category lesson (“Norvel is a device.”) yields closed agreement in both readers. Withdrawing the lesson returns M101 to unknown and M102 to partial agreement; the earlier provisional role familiarity survives without an acquired category. No modal fact is asserted. The M102 learning-needs output includes the role activation source address.
3. “A child eats and drinks in a room.” M102 retains separate native eat/drink terms with the shared child controller and open object roles, not positive assertions. It does not answer that the child eats food from these terms.

These are controlled development examples, not held-out performance estimates. The new tests exercise partial role ownership, conditionality, context and learning/withdrawal. See `tests/test_role_attention_frontier.py` and `evaluation/role_attention102_m101.json`, `evaluation/role_attention102_m102.json`.

## Learning and integrity
Final active suite: `python -m unittest discover -s tests -v` — 76 tests passed in 27.336 s (`evaluation/tests102_active.txt`). Retired brittle benchmarks were not reinstated. Adaptive92: 5/6 teaching, correction, transfer and restart retention; approved external definition acquisition 2/2; zero stale, foil or scope positives. Adaptive93: 4/4 consequence learning, correction, transfer and retention; zero stale effects, unconditional positives, incorrect scope and events. See `evaluation/adaptive92_m102.json` and `evaluation/adaptive93_m102.json`. No production latency improvement claimed.

## Next decision
The unchanged answer score is the decisive finding. Do not keep extending providers just to increase candidate coverage. Consolidate the frontier and existing native graph into a shared owner- and scope-aware dependency computation, and diagnose native query projection separately. Test removal/ablation of the serial recovery routes against the same frozen corpus and separately selected prose. Retain uncertainty locally and preserve independent verification and knowledge withdrawal. Generalized instance identity, recursive scope ownership, backward convergence and learned attention remain incomplete.
