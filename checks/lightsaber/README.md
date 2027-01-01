# Lightsaber development contracts

Run these opt-in checks from the checkout root with Python 3.11 or newer.

```sh
python3 -B -m checks.lightsaber.run 1a
python3 -B -m checks.lightsaber.run 1b
```

The first phase exercises lineage, atomicity, typed roles, joint inference and native validation without a reader. The second runs the first again before testing the reader, learning, competence and facade. Missing code is a blocker. Any failed, skipped, missing or expected-failure contract keeps the checkpoint open. These commands cover the packaged unit tests. The plan also requires independent replay, trace and regression checks.

The proposed package is deliberately absent in this tests-first commit. Until implementation, the phase commands should exit nonzero. File names start with `contract_` so ordinary discovery of existing `test_*.py` modules remains unchanged. Episode text and reference values in `episodes.json` are test data. Production code must never import these fixtures.
