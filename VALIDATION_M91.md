# M91 validation — active description convergence and realistic prose

## Scope and architectural decision

M90's shared description frontier was a readout. M91 lets the bounded existing
prefix solver and shared description frontier condition candidate generation
for a definite-subject positive stative continuation. A compatible description
address comprises the enclosing relation, owning subject and restricted head.
A continuation retains the parent unit and compatible path signatures rather
than becoming a global assertion about the nominal kind. A candidate for
unresolved attachment is retained. Enrichment merges compatible positive
conjuncts, refuses explicit negatives and incompatible same-dimension states,
and preserves original unknown fragments and provenance. The frontier exposes
candidate correspondence between a prior operation hole and later compatible
same-owner evidence, not a certified synonym or lexical acquisition.

The continuation is bounded (at most eight prefix paths and 64 solve checks),
and applies only to a unique eligible direct restricted operand with no direct
competing mention. Unhandled references use the prior behavior. This is not a
complete reference resolver or arbitrary nested-graph update. In particular the
standalone diagnostic decoder may still produce an unscoped reading; the scope
improvement concerns the conversational/consensus graph. No performance gain
or durable knowledge acquisition is claimed.

A separate local correction retains existing native positive property meanings
for an explicit article-marked opaque nominal, alongside unknown property
fragments, when other relational composition fails. It does not infer an
unknown head or its type, or promote modal, negative or disjunctive claims.
No core seed or language-binding changes, and no new runtime module.

## Paired scoped continuation diagnostics

One archived external source (aquifer) plus an authored continuation and two
authored transfer scenarios. Identical inputs in M90 and M91. The later
statements concern containment or a color state. Original unit reused in each.

| Metric | M90 | M91 |
|---|---:|---:|
| Shared description enriched before question | 0/3 | 3/3 |
| Natural-language WH answer contains new relation | 0/3 | 3/3 |
| Scoped native conversational probe supported/probable | 0/3 | 3/3 |
| Incorrect unscoped native probe supported | 3/3 | 0/3 |
| Scoped strict probe supported | 0/3 | 0/3 |

The aquifer's original water-holding operation and spaces-between-particles
fragment remain unresolved. The later `contain` evidence is linked to the
operation hole at the same owner/object, not taken to prove its meaning.
See evaluation/convergence91.py and paired JSON receipts. These three
diagnostic scenarios are not independent external comprehension measurements.

## Frozen historical replay

22 groups, 96 cases, 129 eligible native targets, 151 foils. All individual
strict/closed/graded target and foil flags match the M90 receipt. This is a
regression corpus, not a general English conversational benchmark.

| Metric | M90 | M91 |
|---|---:|---:|
| Working comprehension | 106/129 | 106/129 |
| Graded comprehension | 114/129 | 114/129 |
| Closed comprehension | 67/129 | 67/129 |
| Positive working foils | 0/151 | 0/151 |
| Positive graded foils | 1/151 | 1/151 |

Run `PYTHONPATH=. python -m evaluation.pragmatic91` from the package directory.
See evaluation/pragmatic91_receipts.json and pragmatic91_log.txt.

## Realistic natural-language development benchmark

The frozen manifest contains five manually sampled public-source excerpts,
646 words in 19 paragraphs; CEMM splits these into 44 source units (not
necessarily linguistic sentences). Sources and paragraph text, questions,
expected binding keywords/boolean outcomes and unknown controls are included
in evaluation/realistic91_manifest.json. Source whitespace and punctuation
were normalized and headings omitted. Sources are public-domain narrative or
US government publications. The corpus and questions were fixed before the
M90 replay and M91 edits, but M90 errors were inspected during development;
this is not a blind holdout. SHA256:
3d7e90e303695f100af63de12ba2af8e8883c174882c3f0920a929ed182c5dea.

Each passage is read in successive paragraph appends, in a fresh engine.
Questions are natural-language strings; no target native propositions or
expected answer text enters source decoding. The same questions are run before
exposure. Native answer payloads are graded by boolean outcome or exact
keyword boundaries within binding/readout values, not by an external language
model. The sole positive answer was inspected against its source; the metric
is deliberately simple and not a comprehensive semantic evaluator. Unknown
controls measure abstention, not understanding. Full original answers,
source-unit gaps, prefix receipts and scores are retained.

| Source | M90 | M91 |
|---|---:|---:|
| Aesop, Dog and His Shadow | 0/5 | 0/5 |
| NPS, Beavers | 0/5 | 1/5 |
| NASA, Moon structure | 0/5 | 0/5 |
| Peter Rabbit | 0/5 | 0/5 |
| CFPB, Spending guidance | 0/5 | 0/5 |
| Answerable questions correct (strict or graded) | 0/25 | 1/25 |
| Unanswerable controls appropriately unknown | 10/10 | 10/10 |
| Pre-exposure answerable questions correct | 0/25 | 0/25 |
| Units with lexical native graph candidate | 2/44 | 3/44 |
| Source reading exceptions | 0/5 | 0/5 |

The recovered answer is `Is the interior structure warm?` (supported,
partial_agreement, support_verified=False) from the sentence `The interior
structure is warm and dry.` Dry remains an unresolved property. No closed
answer was added. Twenty-four answerable questions remain missed. Question
coverage includes explicit detail, causal relationships, reference, temporal
relationships, quantities, and modal/practical meaning. Graded interpretation
cannot rescue a candidate that was never constructed. Failures include naive
sentence splitting (honorific periods), opaque nominal and verb bindings,
argument ownership and multi-participant event decoding. The 88.4% historical
graded figure must not be interpreted as general prose comprehension.

Replay: `PYTHONPATH=. python -m evaluation.realistic91 evaluation/realistic91_replay.json`.
For baseline run from M90 directory with its absolute PYTHONPATH and invoke
M91's evaluation/realistic91.py by absolute path with a separate output.
Compare evaluation/realistic91_m90.json and realistic91_m91.json.

## Regression test execution

Final selected run: 245/245 passed (235 inherited + 10 new), 50.371s measured
in that run, concurrent with historical replay; not a performance benchmark.
The entire inherited test suite was not run. The new tests exercise scoped
continuation, context guard, conflict, candidate support and opaque properties.
See evaluation/tests91_final.txt. Invocation:

```
PYTHONPATH=.:tests python -m unittest tests.test_continuous91 tests.test_continuous90 tests.test_continuous89 tests.test_continuous88 tests.test_continuous87 tests.test_continuous86 tests.test_continuous85 tests.test_continuous84 tests.test_continuous83 tests.test_continuous82 tests.test_continuous81 tests.test_continuous80 tests.test_continuous79 tests.test_continuous78 tests.test_meaning_search67 tests.test_continuous72 tests.test_continuous73 tests.test_relational_models27 tests.test_participant_descriptions30 tests.test_recursive_nominal61 tests.test_semantic_invariants tests.test_meaning_graph68
```

## Next priorities

Prioritize fragment generation, role ownership, event continuity and opaque
entity/operation meaning constraints before further closure scoring. Evaluate
natural-language answers and independently mapped native probes on the same
passage to distinguish source-decoding failures from question/readout failures.
Keep this corpus frozen; add independent held-out real documents with broader
domains, question and abstention scoring, cross-paragraph dependencies and
explicitly measured baseline. Do not add sentence-specific bindings to pass
these questions.
