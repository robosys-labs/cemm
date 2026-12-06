"""Identical authored continuity diagnostic for M46 and M47.
Gold checks are native proof/evidence, not an implementation marker."""
import json,sys
from pathlib import Path
from cemm_grounded import Engine,Ref,atom,verify_transitions
from cemm_grounded.concepts import recovered_bindings
from cemm_grounded.model import decode
PREFIX='Alex is an entity. Sam is an entity. Target is a door. The entity opens the Target.'
LATE='Alex is a door. Sam is a person.'
NAME='This is called a process.'
rows=[]
for early in (True,False):
    with Engine(diagnostics=False) as e:
        e.read(PREFIX);root=e.w.gaps[-1]['detail']['retained_trace'];q=atom('designation',subject=Ref(root,'situation'),label='process')
        before=None
        if early:
            e.read(NAME);before=e.ask_meaning(q)
        e.read(LATE)
        if not early:e.read(NAME)
        a=e.ask_meaning(q);deps=next(recovered_bindings(e.w,e.w.step))[3]
        passed=e.verify(a) and set(deps)<=set(a['trace']) and not e.w.events and not e.w.history
        no_early_assertion=before is None or before['status']=='unknown'
        e.read('Sam is not a person.');after=e.ask_meaning(q)
        rows.append({'case':'designation_before_resolution' if early else 'designation_after_resolution','passed':passed,'answer':a,'early':before,'contradiction':after,'negative_controls':no_early_assertion and after['status']=='unknown' and verify_transitions(e.w)['valid']})
for text in ('I zorked the printer.','I zorked my printer.','I rebooted my printer.'):
    with Engine(chronological=True,diagnostics=False) as e:
        def turn(s):e.read(s,speaker='customer',addressee='helper')
        turn('My printer is offline. My computer is offline.');turn(text)
        context=[e.w.entities[r].label for r in e.w.discourse_participants]
        d=e.w.gaps[-1]['detail'];fragment=d.get('meaning');turn('It is online.')
        refs={v.kind:r for r,v in e.w.entities.items() if v.kind in {'printer','computer'}}
        a=e.ask_meaning(atom('state',subject=refs['printer'],dimension='online',value=True))
        negative_controls=not e.w.events and [v for v,_ in e.w.values(refs['computer'],'online')]==[False] and verify_transitions(e.w)['valid']
        rows.append({'case':text,'passed':a['status']=='supported' and e.verify_support(a) and not a['complete'] and negative_controls,'answer':a,'participants_after_unknown_action':context,'unknown_action_fragment':fragment,'negative_controls':negative_controls})
result={'profile':Engine.PROFILE,'passed':sum(x['passed'] for x in rows),'total':len(rows),'negative_controls':sum(x['negative_controls'] for x in rows),'cases':rows}
Path(sys.argv[1]).write_text(json.dumps(result,indent=2));print(result['profile'],result['passed'],result['total'],result['negative_controls'])
