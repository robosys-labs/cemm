# What CEMM understands about “more”

“Ellen has six more balls than Marin” tells us the difference before it tells us either total. CEMM records `count(Ellen, balls) = count(Marin, balls) + 6`. It can answer “How many more?” with six, recognize that Marin has fewer, and ask “How many balls does Marin have?” When Marin has nine, the answer for Ellen is fifteen. If Marin later receives three more balls, Marin has twelve and Ellen still has fifteen. Withdrawing the measurement removes answers that depended on it.

The English reader retrieves candidate meanings for words and spans before it binds a comparison. The vocabulary supplies a possible direction for “more” and a reference role for “than.” The bearer, collection or measured property, reference, and any stated magnitude determine the native relationship. A gain changes a state in an ordered episode. An offset relates two measurements. A strict bound leaves the exact value open. When the reference names both a possible bearer and a known collection, the decoder retains both candidates in the gap.

The native API can express the same relationship with no English input. With the mass of East 500 g above the mass of West and West measuring 2 kg, East measures 2.5 kg. The regression tests also change the English cue spellings and use speaker and addressee as the bearers. Those spellings are supplied to the reader. This experiment measures composition and inference. [Numerical answers and source traces](comparative_grounding_traces.json)

## Paired external results

| ASDiv subset | Earlier runtime | Final runtime |
| --- | ---: | ---: |
| Grades 1–2, previously examined | 3 / 501 | 10 / 501 |
| Grade 3 | 1 / 565 | 3 / 565 |
| Grade 4 | 0 / 202 | 0 / 202 |
| Grade 5, reserved for the final run | 0 / 49 | 0 / 49 |

The earlier runtime is `dea88981` and the final one is `6ec080ed`. Each problem starts a fresh chronological session. The engine receives the published body and question. A success requires one exact numeric answer and successful proof replay. Every eligible problem is scored, including unanswered questions. The authored counting, change and sharing controls remained at 11 of 13 numeric answers and 3 of 3 deliberately underdetermined cases.

The initial comparison change was frozen before the grade-3 run. The next version was frozen before grade 4. A grade-4 failure informed the final reference-resolution change. Grade 5 was first evaluated after that change. Grades 3–5 use the same counting-related categories and integer answer filter as the earlier study. Each excludes normalized bodies seen in SVAMP, lower ASDiv grades, or earlier in the same grade. Similar formulations can recur. [Evaluator](counting_problems.py) · [ASDiv data](https://github.com/chaochun/nlu-asdiv-dataset/blob/master/dataset/ASDiv.xml)

## What the traces show

- **Grade 3, nluds-0591.** “Lizette has 813 stamps. She has 125 more stamps than Minerva.” Asked how many Minerva has, CEMM resolves “she” to Lizette and answers **688**. Both sentences appear in the proof.
- **Grade 4, nluds-0651.** “Kiera has 14 blue envelopes. She has 6 fewer yellow envelopes than blue envelopes.” The earlier reader looked for a participant named “blue envelopes.” The final reader resolves the reference to Kiera’s existing collection and verifies **8** yellow envelopes. The next sentence, “She has 3 times as many green envelopes as yellow envelopes,” produces `nominal_budget` during noun-phrase decoding. The total question produces `count_query_unresolved`. The dataset expects **46**. The whole problem counts as a failure.
- **Grade 5, nluds-1370.** “If one cartridge costs 15 dollars, how many ink cartridges can you buy with 180 dollars?” The body stops at the comma. The reader cannot bind the unit price in the conditional clause and records `unknown_finite_predicate`. The purchase question produces `count_query_unresolved`. The dataset expects **12**.

## Reproduction

From the repository root, set the paths to local copies of ASDiv and SVAMP.

```powershell
$env:PYTHONPATH = (Get-Location).Path
python evaluation/counting_problems.py ASDiv.xml grades12.json --exclude-svamp SVAMP.json
foreach ($grade in 3,4,5) {
    python evaluation/counting_problems.py ASDiv.xml "grade-$grade.json" --exclude-svamp SVAMP.json --held-out-grade $grade
}
python -m unittest discover -s tests -q
```
