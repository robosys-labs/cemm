from pathlib import Path
import sys,json,hashlib
from dataclasses import asdict
root,f=map(Path,sys.argv[1:])
sys.path.insert(0,str(root.resolve()))
from engine import Machine
from bilateral import Reader
from questions import ask
cases=[
('reference','Mira was a pilot. A train arrived. She repaired the radio.','Which pilot repaired the radio?','Mira',[1,3]),
('participant','Iris is an engineer. Iris opened the gate.','What did the engineer open?','the gate',[1,2]),
('pronoun and role','Sera was a biologist. She carried a telescope.','What did the biologist carry?','a telescope',[1,2]),
('state link','The gate was green. Mina locked the gate.','What color was the gate that Mina locked?','green',[1,2]),
('shared actor','Mira lived in Oslo. Mira painted the fence.','Where did the person who painted the fence live?','Oslo',[1,2]),
('passive role','Asha is a sculptor. The statue was made by Asha.','What did the sculptor make?','statue',[1,2]),
('classification','The wind surrounds the town of Rainford.','What town is surrounded by the wind?','Rainford',[1]),
('parallel events','The silver arrow moves between the gates, and the wooden arrow moves between the trees.','Which arrow moves between the gates?','silver arrow',[1]),
('apposition','Nia, a pilot, fixed the radio.','Which pilot fixed the radio?','Nia',[1]),
('implication','If the wire melts, the relay opens. If the relay opens, the motor stops. The wire melts.','Why did the motor stop?','the relay opens',[1,2,3]),
('quantity','The park holds 150 trees. The garden holds 37 trees.','How many trees does the park hold?','150',[1]),
('relation','Lumi is in Vale. A gong rang. Vale is in Taro.','Which place contains Lumi indirectly?','Taro',[1,3]),
('type','Dara is a pilot. Omar is a teacher. Dara repaired the radio.','Which pilot repaired the radio?','Dara',[1,3]),
('effect','The switch was open. If the switch closes, the lamp lights. If the lamp lights, the fan starts. The switch closes.','Does the fan start?','Yes',[2,3,4]),
('event','Nia opened the museum in 1982. A parade followed. Taro closed the museum in 2005.','Who closed the museum?','Taro',[3]),
('attribute','The kite was blue. The sail was red.','What color was the kite?','blue',[1]),
('history','The signal was green. A boat arrived. The signal turned red.','What color was the signal before it turned red?','green',[1,3]),
('cause','A storm damaged the bridge. The road closed because the bridge was unsafe.','Why did the road close?','the bridge was unsafe',[2]),
('alias','The puppy was named Milo. Milo chased a ball.','What did the puppy chase?','a ball',[1,2]),
('direction','Nora called Isha. Isha called Felix.','Who called Isha?','Nora',[1])]
out=[]
def trial(m,q,cut=None):
    b=m.dump();z=reader.read(m,q,asof=cut)
    assert b==m.dump()
    return dict(reply=z.reply.a,status=z.reply.status,metrics=z.metrics,digest=hashlib.sha256(json.dumps(asdict(z),sort_keys=True,default=str).encode()).hexdigest())
for name,text,q,expected,path in cases:
    reader=Reader();m=Machine();m.retain(text)
    ans=trial(m,q);at=m.clock;cuts=[]
    d=ask(m,q,0,audit=True).details or {}
    for i in range(1,m.clock+1):
        n=Machine.load(m.dump());n.withdraw(i,'document')
        cuts.append(dict(removed=i,now=trial(n,q),restored=trial(n,q,at)['digest']==ans['digest']))
    print(name,ans['reply'],ans['metrics']['route'],ans['metrics']['sites'],sum(x['restored'] for x in cuts),len(cuts))
    out.append(dict(name=name,text=text,q=q,expected=expected,analyst_sites=path,answer=ans,cuts=cuts,
        native=dict(raw=d.get('raw'),validation=d.get('validation'),candidates=d.get('candidates',[])[:4])))
(f/(root.name.lower()+'-cases.json')).write_text(json.dumps(out,indent=1,default=str))
