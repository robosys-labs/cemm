"""Observational paired replay of the audit and semantic controls.
Run from either revision with its package on PYTHONPATH. No score or exact
candidate-count gates. Raw outcomes and source-owned dependencies retained.
"""
import json,sys
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode
from cemm_grounded.meaning_search import search

CASES=[
 ('bare_mass','A person has water.','Does a person have water?'),
 ('bare_plural','A person has containers.','Does a person have a container?'),
 ('article','A person has a container.','Does a person have a container?'),
 ('temporal','A dog once had a bone.','Does a dog have a bone?'),
 ('dog_source','A DOG once had a nice piece of meat for his dinner.','Did the dog have meat?'),
 ('plural_class','Lodges are structures.','Are lodges structures?'),
 ('compound_class','Lodges are hollow stick structures with two underwater entrances.','Are lodges structures?'),
 ('purpose','Beavers build dams to increase depth of water.','Do beavers build dams?'),
 ('genitive',"Earth's Moon has a core, mantle, and crust.",'Does the Moon have a core?'),
 ('marked_place','Beavers live in waterways. Blark zorn.','Where do beavers live?'),
 ('opposition','Beavers live in waterways. Beavers do not live in waterways.','Where do beavers live?'),
 ('aspect','A person has gone.','Does a person have gone?'),
 ('quantity','A person has two boxes.','Does a person have a box?'),
 ('negation','A person does not have water.','Does a person have water?'),
 ('modality','A person may have water.','Does a person have water?'),
 ('alternative','A person has a container or a box.','Does a person have a container?'),
 ('acquisition','A norvel has water.','Does a norvel have water?'),
]

def main(out):
    rows=[]
    for key,text,q in CASES:
        with Engine(diagnostics=False) as e:
            s=ContinuousMeaning(e,relational_composition=True,incremental=True)
            r=s.append(text)
            raw=[]
            for u in r['units']:
                proposals=search(e.w,u['text'],_proposals=True,_graph=True)
                raw.append({'text':u['text'],'rejections':proposals.get('rejected'),'proposals':[{'node':encode(p.node),'scope_open':p.scope_open,'sense':p.sense,'indices':p.indices} for p in proposals.get('proposals',())]})
            a=s.converse(q)
            rows.append({'id':key,'text':text,'question':q,'answer':a,'raw':raw,'consensus':r['consensus']['units'],'learning_needs':s.learning_needs(),'source_units':[{'text':u['text'],'gaps':u['gaps'],'alternatives':u['alternatives']} for u in r['units']]})
    Path(out).write_text(json.dumps(encode(rows),indent=2,ensure_ascii=False)+'\n')
if __name__=='__main__':main(sys.argv[1])
