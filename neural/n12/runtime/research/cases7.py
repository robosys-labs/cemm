"""Author diagnostics, independent of the frozen panel scores."""
import json,sys
from pathlib import Path
root,f=map(Path,sys.argv[1:3])
sys.path.insert(0,str(root.resolve()))
from engine import Machine
from bilateral import Reader
from scoring import norm
from dataclasses import asdict
t='Mara carried a lantern. She placed it on the desk.'
q='What did Mara place on the desk?'
cases=[
('two mentions',t,q,'a lantern',[1,2]),
('destination',t,'Where did Mara place the lantern?','desk',[1,2]),
('category as anchor','Mara is a pilot. '+t,q.replace('Mara','the pilot'),'a lantern',[1,2,3]),
('category as answer','Mara was a pilot. She carried a lantern. She placed it on the desk.','Which pilot placed the lantern on the desk?','Mara',[1,2,3]),
('plural subject','The workers opened a gate. They painted it.','What did the workers paint?','a gate',[1,2]),
('passive','Ira carried a box. It was painted by Lena.','What did Lena paint?','a box',[1,2]),
('named second agent','Ava opened a parcel. Ben took it.','What did Ben take?','a parcel',[1,2]),
('actor','Ben repaired a radio. He sold it in London.','Who sold the radio in London?','Ben',[1,2]),
('changed item',t.replace('lantern','parcel'),q,'a parcel',[1,2]),
('plural patient','Nora found the keys. She hid them.','What did Nora hide?','keys',[1,2]),
('destination moved',t.replace('desk','table'),'Where did Mara place the lantern?','table',[1,2]),
('incomplete',t.split('. ')[1],q,None,[]),
('competing items','Mara carried a vase. '+t,q,None,[]),
('competing names','Ben looked at Tara. '+t,q,None,[]),
('denied antecedent','Mara did not carry a lantern. She placed it on the desk.',q,None,[]),
('denied event',t.replace('placed','did not place'),q,None,[]),
('conditional','If Mara carried a lantern, she smiled. She placed it on the desk.',q,None,[]),
('wrong actor',t,q.replace('Mara','Sam'),None,[]),
('wrong destination',t,q.replace('desk','shelf'),None,[]),
('wrong direction',t,q.replace('on the','in the'),None,[])]
reader=Reader()
def trial(m,q,cut=None):
    b=m.dump()
    z=reader.read(m,q,asof=cut)
    assert b==m.dump()
    return asdict(z)
out=[]
for name,txt,prompt,y,sites in cases:
    m=Machine();m.retain(txt)
    a=trial(m,prompt)
    correct=(a['reply']['status']=='guess' and norm(a['reply']['a'])==norm(y)) if y else a['reply']['status']!='guess'
    supported=bool(y and correct and a['metrics']['route']=='meaning' and a['metrics']['sites']==sites)
    cuts=[]
    for k in sites:
        n=Machine.load(m.dump());n.withdraw(k,'document')
        b=trial(n,prompt)
        cuts.append(dict(removed=k,answer=b['reply']['a'],status=b['reply']['status'],route=b['metrics']['route'],
            restored=trial(n,prompt,m.clock)==a,proof_lost=b['metrics']['route']!='meaning' or norm(b['reply']['a'])!=norm(y)))
    out.append(dict(name=name,text=txt,q=prompt,expected=y,sites=sites,correct=correct,supported=supported,before=a,cuts=cuts))
    print(name,correct,supported,a['reply']['a'],[x['removed'] for x in cuts if not x['proof_lost']])
(f/(root.name.lower()+'-diagnostics.json')).write_text(json.dumps(out,default=str,indent=1))
print(sum(x['correct'] for x in out),sum(x['supported'] for x in out))
