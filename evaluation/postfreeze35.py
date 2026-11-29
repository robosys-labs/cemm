"""M34 NASA development corpus, corrected/extended native obligations.
Run against M34 and M35; original evaluator and receipts are unchanged.
"""
import sys,json,hashlib
from pathlib import Path
from cemm_grounded import Engine,Ref,Form,Number,atom
from diagnose21 import external,summarize,fingerprints
K=lambda n:Ref(n,'kind')
P=lambda label,q,f:{'label':label,'query':q,'foil':f}
cloud=atom('form',subject=K('cloud'))
# Condition uses the explicit content from the source, not a guessed temperature or rate.
phase=atom('physical_form',subject=K('water'),form=Ref('gas','phase'))
liquid=atom('physical_form',subject=K('water'),form=Ref('liquid','phase'))
condition=Form('and',(atom('property_change',property=atom('property_of',property=K('temperature'),subject=K('air')),direction=Ref('decrease','change')),atom('become',subject=phase,object=liquid)))
from cemm_grounded.situations import qualified
warm=atom('state_restriction',subject=K('water'),condition=atom('state',subject=K('water'),dimension='thermal_level',value=Ref('warm','thermal_level')))
warm_vapor=atom('physical_form',subject=warm,form=Ref('gas','phase'))
route=atom('possessed',subject=K('atmosphere'),owner=K('earth'))
prop=lambda p,s:atom('property_of',property=K(p),subject=s)
change=lambda p,s,d:atom('property_change',property=prop(p,s),direction=Ref(d,'change'))
temp=change('temperature',atom('possessed',subject=K('air'),owner=K('atmosphere')),'decrease')
height=change('elevation',phase,'increase')
link=lambda a,b:Form('generic',(Form('while',(qualified(a),qualified(b))),))
power=lambda p,n:atom('compute:pow',left=p,right=Number(n))
period=prop('orbital period',K('planet'))
axis=prop('semi-major axis',atom('possessed',subject=K('orbit'),owner=K('planet')))
proportion=lambda a,b:atom('proportional',left=a,right=b)
CORPUS=[
 ('NASA science, forces','https://science.nasa.gov/universe/overview/forces/',
 'Gravity is an attractive force that draws two objects together.',
 [[P('gravity is a force',atom('isa',subject=K('gravity'),kind=K('force')),atom('isa',subject=K('force'),kind=K('gravity'))),P('attraction is a two-participant interaction with decreasing separation',None,None)]]),
 ('NASA Earth Matters, clouds','https://science.nasa.gov/blogs/earth-matters/2024/03/06/eclipse-challenge-clouds-and-our-solar-powered-earth/',
 'Clouds form when air cools and water vapor condenses.',
 [[P('cloud formation is linked temporally to the conjunction of cooling air and condensation of vapor',Form('while',(cloud,condition)),Form('while',(cloud,atom('become',subject=liquid,object=phase))))]]),
 ('NASA water cycle','https://science.nasa.gov/kids/earth/what-is-the-water-cycle/',
 'Warm water vapor rises up through Earth’s atmosphere. As the water vapor rises higher and higher, the atmosphere’s air cools down.',
 [[P('upward motion of warm water vapor through the atmosphere of Earth',atom('motion',subject=warm_vapor,route=route,direction=Ref('up','direction')),atom('motion',subject=warm_vapor,route=route,direction=Ref('down','direction')))],
  [P('increasing elevation of the water vapor and cooling of atmospheric air are linked temporally',link(temp,Form('ongoing',(height,))),link(temp,Form('ongoing',(change('elevation',phase,'decrease'),))))]]),
 ('NASA mechanics','https://science.nasa.gov/learn/basics-of-space-flight/chapter3-3/',
 'The square of the orbital period of a planet is directly proportional to the cube of the semi-major axis of its orbit.',
 [[P('orbital period squared is proportional to orbital semi-major axis cubed, for the same planet',proportion(power(period,2),power(axis,3)),proportion(power(period,3),power(axis,2)))]])]
if __name__=='__main__':
 rows=external(CORPUS);result={'profile':Engine.PROFILE,'runtime_sha256':fingerprints(),'evaluator_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'evaluation_use':'M34 exposed NASA prose, revised native probes; unmapped obligations count as failures; no lessons','summary':summarize(rows),'rows':rows}
 Path(sys.argv[1]).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 for r in rows:
  print(r['document'],r['sentence'],r['status'],sum(p['positive']['source_support'] and p['positive']['complete_verified'] and not p['foil']['sound_support'] for p in r['probes']),len(r['probes']),[g['reason'] for g in r['gaps']],flush=True)
 print({k:v for k,v in result['summary'].items() if k in ['obligations','mapped_obligations','complete_verified_obligations','sound_supported_foils','lexically_available_pct','lexically_available_nonfunction_pct']},flush=True)
