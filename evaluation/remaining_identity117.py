"""Trace current representation boundary; not success/abstention regression gates.
These cases expose source-side defects not repaired by M117's query parity.
"""
import argparse,json
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode
from cemm_grounded.language import Grounder
from cemm_grounded.meaning_graph import situated_query

CASES=[
 ('unique_descriptor','A child has a cup of water. The cup is blue.',['Is the cup blue?','Is the cup of water blue?']),
 ('duplicate_descriptor','A child has a cup of water. A machine has a cup of water. The cup is blue.',['Is the cup blue?','Is the cup of the child blue?','Is the machine’s cup blue?']),
 ('independent_indefinite','A child has a cup of water. A cup of water is blue.',['Is the cup of water blue?','Does the child have a blue cup of water?']),
 ('compound_kind','A child has a blue box. The box is warm.',['Is the box blue?','Is the box warm?','Does the child have a warm blue box?']),
]

def main(path):
    rows=[]
    for label,source,qs in CASES:
        with Engine(diagnostics=False) as e:
            r=ContinuousMeaning(e,situated=True,incremental=True);report=r.append(source);world=report['consensus']['working_world']
            row={'id':label,'source':source,'entities':[{'ref':encode(ref),'kind':ent.kind} for ref,ent in world.entities.items()],
                 'roots':[{'text':u['text'],'alternatives':[a['content'] for a in u['alternatives'] if a['provider']=='native_graph']} for u in report['units']], 'answers':[]}
            for q in qs:
                trial=world.fork();r._query_inventory(trial,report['consensus'],report)
                try:node,_=Grounder(trial).decode(q,True);query=encode(situated_query(trial,q,node))
                except Exception as exc:query={'error':str(exc)}
                row['answers'].append({'text':q,'query':query,'answer':encode(r.converse(q))})
            rows.append(row);print(label,[(a['text'],a['answer']['status']) for a in row['answers']],flush=True)
    Path(path).write_text(json.dumps(rows,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output');main(p.parse_args().output)
