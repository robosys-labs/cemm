# External-prose receipt harness

Small, reproducible harness for the unchanged external diagnostic prose. It
separates what the reader retained, what the query decoder understood, what the
native reasoner proved, what was rendered, and how long each operation took.
It is a receipt, not an accuracy score: a preferred reading answer is never
reported as certified, and a known gap or pending work is never a pass.

## Files

- `evaluation/external_prose/manifest.json` - frozen inputs and expectations.
- `nucleus/prose_evaluation.py` - loader, validator, stage views, verdicts,
  case/manifest runners and CLI.
- `tests/test_prose_evaluation.py` - harness controls (not external accuracy).

## Manifest

Schema: `cemm.external_prose_manifest/1` (`MANIFEST_SCHEMA`).

```json
{
  "schema": "cemm.external_prose_manifest/1",
  "frozen": true,
  "policy": {"unit_budget": 128, "max_cases": 16, "max_probes_per_case": 16},
  "cases": [
    {
      "id": "account-state",
      "split": "development",
      "mode": "chat",
      "source": "My account is locked.",
      "turns": [{"id": "t1", "speaker": "Learner", "addressee": "CEMM",
                 "text": "My account is locked."}],
      "probes": [
        {"id": "account-state:locked", "kind": "original",
         "question": "Is my account locked?",
         "expect": {"status": "supported",
                    "rationale": "The source directly states the account is locked."}}
      ]
    }
  ]
}
```

Validation (`validate_manifest`) rejects anything that is not an exact-schema,
frozen, bounded manifest: case and probe ids must be globally unique, turn ids
unique inside a case, `split` must be `development` or `holdout`, `mode` must be
`chat` or `prose`, chat turns need stable ids plus `speaker`/`addressee`
envelopes, and case/probe counts must fit the policy. For chat cases `source`
must equal the space-joined turn text. An optional top-level `sha256` is checked
against the canonical digest of the manifest without that field when present.

`manifest_sha256(manifest)` is the canonical 64-character digest
(`nucleus.grounding.digest`), independent of JSON formatting or key order. The
shipped manifest currently hashes to:

```
4623bfd3cc07fdf8af9233a29cdc37ccb58d3a9287a5cc1ca4ec909a2968c798
```

## Splits and redaction

Every case shipped here is `development`: all five sources were supplied in the
task prompt, so there is no genuine unseen holdout. `holdout` is supported for
later blind runs. In a holdout receipt, source text, questions, rationales,
rendered text, chat envelopes and every string inside `goal_dependencies` are
replaced by `[holdout redacted]`; `query_gap` is reduced to its code before the
first `:` (for example `missing_reference`). Hashes, counts, statuses, flags,
numbers and non-string structure remain so a result can still be judged without
leaking the text. A requested split that selects no cases is rejected rather
than silently returning an empty receipt.

## Stages

- `read_ns` - one `Engine.read_chat`/`read_prose` call on a fresh in-memory
  `Engine` (never `ChatLab`, so no UUIDs enter the receipt).
- `ask_ns` - one `Engine.ask` call. It includes query decoding and native proof;
  the harness deliberately adds no semantic instrumentation to split them.
- `render_ns` - one `Engine.render` call.

Per case the receipt records source-unit count, retained/rootless/open units,
pending units, work/exhaustion counters, per-probe query gap/open, native
status, completeness/proof flags, bindings, rendered text and all three
timings. `rootless_units` is the raw-unit count without a retained active root
(`source_units - len(partial_sources)`); it is an inventory, not a measure of
semantic loss.

`proof_stage(answer)` reports `native_status`, `claim_tier`, `certified`,
`preferred`, `proof_verified`, `complete`, `native_complete`, dependency
receipts, bindings and binding count. `claim_tier` is `certified` only when
`proof_verified and complete` and there is no pending source coverage, query gap
or open query; it is `preferred` when premise derivation is valid, otherwise
`pending`, `query_open` or `unknown`. Native status alone never implies
certification.

`decode_stage(answer)` reports only `decoded`, `query_open` and `query_gap`; it
does not consult proof status. A text query may fail to decode while the natively
declared query still proves - the controls exercise that separation.

`outcome_view(receipt)` strips runtime (`runtime_ns`, any `*_ns`, `timings`),
host metadata and timestamps everywhere, and the receipt's own top-level output
path/cwd. A nested field named `output` is semantic outcome and is preserved, so
two runs can be compared deterministically without erasing meaning.

## Expectations and verdicts

Expectation statuses: `supported`, `denied`, `unknown`, `qualified`, `pending`,
`known_gap`, `skipped` (each with a rationale).

Verdicts: `pass`, `fail`, `known_gap`, `pending`, `unmapped`, `skipped`.

- `supported`/`denied` compare the native status exactly.
- `unknown` is evaluated only when the query decoded and is neither open nor
  gapped (`decode.query_gap is None and not decode.query_open`); otherwise it is
  `unmapped`, never a pass.
