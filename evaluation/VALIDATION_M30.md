# CEMM Grounded Milestone 30 — relational participant descriptions

## Architecture and scope

M29 discarded the complete NASA charging and power-control sentences when origin and reduced passive descriptions occurred inside a participant. M30 uses an owned native `participant_description(subject, content, role)` operand that binds a particular slot of an existing native relation to its bearer; it does not project the content as an unrestricted fact. Location operands also require grounded role evidence. The English adapter binds `from` to the existing `originate` frame and recognized passive participles to their existing action frames. No equipment-specific vocabulary, charging law, new runtime module or external dependency was added. Unknown labels can remain open conceptual handles without fabricating type membership or concrete instances.

The authenticated retained-source projection can expose a scoped `described_part(content, context)` when its own native type requirements are supported, even if the surrounding action remains unknown. It preserves original source context and dependent taxonomy proofs. Unsupported or disputed descriptions are not projected. This path deliberately does not project positive descriptive fragments from negated or conditional parents. The original sentence remains incomplete when its action is unknown; partial support is not full verification. Later prose can ground a missing source or producer and enable compatible rehearsal of a supported enclosing interaction, without inventing actual occurrences. Withdrawing the later definition removes dependent proof support. The independent audit checks structural role ownership.

## Concrete development demonstrations

- `Water from a narl travels through space.` followed by `A narl is a river.`: native motion remains initially unsupported and rehearsal underdetermined. Later classification supplies the missing type evidence, enabling verification attributed to both sentences and compatible, noncommitting rehearsal. No unrestricted origin fact is inferred. Withdrawal revokes the support.
- `Heat produced by a narl travels through space.` followed by `A narl is a device.`: same convergence for a reduced passive producer description, with native `produce` as the relation rather than an invented verb.
- `A battery in a narl becomes hot.` followed by `A narl is a vehicle.`: explicit subject location retained and grounded; no unrestricted hot-state assertion.
- Exposed NASA charging sentence: a later `Solar panels are devices.` enables a verified *scoped fragment* for the electricity's source; `charges` stays unresolved. `in the spacecraft` is retained without attachment ownership because it may modify the charging operation or the battery. Even after `A spacecraft is a vehicle.`, neither location is certified. This deliberately corrects an initial overly eager attachment interpretation. Known postverbal direct location attachments in the supported nonchronological, binder-free path retain competing interpretations rather than select arbitrarily. This is not a general attachment solver, and broader quantified, relative-clause and chronological cases remain incomplete.
- Exposed NASA Hubble sentence: later `Power is energy. Solar arrays are devices.` supports the retained production description of power, not the unknown `managed` relation and not a universal production assertion. The PCU designation is retained separately. Both added descriptions are constructed follow-up evidence, not part of the unchanged external evaluation or independently verified scientific facts.

## Constructed post-freeze experiment

`evaluation/participant_transfer30.py` generated twelve nonce-label two-sentence sessions after freezing the runtime (`evaluation/runtime30.sha256`): four origins, four production descriptions and four explicit locations. Identical texts, native targets and foils were used for M29 and M30. M30 passed 12/12 and M29 0/12. Each passing session required initial absence of support, verified complete source proof depending on both inputs, rejected foil, compatible rehearsal, no actual instances/events/lessons, and withdrawal revocation. M29 does not have the new `participant_description` contract, so this is a capability comparison, not a representation-independent measure of ordinary prose understanding. Coverage in both versions: 123/148 available words (83.11%); 51/76 nonfunction words (67.11%), measured before each sentence. Receipt: `evaluation/participant_transfer_m30.json`; baseline: `evaluation/participant_transfer_m29.json`.

The preceding model-reuse benchmark was rerun and remains 12/12 (`evaluation/model_reuse_m30.json`). Older standalone evaluation scripts were not all rerun. The complete suite passed 172/172 (164 previous plus eight new; `evaluation/test_results30.txt`). The previous test files are unchanged; eight new tests cover native scope, provenance, recovery, rehearsal, withdrawal, ambiguous attachment, negation and wrong-role rejection.

## External prose (unchanged exposed corpus)

| Sentence | Initial lexical availability | Initial nonfunction availability | M29 complete | M30 complete | M30 status |
|---|---:|---:|---:|---:|---|
| Heat pump operation | 90.91% | 87.50% | 2/2 | 2/2 | grounded |
| Refrigeration classification | 90.91% | 87.50% | 2/2 | 2/2 | grounded |
| Ground-source equipment | 76.47% | 60.00% | 0/2 | 0/2 | partial |
| Battery charging | 66.67% | 33.33% | 0/2 | 0/2 | partial |
| Hubble power control | 50.00% | 22.22% | 0/2 | 0/2 | partial |

Overall available words 48/65 (73.85%); nonfunction 24/41 (58.54%); conservative native alignment estimate 7/65 (10.77%), unchanged. Alignment is not certified contextual understanding. Full obligations remain 4/10; five are unmapped and counted as failures; source-supported obligations 5/10; no supported mapped foils (0/5). Sentence status improves from 2 grounded/1 partial/2 unresolved to 2 grounded/3 partial/0 unresolved. Partial status measures retention, not correctness of the full sentence. The identical evaluation script `documentation28.py` and old receipts are retained; no extra follow-up text was supplied to the external benchmark. No fresh unrestricted corpus or independent external generalization claim. Exact remaining defects include `unknown_action:exchanges`, `unknown_action:charges`, `unknown_action:managed`, unresolved nominal modifiers and relational type gaps. No arbitrary law induction, temporal continuity or charging/energy-storage effect model was implemented.

## Runtime and reproducibility

Python runtime 10,849 -> 11,017 lines (+168, 1.55%); no new runtime modules or external dependencies. Native seed adds one participant-binding contract and location-grounding requirement; English seed adds the origin marker. Profile 30 requires journal replay. No controlled performance claim; diagnostics on the five sentences recorded a higher median reading time, but single runs are not a comparable performance study. The patch is `evaluation/changes30.patch`.

```bash
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/documentation28.py evaluation/documentation_m30.json
PYTHONPATH=. python evaluation/model_reuse29.py evaluation/model_reuse_m30.json
PYTHONPATH=. python evaluation/participant_transfer30.py evaluation/participant_transfer_m30.json
(cd cemm_grounded && sha256sum -c ../evaluation/runtime30.sha256)
```
