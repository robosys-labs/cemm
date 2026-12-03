"""Paired native collective membership and learning diagnostics.

Run with M107 or M108 on PYTHONPATH. Source questions remain unchanged;
member rows, native addresses and exact native membership queries are recorded
rather than treating fluent answers alone as evidence of identity.
"""
import json,sys
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode,decode,atom,Form


def receipt(reader,questions=()):
    s=reader.inspect(); identities=[u.get('source_activation',{}).get('situated_identity',{}) for u in s['units']]
    members=[m for i in identities for m in i.get('members',[])]
    groups=[i['collective'] for i in identities if i.get('collective')]
    membership=[]
    for m in members:
        n=atom('part_of',subject=decode(m['reference']),object=decode(m['collective']))
        query=Form('past',(n,)) if m['past'] else n
        membership.append({'label':m['label'],'meaning':encode(query),'answer':reader.ask_meaning(query),'animal_compatibility':s['scene_base'].compatibility(decode(m['reference']),'animal')})
    return {'groups':groups,'members':members,'membership':membership,'units':[{'text':u['text'],'identity':identity,'graph':[a for a in u['alternatives'] if a['provider']=='native_graph']} for u,identity in zip(s['units'],identities)],'consensus':s['consensus']['units'],'entities':[{'reference':encode(k),'kind':v.kind,'label':v.label,'provisional':v.provisional} for k,v in s['scene_base'].entities.items()], 'answers':{q:reader.converse(q) for q in questions}, 'needs':reader.learning_needs()}


def main(out):
    cases=[('named_actions',['There are two children, and their names are Alice and Bob.','Alice opens a box.','Bob closes a box.'],['How many children are there?','Does Alice open a box?','Does Bob close a box?','Does Bob open a box?','Does Alice close a box?']),
           ('later_names',['There were two children.','Their names were Alice and Bob.'],['How many children were there?']),
           ('mismatch',['There are three children, and their names are Alice and Bob.'],['How many children are there?']),
           ('ambiguous_group',['There are two children.','There are two children.','Their names are Alice and Bob.'],['How many children are there?']),
           ('learning',['There were two norvels, and their names were Alice and Bob.'],['How many norvels were there?'])]
    rabbit=next(c for c in json.loads(Path(__file__).with_name('realistic91_manifest.json').read_text()) if c['id']=='rabbit')
    cases.append(('external_rabbit',rabbit['paragraphs'],[q['text'] for q in rabbit['questions']]))
    rows=[]
    for ident,texts,qs in cases:
        with Engine(diagnostics=False) as e:
            r=ContinuousMeaning(e,situated=True,incremental=True);append_work=[]
            for text in texts:
                s=r.append(text);append_work.append(s['work'])
            row={'id':ident,'append_work':append_work,'before':receipt(r,qs)}
            if ident=='learning':
                acquired=r.acquire([{'id':'authored:membership','text':'Norvels are animals.'}]);row['acquisition']=acquired;row['after']=receipt(r,qs)
                if acquired.get('categories'):
                    e.withdraw(acquired['categories'][0]['step']);row['withdrawn']=receipt(r,qs)
            row['durable_entities']=len(e.w.entities);row['durable_events']=len(e.w.events);rows.append(row)
            print(ident,len(row['before']['members']),{q:a['status'] for q,a in row['before']['answers'].items()},flush=True)
    Path(out).write_text(json.dumps(encode(rows),ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':main(sys.argv[1])
