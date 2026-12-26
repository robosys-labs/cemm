# CEMM Sapiens 1.5.0a22

This experimental build reconstructs assertion and question meanings through
the same typed, probabilistic event graph. Content, aspect, result, collection,
ordinal, causal, path, quantity, learned, and inverse candidates remain in one
open lattice; no parser mode admits or rejects a family. Continuous surface
completion ranks incomplete readings, while executable material coverage and
identity stability determine which candidate—if any—may carry a proof.

1.5.0a18 closed the six interfaces exposed by the sealed post-a17 panel.
Aspectual frames now inherit an omitted controller across coordination and
share temporal boundary complements with their content; reversible morphology
uses stored lexical concepts as graded anchors while retaining rival roots;
recursive path realization preserves modifiers at any depth; and coordinated
ordinal questions execute rank, membership, patient and destination in one
graph. The completeness audit no longer unions incompatible alternative
topologies. A previously unseen nominal dimension can be reconstructed from a
unique typed descriptive state, while competing dimensions remain unresolved.
1.5.0a19 follows the failed sealed a18 transfer rather than hiding it. A
definite head now resumes one unique source-owned compound and retains a
probabilistic mention when several compounds fit. Relation-bounded nominal
spans distinguish participial modifiers from finite predicates, so unfamiliar
forms such as a painted arch remain route landmarks. Aspect boundaries recover
an elided patient only from one compatible prior event, and aspectual reason
questions reconstruct controller, content and incoming causal edge from the
same executable graph instead of trusting a malformed shallow role proposal.
1.5.0a20 follows the sealed a19 transfer rather than tuning it away. Elided
aspect patients are now recovered after the controller's discourse identity
is bound, so a pronoun can continue an earlier event without surface-name
matching. A typed fronted temporal adjunct is shared by every coordinated
aspect host and child; time-like words inside ordinary nominals remain
non-temporal. Both operations require unique semantic evidence and leave
competing patients unresolved. 1.5.0a21 extends that same operation across
source-ordered ongoing event children, so a later cessation can continue an
earlier onset without depending on the completed-event focus window. Packed
interpretations remain live; patient identity is inherited only when all
compatible prior readings agree. See `CEMM_Sapiens_1.5.0a21_Validation.md` for
the final sealed evidence and limitations.

It also reconstructs scalar restrictions through the native
quantity ledger, recursively qualified paths, source-owned nominal dependents,
bounded event locations, temporal state windows and causal result edges. The
question side reuses represented occurrence ports instead of maintaining a
second fixed role grammar. Incomplete rivals remain probabilistic; only the
candidate whose typed graph accounts for every material cue may carry the
proof certificate.

## Architecture & contributing

Start with [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — or open
[`docs/architecture.html`](docs/architecture.html) in a browser for the
interactive visual guide (clickable pipeline diagrams: ingestion,
Situation build, native substrate, query pipeline, learning loop,
conversation + live knowledge panel, evaluation/seal). Regenerate the
HTML with `python -B docs/build_architecture.py`.

## Run

Use Python 3.11 or newer. The core runs with the standard library. NumPy enables the existing trained source-span model and is needed to reproduce the measured results. Tests used Python 3.12.16 and NumPy 2.3.5. ONNX Runtime is only used by the separate N21 comparator.

```sh
python -m pip install .
python -B verify_15.py
python -B -m unittest checks.test_partial checks.test_continuity -v
python -B -m chat
```

The bundled chat stores plaintext locally. The verification script reports two missing 1.4 historical reports already absent from a6. It still checks the current diagnostic input and its seal. Earlier evaluation scripts can refer to artifacts archived with their original builds.

## Follow a changing interpretation

```python
from cemm_sapiens import Sapiens

reader = Sapiens()
reader.read("Ada met Jo. She laughed and smiled.", source="story")
question = "Who laughed?"
before = reader.decide(question)
revision = reader.revision
assert before.estimate is None

reader.read("Ada is a girl.", source="description")
after = reader.decide(question)
assert after.estimate == "Ada"
print(after.coverage, after.confidence, after.estimate)
print(after.reasoning.distribution.options[:3])
print(after.reasoning.distribution.residual)
print(reader.current.identity_domains)
print(reader.nucleus.identity_evidence)
print(reader.nucleus.residuals)
assert reader.decide(question, as_of=revision) == before

reader.retract("description")
assert reader.decide(question).reasoning == before.reasoning
```

For an interpretation with missing evidence, inspect each attempt in `decision.reasoning.attempts`. Each path records matched and pending positions into its own terms, consistent variable bindings, likelihood and sources. The `truncated` flag records resource limits on paths or spans. The active source books are available through `reader.nucleus.accounts`. Residual records never act as an assertion by themselves.

## Meaning of the outputs

| Field | Interpretation |
|---|---|
| `estimate` | Highest uniquely weighted answer, possibly tentative. A tie or zero support yields no estimate. |
| `confidence` | Weight of the leading estimate after reserving unresolved mass. It is uncalibrated. |
| `coverage` | Strongest structural completion score, including witnessed obligations. A high score cannot establish correctness. |
| `reasoning.distribution` | Weighted alternatives and the remaining open mass. Values are relative to the retained candidates. |
| `value`, `status`, `proofs` | Warrant interface. Only a materially complete, executable and identity-stable candidate can populate a proof-bearing answer. An estimate cannot change a fact, satisfy a guard or train a rule. |
| `verify(question, decision)` | Rechecks a decision against the live source closure. A shared interpretation error can pass replay. |

Calling `decide` suffices. There is no parsing mode to select. The legacy `predict` and `retrieve` methods expose different presentation policies over the same source-span proposals. A7's optional alignment switch has been removed. These methods are not required to activate uncertain reasoning.

The approach does not yet solve global event reconstruction, calibrated inference or general retelling. Identities are local to the document and selected branch. Corrections and source withdrawal rebuild the active projection. See CEMM_Reader_Trace.md for independent results and counterexamples.
