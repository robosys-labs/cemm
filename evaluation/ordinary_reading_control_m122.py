"""Capture the learning curve without injecting conditional rules or definitions."""
import json, sys, tempfile
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode
from run_m119 import runtime_hashes
A={'id':'a','text':'A box was closed. A child daxes the box. The box becomes open.'}
B={'id':'b','text':'A bottle was closed. A person daxes the bottle. The bottle becomes open.'}
FOIL={'id':'foil','text':'A bottle was closed. A person daxes the bottle. The bottle is closed.'}
result={'documents':[A,B,FOIL],'stages':{},'runtime_hashes':runtime_hashes()}
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/'reading.db'
    def snapshot(e,r):
        c=r.inspect()['consensus']
        return encode({'induction':c.get('reading_induction'), 'operations':c['operation_dependencies'],
                       'strict_answer':r.ask('Is the box open?'), 'conversational_answer':r.converse('Is the box open?'),
                       'durable_counts':{'entities':len(e.w.entities),'events':len(e.w.events),'claims':len(e.w.claims)}})
    with Engine(path,diagnostics=False) as e:
        r=ContinuousMeaning(e,situated=True,incremental=True,source_id='target');r.append('A box was closed. A teacher daxes the box.')
        result['stages']['before']=snapshot(e,r)
        for stage,docs,replace in [('one',[A],False),('two',[B],False),('contradiction',[FOIL],False),('corrected',[A,B],True)]:
            r.read_and_learn(docs,replace=replace,acquire_explicit=False)
            result['stages'][stage]=snapshot(e,r)
    with Engine(path,diagnostics=False) as e:
        r=ContinuousMeaning(e,situated=True,incremental=True,source_id='target')
        result['stages']['reopened']=snapshot(e,r)
        e.drop_support_scope('ordinary-reading');result['stages']['withdrawn']=snapshot(e,r)
Path(sys.argv[1]).write_text(json.dumps(result,indent=2)+'\n')
