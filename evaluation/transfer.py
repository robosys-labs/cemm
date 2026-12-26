"""Synthetic development probes for seven kinds of reversible lessons.

No benchmark data or external services are required. Each case starts with a
fresh facade. The two construction lessons use a different predicate and
participants from the probes. References and labels deliberately reuse the
taught key, and test its applicability in a new report, not lexical induction.
The role probes specify a reversed source convention for binary predicates.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cemm_sapiens import Sapiens

ACTORS = """Neri Risa Fola Paola Cedric Asha
Ines Ada Nola Silas Otto Marta
Jasper Bina Arun Danilo Yara Niko
Imani Safiya Nils Ravi Estelle Omar
Emeka Orla Nia Dalia Josef Enzo
Quinn Ana Mila Ciro Vira Sumi""".split()
ITEMS = """drum painting scarf glove statue bag
violin mask mirror badge necklace blanket
chair shell kite hat vase coat
suitcase vase cup helmet prism purse
map stool basket necklace pendant backpack
chest rug jewel cloak sculpture shawl""".split()
PLACES = """Harbin Faro Lima Salta Seville Osaka""".split()
VERBS = (("carry", "carried"), ("own", "owned"), ("find", "found"),
         ("wear", "wore"), ("make", "made"), ("paint", "painted"))
NONCE = "nelp vask dorv teln zorp galt".split()
EFFECTS = (("push", "pushed"), ("pull", "pulled"), ("kick", "kicked"),
           ("toss", "tossed"), ("roll", "rolled"), ("drag", "dragged"))
GIFTS = (("give", "gave"), ("hand", "handed"), ("send", "sent"),
         ("sell", "sold"), ("lend", "lent"), ("pass", "passed"))
MOTION = "moved walked traveled ran went swam".split()
FAMILIES = ("operator", "declaration", "question", "role", "effect", "reference", "label")
LESSON = "lesson"
CONTROL = "Where is Zoya?"


@dataclass(frozen=True)
class Probe:
    family: str
    index: int
    report: str
    question: str
    expected: str
    key: str
    value: str = ""


def cases():
    if len(ACTORS) != 36 or len(ITEMS) != 36:
        raise ValueError("expected a six-by-six development panel")
    for i, (actor, item) in enumerate(zip(ACTORS, ITEMS)):
        block, col = divmod(i, 6)
        place = PLACES[block]
        op, past = VERBS[col]
        root = NONCE[col]
        inflected = (root+"s", root+"ed", "was "+root+"ing",
                     "has "+root+"ed", "had "+root+"ed", "is "+root+"ing")[block]
        question = f"Who {past} the {item}?"
        yield Probe("operator", i, f"{actor} {inflected} the {item}.",
                    question, actor, root, op)
        yield Probe("declaration", i, f"To {op} the {item}, credit {actor}.",
                    question, actor, "To visit the arch, credit Eko.")
        yield Probe("question", i, f"{actor} {past} the {item}.",
                    f"Find the agent for {op} on {item}?", actor,
                    "Find the agent for visit on arch?")
        yield Probe("role", i, f"The {item} {past} {actor}.",
                    question, actor, op)
        effect, v = EFFECTS[col]
        yield Probe("effect", i, f"{actor} {v} the {item} to {place}.",
                    f"Where is the {item}?", place, effect)
        left, right = ACTORS[(block+10) % 36], ACTORS[(block+20) % 36]
        # The sender cannot be one of the possible recipients.
        if actor == left:
            left = "Farah"
        if actor == right:
            right = "Wes"
        raw = f"either {left} or {right}"
        chosen = (left, right)[block % 2]
        gift, v = GIFTS[col]
        yield Probe("reference", i, f"{actor} {v} the {item} to {raw}.",
                    f"Who did {actor} {gift} the {item} to?", chosen, raw, chosen)
        label = place + " Central Station"
        yield Probe("label", i, f"{actor} {MOTION[col]} to {place}.",
                    f"Where is {actor}?", label, place, label)


def teach(m, p):
    if p.family == "operator":
        m.teach_operator(p.key, p.value, source=LESSON)
    elif p.family == "declaration":
        m.teach_form(p.key, "", dict(actor="Eko", op="visit", item="arch"), source=LESSON)
    elif p.family == "question":
        m.teach_form(p.key, "", dict(op="visit", item="arch"),
                     requested="actor", source=LESSON)
    elif p.family == "role":
        m.lesson("role", p.key, {"item": "actor", "actor": "item"}, source=LESSON)
    elif p.family == "effect":
        m.demonstrate_effect(p.key, dict(actor="Eko", item="crate", to="Lyon"),
                             [("location", "crate", "Utrecht")],
                             [("location", "crate", "Lyon")], source=LESSON)
    elif p.family in ("reference", "label"):
        m.lesson(p.family, p.key, p.value, source=LESSON, local=p.family=="reference")
    else:
        raise ValueError(p.family)


def read(m, p):
    m.read("Zoya lives in Palermo.", source="control")
    m.read(p.report, source="probe")


def correct(d, value):
    return d.status == "supported" and str(d.value).casefold() == value.casefold()


def observation(d):
    return dict(status=d.status, value=d.value, evidence=d.evidence,
                alternatives=d.alternatives, proof_hash=d.proof_hash)


def exercise(p, path):
    m = Sapiens()
    read(m, p)
    base = m.decide(p.question)
    control = m.decide(CONTROL)
    world = m.current.world_hash
    teach(m, p)
    learned = m.decide(p.question)
    m.save(path)
    persisted = Sapiens.load(path)
    restored = persisted.decide(p.question)
    controls = [m.decide(CONTROL), persisted.decide(CONTROL)]
    checkpoint = restored == learned and persisted.current.world_hash == m.current.world_hash
    persisted.retract(LESSON)
    reversed_answer = persisted.decide(p.question)
    controls.append(persisted.decide(CONTROL))

    # Also present the lesson before the novel story. Global lessons must work
    # in another episode. A local reference must stop at its episode boundary.
    prospective = Sapiens()
    teach(prospective, p)
    if p.family != "reference":
        prospective.new_episode()
    read(prospective, p)
    future = prospective.decide(p.question)
    controls.append(prospective.decide(CONTROL))
    future_ok = (correct(future, p.expected) and LESSON in future.evidence
                 and prospective.verify(p.question, future))
    if p.family == "reference":
        prospective.new_episode()
        read(prospective, p)
        unseen = prospective.decide(p.question)
        future_ok &= (unseen.status == "unresolved" and LESSON not in unseen.evidence
                      and set(unseen.alternatives) == set(base.alternatives))
    checks = dict(
        before=correct(base, p.expected),
        after=correct(learned, p.expected),
        prospective=future_ok,
        evidence={"probe", LESSON} <= set(learned.evidence),
        verified=m.verify(p.question, learned),
        checkpoint=checkpoint,
        reversed=(reversed_answer == base and persisted.current.world_hash == world),
        control=all(correct(c, "Palermo") and c.evidence == ("control",)
                    for c in [control, *controls]),
    )
    return dict(probe=asdict(p), checks=checks,
                passed=all(ok for k, ok in checks.items() if k != "before"),
                before=observation(base), after=observation(learned),
                prospective=observation(future), restored=observation(restored),
                retracted=observation(reversed_answer),
                controls=[observation(c) for c in [control, *controls]])


def run():
    rows = []
    with TemporaryDirectory() as folder:
        path = Path(folder) / "snapshot.json"
        for probe in cases():
            try:
                row = exercise(probe, path)
            except Exception as exc:
                # Count every scheduled case even if an API call itself failed.
                row = dict(probe=asdict(probe), passed=False, checks={},
                           error=f"{type(exc).__name__}: {exc}")
            rows.append(row)
    summary = {}
    for family in FAMILIES:
        group = [r for r in rows if r["probe"]["family"] == family]
        keys = sorted({k for r in group for k in r["checks"]})
        counts = {k: sum(r["checks"].get(k, False) for r in group) for k in keys}
        summary[family] = dict(n=len(group), passed=sum(r["passed"] for r in group), **counts)
    return dict(split="synthetic development", summary=summary, cases=rows)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, help="write all cases, including failures, as JSON")
    args = cli.parse_args()
    result = run()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(result["summary"], sort_keys=True))
    for row in result["cases"]:
        if not row["passed"]:
            print(row["probe"]["family"], row["probe"]["index"],
                  row.get("error", [k for k, v in row["checks"].items() if not v and k != "before"]))
    return int(not all(r["passed"] for r in result["cases"]))


if __name__ == "__main__":
    sys.exit(main())
