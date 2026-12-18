"""Execute the three archived development panels against this release."""
from pathlib import Path
import json,sys,hashlib
root=Path(__file__).resolve().parents[1]
lab=Path(sys.argv[1]).resolve()/'u5lab'
sys.path.insert(0,str(lab))
import challenge, independent
reader=str(root)
first=[challenge.evaluate(p,o) for p,o in zip(challenge.PROBES,challenge.invoke(reader),strict=True)]
b=(lab/'blind.json').read_bytes()
assert hashlib.sha256(b).hexdigest()=='8525c613883b3a971a09edf8d825f1c5451b00d8b18a34a1f43d63d6732c1791'
cases=[]
for i,d in enumerate(json.loads(b),1):
    for story,q,refs,support in ((d['story'],d['q'],d['answers'],d['support']),
                                 (d['foil_story'] or d['story'],d['foil'],[],[])):
        cases.append(dict(pair=i,group=d['category'],passage=story,question=q,refs=refs,sentences=support))
print(json.dumps(dict(challenge=[sum(x['ok'] for x in first),len(first)],
                      independent=independent.run(reader,list(independent.specifications()))['summary'],
                      final_panel=independent.run(reader,cases)['summary']),indent=2))
