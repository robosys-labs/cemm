"""Mechanism demonstration, NOT an unrestricted prose benchmark."""
import json, sys
from pathlib import Path
from cemm_grounded import Engine, Ref, Number, atom
from cemm_grounded.inspection import source_coverage
from cemm_grounded.model import decode
K=lambda n:Ref(n,'kind')
state=lambda d:atom('state',subject=K('narl'),dimension=d,value=True)
result={'profile':Engine.PROFILE,'evaluation':'constructed self-learning and simulation controls'}
with Engine() as e:
    text=['A narl is a device.','If a narl is active, it is online.','If a narl is online, it is connected.'];read=[]
    for line in text:
        read.append({'text':line,'coverage':source_coverage(e.w,line)});e.read(line)
    before=e.ask_meaning(state('connected'));r=e.rehearse([state('active')],[state('connected')]);unchanged=e.ask_meaning(state('connected'))
    line='A narl is active.';read.append({'text':line,'coverage':source_coverage(e.w,line)});e.read(line);after=e.ask_meaning(state('connected'))
    assert before['status']==unchanged['status']=='unknown' and r['status']=='conditional_support' and e.verify(after)
    result['conditional_learning']={'reads':read,'before':before,'hypothetical':r,'without_new_observation':unchanged,'after_observation':after,'verified':e.verify(after)}
with Engine() as e:
    text='A narl is a container.';cov=source_coverage(e.w,text);e.read(text);a,b=Ref('a'),Ref('b')
    action=lambda n:atom('transfer_volume',source=a,destination=b,quantity=n)
    r=e.simulate_sequence([action(Number(500,'mL')),action(Number('3/2','L')),action(Number(1,'L'))],participants={'a':'narl','b':'container'},initial=[(a,'volume',Number(2,'L')),(b,'volume',Number(0,'L'))])
    assert r['completed_steps']==2 and r['status']=='incompatible' and not e.w.entities and not e.w.events and not e.w.history
    result['physical_rehearsal']={'text':text,'coverage':cov,'simulation':r,'actual_entities':len(e.w.entities),'actual_events':len(e.w.events),'actual_state_addresses':len(e.w.history)}
with Engine() as e:
    read=[]
    for line in ['Radiation is heat energy that travels through space.','A machine glazzes a door.']:
        read.append({'text':line,'coverage':source_coverage(e.w,line)});e.read(line)
    report=e.assess('Where does radiation travel?')
    assert report['state']=='partial' and report['support_verified'] and not report['clarifications'] and not report['answer']['complete']
    result['partial_answer']={'reads':read,'assessment':report}
Path(sys.argv[1]).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print('Verified constructed mechanisms: conditional learning, native quantitative rehearsal, useful partial answer.')
