"""A type-grounded state change transfers to an acquired category.
No domain-specific action lesson or injected state supplied.
"""
import json,sys
from pathlib import Path
from cemm_grounded import Engine,atom,verify_transitions

def run():
    rows=[]
    for kind in ['modem','zindle']:
        with Engine(chronological=True,diagnostics=False) as e:
            e.read(f'I have a {kind}.',speaker='customer',addressee='helper')
            learned=e.acquire_support([{'id':'manual','text':f'A {kind} is a device.'}],topics=[kind])
            step=learned['committed'][0]['step']
            e.read(f'My {kind} stopped working.',speaker='customer',addressee='helper')
            ref=next(r for r,v in e.w.entities.items() if v.label==kind and not v.provisional)
            q=atom('state',subject=ref,dimension='working',value=False)
            a=e.ask_meaning(q);passed=e.verify(a) and a['status']=='supported' and verify_transitions(e.w)['valid'] and any(x.meaning.predicate=='acquire_state' for x in e.w.events)
            e.withdraw(step);b=e.ask_meaning(q)
            rows.append({'kind':kind,'learned':learned,'answer':a,'after_withdrawal':b,'passed':passed and b['status']!='supported'})
    return {'profile':Engine.PROFILE,'passed':sum(r['passed'] for r in rows),'total':len(rows),'cases':rows}
if __name__=='__main__':
    r=run();Path(sys.argv[1]).write_text(json.dumps(r,indent=2)+'\n');print(r['profile'],r['passed'],r['total'])
