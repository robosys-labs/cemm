from run import *
from cemm_sapiens.decision import answer
out=[]
s=cases[-1]['story']
q=cases[-1]['items'][0][0]
for mode in ['default','separate_demo','one_source']:
    c=Sapiens()
    if mode=='default':c.read(s)
    elif mode=='separate_demo':c.read(s.split(' Today')[0],source='train').read('Today'+s.split(' Today')[1],source='test')
    else:c.read(s,source='story')
    for step in ('original','remove_examples'):
        if step=='remove_examples':
            for i in range(1,5):
                if mode=='default':c.retract('r'+str(i))
                else:c.withdraw(i)
        d=c.decide(q)
        print(mode,step,d.value,d.status,c.verify(q,d),c.language.learned_effects)
        out.append(dict(mode=mode,step=step,question=q,active=[asdict(r) for r in c.current.records],effects=c.language.learned_effects,decision=asdict(d),verified=c.verify(q,d)))
story='Mia lost her ball. She was sad. Leo found the ball under a chair and gave it back to Mia. Mia smiled.'
for story in (story,story.replace(' and gave','. Leo gave')):
    c=Sapiens().read(story,source='story')
    q='What happened after Leo found the ball?'
    d=c.decide(q)
    print(story,d.value,d.status)
    print([(r['op'],r['roles']) for r in snapshot(c)['claims']])
    out.append(dict(story=story,question=q,decision=asdict(d),**snapshot(c)))
save('revision.json',out)
