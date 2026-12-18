cases=[
 ('Mira did not give the lamp to Jo.',False),
 ('Mira gave the lamp to Jo?',False),
 ('Mira planned to give the lamp to Jo.',False),
 ('Mira promised Jo a lamp.',False),
 ('Mira supposedly gave the lamp to Jo.',False),
 ('Mira almost gave the lamp to Jo.',False),
 ('Did Mira give the lamp to Jo?',False),
 ('The lamp was given to Jo by Mira.',True),
 ('Mira gave Jo the lamp.',True),
 ('Mira gave the lamp to Jo.',True),
 ('Mira gave the lamp to Jo yesterday.',True),
 ('Mira handed the lamp over to Jo.',True)]

from engine import Machine
from language import read
from questions import ask
from collections import Counter
for prior in (False,True):
    result=Counter()
    for text,expected in cases:
        m=Machine()
        for k in ('mira','jo','lamp'):m.entity(k,k.title(),'person' if k!='lamp' else 'object')
        if prior:m.fact('lamp','owner','mira',at=0)
        n=read(m,text,25,verified=True)[0]
        v=m.view(25)
        d=v.decisions[n]
        ok=d.phase=='applied' and d.roles==dict(actor='mira',item='lamp',to='jo') and d.event['op']=='give' and v.ask('lamp','owner').value=='jo'
        if expected:
            assert d.roles==dict(actor='mira',item='lamp',to='jo') and d.event['op']=='give'
            if not prior:
                assert ask(m,'Who gave the lamp to Jo?',25).status=='claimed'
                assert v.ask('lamp','owner').value is None
        if not expected:
            assert d.phase=='held'
            assert ask(m,'Who gave the lamp to Jo?',25).status=='unknown'
        if prior:assert expected==ok
        result['recovered' if ok else 'missed' if expected else 'blocked']+=1
        print(prior,text,d.phase,d.reasons)
    print('prior owner',prior,dict(result))
