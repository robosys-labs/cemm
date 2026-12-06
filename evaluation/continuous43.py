"""Compare the same native proof obligations on M42 and M43; authored development cases."""
import json,sys
from pathlib import Path
from cemm_grounded import Engine,atom,Gap
from cemm_grounded.external_learning import description_claim
from cemm_grounded.model import decode
CASES=[('inline','printer','My printer is offline.','Restart your printer, then check it.','Restart your printer, then check it.',None),('split','printer','My printer is offline.','Restart your printer. Then check it.','Restart your printer, then check it.',None),('paragraph','printer','My printer is offline.','Restart your printer.\n\nThen check your printer.','Restart your printer, then check it.',None),('three_steps','printer','My printer is offline.','Restart your printer. Then check it. Then restart it.','Restart your printer, then check it, then restart it.',None),('nested_condition','printer','My printer is offline.','Restart your printer. Then if it is offline, check it.','Restart your printer, then if it is offline, check it.',None),('unknown_action','computer','My computer is offline.','Reboot your computer. Then check it.','Restart your computer, then check it.','To reboot means to restart a computer.'),('unknown_kind','printer','My printer is offline.','Restart your printer. Then check your zindle.','Restart your printer, then check your zindle.','A zindle is a device.'),('function','modem','I have a modem.','A modem is a device. It is used to connect a computer to a network.',None,None)]
rows=[]
for name,topic,utterance,source,canonical,definition in CASES:
    with Engine(chronological=True) as e:
        e.read(utterance,speaker='customer',addressee='helper');docs=[{'id':'manual','text':source}]
        if definition:docs.append({'id':'dictionary','text':definition})
        r=e.acquire_support(docs,topics=[topic]);proof=None;matched=False
        try:
            if canonical is None:
                gold=description_claim(e.w,'A modem is a device used to connect a computer to a network.')
                def function(n):
                    if getattr(n,'predicate',None)=='function':return n
                    for x in (*getattr(n,'args',()),*(v for _,v in getattr(n,'roles',()))):
                        found=function(x)
                        if found:return found
                gold=function(gold)
            else:gold=description_claim(e.w,canonical)
            matched=bool(gold is not None and len(r['descriptions'])==1 and decode(r['descriptions'][0]['meaning'])==gold)
            if matched:
                proof=e.ask_meaning(gold)
                if canonical is None:
                    from cemm_grounded import Ref
                    category=e.ask_meaning(atom('isa',subject=Ref('modem','kind'),kind=Ref('device','kind')))
                    matched=category['status']=='supported' and e.verify(category)
        except Gap:pass
        passed=bool(matched and proof and proof['status']=='supported' and e.verify(proof) and not e.w.events)
        rows.append({'case':name,'source':source,'passed':passed,'exact_graph':matched,'proof':proof,'receipt':r,'events':len(e.w.events)})
with Engine() as e:
    e.read('Alex is an entity. Sam is an entity. Target is a door. The entity opens the Target.')
    refs={v.display:r for r,v in e.w.entities.items()};q=atom('open',subject=refs['Sam'],object=refs['Target']);foil=atom('open',subject=refs['Alex'],object=refs['Target']);before=e.ask_meaning(q);e.read('Alex is a door. Sam is a person.');after=e.ask_meaning(q);f=e.ask_meaning(foil);historical=e.ask_meaning(q,at=4)
    rows.append({'case':'retrospective_reference','passed':before['status']!='supported' and after['status']=='supported' and after['complete'] and e.verify(after) and f['status']!='supported' and historical['status']!='supported' and not e.w.events and not e.w.history,'before':before,'after':after,'foil':f,'historical':historical,'events':len(e.w.events)})
result={'profile':Engine.PROFILE,'passed':sum(x['passed'] for x in rows),'total':len(rows),'cases':rows}
Path(sys.argv[1]).write_text(json.dumps(result,indent=2,ensure_ascii=False));print(result['profile'],result['passed'],result['total'],[(r['case'],r['passed']) for r in rows])
