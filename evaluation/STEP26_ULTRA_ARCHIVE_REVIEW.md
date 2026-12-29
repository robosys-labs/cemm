# Step 26 — CEMM-Ultra Archive Review: Incorporated and Rejected Ideas

Source inspected (read-only): `C:\Users\Son\Downloads\cemm-ultra-0.24.0a21-continuity.zip`
(CEMM-Ultra 0.24.0a21+continuity: Stream runtime, boundary model, classroom checkpoint, 42 entries).

This is a separate, much larger architecture. No code was copied or imported; only ideas were evaluated against this tree.

## Incorporated

- **Exhaustive-enumeration correctness testing** (from `test_continuity.charts`): small kernels are enumerated over all latent identity worlds and the solver's per-value masses compared exactly, instead of only spot checks. New `checks/test_probability_enumeration.py`:
  - mention identity masses match enumeration (0.6/0.4, sum 1);
  - independent mentions under `count` aggregation match the joint enumeration ({2: .48, 1: .52});
  - soft three-valued coverage matches direct evaluation (`satisfied` vs `unknown`), never a silent drop.

## Evaluated and rejected (with evidence)

- **Evidence source-reliability scaling of mass** (`_observation_weights` multiplied by weakest supporting `Evidence.reliability`). Ultra scales usable grounding by source reliability, but in this kernel `Evidence.reliability` is provenance metadata: 7 established learning/schema tests regressed because learned evidence carries reliability < 1. Reverted; the idea would need an opt-in view or a separate declared channel, not global mass semantics.

## Candidate ideas for later (not implemented)

- **`unexplored` mass**: Ultra reports the probability mass of boundary intervals without a materialized state even when one predicted state exists. Our executor reports truncation only on budget exhaustion; a residual-mass field on `QueryResult` would make incomplete exploration quantitatively visible.
- **`cuts` / unaccounted token indices**: expose source intervals, mass and unaccounted tokens for a reading. We retain source spans and accounting checks; a diagnostic projection is feasible.
- **Boundary-path retention** (two high-scoring boundary paths kept): we already retain up to two posterior-softened alternatives per clause (Step 20) with a 0.15 posterior floor.
- **Source confidence conditioning** (`scene(docs, confidence=...)`, zero-confidence inactive in a Stream): we have per-record branches and evidence, but no uniform source-confidence parameter on reads.
- **UD-derived classroom statistics** (EWT attachment/boundary counts): relevant to the `H_constructed` school-grammar direction as *lesson data*, but its trained checkpoint is not portable to this architecture.

## Verification

Gate: `checks` **375 OK**, `tests` **283 OK**, `acceptance` **58 OK**.
