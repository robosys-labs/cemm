# CEMM Grounded M117 — shared recursive question operands

## Scope

Exact baseline: `CEMM_Grounded_Milestone_116.zip`. The objective is to repair
source/query meaning divergence exposed in M116, retaining the existing World,
immutable term algebra, native proof checker, source journal and acquisition.
Two runtime modules change: `language.py` and `meaning_graph.py`. No seed or
runtime dependency changes. Existing tests remain intact; six behavioral tests
are added. Architecture documentation explicitly prohibits equating matching
descriptions with concrete identities.

## Exact traces and repairs

1. **`Grounder.pred` and `Grounder.operand`**: situated reading already constructs
   a recursive value from `a cup of cold water`. The old situated question path
   binds a flat `cup of cold water` kind, so even the exact source proposition
   cannot receive a native proof. `query_nominal` reuses `np` in a fork to retain
   a declared recursive relation when its role constraints hold and it has no
   free variables or semantic identity/claim mutations. It preserves an exact
   source-owned instance kind as a domain rather than replacing it with a
   description. Ambiguity, scope failure and search exhaustion do not authorize
   flattening the failed recursive value. Ordinary short nominals and ordered
   episodes keep their original domain behavior. The new direct frame operand
   path is scoped to situated, nonchronological, unscoped indefinite operands.
2. **`situated_query` WH projection**: native `has` is a relation, not an executed
   frame in the seed. WH possession previously stayed in the situation/event
   wrapper and could miss a known narrated proposition. Reuse the same role
   projection as native frame WH questions with the exact two-role contract,
   preserve the past wrapper, and permit a recursive native value in the answer
   variable. The proof checker still supplies the answer; no event is created.
3. **`situated_query` indefinite binding**: the old article counter only compared
   the word immediately after `a/an` to a native kind name. Multiword instance
   kinds such as `blue box` therefore escaped the same quantification used for
   `box`. The projector compares the full nominal token sequence, requires the
   count of explicitly indefinite occurrences to match direct roles, and binds
   each eligible role independently. Existing compatibility and mass-noun
   exclusions remain. This is a bounded direct-role projection, not arbitrary
   semantic quantifier restructuring.

Example: `A child had a cup of cold water.` Reader and question now both use
`past(has(subject=child-address, object=filled(subject=cup-kind,
content=state_restriction(subject=water-kind,condition=cold(water-kind)))))`.
The `cold(...)` notation abbreviates the actual native state term. The test
compares actual decoded native terms, not wording or substring matches. WH
returns the complete recursive object. Wrong temperature, different contents,
current rather than past state, and direct ownership of the water do not follow.

## Paired authored diagnostic

`evaluation/recursive_query117.py` is a development-used diagnostic, not a
blind natural-language benchmark. It supplies 43 questions across 13 passages,
with exact source first, independently answered questions afterward. Positive
grading requires `supported`, a verified native proof, no commit, and the
specified binding shape for WH. Twenty controls require actual abstention.

| Target | M116 | M117 |
|---|---:|---:|
| Verified native positives | 7/23 | 23/23 |
| Unsupported/ambiguous/scope controls | 20/20 | 20/20 |
| Durable executed events / durable world records | 0 / 0 | 0 / 0 |

The diagnostic covers nested container descriptions, state restrictions,
different interaction frames, cross-owner content, multiword instance kinds,
ambiguous definites, disjunction and possibility. The baseline and final
receipts contain raw answers, native alternatives, evidence and timing; the
manifest hash is identical. The suite was used during development, so this is
not an estimate of generalization to unseen natural prose.

The baseline diagnostic's summed local reading/query times were 751/6221 ms;
M117's were 788/7371 ms. These runs shared the machine with other validation
processes, so the timings are descriptive only, not an isolated performance
comparison or production-throughput measurement. The richer question path
can involve an additional bounded nominal trial; performance needs a dedicated
serial probe before claiming a speed improvement.

## Frozen external prose and prior diagnostics

The unchanged `realistic91.py --situated` manifest hash is
`3d7e90e303695f100af63de12ba2af8e8883c174882c3f0920a929ed182c5dea`.

