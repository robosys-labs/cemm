# M118 — source-owned recursive descriptive identities

## Result and scope

M118 repairs the category/instance conflation documented in M117. It uses the
existing `World` registry, native terms, source graph, acquisition journal and
proof views; no additional runtime dependency, seed vocabulary or truth store.
The source binder applies to bounded, eligible situated lexical roots, not
arbitrary external language. It preserves explicit source spans and does not
materialize durable objects or execute narrated events.

## Diagnosis

`evaluation/remaining_identity117.py` on the exact M117 archive exposed four
related failures. `filled(subject=cup-kind,content=water-kind)` was treated as a
complete operand without an individual bearer. A second identical description
used the same kind term. A later state attached to `cup-kind` could produce a
supported definite query despite two distinct objects. A direct `blue box`
instance retained a compound registry kind but did not separately expose its
blue state. The query constructor in M117 preserved native recursive terms, but
it had no individual witnesses to quantify over for these source descriptions.

## Repairs

* `meaning_graph.bind_source_descriptions` runs after the existing source
  situation allocation. It binds concrete heads at explicit article/head
  addresses, preserving `filled` and `state_restriction` as recursive native
  role values. The same native tree can contain two separately addressed heads
  with the same kind. Substance and conceptual-role operands retain their
  descriptive semantics. An unresolved attachment or an ineligible root does
  not license an additional witness.
* For source definite recursive descriptions, shared earlier lexical terms are
  structurally matched with their actual typed bearers. A unique match can
  resolve; multiple suitable matches retain alternatives for a supported direct
  state, otherwise retain the unresolved fragment. Source genitives reuse the
  existing positive owner/member lookup on a disposable World fork.
* `relational.py` contains the shared bearer, description matching, role
  eligibility, description traversal, and positive possession projections.
  A described container entails possession of its actual bearer, not of its
  contents independently. The native proof projection retains the same trace
  dependencies. WH bindings discard strictly weaker duplicates of the same
  described witness (bounded to 256 rows), not distinct witnesses.
* Adjectival restrictions of actual source-owned bearers contribute native
  state terms. Explicit adjectives retained by the older compound-instance
  constructor are recovered from the source span. Past modifiers remain
  past. Negated, modal, attributed and disjunctive contexts are not promoted.
* `situated_query` preserves recursive patterns and binds explicitly marked
  bearer domains using native existentials. A present possession question can
  constrain the actual witness using separately stated present states. Do not
  join past state descriptions across narrated times. `language.py` resolves
  definite full descriptors through retained native terms and genitives through
  the same native bearer association. `mention_refs` exposes nested actual
  references to the existing attention machinery.

One existing M117 behavioral test is strengthened: where it used to require
literal source/query term equality, it now checks existential instantiation
with the actual source witness and exact equality of the instantiated root.
The proof, scope, unsupported-answer and non-commit assertions remain.

## Measured results

The exact original M117 archive was extracted separately. The same authored
`identity118.py` diagnostic ran against both runtimes. It requires verified
native proof, no commitment, and the expected recursive WH term where specified.
These are development diagnostics, not blind general comprehension estimates.

| Evaluation | M117 | M118 |
|---|---:|---:|
| Identity/description positive questions | 13/26 | 26/26 |
| Identity/description abstention controls | 18/19 | 19/19 |
| Recursive query positive questions | 23/23 | 23/23 |
| Recursive query abstention controls | 20/20 | 20/20 |
| English composition correct/readout | 26/29 | 26/29 |
| Native composition correct/readout | 24/27 | 24/27 |
| Dependency positive questions | 17/17 | 17/17 |
| Local historical known properties | 8/8 | 8/8 |
| Local unfamiliar descriptions | 5/5 | 5/5 |
| Local abstention controls | 17/17 | 17/17 |
| Frozen external prose correct (unchanged grader) | 9/25 | 9/25 |
| Frozen corpus partial / incorrect / missed | 1 / 1 / 14 | 1 / 1 / 14 |
| Frozen corpus unsupported controls | 10/10 | 10/10 |
| Frozen corpus lexical native candidates | 14/42 | 14/42 |
| Active behavioral tests | 232 | 240 |

232 existing tests passed in one full run (133.637s); eight additional tests
passed separately (9.606s). Both runs used the same final runtime. The new
behavioral tests verify separate concrete handles, recursive WH readout,
source-side and question-side ownership paraphrases, scope, nested repeated
heads, independently stated colors, and reopening/revising/withdrawing a
journal source. The unchanged previous composition, dependency, local and
recursive diagnostics were rerun; narrative diagnostic not rerun separately.
The dependency learning protocol receipt is also retained.

