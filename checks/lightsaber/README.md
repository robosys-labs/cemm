# Lightsaber development contracts

[Interior roles and one-observation predictions](CONTEXT.md) traces the latest 504-question comparison, including tied copy alternatives and all earlier single-story lessons.

[Plan 1B repairs and measured transfer](REVISION.md) compares the original reader with the repaired one and separates changed estimates from new correct answers.

[Shared roles across clauses](ROLES.md) measures which new answers depend on another mention and which survive comparisons with word position.

[Graph discovery and four-way diagnosis](SYNTHESIS.md) covers the 504 paired comparisons, direct and inverse synthesis, work limits and the remaining transfer gap.

[Event correspondence and chance](CORRESPONDENCE.md) covers the earlier 504-question audit, the original false predictions, positional controls and evidence interventions.

[Recurring event structures](RECURRENCE.md) covers the earlier paired participant forecasts, property transfer and counterfactual outcomes.

[Entity and property identity](IDENTITY.md) covers the four previous false changes and transfer under changes in wording.

[Learning state changes](CHANGE.md) records the initial 504-question audit, all proposed event changes and the controlled transfer tests.

[Partial observations and implicit outcomes](PARTIAL.md) records the previous comparison, forward learning checks and controls.

[Single-passage discovery](DISCOVERY.md) records the empty-reader trial, all 504 independent questions, transfer ablations and the latest regression checks.

[Recursive clauses and interacting events](COMPOSITION.md) includes the frozen prose evaluation, limits and current verification commands. See [the preceding discourse milestone](DISCOURSE.md) and [the earlier paragraph and transfer comparison](DEVELOPMENT.md) for the original gaps.

See the [native results, limits and replay instructions](RESULTS.md) and [foundation checkpoint](FOUNDATION.md).

Run these opt-in checks from the checkout root with Python 3.11 or newer.

```sh
python3 -B -m checks.lightsaber.run 1a
python3 -B -m checks.lightsaber.run 1b
```

The first phase exercises lineage, atomicity, typed roles, joint inference and native validation without a reader. The second runs the first again before testing the reader, learning, competence and facade. Missing code is a blocker. Any failed, skipped, missing or expected-failure contract keeps the checkpoint open. These commands cover the packaged unit tests. The plan also requires independent replay, trace and regression checks.

The tests-first revision deliberately omitted the package. On the implementation branch run both the phase runner and the additional atomic, discovery and transfer checks in RESULTS.md. File names start with `contract_` so ordinary discovery of existing `test_*.py` modules remains unchanged. Episode text and reference values in `episodes.json` are test data. Production code must never import these fixtures.

## Independent experiments

Run with assertions enabled. No production package is needed.

```sh
python3 -B checks/lightsaber/experiments/frontier.py
python3 -B checks/lightsaber/experiments/arithmetic.py
python3 -B checks/lightsaber/experiments/one_two.py
python3 -B checks/lightsaber/experiments/scoring.py
```

The frontier experiment constructs eight typed single-write programs over two possible targets and prior values. It prints candidates before comparing observed fields. Its resume pointer pages through a finite regenerated list. It tests a versioned registry and preserves ambiguity. It assumes aligned inputs. It does not implement general synthesis or text understanding.

The arithmetic checks cover family weighting, neutral rows and solver denominators. The text experiment assumes three familiar examples, one unknown line and a structured query. It retrains on each consistent token order. The scoring examples test aggregation over independently replayed rows, including a grounded wrong answer and a lucky guess. A separate evaluator must verify provenance, connectivity, scope and conflicts upstream. Never treat this toy reducer as authority for evidence or external action.

The empty exposure.csv records document checkpoints. Enter one copy per run and condition. Use fractions for rates. Count each held-out family equally in the main report. Preserve unmatched, missing and failed items in their original denominators. No experiment here completes a production checkpoint.
