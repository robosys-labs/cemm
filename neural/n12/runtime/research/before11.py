import os,sys,hashlib,json,zipfile,shutil,collections
from pathlib import Path
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
from check_panels import rows,lock,digest
F=Path('trial11');P=Path('final10');D=Path('comprehension')
def read(p):return json.loads(Path(p).read_bytes())
def lines(p):
 with open(p)as f:
  for row in f:yield json.loads(row)
def frozen():
 assert digest(P/'lock.json')=='8469a46fc4beec763a0ac8b5fbd3f4a7564c734d4c5338111ce7f6e39e9aaae7'
 assert lock(Path('N10B'))==read(P/'lock.json')['reader']
 a=Path('../outputs/CEMM-Neural-N10-evidence.zip')
 assert digest(a)=='0727162263a7d3d7b9213560b67cc49ef9d586da065a6481b95052b499a44525'
 with zipfile.ZipFile(a)as z:
  for k in ['sq','mc','race','extra','high']:
   for model,base in [('n2','n8final'),('mini','n8final'),('n10','final10')]:
    p=f'{base}/{model}-{k}.jsonl'
    assert z.read(p)==Path(p).read_bytes()
  for name in ('after.jsonl','expected.json','book-questions.json','novel-measurements.json'):
   assert z.read('final10/'+name)==(P/name).read_bytes()
def archive(root):
 sys.path.insert(0,str(Path(root).resolve()))
 sys.argv=['trace8.py',root,'comprehension',str(F)]
 import trace8
 from alignment import key,qwords
 from dependency5 import lemma
 from neuro_features import static
 from grounded5 import Chart
 from english9 import steps
 from english10 import goal
 from engine import Machine
 from neuro_infer import content
 data=rows(D,'sq');old=list(lines(P/'n10-sq.jsonl'))
 before=root=='N10B';tag='before'if before else 'after'
 with (F/(tag+'.jsonl')).open('w')as out:
  for i in read(F/'expected.json'):
   j=int(i)-1
   x=trace8.run((data[j],'audit',old[j]))
   assert all(c['prior_restored']for c in x['cuts'])
   if before:assert x['selected']['answer']==old[j]['answer']
   print(json.dumps(x,default=str),file=out)
 tests=read(F/'controls.json');report=[]
 for text,q,goal0 in tests:
  m=Machine();m.retain(text);base=m.dump()
  c=Chart([(e['id'],e['raw'])for e in m._log])
  z=trace8.reader.read(m,q)
  assert base==m.dump()
  d=dict(text=text,question=q,expected=goal0,request=str(goal(q).need),answer=z.reply.a,meta=z.metrics,
    rows=[c0.audit()for c0 in c.clauses.values()],facts=[dict(f.literal.atom.args)for f in c.facts],
    steps=[[x.site,x.occurrence,x.operator,x.role,x.identity]for c0 in c.clauses.values()for i,x in steps(c0)],cuts=[])
  for i in range(1,m.clock+1):
   mm=Machine.load(base);mm.withdraw(i,'document')
   after=trace8.reader.read(mm,q);prior=trace8.reader.read(mm,q,asof=m.clock)
   assert prior==z
   d['cuts'].append(dict(site=i,answer=after.reply.a,status=after.reply.status,restored=True))
  report.append(d)
 (F/(tag+'-controls.json')).write_text(json.dumps(report,default=str,indent=1))
 if not before:return
 terms=collections.Counter(w for k in ('sq','mc','race')for row in rows(D,k)for w in qwords(row['q'])if w.isalpha())
 d=collections.defaultdict(list);h=collections.defaultdict(set)
 for word in sorted(terms):
  d[key(word)].append(word);h[static(word)[1]].add(key(word))
 words=['case','cases','cas','Jane','Jan','Grace','race','rice','nice','James','News','Paris','plans','plan','plane','us','use','used','based','basis','bases','admitted','dress','dresses','processes','process','united','replaced']
 detail=[(w,key(w.lower()),lemma(w.lower()),lemma(key(w.lower())),static(w)[1])for w in words]
 a=dict(types=len(terms),tokens=sum(terms.values()),stem_changed=sum(key(w)!=w for w in terms),nonidempotent=sum(lemma(key(w))!=lemma(w)for w in terms),
  final_e=sum(w.endswith('e')and key(w)==w[:-1]for w in terms),multiform=sum(len(z)>1 for z in d.values()),distinct_hash_collisions=sum(len(z)>1 for z in h.values()),examples=detail,groups={k:v for k,v in d.items()if len(v)>1})
 (F/'normalization.json').write_text(json.dumps(a,indent=1))
 print({k:v for k,v in a.items()if k not in ('examples','groups')})
if __name__=='__main__':
 frozen()
 if sys.argv[-1]=='after':archive('N11')
 else:
  shutil.copyfile(P/'expected.json',F/'expected.json')
  (F/'controls.json').write_text(json.dumps([['Jane opened the case. Jan closed the case.','Who opened the case?','Keep Jane distinct from Jan and bind the case as patient.'],['Grace moved to Paris. Grace then moved to Rome.','Where is Grace now?','Retrieve Rome as latest location.'],['The pilot repaired the plane. The analyst revised the plan.','What did the pilot repair?','Separate plane from plan.'],['Lena did not test the case. Maya tested the case.','Who tested the case?','Positive actor only.'],['Noah packed the vase. Eli delivered the parcel.','Who delivered the vase?','No actor satisfies both requested arguments.']]))
  archive('N10B')
