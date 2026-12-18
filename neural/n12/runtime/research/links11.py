"""Compare matched held-out participant transitions. Only training-split validation documents."""
import sys,math,json
from pathlib import Path
from collections import Counter
build=sys.argv[1]
sys.path.insert(0,str(Path(build,'research').resolve()))
from induce9 import inputs,restored,steps,Memory
from semantic_math.world9 import trajectory
from check_panels import digest
root=Path('trial11')
model=Memory.load((Path(build)/'weights/world9.json').read_bytes())
rows={}
for doc,syntax in inputs():
 if not doc['valid']:continue
 assert doc['tid'] not in model.fixed
 marks={}
 for c in restored(doc['text'],syntax).values():
  for i,x in steps(c):marks[id(x)]=(x,i,c.w[i])
 for p,q in trajectory([r[0]for r in marks.values()]):
  key=f"{doc['tid']}/{p.site}/{marks[id(p)][1]}/{q.site}/{marks[id(q)][1]}"
  prob=model.forecast('future',p,q.role)[0]
  rows[key]=[round(-math.log(prob),8),p.identity,marks[id(p)][2],marks[id(q)][2],p.role,q.role,p.operator]
(root/(build+'-transitions.json')).write_text(json.dumps(rows,separators=(',',':')))
if build=='N11':
 old=json.loads((root/'N10B-transitions.json').read_bytes())
 same=old.keys()&rows.keys()
 assert all(old[k][4:6]==rows[k][4:6]for k in same)
 lost=old.keys()-same
 out=dict(old=len(old),new=len(rows),same=len(same),lost=len(lost),added=len(rows)-len(same),
   old_nll=sum(old[k][0]for k in sorted(same))/len(same),new_nll=sum(rows[k][0]for k in sorted(same))/len(same),
   lost_distinct_heads=sum(old[k][2]!=old[k][3]for k in lost),
   frequent=Counter(' / '.join(old[k][2:4])for k in sorted(lost)if old[k][2]!=old[k][3]).most_common(20))
 print(out)
 (root/'matched.json').write_text(json.dumps(out,indent=1))