| Metric | M116 | M117 |
|---|---:|---:|
| Fully correct automatic grades | 9/25 | 9/25 |
| Partial grades | 1/25 | 1/25 |
| Missed | 14/25 | 14/25 |
| Incorrect per frozen grader | 1/25 | 1/25 |
| Appropriate abstentions | 10/10 | 10/10 |
| Units with any native graph | 18/42 | 18/42 |
| Units with lexical graph | 14/42 | 14/42 |
| Narrative/paraphrase | 31/34 | 31/34 |
| Narrative controls | 10/10 | 10/10 |
| English composition | 26/29 | 26/29 |
| Native composition | 24/27 | 24/27 |
| Composition controls (each interface) | 29/29 | 29/29 |
| Semantic dependency positives | 17/17 | 17/17 |
| Semantic dependency abstention/conflict | 8/8 + 1/1 | 8/8 + 1/1 |
| Local historical native proofs | 8/8 | 8/8 |
| Open local descriptions | 5/5 | 5/5 |
| Local controls | 17/17 | 17/17 |

The previous beaver-purpose string-grader discrepancy applies equally to both
versions; no grader change or extra success credit is introduced. No broad
external-prose gain is established. Unsupported relational vocabulary, sparse
candidate generation, extended subordinate attachment and discourse identity
remain substantial source-side bottlenecks. Eighteen of forty-two source units
have any graph; only fourteen have a lexical native graph. Question repair
cannot recover absent source semantics.

## Exact remaining foundational defect: descriptive operand versus identity

`evaluation/remaining_identity117.py` records four remaining failure probes,
including native query terms and source entity registries. These are failure
traces, not newly imposed test gates.

1. `A child has a cup of water. The cup is blue.` The possession role correctly
   contains `filled(cup-kind,water-kind)`. But its cup bearer is a category, not
   a separately addressed source individual. The next state points at
   `Ref('cup','kind')`. `Is the cup blue?` returns supported against that kind;
   `Is the cup of water blue?` fails at question interpretation. This is not
   proof of a uniquely resolved actual cup.
2. `A child has a cup of water. A machine has a cup of water. The cup is blue.`
   Both possession terms contain the exact same category-based description.
   Only child and machine appear in the entity registry. The definite is
   incorrectly allowed to fall back to the cup category, and a category-level
   blue answer is reported as supported, even though the individual reference
   is unresolved. Both owner-specific state questions abstain. This is an
   unresolved correctness flaw, not merely a missing feature. Source evidence
   must not be promoted into a universal claim or an unambiguous cup identity.
3. `A child has a cup of water. A cup of water is blue.` Identical descriptive
   operands do not establish co-reference across two indefinite introductions.
   The system cannot safely conclude the possessed cup is blue; it abstains
   on the combined question. Do not implement this as term-equality joining.
4. `A child has a blue box. The box is warm.` Here the `blue box` gets a unique
   instance address but the adjective is stored in a compound kind rather than
   an owned state restriction; warmth is supported, blue is not. The problem
   is semantic representational inconsistency, not a lack of the color concept.

The next unified repair should address the source construction boundary:
retain a source-owned existential participant in a relational description,
attach modifiers to that same participant under their original scope, and
retain per-mention alternatives through the existing dependency/identity
mechanism. Description equality alone must never join witnesses. The native
proof layer can subsequently project a locally supported property or role
without inferring later state persistence or global taxonomy. It must handle
repeat mentions, independently introduced identical descriptions, unknown
modifiers, modality, disjunction, correction and replay. This is a proposed
next architecture repair, not a capability delivered by M117.

Additional M117 limitations: direct source-relative queries only; arbitrary
definite/nested and quantified question domains are not generalized; an exact
registered compound instance kind can take precedence over a descriptive
reading and competing representations are not jointly searched. No general
paraphrase or autonomous irregular-morphology acquisition improvement. The
32-source-unit episode budget and 512-work-unit default remain unchanged.

## Verification and reproducibility

`PYTHONPATH=. python -m unittest discover -s tests` completed with **232/232
passing tests** (132.947 seconds in the concurrent validation run). Six new
behavioral tests and 226 pre-existing tests pass. All listed diagnostics were
rerun on the final runtime. Raw receipts are included in `evaluation/`.

Run `PYTHONPATH=. python evaluation/recursive_query117.py /tmp/parity.json` for
the authored diagnostic, `PYTHONPATH=. python evaluation/remaining_identity117.py
/tmp/identity.json` for remaining failures, and `PYTHONPATH=. python
evaluation/realistic91.py /tmp/prose.json --situated` for the frozen corpus.
