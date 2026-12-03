# M122 — ordinary-reading observational acquisition

## Scope and architectural decisions

Exact M121 archive baseline. Seven runtime files changed (six modified, one
added); core_seed.json is byte-identical. No external dependency, new database
schema or new truth store. The existing approved-source journal retains the
ordinary reading documents. The observational frontier is derived and cached
from those documents and existing approved portable knowledge. Passive passage
append still does not approve general acquisition. This explicit approval policy
was retained to avoid training on private or hypothetical conversational text.

The implementation is a first bounded induction slice, not unrestricted
self-learning. It reuses the existing observational state-contrast algebra
(`acquisition.contrast_alternatives`) and native relational-result validator,
rather than learning a new semantic representation. It compares local native
situation roots with exact source-owned participant identities, signed outcomes,
qualified category evidence, source spans and potentially confounding operations.
Duplicate normalized evidence windows count once. Distinct source participants
are not proof of independent real-world evidence. The model records document
independence separately. No induced association becomes a registered lexical
form, asserted state, verified causal rule or executable action.

The existing operation frontier and graph interaction evidence can now reuse
explicit learned models under temporary category assumptions on source-owned
provisional participants. These assumptions remain distinct from actual type
proof; simulator effects are mapped back to the original source references.
A learned observational association can contribute a weak role-fit preference
without excluding competing compatible participants. Query readout still cannot
assert the hypothesis as a fact.

## Controlled learning curve

Target: `A box was closed. A teacher daxes the box.`

A: `A box was closed. A child daxes the box. The box becomes open.`

B: `A bottle was closed. A person daxes the bottle. The bottle becomes open.`

Foil: `A bottle was closed. A person daxes the bottle. The bottle is closed.`

No explicit definitions/conditional rules are supplied to the observational
branch (`acquire_explicit=False`). Raw control receipt:
`evaluation/ordinary_reading_control_m122.json`.

| Stage | Distinct observations | Model status | Conditional open prediction |
|---|---:|---|---|
| Before reading | 0 | absent | none |
| A | 1 | underdetermined | none |
| A+B | 2 | hypothesis | true, given prior closed state |
| A+B+foil | 3 | underdetermined | withdrawn |
| Correct collection to A+B | 2 | hypothesis | restored |
| Reopen database | 2 | hypothesis | restored |
| Withdraw collection | 0 | absent | none |

The common role requirements are `person` for subject, `container` and
`openable` for object. Assignment and inversion both fit the two positive
contrasts; they agree when the initial state is closed. An initially open
object or absent initial state yields no shared outcome. Strict and
conversational questions never assert the target object is open. Durable
entity/event/claim counts remain zero in the controlled run. An explicit
learned conditional rule transfers hypothetically to teacher/container and
child/box, but not person/computer. Two compatible possible antecedents retain
separate roles; neither is proved. A novel possession-associated action also
produces a candidate relational outcome without asserting possession.

## Replay of M121 ordinary supplementary reading

Exact archived 10 published excerpts + 7 authored narratives, total 49 units.
The original 15 positive questions and six controls are unchanged. Independent
engines per passage. First read the target, then acquire published excerpts,
then extend the approved collection with authored narratives. No answers or
expected grades enter the acquisition routines. The normal explicit acquisition
branch is enabled alongside induction; it admits zero new categories, lexical
forms, descriptions or action rules. Neither branch exhausts the explicit
acquisition allowance in these cases.

| Passage | Before correct/partial/missed | After published reading | After all reading | New observation samples |
|---|---|---|---|---:|
| Dog | 0/1/4 | 0/1/4 | 0/1/4 | 0 |
| Rabbit | 2/0/3 | 2/0/3 | 2/0/3 | 3 |
| Spending | 0/1/4 | 0/1/4 | 0/1/4 | 0 |
| Total | 2/2/11 | 2/2/11 | 2/2/11 | 3 |

