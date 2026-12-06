import json
import sys
from pathlib import Path

from cemm_grounded import Engine, Number, Ref, atom
from cemm_grounded.model import encode

def states(engine):
    return [{'owner': ref.name, 'dimension': slot, 'value': encode(value),
             'dependencies': engine.w.explain_trace([trace])}
            for ref, slot in engine.w.history
            for value, trace in engine.w.values(ref, slot)]

rows = {}
with Engine(chronological=True) as e:
    assert e.PROFILE.endswith('/39')
    e.read('Maya has 2 apples. Maya gets 3 more apples.')
    rows['count'] = {'states': states(e), 'answer': e.ask('How many apples does Maya have?'),
                     'gaps': e.w.gaps}
with Engine(chronological=True) as e:
    a, b = e.introduce('Maya','person'), e.introduce('Jo','person')
    x = e.introduce('the key','physical')
    e.observe(atom('give',subject=a,object=x,recipient=b), occurrence=True)
    rows['give'] = {'contract': e.seed['frames']['give'], 'states': states(e),
                    'proof':e.verify(e.ask_meaning(atom('owner',subject=x,object=b)))}
with Engine(chronological=True) as e:
    a, b = e.introduce('tank A','container'), e.introduce('tank B','container')
    for owner, value in ((a,2),(b,1)):
        e.observe(atom('state',subject=owner,dimension='volume',value=Number(value,'L')))
    e.observe(atom('transfer_volume',source=a,destination=b,quantity=Number(500,'mL')), occurrence=True)
    rows['volume']={'contract':e.seed['frames']['transfer_volume'], 'states':states(e),
                    'proof':e.verify(e.ask_meaning(atom('state',subject=b,dimension='volume',value=Number('3/2','L'))))}
Path(sys.argv[1]).write_text(json.dumps(rows,indent=2),encoding='utf-8')
print('give:',rows['give']['proof'],'volume:',rows['volume']['proof'],'count gaps:',[g['reason'] for g in rows['count']['gaps']])
