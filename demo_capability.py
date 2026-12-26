"""Live capability demo for patched CEMM Sapiens 1.5.0a9.

Run:  set PYTHONHASHSEED=42 && python -B demo_capability.py <sapiens-tree>

Legend for answers:
  value + status=supported   committed, proof-carrying answer
  estimate=...               tentative span/binding leader only (no proof)
  value=None status=unknown  honest abstention
"""
import sys, os
root = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\Son\AppData\Local\Temp\opencode\a9_work"
sys.path.insert(0, root)
from cemm_sapiens import Sapiens
import cemm_sapiens
print("CEMM Sapiens", cemm_sapiens.__version__, "tree:", root)

def ask(reader, q):
    d = reader.decide(q)
    est = getattr(d, 'estimate', None)
    tag = "COMMITTED" if d.value is not None else ("ESTIMATE " if est is not None else "ABSTAIN ")
    print(f"  [{tag}] {q}\n     -> value={d.value!r} status={d.status}"
          + (f" estimate={est!r}" if est is not None and est != d.value else "")
          + f" evidence={d.evidence}")
    return d

print("\n" + "=" * 74)
print("A. EMAIL THREAD - ZERO-SHOT COMPREHENSION (no teaching)")
print("=" * 74)
reader = Sapiens()
reader.read(
    "Priya Nair sent the budget update to the whole team. "
    "Finance approved 4200 dollars for the design refresh. "
    "Marcus sent the vendor contract to Legal on Monday. "
    "Elena sent the signed NDA to Legal on Tuesday.",
    source="mail-1-budget")
reader.read(
    "Dev Patel asked every mentor for headcount numbers. "
    "Every mentor sent headcount numbers to Dev Patel on Wednesday. "
    "The team bought equipment for 1800 dollars. "
    "Finance paid the equipment invoice.",
    source="mail-2-action")
reader.read(
    "The steering committee scheduled the launch review for Tuesday. "
    "Priya told the team about the design refresh. "
    "Marcus confirmed the vendor contract.",
    source="mail-3-confirm")

for q in [
    "Who sent the budget update to the whole team?",
    "How much money did Finance approve for the design refresh?",
    "Who sent the vendor contract to Legal?",
    "What did Elena send to Legal?",
    "Who asked every mentor for headcount numbers?",
    "When did every mentor send headcount numbers to Dev Patel?",
    "How much did the team pay for equipment?",
    "When is the launch review?",
    "Who told the team about the design refresh?",
    "Who confirmed the vendor contract?",
    "What color is the budget folder?",
]:
    ask(reader, q)

print("\n-- nucleus snapshot (first mail claims):")
for c in reader.current.claims[:4]:
    print("  ", c.uid, c.op, {k: reader.current.display(v) for k, v in c.roles}, "| phase:", c.phase)
print("  quantities:", [(reader.current.display(x.subject), x.dimension, x.value, x.unit,
                          "exact" if x.exact else "uncertain-basis")
                        for x in reader.current.k.quantities])

print("\n" + "=" * 74)
print("B. EMAIL THREAD SUMMARIZATION")
print("=" * 74)
ask(reader, "Summarize the story.")
for limit in (3, 5):
    s = reader.summarize(limit=limit)
    print(f"\n  summarize(limit={limit}) verified={s['verified']} protagonist={s['protagonist']}")
    print("  text:", s['text'])
    print("  records:", s['records'], "| incomplete:", s['incomplete'],
          "| missing_context:", s['missing_context'])

print("\n" + "=" * 74)
print("C1. TEACHING A NEW OPERATOR: snarped = gave (then transfer)")
print("=" * 74)
reader.new_episode("tickets")
ask(reader, "Who did Lena snarp tickets to?")
reader.teach_operator('snarped', 'gave', source='lesson-snarp')
print("  taught: snarped -> gave (source=lesson-snarp)")
reader.read("Lena snarped two tickets to Omar.", source="tickets-story")
ask(reader, "Who did Lena snarp tickets to?")
ask(reader, "How many tickets did Lena snarp?")
ask(reader, "Who did Lena give tickets to?")