- `qualified` passes only with a preferred (non-certified) supported/denied
  answer. It cannot inspect the internal scope, so it does not by itself prove a
  possibility was scoped rather than asserted.
- `known_gap` and `pending` are predictions checked against the observed state,
  not echoed: if the native answer has become supported/denied the verdict is
  `fail` (a stale expectation). They are never passes.
- Any pending source work makes an otherwise supported probe `pending`, never a
  pass.
- `unmapped` means the probe has no comparable native status or the unknown
  query did not decode.
- `skipped` is for a probe explicitly marked skipped; it is not asked.

Chat probes use the last turn's `speaker`/`addressee` envelope; a probe may
override either field with its own `envelope` object. A probe may instead carry
an encoded `native` meaning (an `Atom` or `Form`). Its `SUBJECT` placeholder is
resolved from exactly one matching retained source occurrence, then
`Engine.ask_meaning` is used; the probe's `question` is only a label for
comparison. Native probes take no chat envelope.

`run_case(case)` returns one case receipt. `run_manifest(manifest, split=None)`
returns `(receipt, summary)`. `main(argv=None)` accepts a manifest path and an
optional `--output`; without `--output` it prints the JSON receipt. Exit codes:
`0` no failures, `1` failures (including unmapped), `2` invalid input, `3`
pending work without failures.

## Baseline (frozen inputs, current code)

15 probes: **4 pass, 11 known gaps, 0 fail**, 0 pending, 0 unmapped, 0 skipped.
The CLI exits 0.

| case | probe | expect | native | tier | query gap | verdict |
| --- | --- | --- | --- | --- | --- | --- |
| account-state | locked | supported | supported | preferred | - | pass |
| modal-account | login | denied | denied | preferred | - | pass |
| faq | how-reset | known_gap | unknown | unknown | - | known_gap |
| faq | where-reset | known_gap | unknown | query_open | missing_reference:where | known_gap |
| faq | error-what-to-do | known_gap | unknown | query_open | modal_wh_meaning_unresolved | known_gap |
| billing | problem | known_gap | unknown | query_open | missing_reference:customer | known_gap |
| billing | who-charged | known_gap | unknown | query_open | wh_meaning_unresolved | known_gap |
| billing | what-should | known_gap | unknown | unknown | - | known_gap |
| billing | dana-charged | known_gap | unknown | query_open | question_inversion_unresolved | known_gap |
| billing | was-i-charged | known_gap | unknown | query_open | question_inversion_unresolved | known_gap |
| billing | customer-asking | known_gap | unknown | query_open | unresolved_nominal:customer asking for | known_gap |
| realistic-email | locked | unknown | unknown | unknown | - | pass |
| realistic-email | possible-locked | qualified | supported | preferred | - | pass |
| realistic-email | problem | known_gap | unknown | query_open | missing_reference:customer | known_gap |
| realistic-email | how-reset | known_gap | unknown | query_open | wh_meaning_unresolved | known_gap |

The bare `Is the account locked?` question stays `unknown`: “probably locked”
is not a fact. The separate native possibility probe resolves the retained
subject and returns a **preferred** supported consequence, never a certified
one. Known-gap entries remain explicit query-form/reference gaps or questions
without a goal or taught policy; they are not successes.

## Concerns

- Active reading answers are structurally preferred: the preferred-hypothesis
  boundary sets `proof_verified` and `complete` to false, so no external answer
  can currently be `certified` in this receipt. Certification remains a
  live-world/admission boundary, and the receipt additionally refuses to certify
  across pending coverage, a query gap or an open query.
- Eleven of fifteen probes are known query-form or reference-decoding gaps, not
  evidence that the source was never read. The FAQ and billing sources are
  retained, but questions such as `how`, `where`, `who`, `what should`, inverted
  `was I` and `customer` nominals do not map yet.
- The possibility probe is preferred, not certified, and its `qualified`
  verdict does not inspect the scope internally. The bare locked question is a
  separate probe and stays unknown.
- `ask_ns` mixes query decoding and native proof by design. Read, ask and render
  costs are recorded separately, but decode/proof are not artificially split.
- No shipped case is an unseen holdout, and the 15 probes are developmental
  diagnostics, not an estimate of general external comprehension. Holdout
  redaction is exercised by a control that runs the email case as holdout and
  checks that query-gap suffixes and source-derived strings do not leak source
  text; a synthetic probe separately checks pending goal-dependency redaction
  because the current email receipt no longer has a pending goal dependency.

## Run

```powershell
python -m unittest tests.test_prose_evaluation -v
python -m unittest discover -s tests -v
python -m nucleus.prose_evaluation evaluation/external_prose/manifest.json
python -m nucleus.prose_evaluation evaluation/external_prose/manifest.json --output receipt.json
```
