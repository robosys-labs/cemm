# Step 27 — CEMM-Ultra a22 Bindings Review: Core/Probes Contract

Source inspected (read-only): `C:\Users\Son\Downloads\cemm-ultra-0.24.0a22-bindings.zip`
(CEMM-Ultra 0.24.0a22: binding/ownership modules, arguments, observations, inference, reader, plus a pre-trained `weights/ownership42.pkl.gz` checkpoint.)

No code or weights were imported. The checkpoint is non-native pre-trained weight data and is excluded by the anti-gaming rules; only the binding contract's ideas were evaluated.

## Incorporated

- **`Decision.probes`** (new default-empty field): partial bindings now expose both sides of the contract already implied by our design — `program` is the hard core, `probes` the soft/optional conditions, `term_coverage` their per-term statuses, `missing` the open dependencies. Populated in frontier hypothesis/unresolved/certified decisions and in unified template execution.
- **Binding-contract property tests** (`checks/test_binding_contract.py`), mirroring a22's ledger stress and role-separation checks:
  1. An optional soft probe never defeats the hard core: with 4 read-events (box+shade, box without shade, book+shade, box+green), the book event is filtered by hard terms while the unshaded box event survives as `unknown` (never dropped) and the blue-shaded one is `satisfied`.
  2. Core+probes is strictly narrower than core alone: promoted replay (Step 3) selects exactly the blue-shaded actor while the core alone returns both.
  3. Passive missing agent never uses the bearer: `The west gate was opened.` → no value (and no gate alternative) for `Who opened the west gate?`; with `by Ahmed Musa` the agent is supplied.
  4. Frontier partial binding exposes non-empty `program` (core) and `probes` (all soft terms).

## Evaluated, not incorporated

- **Pre-trained ownership checkpoint** (`ownership42.pkl.gz`): external learned weights; forbidden in native reasoning and architecture-incompatible.
- **`alternative_core`/`partial_value` replacement estimates**: our graded alternatives already carry separate values without letting one support the other; no new field needed.
- **Support fraction as a utility** ("heuristic, not calibrated"): we keep the lexicographic coverage tier plus mass, already documented as a ranking signal, not a probability.

## Observed limitation (recorded, not fixed)

Date-scoped quantity questions remain weak: `Amara Nwosu repaired three radios in 2011.` + `How many radios did Amara Nwosu repair in 2011?` → `unresolved` (the compiled plan requests role `particle` while the claim stores the marker under `relation`), `in 2010` → `unknown`, unscoped → `supported 3`. This is a legacy Compiler port-mapping gap for temporal markers, recorded for the `H_constructed` question-side work.

## Verification

Gate: `checks` **379 OK**, `tests` **283 OK**, `acceptance` **58 OK**.