print("\n" + "=" * 74)
print("C2. LATER EVIDENCE RESOLVES A PRONOUN (Ada is a girl)")
print("=" * 74)
reader.new_episode("pronoun")
reader.read("Ada met Jo. She laughed and smiled.", source="ada-story")
ask(reader, "Who laughed?")
reader.teach_pronoun('Ada', 'she', source='pronoun-lesson')
print("  taught: she -> Ada (lesson-backed candidate now leads, still")
print("  honestly unresolved at the committed level: Jo remains possible)")
ask(reader, "Who laughed?")

print("\n" + "=" * 74)
print("C3. DEMONSTRATED EFFECT: zelled writes location(item)=target")
print("=" * 74)
reader.demonstrate_effect(
    'zelle',
    roles={'actor': 'kofi', 'item': 'key', 'to': 'drawer'},
    before=[('location', 'key', 'table')],
    after=[('location', 'key', 'table'), ('location', 'key', 'drawer')],
    source='zelled-demo')
print("  demonstrated from one before/after contrast (surface 'zelled' lemmatizes to 'zelle')")
reader.new_episode("zelled")
reader.read("Ravi zelled the letter to the shelf.", source="zelled-story")
for c in reader.current.claims:
    if c.op == 'zelle':
        print("  claim:", c.uid, c.op, {k: reader.current.display(v) for k, v in c.roles})
print("  location states:", [(reader.current.display(s.subject), reader.current.display(s.value))
                              for s in reader.current.k.states if s.relation == 'location'])
ask(reader, "Where is the letter?")

print("\n" + "=" * 74)
print("D. PERSISTENCE: checkpoint, reload in a fresh reader, retract the lesson")
print("=" * 74)
path = r"C:\Users\Son\AppData\Local\Temp\opencode\demo_session.json"
if os.path.exists(path):
    os.remove(path)
reader.save(path)
print("  saved checkpoint:", path)
restored = Sapiens.load(path)
restored.new_episode("tickets-again")
restored.read("Lena snarped two tickets to Omar.", source="tickets-story-2")
print("  (fresh reader, restored journal+language; re-reading the same sentence)")
ask(restored, "Who did Lena snarp tickets to?")
restored.retract('lesson-snarp')
print("  retracted source=lesson-snarp")
print("  (the learned synonymy is gone; the same surface form still matches")
print("   by argument structure, but the taught equivalence no longer fires:)")
ask(restored, "Who did Lena snarp tickets to?")
ask(restored, "Who did Lena give tickets to?")

print("\n  retracting a document source (mail-1-budget) in a fresh reader:")
reader2 = Sapiens()
reader2.read("Finance approved 4200 dollars for the design refresh.", source="mail-1-budget")
ask(reader2, "How much money did Finance approve?")
reader2.retract('mail-1-budget')
ask(reader2, "How much money did Finance approve?")

print("\n" + "=" * 74)
print("C4. PROPOSE -> CONFIRM a lexical hypothesis: blorfed = gave")
print("=" * 74)
reader.new_episode("blorf")
reader.read("Sana blorfed three coins to Ilya.", source="blorf-story")
ask(reader, "Who did Sana give coins to?")
reader.propose('blorfed', 'gave', source='blorf-hypothesis')
print(f"  proposed pending hypothesis at r{reader.revision} (not yet executable)")
ask(reader, "Who did Sana give coins to?")
reader.confirm(f"r{reader.revision}", source='blorf-confirm')
print("  confirmed (source=blorf-confirm)")
ask(reader, "Who did Sana give coins to?")
ask(reader, "How many coins did Sana blorf to Ilya?")

print("\nDemo complete.")
print("(Persistence note: checkpoints are now continuous-memory logs, not")
print("monolithic JSON. The earlier propose+confirm fingerprint mismatch")
print("was fixed by canonical lesson ordering + digest normalization and")
print("is covered by checks/test_memory_log.py.)")
