"""Purposive fresh source diagnostic; NOT representative generalization.
Selected educational prose with no runtime tuning after corpus creation.
All source obligations fixed below. Unmapped obligations remain failures.
"""
import sys, json, hashlib
from pathlib import Path
from cemm_grounded import Engine, Ref, atom
from cemm_grounded.inspection import source_coverage
from cemm_grounded.reading import split_units
from diagnose21 import external, summarize, fingerprints
K=lambda n:Ref(n,'kind')
def isa(s,k):return atom('isa',subject=K(s),kind=K(k))
def probe(label,q=None,f=None):return {'label':label,'query':q,'foil':f}
CORPUS=[
 ('NIST thermometer','https://www.nist.gov/pml/owm/si-units-temperature','A thermometer is a device used to measure temperature.',[[probe('classification',isa('thermometer','device'),isa('device','thermometer')),probe('function is measurement',atom('function_action',subject=K('thermometer'),action=Ref('measure','action')),atom('function_action',subject=K('thermometer'),action=Ref('heat','action'))),probe('measured property is temperature',atom('function',subject=K('thermometer'),content=atom('measure',subject=K('thermometer'),object=K('temperature'))))]]),
 ('NASA light bank','https://science.nasa.gov/eclips/resources/glossary/','A light bank is a group of lights that are connected.',[[probe('light bank is a group composed of lights'),probe('connectedness of member lights')]]),
 ('NASA hydrocarbon','https://spaceplace.nasa.gov/sign-here-glossary/en/','Gasoline is a hydrocarbon.',[[probe('classification',isa('gasoline','hydrocarbon'),isa('hydrocarbon','gasoline'))]]),
 ('NASA urban heat island','https://mynasadata.larc.nasa.gov/lesson-plans/heating-things','An urban heat island occurs when a city experiences much warmer temperatures than in nearby rural areas.',[[probe('urban heat island is a phenomenon occurring in a city'),probe('comparative temperatures relative to nearby rural areas')]]),
 ('USGS water cycle','https://www.usgs.gov/special-topics/water-science-school/faq','Water is stored in the atmosphere, on the land surface, and below the ground. It can be a liquid, a solid, or a gas.',[[probe('water stored at the three described places')],[probe('it refers to water; alternative possible phases')]])]
if __name__=='__main__':
 rows=external(CORPUS)
 for row in rows:
  # The new diagnostic reports incomplete evidence support, never silently
  # treating it as a complete answer. Same score for M24 and M25.
  for p in row['probes']:
   p['source_supported_without_foil']=p['positive']['source_support'] and p['positive']['sound_support'] and not p['foil']['sound_support']
 result={'profile':Engine.PROFILE,'runtime_sha256':fingerprints(),'evaluator_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'evaluation_use':'fresh purposive definition and prose diagnostic; not representative. Exact source text; no additional teaching or source-specific tuning.','summary':summarize(rows),'rows':rows}
 Path(sys.argv[1]).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 for r in rows:print(r['document'],r['sentence'],r['initial_coverage']['available_pct'],r['initial_coverage']['nonfunction_available_pct'],r['status'],sum(p['source_supported_without_foil'] for p in r['probes']),len(r['probes']),[(p['obligation'],p['positive']['status'],p['positive']['complete_verified']) for p in r['probes']])
