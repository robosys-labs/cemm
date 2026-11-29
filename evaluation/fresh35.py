"""Purposively selected fresh published sentences; no tuning after execution.
Selected obligations are not exhaustive sentence interpretations. The source
context can specify conditions and owners not explicit in the isolated excerpt.
"""
import sys,json,hashlib
from pathlib import Path
from cemm_grounded import Engine,Ref,Form,Number,atom
from diagnose21 import external,summarize,fingerprints
from cemm_grounded.situations import qualified
K=lambda n:Ref(n,'kind')
P=lambda p,s:atom('property_of',property=K(p),subject=K(s))
Pow=lambda a,n:atom('compute:pow',left=a,right=Number(n))
Rel=lambda a,b:atom('proportional',left=a,right=b)
C=lambda p,s,d:atom('property_change',property=P(p,s),direction=Ref(d,'change'))
probe=lambda label,q,f:{'label':label,'query':q,'foil':f}
CORPUS=[
 ('Physics Classroom, stopping distance','https://www.physicsclassroom.com/mmedia/energy/cs.cfm',
  'The stopping distance is proportional to the square of the speed of the vehicle.',
  [[probe('stated stopping-distance dependence on squared vehicle speed; implicit same vehicle owner',Rel(P('stopping distance','vehicle'),Pow(P('speed','vehicle'),2)),Rel(P('stopping distance','vehicle'),Pow(P('speed','vehicle'),3)))]]),
 ('UT Austin, gas laws','https://ch301.cm.utexas.edu/gases/gas-laws/gaslaws-all.php',
  'The volume of a gas is directly proportional to the amount of gas.',
  [[probe('stated direct proportionality of gas volume to amount; physical applicability conditions not included in isolated sentence',Rel(P('volume','gas'),P('amount','gas')),Rel(P('volume','gas'),Pow(P('amount','gas'),2)))]]),
 ('NASA JPL, thermal expansion model','https://www.jpl.nasa.gov/edu/resources/lesson-plan/thermal-expansion-model/',
  'The water level rose as the temperature increased.',
  [[probe('temporal association of increasing water level and temperature; implicit temperature owner water',Form('while',(qualified(C('level','water','increase')),qualified(C('temperature','water','increase')))),Form('while',(qualified(C('level','water','decrease')),qualified(C('temperature','water','increase')))))]]),
]
if __name__=='__main__':
 rows=external(CORPUS);result={'profile':Engine.PROFILE,'runtime_sha256':fingerprints(),'evaluator_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'evaluation_use':'fresh purposive diagnostic, sentence-only context, no lessons, no runtime tuning after execution','summary':summarize(rows),'rows':rows}
 Path(sys.argv[1]).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 for r in rows:print(r['document'],r['status'],r['all_obligations_complete_verified'],[g['reason'] for g in r['gaps']])
 print({k:v for k,v in result['summary'].items() if k in ['obligations','mapped_obligations','complete_verified_obligations','sound_supported_foils']})
