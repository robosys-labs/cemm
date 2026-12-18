"""Record hypotheses, negative evidence, revision, and the effect boundary."""
import hashlib
import json
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parent
sys.path.insert(0, str(root))
from engine import Machine
from language import read
from questions import ask


def receipt(m, q, **kw):
    snapshot = m.dump()
    r = ask(m, q, 0, audit=True, **kw)
    assert snapshot == m.dump()
    d = r.details or {}
    return dict(status=r.status, reply=r.a, rule=d.get("rule"),
                state=d.get("state"), answer_state=d.get("answer_state"), hypotheses=d.get("hypotheses", []),
                reference_groups=d.get("reference_groups", []),
                incomplete=d.get("incomplete"), unknown_weight=d.get("unknown_weight"),
                remaining_weight=d.get("remaining_weight"),
                weights=[c.get("weight") for c in d.get("candidates", [])],
                validation=d.get("validation"), raw=d.get("raw"),
                alternatives=[[c["text"], c["support"], c["score"]]
                              for c in d.get("candidates", [])])


def prose():
    for label, story, q, expected in json.loads((here/"controls.json").read_text(encoding="utf-8")):
        m = Machine()
        m.retain(story)
        yield label, receipt(m, q)
        if label in ("nested", "conflict", "rivals", "pronoun"):
            cut = m.clock
            m.withdraw(1, source="document")
            yield label+"-withdraw-1", receipt(m, q)
            yield label+"-historical", receipt(m, q, asof=cut)
    manifest = here/"external.json"
    assert hashlib.sha256(manifest.read_bytes()).hexdigest() == (
        "41d658c426af3c01336c16612cc10995927300c75d09369724f34b93d08df260")
    for case in json.loads(manifest.read_text())["cases"]:
        m = Machine()
        m.retain(case["source"])
        for p in case["probes"]:
            yield p["id"], receipt(m, p["question"])


def state():
    m = Machine()
    for person in ("nia", "sam"):
        m.entity(person, person.title(), "person")
    for key in ("first", "second"):
        m.entity(key, "Key")
    m.fact("first","owner","nia",at=0)
    other = m.fact("second","owner","nia",at=0)
    n, = read(m, "Nia gave the key to Sam.", 1, verified=True)
    def transfer(view):
        d = view.decisions[n]
        owner = view.ask("first","owner")
        return dict(phase=d.phase, alternatives=d.alternatives, deps=sorted(d.deps),
                    owner=owner.value, status=owner.status, proof=owner.proof,
                    second_key=view.truth("second","owner","nia"))
    yield "keys-before", transfer(m.view(1))
    clarified = Machine.load(m.dump())
    binding = clarified.complete(n, item="second")
    chosen = clarified.view(1)
    yield "keys-explicit", dict(phase=chosen.decisions[n].phase,
                                first=chosen.ask("first","owner").value,
                                second=chosen.ask("second","owner").value,
                                proof=chosen.ask("second","owner").proof)
    clarified.withdraw(binding)
    yield "keys-explicit-withdrawn", transfer(clarified.view(1))
    m.withdraw(other)
    yield "keys-after", transfer(m.view(1))
    yield "keys-historical", transfer(m.view(1,asof=n))
    yield "keys-reloaded", transfer(Machine.load(m.dump()).view(1))
    m.withdraw(n, source="speaker")
    yield "keys-event-withdrawn", m.view(1).ask("first","owner").value
    for label, signs in [("unknown", []), ("denied", [False]), ("supported", [True]),
                         ("disputed", [True, False])]:
        m = Machine()
        m.entity("lamp", "Lamp")
        for sign in signs:
            m.fact("lamp", "color", "red", at=0, positive=sign)
        n = m.fact("lamp", "seen", "yes", at=1, guard=["lamp","color","red"])
        v = m.view(1)
        yield label, dict(status=v.ask("lamp","color").status,
                          signed=v.truth("lamp","color","red"),
                          guard=v.decisions[n].reasons, phase=v.decisions[n].phase)
    for scenario in ("open", "positive", "negative", "dispute"):
        m = Machine()
        for k in ["nia", "sam", "ora", "box", "cup"]:
            m.entity(k, k.title())
        m.fact("box","owner","nia",at=0)
        if scenario in ("positive","dispute"):
            m.fact("cup","owner","nia",at=0)
        if scenario in ("negative","dispute"):
            m.fact("cup","owner","nia",at=0,positive=False)
        n = m.give("nia",None,"sam",at=1,
                   options=[dict(actor="nia", item=k, to="sam") for k in ["box","cup"]])
        v = m.view(1)
        d = v.decisions[n]
        yield "transfer-"+scenario, dict(phase=d.phase, reasons=d.reasons,
            alternatives=d.alternatives, box_owner=v.ask("box","owner").value,
            cup_evidence=v.truth("cup","owner","nia"), deps=sorted(d.deps))


def dialogue():
    from chat import respond
    m = Machine()
    q = "Who repaired the clock?"
    def turn(text):
        return dict(input=text, output=respond(m, text, 0))
    yield turn("/read Lana met Ria. She repaired the clock.")
    yield turn(q)
    yield turn("By she I meant Ria.")
    yield turn(q)
    m = Machine.load(m.dump())
    yield dict(restarted=True, **turn(q))
    yield turn(f"/withdraw {m.clock}")
    yield turn(q)


def speaker_dialogue():
    from chat import respond
    rows=json.loads((here/"external.json").read_text())["cases"]
    source,question=next((case["source"],p["question"]) for case in rows for p in case["probes"]
                         if p["id"]=="billing:who-charged")
    m=Machine()
    for text in ("/read "+source,question,"The speaker is Dana.",question):
        yield dict(input=text,output=respond(m,text,0))
    m=Machine.load(m.dump())
    yield dict(restarted=True,input=question,output=respond(m,question,0))
    text=f"/withdraw {m.clock}"
    yield dict(input=text,output=respond(m,text,0))
    yield dict(input=question,output=respond(m,question,0))


if __name__ == "__main__":
    print(json.dumps(dict(prose=dict(prose()), state=dict(state()), dialogue=list(dialogue()),
                          speaker_dialogue=list(speaker_dialogue())), indent=2))
