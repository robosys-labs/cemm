# Milestone 37 — bounded autonomous conceptual acquisition

## Claim and scope

The runtime can identify open conceptual categories in a chronological episode, search a caller-approved collection of raw prose excerpts, choose a native classification, resolve unknown category dependencies, admit source-backed knowledge and revisit earlier meanings without a person supplying the answer per target. This is a bounded autonomous learning loop, not autonomous internet crawling, general conceptual learning, source authentication or reliable unrestricted external comprehension.

No changes to seed or language bindings. No new runtime dependency or LLM. The source selector is intentionally restricted to category questions. Other questions are retained for the appropriate source or person; general documentation cannot certify a customer's actual state. A caller initiates `acquire_from` and supplies the approved documents. No external services are accessed by the runtime.

## Diagnostic results

Eight authored support utterances each start with a genuinely unknown category. Each receives the same nine-document corpus (eight short, unmodified published excerpts and a labeled authored distractor). The runtime is not given the expected parent or the relevant document. Native queries use independently specified gold kinds and the existing replay verifier. Later pronoun statements test original entity identity. Sources and full receipts are in `evaluation/external_learning_m37.json`; the exact corpus and executable checks are in `evaluation/external_learning37.py`. These are deliberately selected examples used during development, not a random holdout or a production accuracy estimate.

| Term | Original verified category | After acquisition | Original turn resolved | Same entity reused after learning |
|---|---|---|---|---|
| mailbox | No | folder | Yes | Yes |
| workstation | No | computer | Yes | Yes |
| scanner | No | device | Yes | Yes |
| modem | No | device | Yes | Yes |
| Chromebook | No | No | No | not counted |
| laptop | No | No | No | not counted |
| passphrase | No | No | No | not counted |
| receipt | No | No | No | not counted |

Summary: 0/8 -> 4/8 verified classifications; 4/4 verified same-entity subsequent state attribution among learned cases; 4/4 remaining unknowns retain questions. All follow-up state probes independently passed, even for the four unknown categories (so the successful follow-ups establish continuity, not an improvement attributable to learning alone). The Chromebook dependency cannot be completed because the laptop passage is not decoded into a usable classification. Passphrase and receipt also encounter unsupported nominal composition. No source is simplified into an invented answer. Only the extracted category is credited for projected definitions; the full source is retained as partial.

## Architecture and constraints

- Native clarification queue supplies targets; priority favors number of dependent targets then requirements. Surface matching only retrieves candidate units; native decoding determines the category, polarity and scope. Positive classification beneath unqualified conjunction/contrast is eligible. Negation, conditions and alternative scopes cannot supply positive classifications.
- Resolve an ungrounded parent recursively, with cycles and dependency depth bounded. Conflicting recognized categories or recognized negative statements for the same target cause abstention. A complete dependency chain is trialed and appended atomically. A candidate must have a grounded parent and satisfy every known role requirement; original evidence and conversation identity remain intact.
- Preserve document ID, SHA-256 of provided document text, unit index, raw source, projection indicator and learning question in the same durable episode journal. Proof traces expose associated external evidence. Reopen redecodes the admitted text, and withdrawal invalidates dependent knowledge. This metadata is provenance of supplied text, not cryptographic authentication of the publisher.
- Bounded input: 64 documents, 262144 characters, 2048 units, 4096 characters/unit, 256 maximum candidate decodes, 32 maximum rounds, 8 dependency levels; existing episode budget still applies. Default 8 rounds and 64 candidates. Exhausting candidate budget during selection prevents committing a partially searched target.
- Document sources are reported separately from dialogue turns; projected passages are marked partial in the grounding report. They are not represented as complete prose comprehension. The remaining clause is not yet itself a recursive autonomous learning target.

## Reproduction

From project root:

```sh
python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/external_learning37.py /tmp/external37.json
PYTHONPATH=. python evaluation/support_assessment36.py /tmp/support37.json
sha256sum -c evaluation/runtime37.sha256
```

Example:

```python
from cemm_grounded import Engine, Ref, atom
with Engine(chronological=True) as e:
    e.read('My workstation is offline.', speaker='customer', addressee='helper')
    result = e.acquire_from([
        {'id': 'example:unrelated', 'text': 'A user sends a message.'},
        {'id': 'example:documentation', 'text': 'A workstation is a computer.'},
    ])
    answer = e.ask_meaning(atom('isa', subject=Ref('workstation','kind'), kind=Ref('computer','kind')))
    assert answer['status'] == 'supported' and e.verify(answer)
    e.read('It is online.', speaker='customer', addressee='helper')
```

## Regression and limits

222/222 unit tests passed, including 8 new tests (39.091 seconds total in this run). The previous support diagnostic is rerun without additional documents; native comprehension and uncertainty behavior are preserved. Runtime Python lines 11878 -> 12015 (+137, 1.15%), no seed additions. Profile 37 requires replay of previous journals. See `evaluation/VALIDATION36.md` for the previous milestone.

The system cannot guarantee source truth, detect every subtle contradiction or recognize every relevant passage. Candidate matching is a literal lexical retrieval heuristic, not semantic search; relevant sources with no matching mention or unsupported syntax can be missed. It may abstain on multiple legitimate parents and may miss contradictions in passages it cannot decode. A single supplied corpus can be misleading. No autonomous URL fetching, cross-episode shared knowledge store, cross-corpus source quality weighting, unrestricted action learning or full-document comprehension is claimed. Scope/provenance must be strengthened before external sources are allowed to drive consequential decisions. Next: extend the same lifecycle to relation, action, procedural and property knowledge with scoped conditions and observed outcomes; validate on previously unseen full support documents and transcripts.
