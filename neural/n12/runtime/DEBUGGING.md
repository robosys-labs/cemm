# U10 visual debugging standard

[Architecture and live capture records](TRACES.html) · [Historical U8 and U9 comparison](TRACES_SUMMARY.html)

## Investigation sequence

1. Freeze the original source, owner, question, expected alternatives, reader revision and evaluation split. Capture the unchanged failure first. Give the reader only the source and question. A question with no expected answer stays unscored.
2. Draw the shortest required meaning path independently of the answer string. Identify entities, relations, role directions, scope, competing references and open operands. Label analyst reconstruction separately from recorded computation.
3. Follow each occurrence from source range to evidence, occurrence, expression and signed claim. Inspect the exact arena, session identity keys and participant addresses. Locate the earliest observed divergence, the last useful fragment, the downstream decision and the source file and line. A missed connection may coexist with a correctly retained name.
4. Compare composition with independent span competition. Check every matching occurrence, compact alternatives, assumptions, unknown weight, candidate support, slot substitution and the rendered reply. Report a tie, withheld answer or missing measurement explicitly. Never equate a successful substitution with verified world knowledge.
5. Withdraw individual premises on independent copies. Compare answer, state, selected support and assumptions, then replay the original cut and compare the full answer audit. Vary just one dependency in a separately labeled control when possible. Report an edited diagnostic separately from recovery on the original input.
6. Keep a before and after artifact for the same source. Check ambiguity, denial, disagreement, pending clarification, unrelated gaps and revision. A claim of improvement requires separate frozen evaluation, coverage, errors, costs and effect checks. These cases are inspected diagnostics.

## Reproduce offline

Run from the unpacked U9 directory with Python 3.12 and the dependencies in requirements.txt. A new capture starts from an empty machine. No private journal is loaded.

~~~powershell
python -B debug_nucleus.py --file passage.txt --question "Which dancer designed Echo?" --expected Nell --out local.html --json local.json
python -B debug_nucleus.py --text "Nell designed Echo." --question "Which dancer designed Echo?" --out unknown.html
python -B debug_nucleus.py --demo
python -B evaluation/capture10.py
python -B -m unittest -q test_debug_nucleus
~~~

Repeat --expected for alternatives. The default withdrawal allowance is eight records, starting with top-candidate support. Increase --limit for longer documents or set it to zero to skip withdrawals. Capture time scales with the number of independent replays. The source text and exact raw claims are present in both exports. Treat generated reports as sensitive when source material is private.

--demo renders bundled evidence. evaluation/capture10.py recaptures 16 paired cases. The separate historical U9 first-lock case remains in TRACES_U9.html. Verify the runtime locks with evaluation/check10.py. The packaged cases use an allowance of 100 per passage. evaluation/atlas9.py also rebuilds the earlier narrative comparison. Do not overwrite earlier evidence during an investigation of a changed reader. Maintain separate build and source fingerprints. For optional UI checks with Playwright and Chromium installed, run python -B evaluation/ui_debug_test.py.

## Identity paths and efficiency

Replay allocates a provisional ENTITY per recognized source occurrence before the question. An addressed READING expression links claim, occurrence, slot and handle. Signed relation expressions preserve source claims. Candidate bindings can substitute the corresponding entity directly. Equal name signatures retrieve possible correspondences without unifying every occurrence. These handles stay outside the live entity registry. Some source ports appear only during question processing.

Compare the Identity paths view with the candidate request and its exact filler. Compare the prior reader in [TRACES_U9.html](TRACES_U9.html). The [Efficiency view](TRACES.html#efficiency) measures the 702-question panel across both builds. Stage durations are inclusive. Keep structural availability, candidate consultation, actual hypothesis selection and verified effects separate.

## Reading the architecture

The diagram shows logical dependencies. Machine.retain splits a document into journal units. signals.encode normalizes alphanumeric runs and encodes them as 96-bit integer codes. Machine.view replays the journal into a new Arena and Ledger. A reference has kind, zero-based index and space. Spaces are process-local. Never join references across reports or runs by equal index.

The ten structural kinds are defined in nucleus/atoms.py. RETAINED takes an occurrence anchored to evidence, a scope symbol and a value. CLAIM carries proposition, context, issuer, evidence, sign, validity, recording time and guard. Its positive sign records retention of the utterance. Negative language inside that utterance is a separate semantic question. An empty ENTITY or CONSTRAINT pool describes native allocations only.

Session ports carry key, label, source record and inclusive token positions. Several projections can be constructed for the same view. The diagram counts rows from the last observed session, including duplicates. The relation view separates sessions. Raw edges may be repeated. Each projection return records the final executed line, which may be an implicit return. Counts refer to watched function calls. The projection itself is transient, and a retained relation need not be consumed.

reading.generate runs the independent span route first. The role filter, optional contextual recall and competition produce weighted candidates. Only rendered candidates receive materialized terms. derivation.calculate can separately compose a result, including a clarification. Both routes can invoke nucleus/validation.py binding. The READING head carries premise claims, role, relation, anchors, question, slot and a typed variable. Arena.subst changes the exposed slot. Candidate source positions are half-open Python character offsets. Rank follows scoring.norm and may match more than one occurrence. An extracted span need not exist for a composed answer.

The capture observes selected Python calls in the current thread and restores the previous profiler. It checks one view, unchanged journal serialization and empty world history. Overhead makes the debugger unsuitable for timing comparisons. New cases carry measured evidence only. Analyst diagnoses in evaluation/diagnoses10.json and evaluation/diagnoses.json are scoped to the bundled case IDs and pinned inputs. A single-record withdrawal tests sensitivity. It cannot isolate every interacting cause.

## Historical U9 diagnosis before the repair

On the original guest-artist passage, record 3 exits observations.project at line 117 with an unresolved subject. Record 5 reaches line 219 with “born” as the operative verb. The session carries birth rows, with no artist alias or profession connection. The guest-list occurrence of “The Weeknd” ranks 17th and its biography occurrence ranks fifth. Rihanna ranks first under an unverified relation. Withdrawing record 5 leaves Rihanna first.

The direct-description control replaces the biography and produces kind / description. The query plan still calls activation.description. Line 409 requires a restriction edge, and line 423 returns without options. The normalized reference rises to third. Rihanna remains first. A compatible role join and a supported guest-list interpretation are both missing. This example diagnoses a current reader limitation. It supplies no independent holdout credit or proposed lexical shortcut.

