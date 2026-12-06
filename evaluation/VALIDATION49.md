# M49 — native relational states, state transitions and generic conditional scope

## Release scope

Based on the supplied M48 archive. Profile `grounded-episode/49` requires replay of earlier journals. Runtime Python grows from 13,753 to 13,804 lines (+51, +0.37%). Native `core_seed.json` is byte-identical to M48 (SHA-256 `9ce3fa27d0042f8c526323f1a89736da2c4ef34c56ac0a6e511ec460e748405d`). The English adapter adds four bounded mapping tables using existing concepts/surfaces: relational-state `connected to`, aspectual `stopped`, eventive nominal `update`, and operational bearers for `working` (device, software, system). No new native frame, ontology entry, truth store, runtime dependency or LLM call. The code changes are in `language.py`, `composition.py`, `session.py`, and `language_en.json`.

## Frozen evaluation

`evaluation/support_assessment36.py` remains byte-identical (SHA-256 `1d9945247075ba4d8048212c0636e66dcf630518cc0ee4082b952df3d43dd884`). M48 and M49 have the same 42 cases, 54 turns, and 57 semantic obligations. No gold changes, no clarification answers injected. The M48 receipt is preserved alongside the M49 receipt. The evaluator requires complete verified source support and no sound foil support.

| Domain | M48 | M49 |
|---|---:|---:|
| Everyday physical world | 6/6 | 6/6 |
| General conversation | 7/8 | 7/8 |
| Accounts and authentication | 5/8 | 5/8 |
| Device and email support | 7/11 | 9/11 |
| Billing and orders | 8/9 | 8/9 |
| Policies and procedures | 0/6 | 1/6 |
| Published support excerpts | 0/9 | 0/9 |
| Total | 33/57 | 36/57 |
| Problematic turns flagged | 21/21 | 18/18 |
| Sound false-answer foils | 0 | 0 |

The three new complete obligations are connection (phone connected to network), failure after change (application stopped working after update), and conditional (payment fails → customer receives a message). The latter is a scoped relationship, not an actual payment failure or message event. The device and email category score is 81.8%; overall score is 63.2%. These are small purposively selected development cases, not blind or representative production measurements. The strict published support subset has not improved.

## Architectural changes and safeguards

1. **Relational state operands:** A declared copular endpoint relation uses the existing `connect` frame, with both explicit endpoints checked by the native role contract. It is a descriptive claim, not an observed connection action. Present, past, and signed scopes remain distinct. The reverse orientation and performed-action foil remain unsupported. The bounded profile is presently `connected to` only. The substrate does not yet maintain a general current-state index for arbitrary relational predicates; conflicting successive connection observations may remain disputed rather than latest-state replacement. No network reachability or connectivity to a different endpoint is inferred.
2. **State cessation and temporal anchors:** A completed aspectual verb and a grounded boolean gerund property are bound through the existing `acquire_state` result contract. For the operational sense of `working`, native type ancestry must support device/software/system. The actual result is the explicitly reported nonworking state. Existing effects, event ordering, and independent transition verification handle the occurrence. No earlier positive observation is manufactured. The corresponding copular property uses the same operational type constraint rather than confusing device functionality with an ongoing human work activity. Explicit past qualifiers remain nonexecuting historical descriptions, and negative scope does not assign a result. An explicit definite eventive nominal (`the update`) after a factual temporal connector supplies a local event anchor, with the existing `happen` description and `after` composition. No update actor, affected object, exact time, causal link, or separate performed update event is fabricated. General nominalized events, arbitrary aspectual operators and historical insertion remain open.
3. **Generic conditional participants:** In an expository IF with no situated participants or existing instance witnesses, the pre-existing descriptive scope is activated for its child propositions. An independently named known category in the condition/consequence may be a distinct kind operand instead of a new scene entity. Existing conditional participant resolution, type checking, and scope guards remain active. The resulting whole IF is admitted without asserting its children or creating an event. This is intentionally bounded; generic rules in a mixed scene/document context and arbitrary exceptions remain unresolved. Explicit `unless` has not been changed.
4. **Learning transfer:** In an authored experiment, CEMM first encountered a previously unseeded modem or zindle as a customer possession. It then acquired `A modem/zindle is a device` from an approved supplied corpus. Native type ancestry allowed the same operational state transition when the customer reported that the item stopped working. The state and transition verified in 2/2 cases. Withdrawal of the classification removed the supported conclusion in both. No new action lesson or device-specific predicate was supplied. A proactive explicit topic alone, without an active learning target, did not admit this unfamiliar classification; that remains a separate limitation of the existing acquisition policy.

## Verification

- Initial M49 regression run before final type-scoped transition refinement: 324/324 (117.167 s).
- Final complete suite after all runtime changes: **331/331 passed** (126.854 s), including 7 focused tests. Focused run: 7/7 (1.298 s). Source withdrawal, persistence, negative and historical scopes, no fabricated event/actor, temporal links, transfer to another known category, and no asserted conditional child are checked.
- Same earlier diagnostics: continuous comprehension 9/9; situation integration 3/3; retained-scope 7/7; direct native root 7/7; open-meaning continuity 5/5 with 5/5 negative controls. Earlier difficult published procedures remain 0/3. Existing goal/procedure behavior passes. Learned category state-transfer diagnostic 2/2.
- No evaluator modification, native seed additions, new dependencies, or claims of an end-to-end latency improvement. General shared-modality clarification, prerequisite orientation/implicit actor semantics, long-range context, dependency-local scheduling/checkpoints and general source learning remain outstanding.

## Next priorities

1. Represent a resource requirement for an action using a native scoped action operand, without silently choosing the password as actor. The existing `prerequisite` contract has entity-valued roles and an older process→resource convention; the frozen evaluator expects resource→meaning. Resolve that representation mismatch transparently before claiming support. Preserve explicit role-mismatch negative controls.
2. Propagate a clarified modal sense through an explicitly shared modality while retaining independent negation scope. Do not assume ability whenever the surface is `can` or `cannot`.
3. Improve question/nominal composition and published support transcripts, distinguishing useful incomplete understanding from fully verified meaning. General policies and published excerpts remain the weakest domains.
4. Complete local dependency propagation rather than adding separate workflow or situation systems.

## Reproduce

From the unpacked M49 root (Python standard library):

```sh
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python -m unittest discover -s tests -p test_support_relational49.py -v
PYTHONPATH=. python evaluation/support_assessment36.py /tmp/support49.json
PYTHONPATH=. python evaluation/learned_state_transfer49.py /tmp/transfer49.json
for b in continuous43 situation_integration44 open_scope45 native_root46 open_continuity47 procedures40; do
  PYTHONPATH=. python evaluation/$b.py /tmp/${b}_m49.json
done
sha256sum -c evaluation/runtime49.sha256
```

See `evaluation/support_assessment_m49.json`, `evaluation/test_results49_release.txt`, `evaluation/test_results49_focused.txt`, `evaluation/learned_state_transfer49.json`, the earlier diagnostic receipts, and `M49.patch` (runtime and focused tests relative to M48). Timing is local and environment-sensitive.
