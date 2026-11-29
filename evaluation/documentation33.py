"""Exposed M27 documentation corpus, M33 development comparison, not a holdout.
Exact source excerpts; no per-sentence lexical lessons or assumed model bindings.
All ten gold native obligations mapped below; evaluate baseline with the same probes.
"""
import sys,json,hashlib
from pathlib import Path
from cemm_grounded import Engine,Ref,Var,Form,atom
from diagnose21 import external,summarize,fingerprints
K=lambda n:Ref(n,'kind')
def isa(a,b):return atom('isa',subject=K(a),kind=K(b))
def probe(label,q=None,f=None):return {'label':label,'query':q,'foil':f}
def scoped_transfer(obj):
    a,b=Var("origin","entity"),Var("destination","entity")
    return Form("exists",(Form("exists",(atom("transfer",subject=K("heat pump"),object=K(obj),origin=a,destination=b),),b,K("place")),),a,K("place"))
def owned(b,body,role):return atom('participant_description',subject=K(b),content=body,role=Ref(role,'role'))
def located(b,p):return atom('located',subject=K(b),location=K(p),relation=Ref('in','spatial'))
def alternatives(*names):return atom('alternatives',content=Form('or',tuple(atom('member',subject=K(n)) for n in names)))
def exchange(obj):return atom('exchange',subject=K('ground-source heat pump'),object=K(obj),counterpart=alternatives('ground','groundwater'))
origin=owned('electricity',atom('originate',subject=K('electricity'),source=K('solar panel')),'subject')
battery=located('battery','spacecraft')
charge=atom('charge',subject=origin,object=battery)
creation=owned('power',atom('create',subject=K('solar array'),object=K('power')),'object')
manage=atom('manage',subject=K('power control unit'),object=creation)
CORPUS=[
 ('DOE geothermal heat pumps','https://www.energy.gov/hgeo/geothermal/geothermal-heat-pumps',
  'Heat pumps move heat from one place to another using electricity. Air conditioners and refrigerators are two common examples of heat pumps.',
  [[probe('electricity is the resource used',atom('use',subject=K('heat pump'),object=K('electricity')),atom('use',subject=K('heat pump'),object=K('water'))),probe('heat is moved between distinct unspecified places',scoped_transfer('heat'),scoped_transfer('water'))],
   [probe('air conditioner is a heat pump',isa('air conditioner','heat pump'),isa('heat pump','air conditioner')),probe('refrigerator is a heat pump',isa('refrigerator','heat pump'),isa('heat pump','refrigerator'))]]),
 ('DOE geothermal equipment','https://bsesc.energy.gov/energy-basics/hvac-geothermal-heat-pumps',
  'A ground-source heat pump is an electric heat pump that exchanges heat with the ground or groundwater.',
  [[probe('ground-source heat pump is a heat pump',isa('ground-source heat pump','heat pump'),isa('heat pump','ground-source heat pump')),probe('electric operation and disjunctive heat exchange',Form('and',(atom('use',subject=K('ground-source heat pump'),object=K('electricity')),exchange('heat'))),exchange('water'))]]),
 ('NASA spacecraft power','https://spaceplace.nasa.gov/what-powers-a-spacecraft/en/',
  'The electricity from the solar panels charges a battery in the spacecraft.',
  [[probe('electricity from solar panels charges battery',charge,atom('charge',subject=origin,object=located('battery','room'))),probe('battery belongs spatially to spacecraft',atom('described_part',content=battery,context=charge),atom('described_part',content=located('battery','room'),context=charge))]]),
 ('NASA Hubble power control','https://science.nasa.gov/mission/hubble/observatory/design/electrical-power/',
  'Power created by the solar arrays is managed by the power control unit (PCU).',
  [[probe('power is produced by solar arrays',atom('described_part',content=creation,context=manage),atom('create',subject=K('power control unit'),object=K('power'))),probe('power is managed by PCU',manage,atom('manage',subject=K('solar array'),object=creation))]])]
rows=external(CORPUS);result={'profile':Engine.PROFILE,'runtime_sha256':fingerprints(),'evaluator_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'evaluation_use':'exposed M27 documentation; complete mapping of existing obligations; exact excerpts; same evaluator for M32 and M33; no per-document teaching; vocabulary seed expanded in M33','summary':summarize(rows),'rows':rows}
Path(sys.argv[1]).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
for r in rows:
 print(r['document'],r['sentence'],r['initial_coverage']['available_pct'],r['initial_coverage']['nonfunction_available_pct'],r['status'],sum(p['positive']['source_support'] and p['positive']['complete_verified'] and not p['foil']['sound_support'] for p in r['probes']),len(r['probes']),[g['reason'] for g in r['gaps']])
print({k:v for k,v in result['summary'].items() if k in ['source_words','lexically_available_words','nonfunction_words','lexically_available_nonfunction_words','obligations','mapped_obligations','complete_verified_obligations','sound_supported_foils']})
