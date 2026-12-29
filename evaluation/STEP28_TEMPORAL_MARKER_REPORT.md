# Step 28 — Temporal-Marker Port Repair (in 2011 ≠ particle)

Baseline: `d599e1dd` (Step 27). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## Defect (recorded in Step 27)

`Amara Nwosu repaired three radios in 2011.` + `How many radios did Amara Nwosu repair in 2011?` returned `unresolved`: the compiled plan requested `('role','?event','particle','e3')` while the passage stores the marker under `relation`. Root cause: `binding.orient` treats a particle-shaped marker (`in` carries `verb_particle`) as a phrasal particle unless the governed nominal is tagged temporal; `2011` is tagged only `number`, so the temporal-adjunct guard did not fire and the preposition was moved to `particle`.

## Fix

`binding.orient`: the temporal/adjunct guard now includes `number` and `ordinal` nominals. A particle-shaped marker governing a quantified or temporal nominal stays a prepositional relation, never the verb's particle. Curriculum tags only (no surface word lists).

## Measured

- `in 2011` → **supported 3** (was unresolved).
- `in 2010` → **unknown, value None** (no cross-year leakage).
- unscoped → supported 3 (unchanged).
- Regression test added (`checks/test_binding_contract.py::test_temporal_marker_keeps_relation_not_particle`).

## Verification

- Gate: `checks` **380 OK**, `tests` **283 OK**, `acceptance` **58 OK**.
- Legacy panels vs Step 27: sealed 40, blind 40, fables 17/13, fresh 50, fresh2 39, neutral 158/30 — **0 row diffs** on all six.
