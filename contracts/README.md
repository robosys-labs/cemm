# The first 25 behavior checks

The story and expected decisions are in `first_slice.json`. Implement two independent input adapters to the new solver. The first supplies typed assertions. The second reads each prose sentence exactly as specified. Use a fresh session for each variant, apply the replacements, omissions or append operations, then answer the specified question at its knowledge cut. Within the conflict variant both reports concern the same occurrence. The story rules are part of the fixture.

The first-slice checker validates externally recorded trace fields. The implementation under test must have access to the story, rules, visible options where applicable and question. Keep expected values and score keys in the evaluator. Do not train on these checks, and extend them with independent name changes, alternative sources and unseen actions.

Record one JSON object per line, 50 records in total. Each case ID occurs once under each adapter. A minimal example of the record layout follows. Hashes shown here are placeholders.

```json
{"case":"F01","adapter":"prose","as_of":4,"status":"supported","value":"Amos","evidence":["r1","r2"],"selected":null,"truncated":false,"world_before":"w","world_after":"w","semantic_hash":"s","plan_hash":"p","candidate_hash":"c","proof_hash":"d"}
```

- Use `structured` or `prose` for the adapter. Type booleans explicitly. A missing answer uses JSON null. A choice records the exact option text or null.
- Give disputed answers positive and negative evidence lists. Include both in the evidence union. For F22, `alternatives` must contain Amos and Ben.
- Project evidence onto original story IDs for the checker. Save the complete typed derivation DAG separately with rule versions, guards, time intervals and scope. A role can cite its direct occurrence. A derived current owner must also cite the premise that made transfer possible.
- Canonicalize variables, local entity IDs and order-insensitive collections before comparing semantic hashes. Exclude surface offsets and adapter names from semantic comparisons. Keep semantics, sign, scope, uncertainty, occurrence and time. Compute hashes independently from captured traces, never from the expected result. The world hash excludes presentation and dialogue focus. The candidate hash includes alternatives and proof references before options enter the system.
- The checker tests fields, trace equality, specified minimum support and unavailable IDs. It cannot verify the causal validity of a proof, detect every extraneous premise, or authenticate a claimed hash. Check proof replay, refusal of a fabricated guard and removal of each parent independently. Publish failed cases as well as passes.

```bash
python3 -B contracts/check_slice.py --self-test
python3 -B contracts/check_slice.py new-reader-traces.jsonl
```

The self-test runs fabricated passing records plus cases with wrong answers, missing premises, invented options, duplicate records, branch errors and changed hashes. This is a test of the checker. No rewrite implementation is included.

## Additional paired controls

In `pairs.json` each row is [case ID, skill, question, first story and its references, second story and its references]. Both forms must pass. The `replay/pairs.py` runner tests surface answers on the old releases. The future implementation should additionally report the derivation, scope and state differences. P09 uses the ordinary gift and loan interpretation from the first slice. P15 expects a computed amount, accepting the digit or its number word. P16 uses a definition local to the story.
