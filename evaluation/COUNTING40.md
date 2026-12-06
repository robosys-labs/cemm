# Counting in chronological episodes

Milestone 40 commit `540fbf8a` is the release baseline. Its runtime matched the release manifest before the counting changes. The final runtime tested below is `8ec6f8d6`. Both use the normal `Engine(chronological=True)`, `read`, and `ask` entry points. Each problem starts a fresh episode. Only the story and question are passed to the engine. Scoring requires one correct numeric binding, a supported answer, and a successful replay through `Engine.verify`.

## From the Milestone 39 contracts to a count that can change

- “Maya has 2 apples” produced a `count(subject, object, count)` claim. The following “Maya gets 3 more apples” produced `invalid_kind`. The old binding of 2 came back with `complete: false`.
- Giving an identified key changed that key’s owner. The Milestone 39 native query verified the recipient’s ownership.
- A native transfer of 500 mL between containers starting at 2 L and 1 L produced two 1.5 L balances. The proof includes the prior volumes and the transfer. [Milestone 39 trace receipts](count_contracts_m39.json)

A counted collection now has an address consisting of the holder and the kind of item. An opening observation, a received quantity, a removed quantity, and an explicitly named transfer use the existing chronological state history. The transition audit reconstructs each write. A known starting balance can change even when the other participant’s starting balance is unknown. An unknown transfer amount makes the affected balances unknown until another observation supplies them.

An equal distribution records the amount each member receives separately from the holder’s remaining balance. Distributing six of twenty leaves fourteen. Distributing the rest uses the preceding balance. An unspecified item with competing collections stays unresolved. Uneven division of whole items leaves a gap. Comparisons and totals read two observed balances at the requested step and retain both proofs.

## Results

| Set | Original M40 | Final |
| --- | ---: | ---: |
| Authored counting, change, and sharing questions | 1/13 | 11/13 |
| Authored cases requiring an unknown answer with no numeric binding | 2/3 | 3/3 |
| SVAMP follow-up | 0/990 | 3/990 |
| Fresh ASDiv grade 1 and 2 subset | 0/501 | 3/501 |

The first version of the change, frozen before inspection of the test results, scored 10/13 on the authored numeric questions and 0/990 on SVAMP. SVAMP then exposed a missing comparison question and became a development set. Ten separately inspected development records are excluded from the 990. The final three SVAMP successes include the comparison that prompted the change.

The ASDiv selection was fixed before inspecting the passages. It includes every grade 1 or 2 case in the eleven counting-related solution categories listed in the evaluator with one nonnegative integer answer in the accepted label format. Identical normalized SVAMP bodies are excluded. Similar wording can still occur across datasets. The 501 cases all ran on both versions. The ASDiv successes were two totals and one transfer. Equal sharing succeeded in the authored stories.

## What the traces show

| Source | Observed result |
| --- | --- |
| Authored: “Luz had 29 stamps, gave away 5, then shared the rest equally among 6 clubs.” | 29 → 24 → 4 per club. The ordered clauses retain their common actor and item. |
| ASDiv `nluds-0126`: “Josh had 142 pencils. He gave 31 pencils to Dorothy.” | “How many pencils does Josh have left?” returned **111**. Dorothy’s opening balance remains unknown. |
| ASDiv `nluds-0002`: “Ellen has six more balls than Marin. Marin has nine balls.” | The first sentence produced `nominal_scope_unresolved:more balls than marin`. “How many balls does Ellen have?” then produced `missing_reference:ellen`. The expected answer is 15. Comparing two known stocks works, while recording an offset against a stock established later remains open. |
| ASDiv `nluds-0001`: “Seven red apples and two green apples are in the basket.” | The statement produced `nominal_budget` and “How many apples are in the basket?” produced `count_query_unresolved`. The expected answer is 9. |
| Authored: “There are 18 tiles in a box. The tiles are packed into 3 equal bags.” | Both statements produced `invalid_kind`. The per-bag question produced `count_query_unresolved`. The expected answer is 6. |
| Authored: “Inez has 10 marbles. Inez puts them into groups of 3.” | The second sentence produced `plural_or_singular_reference_unresolved`. The remainder question produced `count_query_unresolved`. The expected answer is 1. |

## Reproduction

From the repository root in PowerShell, set `$env:PYTHONPATH=(Get-Location).Path`. With the [SVAMP data](https://github.com/arkilpatel/SVAMP/blob/main/SVAMP.json) and [ASDiv data](https://github.com/chaochun/nlu-asdiv-dataset/blob/master/dataset/ASDiv.xml) downloaded, run:

```powershell
python evaluation/counting_problems.py evaluation/counting_stories.json stories-results.json
python evaluation/counting_problems.py SVAMP.json svamp-results.json --unseen
python evaluation/counting_problems.py ASDiv.xml asdiv-results.json --exclude-svamp SVAMP.json
python -m unittest discover -s tests -v
```

The evaluator checks the dataset hashes. Each result contains the original question, expected number, returned values, completion status, query gap and failing source sentences. Available runtime traces supply the file, function, line and character span. Failed questions and exceptions count against the denominator.
