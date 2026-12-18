"""Replay after the first lock. No new claims of prospectivity."""
import hashlib,json,sys
from pathlib import Path
from collections import Counter
from compare9 import compact,rows,summarize
from effect9 import test
if __name__=='__main__':
    before=rows('u9')
    after=rows('release9')
    assert len(before)==len(after)==8721
    labels=rows('pairs')+rows('links')
    changes=[]
    for i,(a,b) in enumerate(zip(before,after,strict=True)):
        assert a['id']==b['id']
        if compact(a)!=compact(b):
            d=dict(index=i,id=a['id'],before=compact(a),after=compact(b))
            if i>=7631 and b['exact']:
                d['replay']=test((labels[i-7631],b,a,a,a))
                for k in ('strict','needs_activation','needs_analogy'):d['replay'].pop(k)
            changes.append(d)
    report=dict(changes=changes,n=len(after),total=summarize(after),prior=summarize(after[:5251]),
                pairs=summarize(after[7631:7721]),links=summarize(after[7721:]),reserved=summarize(after[7631:]))
    print(len(changes),'changed',report['reserved']['exact'],'exact on retrospective reserved set')
    Path('evidence/replay.json').write_text(json.dumps(report,indent=2))

