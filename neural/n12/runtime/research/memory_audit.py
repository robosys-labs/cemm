"""Authored transfer checks with independent source and retraction controls."""
from pathlib import Path
import sys,json,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine import Machine
from bilateral import Reader
out=[]
for pred in ['glorped','vexaled','skiffed','plenned','zarpled','florped','marked','painted']:
    for name in ['Lia Brown','Nia Day','Lara Lake']:
        a=f'Eva Cole {pred} Rio.'
        b=f'{name} {pred} Ada.'
        question=f'Who {pred} Ada?'
        lesson=f'Who {pred} Rio?'
        m=Machine();r=Reader()
        m.retain(a,source='tutor')
        try:
            r.learn(m,lesson,source='tutor');method='native'
        except ValueError:
            r.teach(m,lesson,'Eva Cole',sites=[1],source='tutor');method='explicit'
        m.retain(b,source='tutor')
        pre=Reader().read(m,question,source='tutor')
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'lesson.json'
            assert r.save_lessons(m,path)==1
            n=Machine.load(m.dump());r=Reader()
            assert r.load_lessons(n,path)==1
            before=n.dump();z=r.read(n,question,source='tutor')
            assert before==n.dump()
            n.retain(b,source='outsider')
            outside=r.read(n,question,source='outsider')
            n.withdraw(1,'tutor')
            post=r.read(n,question,source='tutor')
            assert not post.metrics['feedback'] and not outside.metrics['feedback']
            assert Reader().load_lessons(n,path)==0
        out.append(dict(method=method,target=question,expected=name,prior=pre.reply.a,after=z.reply.a,
                    proposed=z.metrics.get('learned_proposal'),raw=z.metrics.get('neural'),
                    feedback=z.metrics['feedback'],other=outside.metrics['feedback'],revoked=post.metrics['feedback']))
print('cross document',len(out),'native',sum(x['method']=='native' for x in out),'active',sum(x['feedback']>0 for x in out))
print({k:sum(x[k]==x['expected'] for x in out) for k in ['prior','raw','proposed','after']})
(Path(sys.argv[1])/'memory.json').write_text(json.dumps(out,indent=2))
