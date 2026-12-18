"""Authored controls, source captured before N4 development."""
from pathlib import Path
import sys,json,hashlib
from dataclasses import asdict
base,f=map(Path,sys.argv[1:])
sys.path.insert(0,str(base.resolve()))
from engine import Machine
from bilateral import Reader
from questions import ask
cases=[
("Amara needed a compass. She went to the harbor to get a compass. A radio played.","Why did Amara go to the harbor?",["To play the radio","To get a compass","To fix the boat","To sell the radio"],1,[1,2]),
("Jules owned a map. He handed the map to Mara. A drum sounded. Mara gave the map to Bex.","Why could Mara give the map to Bex?",None,"He handed the map to Mara",[1,2,4]),
("Tomi is an artist. The mural was painted by Tomi.","Which artist painted the mural?",None,"Tomi",[1,2]),
("Tomi is an artist. A lamp flickered.","Which artist painted the mural?",None,None,[1]),
("Kira wanted to buy a lantern. Kira left her money at home. Kira reached the market. Later Kira returned with the money. The stall had closed.","Why couldn't Kira buy the lantern at first?",["She had no savings","She left her money at home","The market was closed","She had lost the lantern"],1,[1,2,3]),
("Lea was in the garden. She walked to the library. The clock struck twelve. She went to the station.","Where is Lea now?",None,'station',[1,2,4])]
def probe(m,at=None):
    pre=m.dump();z=r.read(m,q,choices=opts,asof=at);assert pre==m.dump()
    h=hashlib.sha256(json.dumps(asdict(z),sort_keys=True,default=str).encode()).hexdigest()
    return dict(answer=z.reply.a,status=z.reply.status,rank=z.rank,audit=z.metrics,hash=h)
out=[]
for text,q,opts,expected,required in cases:
    r=Reader();m=Machine();m.retain(text);clock=m.clock
    z=probe(m);old=ask(m,q,0,choices=opts,audit=True)
    cuts=[]
    for i in range(1,clock+1):
        n=Machine.load(m.dump());n.withdraw(i,'document')
        t=probe(n);t['site']=i;t['replay']=probe(n,clock)['hash']==z['hash']
        cuts.append(t)
    d=old.details or {}
    print(q,repr(z['answer']),z['rank'],z['audit']['sites'],z['audit']['route'],sum(t['replay'] for t in cuts),'/',len(cuts))
    out.append(dict(source=text,question=q,options=opts,analyst_expected=expected,analyst_support=required,recorded=z,cuts=cuts,
        native=dict(raw=d.get('raw'),proposals=d.get('candidates',[])[:4],validation=d.get('validation'))))
(f/(base.name.lower()+'-cases.json')).write_text(json.dumps(out,default=str,indent=2))