All six controls abstain; durable entity/event/claim counts remain unchanged.
The Rabbit samples are native possession associations following `took`, `bought`
and `buys`:

- `A girl took a box. She had the box.` — one directly grounded post-relation,
  no contrasting pre-relation; the role categories remain specific.
- `A person bought a cup. The person paid money. The person has the cup.` — one
  post-relation, with paid money retained as competing explanation.
- `A girl buys a bag. The girl pays money. The girl has the bag.` — one
  post-relation, open object category and intervening payment.

All three are underdetermined. Zero hypotheses attach to operation dependencies
in the original target: there the roles include recursively restricted
participants, compound collections and/or unresolved domains, not the plain
entity references accepted by this first projection path. No irregular
lexical alias or generalized causal acquisition was inferred. This is a real
negative transfer result, not a new comprehension success. The published
excerpts yield no usable observational samples in any of these three cases.

## Frozen original external corpus, without supplementary training

Replayed unchanged M121 `run_m121.py --suite original` on all five passages,
35 questions (25 positives, 10 controls). Literal grading remains exactly
9 correct / 4 partial / 11 missed / 1 incorrect. All 10 controls abstain.
Six positives have verified native support; two probable supported; two
matching partial; four ambiguous partial; remaining 21 unknown include controls.
The inherited literal grader can reject a valid serialized native answer; its
raw counts are preserved. All source texts, source graphs during query, and
persistent World counts were preserved. No case error. Runtime hashes unchanged
through the replay. Recorded read time 10.366 s total in this concurrent local
run; not an isolated latency comparison. No new independent blind corpus or
large-scale reading throughput benchmark was run.

## Remaining research priorities, based on observed failure

1. Extract eligible local native subterms with their scope and exact reference
   domains, instead of depending on a unique whole local root. Treat alternatives
   and confounding evidence explicitly; no blanket scope relaxation.
2. Transfer observational evidence through recursive role operands and
   distributed collections, preserving identity, polarity, modality and source
   qualification. This is the confirmed blocker for the original Rabbit target.
3. Compare candidate surface forms using common native interaction evidence,
   including irregular morphology and paraphrase, without asserting aliases
   from spelling or co-occurrence. Independently test tense and operation
   identity. Current grouping remains surface-specific.
4. Learn useful conditional semantic consequences beyond local state/possession
   patterns, including relation/portion, conceptual inclusion and perspective.
   Obtain additional contrasting ordinary readings rather than promoting a
   temporal association into a causal fact.
5. Measure the marginal learning curve on untouched prose with independent
   reading exposure, held-out questions, correction, and useful qualified
   answers. Keep evidence levels separate.

## Replay commands

Run in extracted project root:

```sh
python -m unittest discover -s tests -v
PYTHONPATH=.:evaluation python evaluation/ordinary_reading_control_m122.py evaluation/ordinary_reading_control_m122.json
PYTHONPATH=.:evaluation python evaluation/ordinary_reading_m122.py evaluation/ordinary_reading_m122_inputs evaluation/ordinary_reading_m122_results
PYTHONPATH=.:evaluation python evaluation/run_m121.py evaluation/ordinary_reading_m122_external.json --suite original
```

Approved raw reading collection budget: up to 64 documents and 256 units
across ordinary-reading scopes, maximum 32 units per document. Observation
windows have up to two intervening connected native operations. Unchanged
source revisions are cached; approved knowledge changes may replay the
collection. Replace or drop the scope to retract its derived hypotheses.
Explicitly acquired evidence has its independent existing withdrawal lifecycle.

## Final validation and packaging

361/361 unittest tests passed in 202.900 seconds, including all 350 existing
and 11 new behavioral tests. All tests ran on the final runtime. The M122 patch
contains runtime changes, tests, the replay drivers and input fixtures, and
architecture/API documentation (15 files); generated evaluation receipts are
in the complete archive. Applied successfully to a fresh extraction of the
exact M121 archive; all 15 patched file hashes match the tested working tree.
