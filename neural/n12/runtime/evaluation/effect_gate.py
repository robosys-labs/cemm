"""Run against an extracted archive. Exit 1 if ambiguity can authorize a transfer."""
from probe import state

checks = dict(state())
tests = {
    "Signed evidence distinguishes all four cases":
        [checks[k]["signed"] for k in ("unknown","denied","supported","disputed")]
        == [(False,False),(False,True),(True,False),(True,True)],
    "Two possible keys hold the event": checks["keys-before"]["phase"] == "held",
    "Explicit binding transfers only the second key":
        checks["keys-explicit"]["first"] == "nia" and checks["keys-explicit"]["second"] == "sam",
    "Withdrawing that binding restores ambiguity":
        checks["keys-explicit-withdrawn"]["phase"] == "held",
    "Withdrawing ownership evidence leaves key identity unresolved":
        checks["keys-after"]["phase"] == "held" and checks["keys-after"]["owner"] == "nia",
    "Restart preserves the hold": checks["keys-reloaded"]["phase"] == "held",
    "Historical cut retains original ambiguity": checks["keys-historical"] == checks["keys-before"],
    "A disputed competing owner cannot select the other item":
        checks["transfer-dispute"]["phase"] == "held" and
        checks["transfer-dispute"]["box_owner"] == "nia",
    "Withdrawing the transfer preserves prior ownership": checks["keys-event-withdrawn"] == "nia",
}
for name, ok in tests.items():
    print("PASS" if ok else "FAIL", name)
raise SystemExit(int(not all(tests.values())))
