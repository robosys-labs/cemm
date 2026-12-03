"""Paired observations of source activation and native answer retrieval (not a score gate)."""
import json,sys
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode

CASES=[('source_only','A dog blarked a norvel. A child had norvel.','Did the child have norvel?'),
       ('historical_wh','Rabbits lived in a sand-bank.','Where did the rabbits live?'),
       ('property','The warm, weathered interior wall is flarn.','Is the interior wall warm?'),
       ('plural','A person blarked three norvels. They lived with a child in a room.','Where did they live?')]
def rows(r):
    return [{'text':u['text'],'source_activation':u.get('source_activation'),
             'alternatives':u['alternatives'],'gaps':u['gaps']} for u in r['units']]
def read(e,text):
    s=ContinuousMeaning(e,relational_composition=True,incremental=True);s.append(text);return s
observations=[]
for name,text,q in CASES:
    with Engine(diagnostics=False) as e:
        s=read(e,text);a=s.converse(q);observations.append({'id':name,'question':q,'answer':a,'units':rows(s.inspect()),'events':len(e.w.events)})
        print(name,a['status'],a.get('evidence_level'),flush=True)
with Engine(diagnostics=False) as e:
    s=read(e,CASES[0][1]);q=CASES[0][2];before=s.converse(q)
    lesson=s.acquire([{'id':'lesson','text':'Norvel is a device.'}]);after=s.converse(q)
    for c in lesson['categories']:e.withdraw(c['step'])
    withdrawn=s.converse(q)
    learning={'before':before,'lesson':lesson,'after':after,'withdrawn':withdrawn}
corpus=[]
for case in json.loads(Path(__file__).with_name('realistic91_manifest.json').read_text()):
    with Engine(diagnostics=False) as e:
        s=ContinuousMeaning(e,relational_composition=True,incremental=True)
        for paragraph in case['paragraphs']:s.append(paragraph)
        corpus.append({'id':case['id'],'units':rows(s.inspect()),'events':len(e.w.events)})
units=[u for c in corpus for u in c['units']];charts=[u['source_activation'] for u in units if u['source_activation'] is not None]
summary={'units':len(units),'activation_charts':len(charts),'units_with_mentions':sum(bool(c['mentions']) for c in charts),
         'units_with_open_contracts':sum(bool(c['open_contracts']) for c in charts),
         'units_with_lexical_candidates':sum(any(a['provider']=='native_graph' and a.get('lexical') for a in u['alternatives']) for u in units),
         'units_with_open_contracts_and_no_graph_candidate':sum(bool((u['source_activation'] or {}).get('open_contracts')) and not any(a['provider']=='native_graph' for a in u['alternatives']) for u in units)}
Path(sys.argv[1]).write_text(json.dumps(encode({'summary':summary,'diagnostics':observations,'learning':learning,'corpus':corpus}),indent=2,ensure_ascii=False)+'\n');print(summary,flush=True)
