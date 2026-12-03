"""Targeted semantic review of conditional-readout regression fixtures."""
import argparse
import json
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode

def run(output):
    cases=[
        ('carefully','A child carefully opens a box. The child is warm.','Does the child open the box?',True),
        ('nearly','A child nearly opens a box. The child is warm.','Does the child open the box?',True),
        ('allegedly','A child allegedly opens a box. The child is warm.','Does the child open the box?',True),
        ('contextual_prediction','A machine heats food. A machine vasks water.','Does a machine heat water?',False),
        ('ambiguous_bearer','A child has a cup of water. A machine has a cup of water. The cup is blue.',"Is the child's cup blue?",True),
        ('collective','There were three children. They lived in a room.','Where did the children live?',True),
        ('unknown_group','A person blarked three norvels. They lived with a child in a room.','Where did the norvels live?',False),
    ]
    result={'scope':'Targeted fixtures from existing active tests; inspect source qualification and answer precedence, not just status changes.','cases':[]}
    for name,source,question,situated in cases:
        with Engine(diagnostics=False) as engine:
            reader=ContinuousMeaning(engine,situated=situated,relational_composition=True,incremental=True)
            report=reader.append(source)
            strict=reader._ask_agreed(question,report)
            conversational=reader.converse(question)
            probable=reader._ask_probable(question,report,strict)
            result['cases'].append({'id':name,'source':source,'question':question,'strict':encode(strict),'conversational':encode(conversational),'probable_route_direct':encode(probable),
                                    'source_units':[{k:encode(u[k]) for k in ('text','alternatives','source_activation','gaps') if k in u} for u in report['units']]})
            print(name,strict['status'],conversational['status'],conversational.get('matches_description'),conversational.get('ambiguous'),probable['status'],flush=True)
    Path(output).write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output');run(p.parse_args().output)
