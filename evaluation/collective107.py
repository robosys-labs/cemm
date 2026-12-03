"""Paired source-owned collective and partial-role diagnostics; no score gates."""
import json,sys
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode

CASES=[
('count','There are three children.',['How many children are there?','How many children were there?']),
('continuation','There were three children. They lived in a room.',['How many children were there?','Where did the children live?','Where did the child live?']),
('ambiguity','There were three children. There were two children. They lived in a room.',['How many children were there?','Where did the children live?']),
('member','There were three children. A child opens a box.',['Does the child open the box?','Does the children open the box?']),
('scope','There may be three children.',['How many children are there?']),
('learning','There were three norvels. They lived in a room.',['How many norvels were there?','Where did the norvels live?'])]

def receipt(r,qs):
    s=r.inspect();return {'consensus':s['consensus']['units'],'units':[{'text':u['text'],'identity':u.get('source_activation',{}).get('situated_identity'),'joint':u.get('source_activation',{}).get('joint'),'alternatives':[a for a in u['alternatives'] if a['provider']=='native_graph']} for u in s['units']], 'entities':[{'reference':encode(k),'kind':v.kind,'provisional':v.provisional,'label':v.label} for k,v in s['scene_base'].entities.items()], 'answers':{q:r.converse(q) for q in qs},'needs':r.learning_needs()}

def main(out):
    rows=[]
    for id,text,qs in CASES:
        with Engine(diagnostics=False) as e:
            r=ContinuousMeaning(e,situated=True,incremental=True);r.append(text);row={'id':id,'before':receipt(r,qs)}
            if id=='learning':
                row['acquisition']=r.acquire([{'id':'authored:collective','text':'Norvels are animals.'}]);row['after']=receipt(r,qs)
                try:
                    acquired=row['acquisition']['categories']
                    if acquired:e.withdraw(acquired[0]['step']);row['withdrawn']=receipt(r,qs)
                    else:row['withdrawn']={'status':'no_acquired_category'}
                except Exception as exc:row['withdrawn']={'error':repr(exc)}
            row['durable_entities']=len(e.w.entities);row['durable_events']=len(e.w.events);rows.append(row)
    for c in json.loads(Path(__file__).with_name('realistic91_manifest.json').read_text()):
        if c['id'] not in ('rabbit','beavers'):continue
        with Engine(diagnostics=False) as e:
            r=ContinuousMeaning(e,situated=True,incremental=True)
            for p in c['paragraphs']:r.append(p)
            rows.append({'id':c['id'],'external':receipt(r,[q['text'] for q in c['questions']])})
    Path(out).write_text(json.dumps(encode(rows),ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':main(sys.argv[1])
