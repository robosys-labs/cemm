"""Record the interpreted clauses before asking any question."""
from run import Sapiens,Path,save
stories=Path(__file__).resolve().parents[1].joinpath('prose_15_panel.txt').read_text().splitlines()[::5]
rows=[]
for i,s in enumerate(stories,1):
    story=s.split('|')[1]
    v=Sapiens().read(story,source='story').current
    rows.append(dict(id=i,story=story,blocked=v.blocked,
        claims=[dict(uid=x.uid,op=x.op,roles={k:v.display(a) for k,a in x.roles},
                sign=x.sign,time=x.time,context=x.context,phase=x.phase,confidence=x.confidence)
                for x in v.claims]))
save('prose_trace.json',rows)
