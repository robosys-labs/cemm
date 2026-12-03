"""Paired attention observations. No benchmark score or fixed weight is a gate."""
import json,sys
from pathlib import Path
from cemm_grounded import Engine, Ref, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.meaning_graph import Choice, solve, pragmatic_paths
from cemm_grounded.model import encode

CASES=[
('recency','A device is gray. A container is blue. It is warm.',['Is the container warm?','Is the device warm?']),
('controller','A device has a container. It is warm.',['Is the device warm?','Is the container warm?']),
('actor_shift','A dog had a bone. A child had a box. He went to a room.',['Did the child go to a room?','Did the dog go to a room?']),
('topic_return','A dog had a bone. A child had a box. A dog went home. He went to a room.',['Did the dog go to a room?','Did the child go to a room?']),
('gap','A dog had a bone. Blark zorn. He went to a room.',['Did the dog go to a room?','Did the bone go to a room?']),
('accumulated_topic','A device is gray. A device is warm. A container is blue. It is open.',['Is the container open?','Is the device open?'])]

def path_rows(graph):
    rows=[]
    for path,weight in sorted(pragmatic_paths(graph,len(graph['source_indices'])),key=lambda x:-x[1]):
        rows.append({'last_root':encode(path['choices'][-1].node),'last_bindings':encode(path['choices'][-1].bindings),
                     'score':path['score'],'native_score':path.get('native_score'),'attention_score':path.get('attention_score'),
                     'attention':path.get('attention'),'relative_weight':weight})
    return rows

def observe(text,questions):
    with Engine(diagnostics=False) as e:
        s=ContinuousMeaning(e,relational_composition=True,incremental=True);r=s.append(text);g=r['graph']
        rows=path_rows(g)
        ans=[{'question':q,'strict':s.ask(q),'graded':s.converse(q)} for q in questions]
        return {'text':text,'graph_status':g['status'],'paths':rows,'answers':ans,'events':len(e.w.events),
                'prior_attention':[u.get('source_activation',{}).get('prior_attention') for u in r['units']],
                'query_independent_rank':rows==path_rows(s.inspect()['graph'])}
rows=[{'id':key,**observe(text,qs)} for key,text,qs in CASES]
# Native controls deliberately supply candidate meanings to isolate selection
# from language parsing. They are not language-comprehension successes.
operations=[]
with Engine(diagnostics=False) as e:
    who,water=Ref('child','kind'),Ref('water','kind')
    nodes={f:atom(f,subject=who,object=water) for f in ('eat','drink')}
    choices=tuple(Choice(n,False,0.,source='Ambiguous action',selected=((0,16),)) for n in nodes.values())
    for f,n in nodes.items():
        result=solve(e.w,[(Choice(n,False,0.,source='Prior operation'),),choices])
        operations.append({'prior_frame':f,'graph_status':result['status'],'paths':path_rows(result),'verified':result['support_verified']})
manifest=json.loads(Path(__file__).with_name('realistic91_manifest.json').read_text())
external=[]
for c in manifest:
    with Engine(diagnostics=False) as e:
        s=ContinuousMeaning(e,relational_composition=True,incremental=True)
        for p in c['paragraphs']:s.append(p)
        r=s.inspect();g=r['graph'];external.append({'id':c['id'],'graph_status':g['status'],'paths':path_rows(g),
            'unit_candidates':[{'text':u['text'],'alternatives':[a for a in u['alternatives'] if a['provider']=='native_graph'],'prior_attention':u.get('source_activation',{}).get('prior_attention')} for u in r['units']]})
Path(sys.argv[1]).write_text(json.dumps(encode({'language_diagnostics':rows,'native_operation_controls':operations,'external':external}),indent=2,ensure_ascii=False)+'\n')
for c in rows:print(c['id'],c['graph_status'],[(a['graded']['status'],a['graded'].get('answer_status'),a['strict']['status']) for a in c['answers']],[(r['last_bindings'],round(r['relative_weight'],3)) for r in c['paths']],flush=True)
for c in operations:print('native',c['prior_frame'],c['graph_status'],[(p['last_root']['predicate'],round(p['relative_weight'],3)) for p in c['paths']],flush=True)
