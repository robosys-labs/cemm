"""Controlled ledger checks. No assessment passages, no synthetic geography or ownership demands."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine import Machine
from bilateral import Reader
from dataclasses import asdict
r=Reader();out={}
def run(tag,m,q,at,expected,asof=None):
    before=m.dump()
    a=r.read(m,q,at=at,asof=asof)
    assert before==m.dump()
    if expected is not None:assert a.reply.a==expected,(tag,a)
    else:assert a.reply.status!='guess'
    out[tag]=dict(result=asdict(a),at=at,asof=asof,q=q)
m=Machine(policies={'temperature':None})
m.entity('oven','oven')
for i,t in enumerate(['cold','cold','hot','warm']):
    m.fact('oven','temperature',t,at=i,verified=True,origin='obs'+str(i))
q='How often did the temperature of the oven stay the same after 1 hour?'
run('endpoints',m,q,4,'1 of 2')
run('early',m,q,2,'1 of 1')
run('previous state',m,'What was the temperature of the oven previously?',3,'hot')
run('different subject',m,q.replace('oven','tank'),4,None)
m=Machine()
q='How often did temperature stay the same after 2 hours?'
for i in range(5):m.episode('temperature',2,i<4,'origin'+str(i),through=2)
m.episode('temperature',2,True,'origin1',through=2)
m.episode('temperature',3,False,'origin10',through=2)
old=m.clock
run('replicate',m,q,3,'4 of 5')
run('early episode',m,q,1,None)
m.episode('temperature',2,False,'origin1',through=2)
run('disputed origin',m,q,3,'3 of 4')
run('prior cut',m,q,3,'4 of 5',old)
assert out['prior cut']['result']==out['replicate']['result']
Path(sys.argv[1],'history.json').write_text(json.dumps(out,indent=2,default=str))
print(len(out),'history probes passed')
