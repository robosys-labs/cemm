# M5 Gate Report — dev-only (2026-12-28)

Pre-registered gate: SQuAD-dev graded F1 > 0.62 with U5 forbidden.
**Result: NOT MET.** Measured ceiling with current mechanisms is ~0.19.
Per plan C12 the locked holdout was not run and no parameter was tuned on it.

## Measured dev numbers (guard on, pretrained lexical language loaded once)

| Arm | EM | F1 | Notes |
|---|---|---|---|
| M3 frontier structural (graded) | 0.060 | 0.107 | `evaluation/m3_squad_dev_graded.json` (M3 commit) |
| + M4 lexical operator priors | 0.057 | 0.107 | unchanged; paraphrases already canonicalized by curriculum paradigms |
| + M5.2 lexical-alignment, structural preferred | 0.080 | 0.172 | lexical subset (104 items) F1 0.189 |
| + M5.2 lexical-alignment, lexical preferred on unknowns | 0.073 | 0.189 | current head (`m6_recon_dev_fallback.json`); structural subset F1 0.227 |
| Structural-only after reconstruction change | 0.057 | 0.107 | identical (`m6_recon_dev_graded.json`) |

Calibration (`evaluation/frontier_calibration_v1.json`, dev prefix 120,
coordinate ascent, foil guard = 0 supported on prose_dev in every trial):
base 0.087 → fallback on 0.134 → lexical-preferred 0.141. `fallback_min_score`,
`lexical_min_similarity`, and `lexical_floor_mass` were indifferent at the
tried values. Best config stored in the calibration receipt
(`fallback_enabled=true`, `prefer_structural_unknown=false`, defaults otherwise).

## Autonomous shared-event reconstruction (ceiling mechanism)

`AcquiredLanguageMemory._reconstruct_shared_events` promotes shared
executable event structures from schema trials without whole-record
`transferable` admission (which a record containing an unknown predicate
can never satisfy — the previous chicken-and-egg blocker):

- one representative trial per independent binding; signed effect patterns
  common to all bindings; alignment to known operators whose own trials
  share the pattern for compatible role sets;
- with ≥4 episodes, promotion requires pairwise-distinct role filler
  signatures (identifiability); otherwise the structure stays at
  projection level with no guessed correspondence;
- aligned rival trials from a record holding an unknown-operator rival are
  excluded from prototypes, so a learned alignment cannot authenticate
  its own premises;
- retraction of prototype sources revokes the operator correspondence;
  retraction of episode sources shrinks/removes the learned effects
  (exact integer/source lifecycles, no stale promotions).

Controlled demonstration (`checks/test_shared_event_reconstruction.py`):
invented `glorped` across four varied transfer episodes aligns to `give`
(posterior 0.85), executes in a new episode (`Who gave the key to Omar?`
→ supported `Nia`; `Who owned the key?` → supported `Omar`), retracts
cleanly, is blocked by the indistinguishable-signature foil, and never
promotes from a single binding. A latent crash exposed by aligned
readings (tuple provenance from contrast-teaching chart rules reaching
`Evidence`) is fixed by `_source_names` flattening at claim construction.

Accumulation measurement on ordinary prose: one learning instance reading
the first 120 SQuAD-dev passages as separate episodes (lexical-preferred
config, guard on) reached F1 0.154 with **zero** promotions in 1,276 s.
Ordinary single-passage QA does not repeat shared effect structures with
explicit later state changes often enough for reconstruction to fire;
the remaining ceiling is candidate generation for one-off passages
(legacy funnel: `plan_no_execution` dominates), not operator alignment.

## Other gates (status)

- B1 MC160 open-answer (graded, baseline measured once): 12/240 pass.
- B2 fresh prose (baseline measured once, never tuned): dev answerable
  0.1875; holdout answerable 0.1062; foil supported rate 0.0 both.
  By skill (holdout): literal 0.073, reference 0.333, state 0.025, cause 0.0.
- C summarization content-unit (dev, scorer fixed to anchor-coverage):
  mean F1 0.5428 (precision 0.8165, recall 0.4444), all within cap.
  Below the 0.65 dev target; locked summary holdout not run.
- Legacy gate: checks 313 OK, tests OK, acceptance 58 OK.
  Legacy funnel/roles/panels unchanged by default-off frontier paths.

## Conclusion

Gates A/B1/B2/C are **not** met at >0.60. The reconstruction mechanism
breaks the operator-alignment ceiling where shared episodes exist, and
the lexical-alignment fallback roughly doubles dev F1 (0.107 → 0.189),
but neither reaches the pre-registered thresholds on ordinary prose.
Next lever per funnel evidence is passage/question candidate generation
and state/cause composition on dev stories only — not holdout tuning,
not score inflation.
