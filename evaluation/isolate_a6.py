"""Post-test diagnostic contrasts only. No probe is used to grade generalization."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()))
from cemm_sapiens import Sapiens
probes=[
    ('predicate abstraction',['Dad folded a boat out of paper.'],['What did Dad fold?','What did Dad make?']),
    ('head selection',['Beth lost a red mitten.','Before school, Beth lost a red mitten.',
        'Just before school, Beth lost a red mitten.'],['Who lost a mitten?','What color was the mitten?']),
    ('temporal direction',['After lunch, Maya and her uncle got on a bus.',
            'Before lunch, Maya and her uncle got on a bus.'],['When did Maya get on the bus?']),
    ('material',['Dad put oil on the wheel.','Dad put a drop of oil on the wheel.'],
            ['Who put oil on the wheel?','What did Dad put on the wheel?']),
    ('containment',['His little sister shook a box of rice.','The rice was in the box.'],
            ['What was in the box?']),
    ('measured repetition',['Sam swung three times.','Sam swung three more times.',
              'Sam swung back and forth three more times.'],['How many times did Sam swing?',
                                                               'How many more times did Sam swing?']),
    ('quantity after change',['Zoe had three books.','Zoe had three books. She returned two of them.',
                'Zoe had three books. She returned two of them. She kept the book about whales.'],
              ['How many books did Zoe keep?','How many books did Zoe have at the end?'])]
output=[]
for group,stories,queries in probes:
    for text in stories:
        c=Sapiens().read(text,source='observation')
        v=c.current
        semantics=[(x.op,{k:v.display(n) for k,n in x.roles}) for x in v.claims]
        for q in queries:
            d=c.decide(q)
            output.append(dict(group=group,text=text,question=q,value=d.value,verified=c.verify(q,d) if d.value is not None else None,
                missing=d.missing,status=d.status,program=d.program,semantics=semantics))
print(json.dumps(output,indent=2))
