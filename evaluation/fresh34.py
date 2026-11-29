"""Precommitted new published excerpts: no lessons, unchanged scoring on M33/M34."""
import sys,json,hashlib
from pathlib import Path
from cemm_grounded import Engine,Ref,Form,atom
from diagnose21 import external,summarize,fingerprints
K=lambda n:Ref(n,'kind')
def p(label,q,f):return {'label':label,'query':q,'foil':f}
def cause(s,e):return atom('cause',subject=K(s),effect=e)
def phase(n):return atom('physical_form',subject=K('water'),form=Ref(n,'phase'))
def group(*ns):return atom('collection',content=Form('and',tuple(atom('member',subject=K(n)) for n in ns)))
def definition(body):return atom('definition',subject=K('condensation'),kind=K('process'),content=body)
def down(s,**roles):return atom('motion',subject=s,direction=Ref('down','direction'),**roles)
water=down(K('water'),location=K('land'))
precip=down(group('rain','snow','hail'),origin=K('cloud'))
transition=atom('become',subject=phase('gas'),object=phase('liquid'),direction=Ref('return','direction'))
CORPUS=[
 ('USGS water cycle','https://www.usgs.gov/water-science-school/water-cycle',
  'Gravity causes water to flow downward on land. It causes rain, snow, and hail to fall from clouds.',
  [[p('gravity causes water motion with downward direction and land context',cause('gravity',water),cause('sun',water))],
   [p('gravity is retained as the causal actor; rain, snow and hail descend from clouds',cause('gravity',precip),cause('water',precip))]]),
 ('USGS evaporation','https://www.usgs.gov/water-science-school/science/evaporation-and-water-cycle',
  'The opposite of evaporation is condensation. Condensation is the process of water vapor turning back into liquid water.',
  [[p('evaporation and condensation are opposites',atom('opposite',subject=K('evaporation'),object=K('condensation')),atom('opposite',subject=K('condensation'),object=K('water')))],
   [p('condensation is a process',atom('isa',subject=K('condensation'),kind=K('process')),atom('isa',subject=K('process'),kind=K('condensation'))),
    p('water vapor returns to liquid state in the defined process',definition(transition),definition(atom('become',subject=phase('liquid'),object=phase('gas'),direction=Ref('return','direction'))))]]),
 ('USGS beginner water cycle','https://water.usgs.gov/edu/watercycle-kids-beg.html',
  'Condensation causes clouds to form.',
  [[p('condensation causes cloud formation',cause('condensation',atom('form',subject=K('cloud'))),cause('evaporation',atom('form',subject=K('cloud'))))]])]
if __name__=='__main__':
 rows=external(CORPUS); result={'profile':Engine.PROFILE,'runtime_sha256':fingerprints(),'evaluator_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'evaluation_use':'fresh purposive excerpts; precommitted before first M33 run; no teaching; M34 development comparison','summary':summarize(rows),'rows':rows}
 Path(sys.argv[1]).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 for r in rows:
  print(r['document'],r['sentence'],r['status'],sum(p['positive']['source_support'] and p['positive']['complete_verified'] and not p['foil']['sound_support'] for p in r['probes']),len(r['probes']),[g['reason'] for g in r['gaps']],flush=True)
 print({k:v for k,v in result['summary'].items() if k in ['obligations','complete_verified_obligations','sound_supported_foils','lexically_available_pct','lexically_available_nonfunction_pct']},flush=True)
