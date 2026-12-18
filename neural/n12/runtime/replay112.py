"""Optional independent replay using the user's extracted 1.12 package."""
import json,sys
from pathlib import Path
root=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(root))
from evaluation17.data import panel,answers
from evaluation17.freeze import fit
from documents17 import Document,predict
from evaluation112.study import verify
verify()
bg,weights=fit(list(panel('dev'))[:56],answers('dev')[:56])
archive=json.loads(Path('predictions.json').read_text())
rows=list(panel('test'))
attempts=[]
for i,(_,_,_,story,question,options) in enumerate(rows):
    doc=Document(story,bg)
    prediction=predict(doc,question,options,weights)
    vector=doc.k.distribution(doc.links(question,options),weights[0])
    assert max(abs(a-b) for a,b in zip(archive[i]['primary'],vector,strict=True))<1e-10
    assert archive[i]['choice']==prediction['best']
    assert doc.k.distribution(doc.links(question,[options[0]]),weights[0])==(1.0,)
    if prediction['suggestion'] is not None:attempts.append((i,prediction['suggestion']))
assert len(rows)==len(archive)==240
keys=answers('test')
print('Original 1.12 and current primary vectors agree to 1e-10 on all 240.')
print('Old offer gate attempts and correct',len(attempts),sum(keys[i]==j for i,j in attempts))
print('Original singleton scores of 1.0:',len(rows))
