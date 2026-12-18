"""Authored paired tests of reversibility and generalization to new source combinations."""
from run9 import *
from episodes9 import Experience
from dataclasses import asdict
from itertools import product
from collections import Counter
def prepare():
 trials=[]
 for kind,patient,negative,positive,base,finish in [('tested','lamp','tired','ready','red','green'),
     ('touched','box','sad','happy','yellow','blue'),('opened','case','cold','warm','white','black')]:
  worlds=[]
  for mirror in (False,True):
   docs=[]
   for j,person in enumerate(('Ivy','Lara','Anne','Ben','Luke','Eve')):
    feature=(negative,positive)[j%2]
    effect=(base,finish)[bool(j%2)!=mirror]
    docs.append([kind+str(j),f'{person} was {feature}. The {patient} was {base}. {person} {kind} the {patient}. The {patient} was {effect}.','local',j>=2])
   worlds.append(docs)
  for pair,rev,order,endpoint,option in product([('Mira','Nora'),('Omar','Theo')],range(2),range(2),range(2),range(2)):
   names=pair[::-1]if rev else pair
   states=[f'{names[0]} was {positive}.',f'{names[1]} was {negative}.']
   text=' '.join((states[::-1] if order else states)+[f'The {patient} was {base}.',f'Someone {kind} the {patient}.',f'The {patient} was {(base,finish)[endpoint]}.'])
   trials.append(dict(group=kind,training=worlds,text=text,q=f'Who {kind} the {patient}?',choices=pair[::-1]if option else pair,
                      expected=[names[1-endpoint],names[endpoint]]))
 return trials
def capture():
 check()
 inp=F/'scene-inputs.json';cases=read(inp);assert cases==json.loads(json.dumps(prepare()))
 output=[];tally={};pairs=Counter();journals={}
 for group in sorted({r['group']for r in cases}):
  case=next(r for r in cases if r['group']==group)
  journals[group]=[]
  for train in case['training']:
   r=Reader()
   accepted=[r.observe(*row)for row in train]
   journals[group].append((r,accepted))
 base=Reader(predictive=False)
 for i,row in enumerate(cases):
  stats=tally.setdefault(row['group'],Counter())
  m=Machine();m.retain(row['text']);prior=m.dump();q=row['q'];opts=row['choices']
  b=base.read(m,q,opts);rank=b.rank
  if rank<0:rank=int(np.argmax(m.view(0).choices(q,opts).scores))
  out=dict(id=i,n8=opts[rank],worlds=[])
  for r,accepted in journals[row['group']]:
   rep=r.experience.dump();z=r.read(m,q,opts)
   opened=r.read(m,q)
   assert rep==r.experience.dump()and m.dump()==prior
   out['worlds'].append(dict(reply=z.reply.a,route=z.metrics['route'],open=opened.reply.a,trace=z.metrics.get('world9'),decoded=accepted))
  if i%32==0:
   reader0=journals[row['group']][0][0]
   rep=reader0.experience.dump();z=reader0.read(m,q,opts)
   rr=Reader(experience=Experience.load(rep,asof=6))
   out['cuts']=[]
   for rec in range(1,m.clock+1):
    mm=Machine.load(prior);mm.withdraw(rec,'document')
    after=rr.read(mm,q,opts);before=rr.read(mm,q,opts,asof=m.clock)
    assert before==z
    out['cuts'].append(dict(removed=rec,route=after.metrics['route'],response=after.reply.a,restored=True))
   revoked=Experience.load(rep);revoked.withdraw(row['training'][0][0][0])
   after=Reader(experience=revoked).read(m,q,opts)
   restored=Reader(experience=Experience.load(revoked.dump(),asof=6)).read(m,q,opts)
   assert restored==z
   out.update(history_removed=after.metrics['route'],history_restored=True,untrained=base.read(m,q).reply.a)
  output.append(out)
 (F/'scene-results.json').write_text(json.dumps(output,default=str,indent=1))
 for row,out in zip(cases,output,strict=True):
  stats=tally[row['group']]
  stats['pairs']+=1
  a,b=out['worlds']
  stats['switched']+=a['reply']!=b['reply']
  for w,expected in zip(out['worlds'],row['expected'],strict=True):
   stats['n']+=1;stats['expert']+=w['route']=='predictive';stats['correct']+=w['reply']==expected
   stats['baseline']+=out['n8']==expected;stats['open']+=w['open'].casefold()==expected.casefold()
 print(tally)
 (F/'scene-summary.json').write_text(json.dumps(tally,indent=1))
if __name__=='__main__':
 if 'prepare' in sys.argv:(F/'scene-inputs.json').write_text(json.dumps(prepare(),indent=1))
 else:capture()
