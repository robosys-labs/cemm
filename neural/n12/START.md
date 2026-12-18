# CEMM Neural N12

Experimental reader for Python 3.13.4 on Windows x64. Extract the build first. Historical files inside runtime describe the earlier readers. The current instructions and checksums are at the archive root.

~~~powershell
python -m pip install -r runtime/requirements-n2.txt
Set-Location runtime
python -B neural_cli.py --text "Nina did not paint the fence but repaired the gate." --question "Who repaired the gate?" --assessment
~~~

The default Reader compares candidate answers before binding. Reader(joint="untrained") disables the N12 disagreement decision. The frozen base recognizer is common to both modes. The separate book learner updates automatically during ingestion. A forced rank may exist even if the ordinary reply is unresolved. When comparison runs, result.metrics["n10"]["frame11"] records the event count, fixed arguments, unresolved modifiers and occurrence matches. Check the final path for the actual decision. Neural feature keys are approximate. Literal addresses and grammatical lemmas remain separate in the new interpretation path.

## Long documents

Start with a fresh N12 database. Earlier databases lack the complete occurrence index. A UTF-8 manuscript can be streamed by chapter. A new database retains original text in plaintext. Treat it as sensitive if the source is private. Chapter IDs must be unique within a book. Repeating ingestion into the same book and database will reject duplicates.

~~~powershell
python -B book12.py story.db --book manuscript --ingest manuscript.txt --limit 12
python -B book12.py story.db --book manuscript --question "Who repaired the gate?"
python -B book12.py story.db --book manuscript --entity Mira --at 7
python -B book12.py story.db --book manuscript --entity Mira --frames --limit 20
~~~

The CLI recognizes conventional chapter and part headings. The API accepts explicit chapter boundaries and independent source names. Large unsplit paragraphs are retained even when the local parser cannot decode them. For a single chapter with overlong sentences, split at natural sentence boundaries. Each record in a summary carries the original passage, chapter, local sequence, offset and owner. Search-based answers combine retrieved excerpts and remain tentative.

~~~python
from bilateral import Reader
reader = Reader()
with reader.library() as book:
    book.ingest("ch1", "Mira was in Paris. The lamp was red.", chapter=1)
    book.ingest("ch3", "Mira was in Rome. The lamp was green.", chapter=3)
    book.ingest("flashback", "Mira was in Madrid.", chapter=2)
    assert book.state("mira","location",at=2)["value"] == "madrid"
    assert book.state("mira","location",at=2,asof=2)["value"] == "paris"
    assert book.ask("Where is Mira?")["answer"].casefold() == "rome"
    print(list(book.transitions("mira","location")))
    print(book.predict_roles("Mira")["roles"])
    print(book.summary(2))
    book.withdraw("ch3")
    assert book.state("mira","location")["value"] == "madrid"
    assert book.state("mira","location",asof=3)["value"] == "rome"
~~~

A file path passed to reader.library(path) persists the journal across sessions. The default uses an in-memory database. The scope argument isolates independent books. Time is the integer chapter or caller-provided event index. The local record sequence breaks ties inside a chapter. As-of revision counts source additions and withdrawals. Story dates, flashbacks and aliases are not resolved automatically.

~~~python
with reader.library() as book:
    book.ingest("entry", "Grace moved to Paris. She moved to Rome.", chapter=1)
    assert book.ask("Where was Grace previously?")["answer"] == "Paris"
    assert book.ask("Where is Grace now?")["answer"] == "Rome"
    for row in book.occurrences("grace"):
        print(row["tick"], row["seq"], row["event"].record())
~~~

An occurrence contains local source positions, role, original words, identity, scope and derivation. A stored event can be incomplete. Denials and reports remain available for inspection. Direct state queries and single-event questions use the journal first. The retrieval fallback joins non-contiguous records in reading order and may suggest an unsupported answer. Treat results as hypotheses and inspect the sources.

## Context and learning

~~~python
with reader.library() as book:
    book.ingest("day-1", "Ada moved to Paris. Ada will move to Rome.", chapter=1)
    assert book.ask("Where is Ada now?")["answer"] == "Paris"
    assert book.ask("Where will Ada move?")["answer"] == "Rome"
    for row in book.contexts("ada"):
        print(row["world"].record(), row["event"].record())
    print(book.next_roles("move", "actor"))
~~~

~~~python
with reader.library() as school:
    for n, (person, place) in enumerate([("June","Lille"),("Joe","Lima"),("Paul","Rome"),("Grace","Leeds")]):
        school.ingest(str(n), f"{person} glided to {place}. {person} was in {place}.", chapter=1, scope=str(n))
    school.ingest("later", "Anita glided to Naples.", chapter=1, scope="new")
    result = school.ask("Where is Anita now?", scope="new")
    assert result["status"] == "predicted" and result["answer"] == "Naples"
    assert school.state("anita","location",scope="new")["status"] == "unknown"
    school.withdraw("0")
    school.withdraw("1")
    assert school.infer_state("anita","location",scope="new") is None
~~~

Facts and identity links are book-scoped. Abstract predictive patterns transfer across books in the same database. Keep unrelated or private training populations in separate databases. The database includes raw text. Set book.autonomous = False before ingestion to disable automatic learning and learned predictions. Use asof to reproduce a past knowledge revision. Book queries do not update the frozen short-passage reader.

~~~powershell
python -B book12.py story.db --book manuscript --rules
python -B book12.py story.db --book manuscript --frames --mode anticipated
python -B book12.py story.db --book manuscript --senses --entity Ada --operator move
~~~

## Structured histories

~~~python
from semantic_math.history10 import History
with History() as world:
    world.add("first",1,[("relation","A","reports_to","B",True),("state","A","mode","ready",True)])
    world.add("second",9,[("relation","A","reports_to","B",False),("state","A","mode","away",True)])
    assert world.related("B","reports_to",inverse=True,at=2) == {"A"}
    assert world.related("A","reports_to") == set()
    assert world.state("A","mode")["value"] == "away"
~~~

Single-valued state dimensions follow the newest visible observation. Concurrent different positive values or both signs for a value produce conflict. A denial by itself does not infer a replacement value. Relations are multi-valued and signed per pair. History queries retain earlier observations. The role forecaster compares previous and subsequent roles only within the selected context. A forecast cannot modify a state. The separate N9 Reader.observe demonstration learner still requires explicit training documents. Book ingestion does not silently teach the reader from its own answers.

## Tests

~~~powershell
python -m pip install torch==2.6.0 safetensors==0.5.3
python -B -m unittest -q
~~~
