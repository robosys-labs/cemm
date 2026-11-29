"""Constructed session controls, with no explicit vocabulary lessons."""
import json
import sys
from pathlib import Path
from cemm_grounded import Engine, Ref, atom
from cemm_grounded.inspection import source_coverage
from cemm_grounded.model import encode

K=lambda label:Ref(label,'kind')
def run(label,texts,queries,rehearsal=None):
    with Engine() as e:
        rows=[]
        for text in texts:
            coverage=source_coverage(e.w,text)
            e.read(text)
            rows.append({'text':text,'initial_coverage':coverage,'profile':e.concept_grounding(label),
                         'rehearsal':e.simulate_interaction(rehearsal) if rehearsal else None})
        probes=[]
        for query in queries:
            answer=e.ask_meaning(query)
            probes.append({'query':encode(query),'status':answer['status'],'verified':bool(e.verify(answer)), 'answer':answer})
        return {'concept':label,'reads':rows,'probes':probes,'entity_count':len(e.w.entities),'event_count':len(e.w.events),
                'explicit_lessons':len(e.lessons)+len(e.nominal_lessons),'gaps':e.w.gaps}

def motion(label,route):return atom('motion',subject=K(label),route=K(route))
def isa(label,kind):return atom('isa',subject=K(label),kind=K(kind))

cases=[run('radiation',['Radiation is heat energy that travels through space.','It travels through air.'],
           [isa('radiation','heat energy'),isa('radiation','heat'),isa('radiation','energy'),motion('radiation','space'),motion('radiation','air')],motion('radiation','space')),
       run('narl',['A narl travels through space.','Water is cold.','Narl is heat energy.','It travels through air.'],
           [isa('narl','energy'),motion('narl','space'),motion('narl','air')],motion('narl','space')),
       run('zorb',['A zorb glazzes water.','Water is cold.','Zorb is a kind of container.','It contains ice.'],
           [isa('zorb','container'),atom('contain',subject=K('zorb'),object=K('ice'))]),
       run('velt',['A lerp is heat.','Velt is lerp energy that travels through space.'],
           [isa('velt','lerp'),isa('velt','heat'),isa('velt','energy'),motion('velt','space')],motion('velt','space'))]
result={'profile':Engine.PROFILE,'evaluation':'constructed development sessions, not held-out prose','cases':cases,
        'summary':{'verified':sum(p['verified'] and p['status']=='supported' for c in cases for p in c['probes']), 'total':sum(len(c['probes']) for c in cases),'explicit_lessons':sum(c['explicit_lessons'] for c in cases),'entities':sum(c['entity_count'] for c in cases),'events':sum(c['event_count'] for c in cases)}}
Path(sys.argv[1]).write_text(json.dumps(encode(result),ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result['summary']))
