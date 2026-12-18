# CEMM Unified Nucleus U9

17 December 2026 · Local research build based on U8

[Visual nucleus debugger](TRACES.html) · [Debugging standard](DEBUGGING.md) · [U8 comparison](TRACES_SUMMARY.html) · [Decision and results](EVALUATION.md) · [Reproduction](REPRODUCE.md)

## Run

Python 3.12 with NumPy. The local rankers require no network access.

```powershell
$env:PYTHONUTF8 = '1'
python -m pip install -r requirements.txt
python -B evaluation/check9.py
python -B -m unittest -q
python -B evaluation/chat_test.py
python -B evaluation/effect_gate.py
python -B -m cemm_grounded.webchat
```

Open [localhost on port 8148](http://localhost:8148) with that exact origin. Run a single trusted instance in a private directory. The plaintext file `u9-journal.json` is separate from earlier journals and the current SQLite chat database. Source names are labels without authentication.

## A controlled conversation

```text
/read Ari is a poet. Nell is a dancer. Ari designed Echo. Nell designed Echo.
Which dancer designed Echo?
/withdraw 2
Which dancer designed Echo?
```

The first suggestion is Nell. The next question should leave both events open. With a fresh journal try the following separate exchange.

```text
/read Jo is a dancer. Jo designed Delta.
/read Nell designed Echo.
Which dancer designed Echo?
/withdraw 2
Which dancer designed Echo?
```

This time Nell is a hypothesis by analogy. The source never states Nell's profession. Withdrawal removes the teaching link. No inferred profession becomes a live fact.

## Evidence inspection

```python
from engine import Machine
from questions import ask

m = Machine()
m.retain("Crane is a theatre company. It was founded in 1948.")
m.retain("Emi Vale is a theatre director who currently works for Crane.")
q = "Which theatre director currently works for the theatre company founded in 1948?"
a = ask(m, q, 0, audit=True)
assert a.status == "guess" and a.a == "Emi Vale"
assert set(a.details["candidates"][0]["support"]) == {1, 2, 3}
print(a.details["candidates"][0]["assumption"])
m.withdraw(2, "document")
assert ask(m, q, 0).status != "guess"
assert ask(m, q, 0, asof=3).a == "Emi Vale"
assert not m.view(0).history
```

`view.proposals` reports original source-relative occurrences. The answer receipt can also contain typed paths, teaching dependencies, supporting spans, alternative readings and unknown mass. Weights are uncalibrated. A successful conditional answer never authenticates a teaching source or executes an action.

The new activation path reconstructs evidence for the current cut. The richer ranking features are used on multi-block prose. Typed queries can also join multiple retained documents from the same source and scope. Persistent state consists of the retained records and corrections. General background induction, cross-source knowledge promotion and migration from the current chat database remain open.
