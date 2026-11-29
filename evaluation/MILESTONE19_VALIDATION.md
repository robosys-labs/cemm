# Milestone 19 — validation and architectural review

## Alternate branch review

Inspected `CEMM_Grounded_Milestone_16 (1).zip` alongside the M18 mainline.
The alternate separates `core_seed.json` and `language_en.json`, contains a
416-line perception adapter, supports reviewed direct word bindings, and uses
native role constraints and token ownership to constrain interpretation. Its
README describes a 171-test retirement, an 11/11 support panel, and a separate
verification artifact. The supplied archive contains runtime and README, not
those tests or the verification artifact. Those reported figures were not
independently established here.

Adopted: seed separation, explicit word-to-native pieces, conservative scope
ownership, positive situation-link projection, independent typed query variables,
state restriction ownership and bounded participant assignment. Reused the
existing native admission, learning journal, answer and proof verification.
Did not merge the whole perception parser or its speculative lexical ranking.
That would duplicate the mainline English decoder and bring in older behavior.
Native mode is an experimental alternative lexical front-end, not a second truth
engine and not an implemented unified whole-prose constraint worklist. It uses
only stable base contract bindings. The English decoder continues to use its
language-specific grammar and a merged seed; separation is not full elimination
of surface contracts from frame specifications.

## Development example and correctness

The DOE heat-pump example from the alternate README was independently ingested.
M18 failed whole-clause interpretation (`invalid_kind`). M19 verified all three
predeclared questions. It maintains the comparison to a refrigerator, the use
of electricity and the intended transfer of heat with independent cool-origin
and warm-destination restrictions. No actual event is introduced. A completed
occurrence question remains unsupported. The source is a reused development
example, not unseen evidence.

For an introduced account, `The account is locked and unfamiliar.` retains the
locked assertion and a property hole in a conjunction. The query for the locked
state has `status=supported`, `proof_verified=true`, `complete=false` due to
conservative outstanding-gap coverage. An analogous disjunction does not assert
that the account is locked. We have not relaxed coverage to force a pass.

## Frozen lexical experiment

`evaluation/runtime19.sha256` was recorded before generating fresh nonce
vocabularies and selecting the external source excerpts. All hashes were
rechecked. `generalization19.py` uses a deterministic RNG and three alphabets
(Latin accented, Greek, Cyrillic), eight schemas (state, opening/closing,
placement, transfer), enumerating all masks in each declared band. Each atomic
input has 2–5 words, no hidden articles or grammatical markers. Reviewed kinds
refer to already-known world categories; unknown words are taught directly as
native pieces. Native types determine unambiguous binary roles; for placement
and transfer the reviewed action binding supplies an explicit participant-role
order when types alone do not suffice. This is not an experiment in learning new
world categories from raw prose, arbitrary natural-language grammar, or
autonomous word discovery.

| Unknown fraction of all words | Cases | Correct missing-word questions | Exact canonical meaning and verified answer after teaching |
|---|---:|---:|---:|
| 50% | 16 | 16 | 16 |
| 60% | 20 | 20 | 20 |
| 66.7% | 6 | 6 | 6 |
| 75% | 8 | 8 | 8 |
| 80% | 10 | 10 | 10 |
| Total | 60 | 60 | 60 |

The original receipt `generalization_m19_precanonical.json` scored 58/60 exact
graph matches, even though all 60 verified their expected positive queries.
The two failures used `state(open=false)` in the expected term; the native
algebra normalizes that to `not(state(open=true))`. The evaluator was corrected
to canonicalize only the expected graph using the existing algebra (not the
runtime or the source). Both raw and canonical match flags remain in the final
receipt. No test case was removed, and the pre-correction receipt is retained.
A passing case requires exact canonical graph, supported complete verified
native answer, no unresolved gaps, unchanged source, exact missing-word list,
correct initial lexical count, and no supported foil before or after learning.
No case asserts a complete atomic claim before all missing words are clarified.
This is good reviewed acquisition/closure evidence, not autonomous 60/60
comprehension at incomplete grounding. Initial ingestion median by band is
approximately 0.7 ms; excludes setup, clarification, replay and verification.
The experiment is purposive, synthetic and bounded, not a statistical estimate
of open-domain accuracy.

## External prose (unchanged, fresh evaluation)

Eight sentences across seven excerpts, selected and annotated after the runtime
freeze. Text from USGS, NASA, DOE and CDC; the source URLs and full obligations
are in `generalization19.py` and JSON receipts. One source's scientific notation
is represented in the retrieved plain-text form `10^{15}`. The solar excerpt
contains two consecutive sentences. No lessons, seed additions or runtime
changes were made to fit these sentences. The same evaluator was executed on M18.

| Outcome | M18 | M19 |
|---|---:|---:|
| Grounded sources | 0/8 | 0/8 |
| Partial sources | 1/8 | 1/8 |
| Unresolved sources | 7/8 | 7/8 |
| Verified positive native probes | 0/2 | 0/2 |
| Incorrect supported foil probes | 0/2 | 0/2 |

Only two native positive probes and two foils were attempted. Other obligations
are recorded but not automatically scored, because the required relationship
representation or evaluator is incomplete. Zero supported foils does not
establish overall correctness. The small corpus is not random or independently
annotated. It includes comparisons, composition, quantification, intended
function, possession and compound/possessive nominal descriptions.

Failure trace: comparative copular complements; complex nominal budget; unknown
action `all` when quantification should own scope; unresolved possessive/perfect
construction for zero-count assertions; unknown `store`; missing Moon reference.
The diagnostic lexical report is not itself a semantic graph or a measure of
semantic completeness. In particular the density sentence recognizes 13/17
reported tokens yet retains no complete meaning. The native mode is not an
English parser fallback and cannot be used to claim improvement on these inputs.

## Prior controls and performance

- 36/36 invariant tests (28 retained + eight new). No historical test removal.
- Previous masking development: 21/21; vocabulary holdout: 17/21.
- Prior frozen directional experiment: 20/20 across unmasked and masked bands.
- Prior eight-sentence development corpus: 5 grounded, 3 unresolved.
- Prior eleven-sentence corpus: 3 complete structural graphs, 4 partial,
  4 unresolved (structural score not independent semantic correctness).
- Prior seven-sentence fresh control: 0 grounded, 1 partial, 6 unresolved,
  1/4 verified positive probes. No improvement.
- Seven-run median reading time on the two old development corpora:
  M19 81.611 and 105.660 ms; historical M18 83.666 and 120.398 ms.
  These are separate historical runs, not a controlled concurrent comparison.
- Source size: 7,944 -> 8,258 physical Python lines (+314, 3.95%); two new
  runtime modules (`native_pieces.py`, `seed.py`), no new dependencies.

## Next fundamental work

The strongest remaining blocker is not token recognition. The English adapter
still requires too much local clause/nominal success before semantic constraints
can operate on the situation as a whole. The alternate's full-ownership checks
are necessary for admission but insufficient for incremental understanding.
The next work should place each anchored fragment in a scope-owned shared
constraint worklist, retaining incompatible alternatives, unknown operands and
cross-clause identity until native contracts converge. Candidate pruning should
be driven by type, logical scope, relation and world-state feasibility rather
than by surface-form ranking. A separate held-out corpus with obligation-level
annotation must distinguish initial grounded claims, clarification success and
subsequent transfer to new sources. Avoid expanding the grammar to match this
particular external control. Broader semantic convergence and unrestricted
natural-language reading remain unsolved.

Journal profile is 19; existing older journals require replay into a new one.
No automated migration. See README.md for reproduction commands.