The former false-positive control was `Is the cup blue?` when a child and a
machine each had a cup of water and the next source sentence said `The cup is
blue.` M118 abstains. When the earlier descriptions instead distinguish water
and food, `The cup of water is blue` selects the correct bearer, and the
owner-specific query agrees. The independent indefinite trace `A child has a
cup of water. A cup of water is blue.` no longer lets the latter description
color the child's cup. In `A child has a cup of a cup of water`, the two cup
heads retain distinct source addresses. The inner cup is not automatically
possessed independently of its enclosing described object.

All raw evaluations are in `evaluation/`, including exact answers and source
roots in `identity118_m117.json`, `identity118_m118.json`,
`remaining_identity118.json`, and the frozen `realistic118_situated.json`.

## Serial latency microprobe

Three runs per fixture, median wall time in milliseconds, fresh Engine each
run, two queries per fixture, baseline then repaired runtime. Small local
microprobe only; not a throughput or statistically controlled benchmark.
Different proof coverage on the two-owner fixture changes the workload.

| Fixture | M117 read / 2 queries | M118 read / 2 queries |
|---|---:|---:|
| Simple box | 100.88 / 239.62 | 35.56 / 164.82 |
| Described cup | 43.66 / 207.10 | 53.53 / 242.85 |
| Two distinct owners and descriptions | 106.58 / 228.90 | 162.14 / 357.35 |

The simple-box decrease may include startup/cache effects. The richer
reference selection incurs measurable cost. No general speedup is claimed.
See `latency118.py` and both JSON receipts for raw measurements.

## Remaining foundational defects (not fixed)

1. **Agreement over relational consequences rather than individual ground
   facts.** `A child has a cup of water. A machine has a cup of water. The cup
   of water is blue.` retains two lexical native `state(color=blue)` branches
   with distinct source entity references. `Is the cup blue?` correctly
   remains unknown; `Is a cup blue?` only returns probable. Both retained
   alternatives support existence of a blue cup, but the common-ground view
   does not generally project invariant quantified consequences across
   different witnesses. This must not be repaired by selecting an arbitrary
   identity or by fabricating a third witness. With the bare definite `The cup
   is blue` some paths remain opaque rather than enumerating all choices.
2. **A compound registry kind still acts as a permanent description in some
   question routes.** `A child has a blue box. The box is red.` returns
   `conflict` for `Is the box blue?`, unknown for `Is the blue box red?`, but
   supported for both `Does the child have a blue box?` and `Does the child
   have a red box?`. The first possession question uses the older `@possessed`
   existential over `blue box` kind, whereas the second uses a `box` witness
   with a current color condition. The signed native reasoner can also prove
   an open-domain existential using a disputed witness without independently
   proving its negation. The proof may be valid positive support without
   clean support; propagating a dispute must not manufacture a false universal
   denial. Remove descriptive adjective information from permanent instance
   categories and carry proof-local dispute evidence through witness selection.
   Do not merely add another surface rewrite.
3. Explicit source allocation currently requires one eligible lexical matrix
   root and an unambiguous source address. Arbitrary modifiers, more complex
   attachment, non-referential quantities, multiple independent ambiguous
   role slots, generic readings, ungrounded words and temporal event histories
   still need broader native coverage. Stable identity across arbitrary source
   insertions or cross-document aliasing is not established. The 32-unit
   reader and bounded work allowances remain unchanged.
4. The broader comprehension needle is unchanged: only 14/42 corpus units
   have lexical graph candidates. E.g. `Did the dog have meat?` is still
   `no_native_proof`, `Where did the meat fall?` and `Why did the dog open his
   mouth?` remain `query_meaning_open`, and all eight financial-literacy units
   lack lexical candidates. Reuse the existing recursive native constructor
   and compose smaller grounded fragments with retained identity/role/scope
   dependencies instead of adding isolated phrase recognizers. These repairs
   alone do not address irregular acquisition, unrestricted paraphrase or
   general discourse comprehension.

The first two exact additional probes are recorded in `remaining118.json`,
with a successful nested-reference pronoun control. They are explicitly not
counted as successful test coverage. M118 has bounded source/address matching
logic in the adapter, not a language-independent general nominal reifier.

## Reproduction

From the project root:

```sh
PYTHONPATH=. python -m unittest discover -s tests
PYTHONPATH=. python evaluation/identity118.py /tmp/identity118.json
PYTHONPATH=. python evaluation/recursive_query117.py /tmp/recursive118.json
PYTHONPATH=. python evaluation/composition113.py /tmp/composition118.json
PYTHONPATH=. python evaluation/dependency112.py /tmp/dependency118.json
PYTHONPATH=. python evaluation/local_composition116.py /tmp/local118.json
PYTHONPATH=. python evaluation/realistic91.py /tmp/realistic118.json --situated
PYTHONPATH=. python evaluation/latency118.py /tmp/latency118.json
```

For the paired baseline use the exact M117 archive as the absolute `PYTHONPATH`
while running the same diagnostic script. `M118.patch` contains code, tests,
reproduction scripts and documentation (raw receipts are in the full archive).
