# Milestone 20 — validation and architectural findings

## Scope

Milestone 19 is the baseline. The development goal is a meaning-first
interpreter which retains scoped semantic fragments, uses native contracts to
constrain unknown pieces and acquires them only on justified evidence. A
recognized surface form is not a verified contextual meaning. All runtime
changes are contained in existing modules. Runtime Python LOC: 8,258 -> 8,438
(+180; 2.18%, including documentation and diagnostic code). No seed growth.
The prior README and validation are retained in evaluation/.

## Implementation

1. `inspection.source_coverage` builds on the existing lexical index and
   exposes exact source word spans. A maximum nonoverlapping match chooses
   compound spans without counting a source word twice. It distinguishes
   function words from all other words, counting unknown words in the latter
   denominator. It counts a possible lexical binding, not its contextual
   correctness. Conservative coverage can undercount known constructional
   operators and multiword grammatical forms. An inflection candidate can
   count as available even if that interpretation is invalid in context.
   The `include_prefix` report replays the current revision; use real pre-read
   capture for independent tests. In this sample there are no lessons or
   later edits. Initial coverage is before each read; final source status and
   query probes are after the document, allowing normal contextual continuity.
2. `grounding.contract_action_options` maps recognized attachment markers
   onto existing frame role declarations and invokes native role constraints.
   `shared_action_options` intersects candidate domains of repeated unresolved
   actions. It is bounded (512 assignments per use, at most 16 uses) and never
   presents an incomplete search as complete. A common frame is a conditional
   hypothesis, not evidence that all uses are monosemous. Empty domains remain
   unresolved. The existing clarification/replay path exposes the suggestions.
3. `composition` retains independently scoped positive operands in selected
   incomplete comma-delimited conjunctions and causal complements. It will
   not project a disjunction, invent an antecedent or assert a purpose as an
   occurrence. A supported sibling proof does not certify the whole source.
4. After the initial holdout, the morphology trace revealed that exact unknown
   singular labels ending in s were truncated. `Grounder.nominal_head` now
   preserves explicit singular and previously known exact labels, and only
   normalizes unmarked labels to known category stems. `singular` remains a
   surface morphology hint, not an identity operation. Explicit type/kind/sort
   classification licenses an opaque category label in the declared nominal
   scope. It does not manufacture a category ancestry or physical properties.

## Freeze protocol and receipts

Initial runtime frozen before selecting the 12 external sentences and
controlled nonce vocabulary. `runtime20_initial.sha256` identifies it;
`restore_initial20.patch` restores it from the final release in a separate
working copy. The original `generalization20.py` hash is retained in
`holdout20.sha256`. The same coverage instrument and gold evaluation are run
against M19 and M20. The source selection is purposive, not representative of
all prose. The runtime is final-frozen after inspecting initial results.
No test, seed or gold obligation was changed to obtain the final rerun score.
The final repeat is development evaluation, not an independent new holdout.

| Receipt | Purpose |
|---|---|
| fresh_external_m19_comparable.json | M19 with common coverage instrument |
| fresh_external_m20_initial.json | first frozen M20 unrestricted run |
| fresh_external_m20.json | final M20 rerun, after morphology/classification fixes |
| shared_sense_m20_initial.json | first frozen 12-pair controlled run |
| shared_sense_m20.json | final 12-pair controlled rerun |
| test_results20.txt | final 44 invariant tests |
| milestone20_results.json | original controlled development corpus |
| holdout20_results.json | earlier vocabulary holdout |
| generalization_m20_directional.json | earlier directional benchmark |
| generalization_m20_lexical.json | earlier native adapter benchmark |

## New unrestricted sample

Nine excerpts, twelve original sentences from USGS, NASA, DOE, NWS and CFPB.
No supplied teaching or vocabulary modification. The exact texts, URLs,
per-sentence raw spans, gaps, gold obligations and native probes are in the
harness and JSON receipts. No outcome-based exclusions. Four of fourteen gold
obligations have mapped positive/foil native probes; the other ten count as
unverified, not as passes. The evaluator cannot independently certify all
possible native representations. Replay verification is not independent proof
of linguistic fidelity; the human-written gold propositions supply the expected
meaning. The initial supported Sun/object proof was already in seed knowledge
and does not establish source comprehension. The final new verified fog taxonomy
claim has source provenance but its root category remains ungrounded.

