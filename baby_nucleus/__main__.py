"""Run a traced learning example or hold a conversation."""
import argparse
from pathlib import Path
import sys

from . import Goal, Nucleus
from .model import Unparsed


def _receipts(ids):
    return ", ".join(f"[{i}]" for i in ids)


def _answer(answer):
    parts = [answer.status.capitalize()]
    if answer.interpretations:
        for r in answer.interpretations:
            operands = ", ".join(f"{slot}={v.label}" for slot,v in r.frame.roles)
            parts.append(f"{r.frame.predicate}({operands})")
    elif answer.values:
        parts.append(" or ".join(answer.values))
    if answer.missing:
        parts.append("unresolved " + ", ".join(answer.missing))
    if answer.evidence:
        parts.append(_receipts(answer.evidence))
    return " | ".join(parts)


def _source(nucleus, source_id):
    entry = nucleus.journal[source_id - 1]
    print(f"[{entry.id}] {entry.source} | {entry.text}")


def _read(nucleus, text, source):
    ids = nucleus.read(text, source=source)
    for source_id in ids:
        _source(nucleus, source_id)
    return ids


def _readings(nucleus, source_id):
    for reading in nucleus.interpretations(source_id):
        frame = reading.frame
        roles = ", ".join(f"{role}={value.label} ({' or '.join(value.readings)})" for role, value in frame.roles)
        scope = "" if frame.scope == "asserted" else f"{frame.scope} "
        remaining = " | unresolved " + ", ".join(reading.open_terms) if reading.open_terms else ""
        print(f"  {scope}{frame.predicate}({roles}) | {_receipts(reading.evidence)}{remaining}")


def demo():
    nucleus = Nucleus()
    observation, = _read(nucleus, "A tavor mirps through blen.", "field notes")
    _readings(nucleus, observation)
    _read(nucleus, "Nia mirps through Glasswater.", "field notes")
    question = "Through what does Nia travel?"
    print(question, _answer(nucleus.ask(question)), sep="\n  ")

    documents = {"Field glossary": "Mirps means glides.", "Motion glossary": "Glides means travels.",
                 "Tool glossary": "Tends means guards."}
    goal = Goal("motion", (("subject", "nia"),), "route")
    lesson = nucleus.pursue(goal, documents, budget=3)
    print(f"\nGlossary entries selected {len(lesson.admitted)} of {len(documents)}")
    print("Terms sought | " + ", ".join(lesson.sought))
    for source_id in lesson.admitted:
        _source(nucleus, source_id)
    print(question, _answer(nucleus.ask(question)), sep="\n  ")
    _readings(nucleus, observation)
    _read(nucleus, "Sol mirps through Amberwood.", "field notes")
    question = "Through what does Sol travel?"
    print(question, _answer(nucleus.ask(question)), sep="\n  ")

    print()
    _read(nucleus, "Atlas is offline. Atlas reboots. Atlas is online. Beacon is offline.", "service log")
    print("If Beacon reboots", _answer(nucleus.predict("reboot", "beacon")), sep="\n  ")

    print()
    _read(nucleus, "Maya has 12 apples. Maya gives 4 apples to Jo. "
          "Maya shares the remaining apples equally among 2 friends.", "inventory")
    per_friend = Goal("share_each", (("owner", "maya"), ("item", "apple")))
    print("Apples per friend", _answer(nucleus.answer(per_friend)), sep="\n  ")


def chat(journal=None):
    nucleus = Nucleus.load(journal) if journal and journal.exists() else Nucleus()
    interactive = sys.stdin.isatty()
    if interactive:
        print("Statement or question. /quit to finish.")
    while True:
        try:
            line = input("> " if interactive else "").strip()
        except (EOFError, KeyboardInterrupt):
            if interactive:
                print()
            break
        if line == "/quit":
            break
        if not line:
            continue
        if line.endswith("?"):
            print(_answer(nucleus.ask(line)))
        else:
            for source_id in _read(nucleus, line, "conversation"):
                if any(isinstance(p, Unparsed) for p in nucleus.journal[source_id - 1].pieces):
                    print("  Unresolved")
                _readings(nucleus, source_id)
            if journal:
                nucleus.save(journal)


def main():
    parser = argparse.ArgumentParser(prog="python -m baby_nucleus", description="Source-grounded learning and recall")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true", help="run the traced example (default)")
    mode.add_argument("--chat", action="store_true", help="read statements and answer questions")
    parser.add_argument("--journal", type=Path, metavar="FILE", help="save or reopen a chat")
    args = parser.parse_args()
    if args.journal and not args.chat:
        parser.error("--journal requires --chat")
    try:
        if args.chat:
            chat(args.journal)
        else:
            demo()
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
