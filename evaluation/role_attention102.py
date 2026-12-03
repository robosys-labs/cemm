"""Paired observations of native role attention, no expected-answer gate."""
import json,sys,time
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode

def reader(e,text):
    s=ContinuousMeaning(e,relational_composition=True,incremental=True);s.append(text);return s

def snapshot(s):
    r=s.inspect()
    return [{'text':u['text'],'alternatives':u['alternatives'],'activation':u['source_activation']} for u in r['units']]

out={}
with Engine(diagnostics=False) as e:
    s=reader(e,'A child opens a box under a table. A child daxes a box.')
    before=snapshot(s);q='Does a child close a box?';before_answer=s.converse(q)
    lesson=s.teach('daxes means closes.',kind='action');after=s.converse(q)
    e.withdraw_lesson('daxes');withdrawn=s.converse(q)
    out['spreading']={'before':before,'before_answer':before_answer,'lesson':lesson,'after':after,'withdrawn':withdrawn,'events':len(e.w.events)}
with Engine(diagnostics=False) as e:
    s=reader(e,'A person can build norvel in a territory. A child had norvel.')
    q='Did the child have norvel?';before=s.converse(q);needs=s.learning_needs();units=snapshot(s)
    t=time.perf_counter();lesson=s.acquire([{'id':'lesson','text':'Norvel is a device.'}]);after=s.converse(q);elapsed=(time.perf_counter()-t)*1000
    for c in lesson['categories']:e.withdraw(c['step'])
    out['nominal_learning']={'units':units,'before':before,'needs':needs,'lesson':lesson,'after':after,'withdrawn':s.converse(q),'elapsed_ms':elapsed,'events':len(e.w.events)}
with Engine(diagnostics=False) as e:
    s=reader(e,'A child eats and drinks in a room.')
    out['partial_roles']={'units':snapshot(s),'unsupported_answer':s.converse('Does a child eat food?'),'events':len(e.w.events)}
Path(sys.argv[1]).write_text(json.dumps(encode(out),indent=2,ensure_ascii=False)+'\n')
for key in ('spreading','nominal_learning'):
    row=out[key];print(key,'after',row['after']['status'],row['after'].get('evidence_level'),'withdrawn',row['withdrawn']['status'],row['withdrawn'].get('evidence_level'))