| All-word initial availability | Count | Fully grounded, initial M20 | Fully grounded, final M20 | Partial, final M20 |
|---|---:|---:|---:|---:|
| 20–<40% | 4 | 0 | 0 | 1 |
| 40–<60% | 4 | 0 | 0 | 0 |
| 60–<80% | 1 | 0 | 0 | 0 |
| 80–100% | 3 | 0 | 0 | 0 |

Exactly 6 sentences have initial availability in the inclusive 50–80% band.
None fully grounds. Only two sentences have nonfunction availability >=60%
and <80%, with one >=80%. None fully grounds. Per-row values are identical
across initial M20, final M20 and M19 in this sample.

| Metric | M19 | Initial M20 | Final M20 (development rerun) |
|---|---:|---:|---:|
| Fully grounded | 0/12 | 0/12 | 0/12 |
| Partial | 0/12 | 0/12 | 1/12 |
| Unresolved | 12/12 | 12/12 | 11/12 |
| Verified mapped positive probes | 0/4 | 0/4 | 1/4 |
| Supported proof, mapped positive | 1/4 | 1/4 | 2/4 |
| Supported mapped foils | 0/4 | 0/4 | 0/4 |
| All gold obligations verified | 0/14 | 0/14 | 1/14 |

This establishes neither reliable unrestricted comprehension nor safety beyond
these four foils. The strongest failure examples are radiation with 87.5% raw
and 80% nonfunction availability (copular complement), convection with 81.82%
raw and 77.78% nonfunction availability (nominal scope), and solar superlative
with 80% raw and 60% nonfunction availability (nominal budget). These indicate
that vocabulary expansion alone will not close the remaining gap.

## Controlled cross-source convergence

Four subject/place combinations, three masking configurations each. Both
sentences in each pair contain the same nonce verb. The contrastive markers
` toward ` and ` away from ` constrain compatible native relationships. Before
clarification all 12 pairs have a singleton shared motion frame and zero
source claims. The oracle gives fixed category labels and the verb definition;
no autonomous lexical truth is claimed. The first frozen run resolves 10/12
pairs exactly after explicit review. Two failed because singular labels ending
in s lost identity. After fixing identity normalization, the repeated trial
resolves 12/12; the earlier result is retained. Each pair requires two exact
positive native queries, rejection of incorrect destination queries, no
remaining gaps and no pending clarifications.

| Initial all-word availability (first / second sentence) | Pairs | Final resolved |
|---|---:|---:|
| 83.33% / 85.71% | 4 | 4 |
| 66.67% / 71.43% | 4 | 4 |
| 50% / 57.14% | 4 | 4 |

Median combined read + pre-read coverage time is 12.995 ms for two sentences
in the final controlled trial. This is not a separate ingestion-only latency
measurement or a controlled comparison with M19. Benchmark processes may
contend for CPU; no speedup claim is made.

## Regression control

All 44 invariant tests pass (36 existing plus 8 new). Prior controlled scores
remain 21/21 original development, 17/21 vocabulary holdout, 20/20 directional,
60/60 native adapter. No old test removed. The profile changes to 20, with no
automatic journal migration.

## Next architectural priorities

Current narrowing operates on unresolved action fragments already emitted by
the decoder. It is not a universal constraint worklist. Most failed sentences
never expose useful partial graphs: the remaining high-value work is to
create typed nominal and proposition fragment operands before clause closure;
attach descriptions and modifiers to those operands with explicit ownership;
propagate cross-clause identity and type constraints; and incrementally revisit
only fragments whose domains change. Avoid adding domain-specific sentence
rules or claiming closure from recognition statistics. For subsequent tests,
freeze runtime and seed, fix source selection and gold before execution,
report both raw and nonfunction coverage strata and verified positives/foils,
and separate autonomous recovery from clarification-assisted recovery.
