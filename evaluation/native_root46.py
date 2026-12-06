"""Matched native-root retention diagnostic and top-level source decode counts."""
import sys,json
from pathlib import Path
from unittest.mock import patch
from cemm_grounded import Engine,verify_transitions,atom
from cemm_grounded.model import decode
from cemm_grounded.reasoning import free_vars
from cemm_grounded.concepts import recovered_bindings
from cemm_grounded.language import Grounder
PREFIX='Alex is an entity. Sam is an entity. Target is a door.'
LATE='Alex is a door. Sam is a person.'
CASES=[('conditional','If the entity opens the Target, the Target is open.',1,2,True),('negation','The entity does not open the Target.',1,2,True),('question','Does the entity open the Target?',1,2,False),('past','The entity opened the Target.',1,2,False),('shared_actor','The entity opens the Target and closes the Target.',1,2,True),('independent_actors','The entity opens the Target before the entity closes the Target.',2,4,True),('anaphoric_actor','The entity opens the Target before he closes the Target.',2,4,True)]
rows=[]
for label,text,holes,alternatives,project in CASES:
 with Engine(diagnostics=False) as e:
  e.read(PREFIX);calls=[];original=Grounder.decode
  def counted(self,*a,**kw):
   calls.append(a[0]);return original(self,*a,**kw)
  with patch.object(Grounder,'decode',counted):e.read(text)
  g=e.w.gaps[-1];d=g['detail'];raw=decode(d.get('meaning'));roots=d.get('source_roots',[])
  ids={v.display:r for r,v in e.w.entities.items()};a=atom('open',subject=ids['Alex'],object=ids['Target']);b=atom('open',subject=ids['Sam'],object=ids['Target']);c=atom('close',subject=ids['Sam'],object=ids['Target'])
  before=list(recovered_bindings(e.w,e.w.step));e.read(LATE);after=list(recovered_bindings(e.w,e.w.step));proof=e.ask_meaning(after[0][1]) if after else None
  controls=not before and not e.w.events and not e.w.history and e.ask_meaning(a)['status']!='supported' and verify_transitions(e.w)['valid']
  passed=bool(d.get('native_root') and len(free_vars(raw))==holes and len(roots)==alternatives and len(calls)==1 and controls and (len(after)==1 and e.verify(proof) if project else not after))
  rows.append(dict(case=label,text=text,source_decodes=len(calls),native_root=bool(d.get('native_root')),holes=len(free_vars(raw)),expected_holes=holes,retained_alternatives=len(roots),expected_alternatives=alternatives,recovered=len(after),expected_recovery=project,controls=controls,passed=passed,gap=g,proof=proof))
result={'profile':Engine.PROFILE,'passed':sum(r['passed'] for r in rows),'total':len(rows),'source_decodes':sum(r['source_decodes'] for r in rows),'cases':rows}
Path(sys.argv[1]).write_text(json.dumps(result,indent=2));print(result['profile'],result['passed'],result['total'],[(r['case'],r['source_decodes'],r['holes'],r['retained_alternatives'],r['recovered'],r['passed']) for r in rows])
