# Milestone 24 — recursive conceptual convergence

## Changes and architectural scope

- `concepts.py`: retain eligible incomplete native meanings with an authenticated source receipt, derive explicit taxonomy closure in a bounded fixed point, settle nominal dependencies using later source-backed head or constituent evidence, and project recovered relationships with both original and later proof dependencies. A candidate head does not count as evidence. Only nonchronological conceptual meanings with nominal holes are eligible; unknown actions, properties, fragments, actual entities, historical occurrences and request/goal/question scopes are excluded. Recovered expressions retain their original logical scope. No effects or actual events are retroactively committed.
- `world.py`, `audit.py`, `grounding.py`, `inspection.py`, `relational.py`, `session.py`: integrate recovery into existing proof, type, learning-target, and inspection paths; verify retained source receipts; separate retained/recovered claims and unresolved gaps; block conflicting acquired positive conceptual frame claims and their parent projections when role constraints are incompatible. Prefix queries reconstruct historical knowledge; withdrawal replays evidence. A report does not credit mere availability of a candidate head as a recovered claim. Role-conflict detection is bounded, not general contradiction resolution.
- `language.py`: retain a previously attested conceptual label as a conceptual complement where the existing adapter recognizes it, even if it is not yet fully typed. This is not a universal concept/instance resolver.
- `situations.py`, `core_seed.json`: add two native selection-facet declarations (`motion.place -> route`, `go.place -> destination`) and a bounded native role-selection fallback for generic WH queries. Distinguish a route from a destination or present location. No new English vocabulary; English overlay unchanged.
- `evaluation/diagnose21.py`: attribute audited `retained_meaning` roots to their source alongside `source_meaning`. Only projected roots with proof dependencies qualify. This is a necessary evaluation extension for recovery, not credit for storing fragments.

## Executed regressions

115/115 unittest tests passed in 14.350 seconds; all 107 previous tests retained unchanged. Eight new invariants check actual dependency recovery, recursive taxonomy, constituent composition, preservation of negative/conditional/possible scope, historical prefix verification and withdrawal, incompatible later classification, native route answers, and rejection of altered retained receipts. No test removals.

Earlier controlled scores: 21/21 original, 17/21 vocabulary holdout, 20/20 directional, 60/60 reviewed lexical. See current `*24*` evaluation receipts. Historical water-cycle structural results unchanged (3 complete, 4 partial, 4 unresolved); old directional external set unchanged (0 grounded, 1 partial, 6 unresolved, 1/4 native probes). No controlled performance comparison is claimed.

## Frozen constructed mechanism trial

Runtime hash recorded in `evaluation/runtime24.sha256` before selection/execution of this evaluation. `convergence24.py` specifies deterministic previously unused nonce labels, 12 sessions / 28 sentences / 24 obligations and 24 foils. Four sessions each for motion dependency, recursive dependency, and constituent dependency. No explicit lexical lessons. Same gold/evaluator against M23 and M24. This is a constructed mechanism test, not arbitrary external prose. A positive must be source-supported, complete and independently replay-verified; a supported incorrect foil fails the obligation. All-word and nonfunction-word percentages are lexical availability, not contextual comprehension.

| Metric | M23 | M24 |
|---|---:|---:|
| Initial first-sentence word availability | 44/64 (68.75%) | 44/64 (68.75%) |
| Initial first-sentence nonfunction availability | 20/40 (50%) | 20/40 (50%) |
| All reads, pre-read word availability | 84/124 (67.74%) | 84/124 (67.74%) |
| All reads, pre-read nonfunction availability | 40/80 (50%) | 40/80 (50%) |
| Immediately verified obligations | 4/24 | 4/24 |
| End-of-session verified obligations | 4/24 | 22/24 |
| Sessions with every gold obligation verified | 0/12 | 11/12 |
| Supported incorrect foils | 0/24 | 0/24 |
| Actual events | 0 | 0 |
| Concrete entities | 1 | 1 |

The failure is retained: “A zljmiqnc is zssarcqj device. Zssarcqj is machine.” The latter sentence treats the previously encountered label as a scene instance instead of a conceptual kind. Both associated classification probes fail, and an unintended concrete entity appears in both versions. The other 11 sessions verify their obligations, but not all their source sentences are classified as fully grounded (M24: 19 grounded, 9 partial). This is an important remaining concept/instance identity problem; no success is claimed for arbitrary compound meanings.

## Ordinary external prose

Previous exposed 12-sentence corpus, same 14 gold obligations: M23 and M24 both 3/14 source-backed complete verified, 0/4 supported foils, 1 grounded / 1 partial / 10 unresolved. Lexical availability 71/126 (56.35%), nonfunction availability 30/85 (35.29%), native alignment estimate 4/126 (3.17%). Only 4 obligations mapped; all 14 remain in the denominator. No improvement on this development corpus.

New purposive unrestricted sample, selected after runtime freeze: NASA comet glossary (two sentences), NOAA tsunami explanation (two sentences), and DOE battery explanation (one sentence). Exact source excerpts, URLs, pre-read word inventories, gaps and fixed gold obligations in `evaluation/convergence_m23.json` and `evaluation/convergence_m24.json`. No tuning after the trial and no outcome-based exclusions. Evaluate at each read and again at passage end. This is a small diagnostic sample, not a representative population estimate.

| Passage / sentence | All-word availability | Nonfunction availability | M24 result |
|---|---:|---:|---|
| Comet 1 | 81.82% | 66.67% | unresolved |
| Comet 2 | 60% | 33.33% | unresolved |
| Tsunami 1 | 50% | 14.29% | unresolved |
| Tsunami 2 | 81.25% | 57.14% | unresolved |
| Battery 1 | 45.45% | 25% | unresolved |

Both runtimes: 39/60 (65%) available source words; 13/34 (38.24%) available nonfunction words; 0/5 fully grounded; 0/11 verified obligations, including 9 unmapped obligations; 0/2 supported mapped foils. The fresh sample does not demonstrate unrestricted generalization. High lexical coverage still does not guarantee native composition. Remaining barriers include creating a conceptual identity inside a complex definition, composition of noun modifiers and relative clauses, material/causal/quantity meanings, and induction of unfamiliar relations. This trial tests ordinary prose without adaptation and intentionally does not supply missing knowledge.

## Release limitations

No arbitrary relation induction, no general conversational/world simulation, no full natural-language parser. Recovery currently has bounded nominal scope and is not an independently validated dynamic physics simulator. The new role-query fallback is restricted to declared native roles and supported complete evidence. No performance claim for convergence at large scale; closure work must be profiled on larger passages. Journal profile 24 requires replay into a new database. No automatic migration. Existing seed changes are limited to two native query selection-facet declarations. No new English lexicon entries. Older receipts preserved, but not treated as freshly run unless explicitly stated above.
