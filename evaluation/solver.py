"""Validate projected meaning and shared evidence on the Sapiens 0.11 solver.
python3 -B review_a/solver.py sapiens > review_a/solver.json
"""
import sys
from dataclasses import asdict
from pathlib import Path
import json
sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
from cemm_sapiens import BeliefKernel, Evidence, QueryPlan
k=BeliefKernel()
mia=k.new_entity('Mia')
ada=k.new_entity('Ada')
ball=k.new_entity('ball')
she=k.mention('she','she',((mia,.8),(ada,.2)))
carry=k.add_event('carry',{'subject':she,'object':ball},evidence=(Evidence('narrator','report'),))
subject=('role',carry.identity,'subject','?who')
obj=('role','?e','object',ball)
tests=[]
def run(name,select,constraints,expected):
    p=QueryPlan((select,),constraints)
    results=k.solve(p)
    tests.append(dict(name=name,plan=asdict(p),expected=expected,results=[asdict(r) for r in results]))

run('single role','?who',(subject,), 'Mia .8 and Ada .2')
run('same observation twice','?who',(subject,subject),'Mia .8 and Ada .2')
run('conflicting fillers of a singular reference','?e',(
    ('role','?e','subject',mia),('role','?e','subject',ada)),
    'No supported event meets both constraints')
run('no negative evidence','?e',(obj,('not',('role','?e','destination',mia))),
    'Under open-world negation the destination is unknown. A separate absence filter may test the database.')
run('unbound output','?unbound',(obj,), 'Reject this plan before execution')
print(json.dumps(dict(entities=dict(Mia=mia,Ada=ada,ball=ball),event=carry.identity,tests=tests),indent=2))
