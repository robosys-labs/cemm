"""Can the learner create its own separating scenario from legal edits?"""
from cemm import Learner,Reading,Scene
from lab_worlds import Routes
from collections import Counter
from dataclasses import asdict
from pathlib import Path
import json,random

class Directory:
    def __init__(self,seed):
        self.w=Routes(seed)
        self.root='a' if self.w.left else 'b'
        self.probes=[]
    def capabilities(self,base):
        # All six leaves are editable. The hidden route is never exposed.
        return {(p,e):('new person '+str(i),) for i,(p,e,v) in enumerate(base.before) if p in self.w.names[2:5]}
    def measure(self,base,trial,cap):
        src={(p,e):v for p,e,v in base.before}
        data={(p,e):v for p,e,v in trial.before}
        assert trial.ports==base.ports and trial.read==base.read and src.keys()==data.keys()
        assert all(old==data[q] or data[q] in cap[q] for q,old in src.items())
        a,b=divmod(self.w.secret,3)
        unit=data[self.w.names[a],base.ports[self.root]]
        self.probes.append(trial)
        return Reading((data[self.w.names[2+b],unit],),'isolated directory')

def run(seed,*,prior=True):
    d=Directory(seed)
    w=d.w
    observed=Learner()
    base=w.case(0)
    observed.observe(base,w.observe(0,base))
    offers,questions=w.pools()
    if prior:observed.run(offers,w.observe,len(offers),goal=questions[7],audit=False)
    raw=observed.ask(questions[7])
    actions=[]
    cap=d.capabilities(base)
    for entry,edits,why,forecast,result in observed.explore(base,cap,questions[7],lambda case:d.measure(base,case,cap),3):
        actions.append(dict(changes=edits,reason=why,prediction=asdict(forecast),
                            observation=asdict(result),entry=entry))
    answers={i:asdict(observed.ask(q)) for i,q in questions.items()}
    assert not set(w.calls)&set(questions)
    # Reveal requested answers only now.
    for i,row in answers.items():
        assert row['answers']==(w.value(i,w.secret),)
        if actions:assert actions[-1]['entry'] in row['sources']
    checkpoint=len(observed.events)
    reloaded=Learner(json.loads(json.dumps(observed.events)))
    assert {i:asdict(reloaded.ask(q)) for i,q in questions.items()}==answers
    for a in actions:observed.withdraw(a['entry'],'isolated directory')
    assert observed.ask(questions[7])==raw
    assert asdict(observed.ask(questions[7],asof=checkpoint))==answers[7]
    return dict(seed=seed,initial=asdict(raw),prior_reads=len(w.calls)-1,
                experiments=actions,final=answers,edits=sum(len(a['changes']) for a in actions))
def main():
    rows={}
    for label,start,prior in [('after_offers',8421,True),('design_only',18341,False)]:
        cases=[run(start+i,prior=prior) for i in range(48)]
        summary=dict(reads=sum(len(r['experiments']) for r in cases),edits=sum(r['edits'] for r in cases),
                     distribution=Counter(len(r['experiments']) for r in cases),before=2*sum(r['initial']['answers'][0]!=None for r in cases),correct=2*len(cases))
        rows[label]=dict(summary=summary,cases=cases)
        print(label,summary,flush=True)
    (Path(__file__).parent/'results/intervention.json').write_text(json.dumps(rows,indent=1))
if __name__=='__main__':main()
