# Milestone 44 validation

This checkout combines Milestones 41–44 with the existing counting, comparison and tentative-definition work. The integrated suite passes 331 tests. All 28 runtime files in the downloaded Milestone 44 archive match its release manifest. The original release report covers the archive as shipped. [Milestone 44 release report](evaluation/VALIDATION44.md) · [Milestone 40 baseline](evaluation/VALIDATION40.md)

## What CEMM learns from a definition

We gave CEMM “Heat pelks through space. This norp is called vema.” It could identify *pelks* as an unknown action. A separate document then said “To pelk means to travel.” Asked “What is vema?”, CEMM offered two possible meanings, heat travelling through space and heat travelling. It retained the route and the shorter reading without asking the dictionary to define *vema*.

The same distinction matters when later evidence identifies a participant. In “The entity opens the Target,” either Alex or Sam was initially eligible. Learning that Alex is a door and Sam is a person let CEMM recover Sam opening the target. “This process is called vema” worked before or after the clarification. Contradicting the classification removed support for the current answer. The earlier answer could still be verified at its original step. [Reference tests](tests/test_demonstrative_reference.py)

## Masked science prose

Four previously evaluated public excerpts supplied 35 variants. In each, 50–80% of the listed distinct content words were replaced with opaque words. The score requires the original subject, or its opaque replacement, and the expected native relation together in a tentative definition. It measures that part of the sentence. The four originals and every substitution are recorded with their sources. [Inputs](evaluation/masked_meanings.json)

| Evidence available | Correct tentative subject and relation |
|---|---:|
| Original verb visible | 9/16 |
| Verb hidden, before a definition | 0/19 |
| Verb hidden, definition supplied for an unrelated word | 0/19 |
| Verb hidden, definition supplied for that word | 8/19 |

The two glossary conditions start fresh episodes with identical masked text. Only the word being defined changes. For “Uranus tulvo on its pravin,” the gloss “To tulvo means to rotate” recovered Uranus rotating. “On its pravin” stayed unresolved. All nine hidden-verb bell variants still failed. In one, the predicate reader chose *bell* as the unknown action, so the glossary entry for the actual verb was never requested. Two water variants exceeded the noun-phrase budget before the verb could be learned. [Paired results and traces](evaluation/meaning_glosses_m44.json)

## Fresh location questions

We sampled 32 distinct stories from the 200 stories in the English 1k bAbI Task 1 test split, with seed 44017, and scored the first question in each. CEMM received only the original statements and question in a fresh chronological episode. A pass required the exact place, a verified answer and the dataset’s supporting sentence in the proof. **2/32 passed.** These are independently authored synthetic stories. The runtime was frozen before scoring. [bAbI task definitions](https://github.com/facebookarchive/bAbI-tasks) · [All 32 results](evaluation/location_questions_m44.json)

“Daniel went to the garden. Mary moved to the bedroom.” produced **bedroom** for “Where is Mary?” In a different story, “John travelled to the garden” reached the native motion frame, but the reader could not bind “to the garden” as a destination. “Where is John?” then returned `missing_reference:john`.

## Regression results

| Check | Integrated result |
|---|---:|
| Recovering an interaction, retaining conversational focus, and reopening an unfinished source | 3/3 |
| Continuity across clauses, sentences and later evidence | 9/9 |
| Counting, changes and sharing | 11/13 numeric answers and 3/3 underdetermined cases |
| Frozen support assessment | 30/57 verified obligations, 24/24 turns with unmet obligations flagged, 0 supported false controls |

The two counting failures were passive packing into equal bags and finding a remainder after grouping marbles. The three previously published support procedures still yielded zero complete procedures. [Counting cases](evaluation/counting_stories.json) · [Published procedure diagnostic](evaluation/procedures40.py)

## Reproduction

Run from the repository root. For the location test, supply `en/qa1_single-supporting-fact_test.txt` from the [bAbI v1.2 data archive](https://s3.amazonaws.com/text-datasets/babi_tasks_1-20_v1-2.tar.gz). The scorer checks the input digest.

```sh
python -m unittest discover -s tests -q
python -m evaluation.meaning_glosses glosses.json
python -m evaluation.location_questions qa1_single-supporting-fact_test.txt locations.json
python -m evaluation.situation_integration44 integration.json
python -m evaluation.continuous43 continuity.json
python -m evaluation.counting_problems evaluation/counting_stories.json counting.json
python -m evaluation.support_assessment36 support.json
```

The episode profile is `grounded-episode/44`. To use an earlier SQLite episode with this runtime, replay its original inputs into a new database.
