# M51 — scope-preserving support inquiries, quantities, exceptions and prerequisite-aware planning

## Release

Based on M50. Profile `grounded-episode/51`; older journals require replay. Runtime Python: 13,870 → 13,948 lines (+78, +0.56%). One native category (`detail` as information), two additional lexical index entries, no additional runtime dependencies or LLM calls. No new interaction frame or relational contract. The frozen evaluator is byte-identical to M50 (SHA-256 `1d9945247075ba4d8048212c0636e66dcf630518cc0ee4082b952df3d43dd884`).

## 1. Frozen support benchmark

| Domain | M50 | M51 |
|---|---:|---:|
| Everyday physical world | 6/6 | 6/6 |
| General conversation | 7/8 | 7/8 |
| Accounts and authentication | 5/8 | 5/8 |
| Device and email support | 9/11 | 9/11 |
| Billing and orders | 8/9 | 8/9 |
| Policies and procedures | 2/6 | 2/6 |
| Published support excerpts | 1/9 | 1/9 |
| Total | 38/57 | 38/57 |
| Missed-obligation turns flagged by runtime | 16/16 | 14/16 |
| Sound false-answer foils | 0 | 0 |

No fresh external samples were collected. Two missed frozen probes are now exact source-verifiable richer meanings under the new diagnostic: `How do I reset my password?` preserves a possessed description without creating a password instance, and `Could you please provide more details?` preserves the additional-quantity operand. The old evaluator instead asks for a concrete password identity and an unqualified nominal object respectively. Do not count these as passes in the original score or claim perfect gap detection. The two turns need no clarification according to the current assessor, but this is not an independently established general uncertainty-detection rate. See the exact receipts in `evaluation/support_assessment_m51.json` and the matched comparison below.

## 2. Matched development diagnostic

`evaluation/support_goal51.py` was run unchanged against M50 and M51. It uses authored, scope-preserving native queries, an explicit shared dialogue setup and an explicit reply to the unresolved `can` modality in one case. All semantic probes require source-backed, independently replay-verifiable support and reject sound positive foils. No events are fabricated.

| Semantic obligation | M50 | M51 |
|---|---|---|
| Method inquiry with described password | Fail | Pass |
| Method inquiry with existing password | Fail | Pass |
| Request for more details | Fail | Pass |
| Request for more messages | Fail | Pass |
| Explicit permission with exception | Fail | Pass |
| Exception with ambiguous `can`, after clarification | Fail | Pass |
| Total | 0/6 | 6/6 |

Zero sound false-answer foils on both versions. These are targeted development cases, not a blind holdout. The clarification-supplied case is not counted as autonomous comprehension on the frozen corpus.

## 3. Prerequisite-aware candidate reasoning

Acquired meaning-valued requirements now participate in both single-step support options and ordered procedure progress. A positive, source-verifiable atomic generic prerequisite is matched against the proposed action using explicit case bindings and supported native kinds. The requirement must have the same frame and role structure. A resource kind requires a caller-provided binding; the engine does not search other customer episodes or invent a witness. A candidate additionally requires supported local possession/association and explicit availability. Missing evidence is not proof of absence. These are conservative planning checks, not sufficient conditions for success or authority to execute.

| Stage (same approved authored documents and customer case) | M50 | M51 |
|---|---|---|
| Resource not bound | candidate | needs_resource_binding |
| Resource associated; availability unknown | candidate | needs_resource_observation |
| Explicitly available resource | candidate without prerequisite proof | candidate with verified prerequisite evidence |
| Explicitly unavailable resource | candidate | resource_obstructed |
| Correct stage with verified requirement evidence | 0/4 | 4/4 |

The test also verifies that another person's resource cannot satisfy the customer's requirement, withdrawing the requirement removes its planning constraint, and subsequent resource unavailability does not invalidate an already observed occurrence. Goal-directed search distinguishes missing resource evidence from a failed action. Generic quantified requirements, nested prerequisites, resource discovery/binding without the caller, implicit availability, and arbitrary feasibility reasoning remain outstanding. Requirement checking scans current claims; it is not general dependency-local scheduling.

## 4. Architecture and semantic boundaries

- **Inquiries:** a method question uses the existing `inquiry` and `selection` meanings. When a possessive target lacks a concrete referent, the query can retain the existing native possessed description; actual possession and action are not asserted. Source-recorded inquiries with answer variables are now indexed for exact native proof lookup without being used as fact/rule witnesses. Their selection variables are not bound to facts by this mechanism. Known and described targets both work, including reopen/withdrawal. Answer generation for the method itself is a separate obligation.
- **Additional quantity:** requests such as `provide more details` use the existing `described_group` relation with `additional` quantity and unspecified distinction. A plural noun operand is required by this English adapter mapping. `detail` is seeded as a kind of information. No exact number, particular comparison baseline, new individual, or performed provision is inferred. Other comparative quantities remain incomplete.
- **Exceptions:** reuse the existing descriptive scope for generic trailing and leading `unless`. Canonical native ordering is condition then consequence, consistent with `if`; the guarded modality remains intact. Prior consumers of the old `unless` ordering must migrate. A literal permission is understood directly; the ambiguous modal `can` still requires clarification. The root does not assert either the permission outside its guard or the completion state. General exception application to execution and arbitrary nested scope remain incomplete.
- **Planning:** uses verified existing native proofs rather than a new workflow or knowledge subsystem. Resource evidence and rule applicability are bounded as described above. No claim of new causal laws, actual event, success probability, or general authorization.

## 5. Verification

- M50's unchanged regression suite: 339/339, 122.529 s (`evaluation/test_results51_pre.txt`).
- New focused suite: 8/8, 20.939 s (`evaluation/test_results51_focused.txt`). Both were run on the M51 runtime; separate runs, 347 tests passed in total. No inherited test assertions were changed.
- Matched semantic diagnostic: M50 0/6, M51 6/6; prerequisite stages M50 0/4, M51 4/4.
- Continuous comprehension 9/9; situation integration 3/3; retained scopes 7/7 and 7/7 controls; direct native root 7/7; open continuity 5/5 and 5/5 controls. Existing authored procedural progress sequence still yields candidate → observation → candidate → goal not met → goal met.
- Frozen support score unchanged; no new end-to-end speed measurement or blind published benchmark is claimed.

## 6. Reproduce

From unpacked M51 root:

```sh
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/support_assessment36.py /tmp/support51.json
PYTHONPATH=. python evaluation/support_goal51.py /tmp/matched51.json
# Use absolute path to unpacked M50 root, from M51 directory:
PYTHONPATH=/path/to/M50 python evaluation/support_goal51.py /tmp/matched50.json
for b in continuous43 situation_integration44 open_scope45 native_root46 open_continuity47 procedures40; do
  PYTHONPATH=. python evaluation/$b.py /tmp/${b}_m51.json
done
sha256sum -c evaluation/runtime51.sha256
```

## 7. Remaining priorities

Resolve contextual modality and reported inability without forcing a particular interpretation; handle remaining ordinary inquiries and implicit action arguments; acquire unfamiliar action definitions and resource conditions from external prose; extend exception and prerequisite reasoning to nested and quantified meanings; complete dependency-local semantic scheduling and persistence. Run fresh multi-turn published support passages with a precommitted scope-preserving evaluator instead of modifying the frozen gold. The strict published subset remains 1/9 and general support comprehension 38/57.
