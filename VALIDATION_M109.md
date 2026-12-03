# M109 — Source-owned dialogue and native scope

## Architecture

The M108 native Grounder can decode a statement such as `Alice says that Bob is allowed to open the box` against existing source-local entities, but the continuous graph's lexical path rejects attribution and modal scope. M109 connects the existing scoped native composer to the primary situated source path when the matrix participant is an existing, uniquely resolvable, nonprovisional instance. The native decoder runs in a disposable fork. The join requires the complete native scope, no free variables, no newly introduced witnesses, no new claims or unresolved binding holes, and native constraints. It does not copy the speculative world's mutations. Unresolved attributed content remains scope-open. Pronoun-only and indefinite matrix subjects are deliberately excluded from this bounded join.

Direct addressed quotations reuse the existing `say` frame and scoped operand constructor. A new optional typed `recipient: person` adjunct on that frame retains the addressee, including when the content mentions someone else. Existing frame projections allow recipient-unspecified content questions. Quoted I and you use the local speaker and addressee; the outer perspective is restored. The existing imperative constructor supports addressed negative imperatives, and quoted interrogatives retain question scope. Sentence-final punctuation inside a quote is distinguished from nominal text. No authority, actual performance, truth of a quoted assertion or external world state is inferred. Positive matrix attention retains explicit recipients but does not descend into the quoted content as an assertion. Scoped content projections retain recipient ownership. No new lexical vocabulary, runtime modules, dependencies or independent dialogue engine. Four existing Python modules changed, net +80 runtime lines; one optional native frame adjunct added (three JSON lines).

## Paired dialogue diagnostics

The same `evaluation/dialogue109.py` ran against M108 and M109. Eight answerable authored cases test first-person reference, explicitly addressed second person, positive and negative requests, reported permission, direct permission, quoted permission, and a historical question. M108: 0/8 correct; M109: 8/8. Three unresolved/ambiguous/hypothetical report controls abstain in both. All 35 unsupported-action/state/permission controls abstain in both. Six new integrity tests independently exercise ownership, force, historical scope, ambiguity, learning and noncommitment. These are development diagnostics, not a statistical holdout. The spoken content remains an attributed native tree; it is not rendered into natural English by a new generation system.

In the dialogue learning episode `Alice says to Bob, "You dax the box."`, the initial unknown action belongs to the recipient and box. M109 exposes the action need `dax` before teaching. One reviewed lesson `Dax means close.` makes the reported action retrievable. `Dax means opens.` corrects the report; withdrawal reopens its meaning and restores the learning need. M108 remains unknown throughout the same episode, despite accepting the lesson. Neither naked closing nor opening is asserted at any stage. The underlying learning journal is reused, and the full source is conservatively regenerated following a knowledge change. No source-local individual or event enters the durable Engine.

## Frozen realistic replay

Unchanged manifest and scorer: `evaluation/realistic91_manifest.json` and `evaluation/realistic91.py`, situated profile. Both M108 and M109: 7/25 graded correct, 6/25 agreement-based correct, 14/40 lexical source units, 10/10 appropriate abstentions, one phrase-scorer mismatch classified incorrect. All 35 question grades unchanged. Peter Rabbit's interrupted attribution and implicit audience still fail, including the garden permission question. Explicit existing speaker and recipient grounding is not equivalent to general dialogue comprehension.

The final adaptive protocol: 6/6 lexical acquisition, correction, transfer and restart retention; 2/2 approved-source acquisitions; 4/4 consequence acquisition, correction, transfer and retention. No stale operational effects or unconditional positives in those controls. The final benchmark and adaptive protocols used the final runtime. See raw JSON and log receipts in `evaluation/`.

## Reproduce

```sh
PYTHONPATH=. python evaluation/dialogue109.py evaluation/dialogue109_m109.json
PYTHONPATH=/absolute/path/to/M108 python evaluation/dialogue109.py evaluation/dialogue109_m108.json
PYTHONPATH=. python evaluation/realistic91.py evaluation/realistic109_situated.json --situated
PYTHONPATH=. python evaluation/adaptive103.py /tmp/learning109
PYTHONPATH=. python -m unittest discover -s tests -v
```

## Limitations

The situated profile is opt-in. The new path requires an existing unambiguous matrix instance, and its direct addressed quotation syntax uses explicit recipient delimitation. It does not resolve an implicit audience, interrupted quotations, multi-utterance speaker tracking, group-to-individual permission distribution, authority or ambiguous modal senses. The ordinary passage segmenter still does not reliably preserve extended dialogue spans. The new path reuses the native composer rather than removing the older serial providers. No general comprehension or performance improvement is claimed. Next priority: source-owned dialogue segmentation and contextual participant/recipient resolution, with explicit semantic force and scope preserved.

## Active integrity suite

The complete final suite passed **113/113** tests in one run (79.546 seconds). The earlier preliminary run passed all 107 inherited tests and the separate final dialogue run passed all six new tests. `evaluation/tests109_final.txt` is the authoritative full-suite receipt. Runtime timings are local execution measurements, not a comparative performance claim.
