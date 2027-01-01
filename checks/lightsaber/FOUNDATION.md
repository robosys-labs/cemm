# Plan 1A checkpoint

The implementation at `cb05fa9ab983f255c36461764c475c6ee9761b3c` passed against the contracts at `02c5a344a862c3354f0972752009f2d408e6b915`. Git trees `c385d197c5edca3fb5ccfd85cc6e8a7481b41943` and `2d244a89936e59c40010487265271c0b329cd180` respectively. The tests-only runner returned 2 before implementation.

## Runs

CPython 3.12.16, NumPy 2.3.5 for legacy tests, setuptools 84.2.1, wheel 0.48.0, PYTHONHASHSEED=42. Lightsaber uses only the standard library. An isolated -ISB interpreter imported all foundation modules from the built wheel and opened an empty graph. Injecting an illegal second import made the boundary test fail. The offending module was then removed.

| Command after python3 -B | Baseline | Foundation |
|---|---:|---:|
| -m checks.lightsaber.run 1a | missing package | 21 OK |
| -m unittest -v checks.lightsaber.contract_atomic | absent | 12 OK |
| checks/lightsaber/experiments/arithmetic.py | independent control | joint, dependence and neutral controls OK |
| -m unittest discover -v -s checks | 439 OK, 104.070 s | 439 OK, 100.595 s |
| -m unittest discover -v -s tests | 283 OK, 97.366 s | 283 OK, 95.129 s |
| -m unittest discover -v -s acceptance | 58 OK, 3.823 s | 58 OK, 3.464 s |

The 780 per-test names and results matched. No skips or expected failures. Times are concurrent wall times, unsuitable for performance claims. The integer-weight oracle compared all joint rows on 256 seeded problems (42) at absolute tolerance 1e-12. The 10-variable chain requires 68 table visits. The first test incorrectly expected exact elimination at 64. Both bounded at 64 and exact at 68 are now checked against enumeration. Fault tests cover interrupted body, builder, registration, I/O failure, torn tail, corruption, revision mismatch, unsupported evidence, branch and role mismatch, negative claims and dependent replay after each edit.

## Checkout reproducibility

The untouched LF checkout initially had five failures in test_frontier_integrity, test_authored_fixtures_schema and test_frontier_manifest. All stopped at the MC160 byte hash. Three JSON files match the existing manifest exactly under CRLF. The baseline used .git/info/attributes with the same three rules now in .gitattributes. No fixture blobs, assertions, manifests or weights changed. Use a fresh Git checkout. For a source archive, materialize the declared line endings before checking the manifest. SHA-256 values follow.

```text
024900de6fb2e0312302538ae0d6b161371c681990e82d52fef2972cf73441b0  evaluation/frontier_benchmarks_v1.json
c7d81419faed195f0b0765a587ab1994b8312aaa07e4833a0b5e4f679a79cb7d  evaluation/mc160_open_test.json
9d980d2c10f43fbf858ed4688d576eb64fdf6813ec287a9758beb0298b1f23c8  evaluation/summary_sources_v1.json
e7eca0a1dd15cc852e8a3b4865f1f0d62036f1162c98db676433c12d52396a95  evaluation/summary_units_v1.json
95aa6a52d5d6a735563366753ca50492a658031da74f301ac5238b03966972c9  cemm_squad_dev_v11.json
cb019130d7372b54274596bda46283ca6d4a04e256582381fd4b96aaab988cc3  cemm_sapiens/proposals/joint.npz
56b1c4b874fd1da538587d6ac407bcbf9ca525e1d290dbc305accaaa32bc289a  checks/lightsaber/episodes.json
2916296ed29693565c678ab7f93c761023e630fd9cae77c0b373cbccac5a76e7  checks/lightsaber/experiments/frontier.py
```

This is a single-writer implementation. It rebuilds projections from immutable inputs at publication. Snapshot costs and search throughput on large corpora are unmeasured. Native validation checks addressed bindings in a shared occurrence. It assigns no permanent semantic status.

## Next experiment, fixed before integration

Use the existing seed and episode fixtures as development data only. The structural control has two possible targets, two arguments and two state reads, equal program priors, a three-program page and eight total proposals. Require identical full and resumed sets, 8 → 3 → 1 → 3 compatibility and a correct fresh projection. Rerun after symbol and slot permutation. Reject changed manifests and leakage. Text controls use a cap of 64 proposals per fragment, no noise for ties and 0.1 for repeated-source tests. Compare no exposure, one document, ambiguous or discriminating second document, correction and deletion on withheld participants. No independent pilot family is assigned to these development tests.
