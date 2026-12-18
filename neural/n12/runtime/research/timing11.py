from run11 import *
import statistics as st,subprocess
check()
names={'n2':'N2','n10':'N10B','n11':'N11','mini_onnx':'comprehension'}
order=[['n2','n10','n11','mini_onnx'],['n11','n2','n10'],['n10','n11','n2']]
summary={m:[]for m in names};keys=None
for i,seq in enumerate(order):
 dest=F/f'round{i+1}';dest.mkdir(exist_ok=True)
 for m in seq:
  print(time.strftime('%H:%M:%S'),m,i,flush=True)
  path=dest/(m+'-timing.jsonl')
  if not path.exists() or len(load(path))!=120 or not (dest/(m+'-speed.json')).exists():
   with (dest/(m+'.log')).open('w')as out:
    subprocess.run([sys.executable,'-B',str(R/'research/speed.py'),m,names[m],str(D),str(dest),'40'],stdout=out,stderr=subprocess.STDOUT,check=True)
  records=load(path)
  ids=[(x['panel'],x['id'])for x in records]
  if keys is None:keys=ids
  assert keys==ids and len(set(keys))==120
  for panel in panels[:3]:
   base=F if m=='n11' else P if m=='n10' else B
   ref={x['id']:x for x in load(base/(m.split('_')[0]+'-'+panel+'.jsonl'))}
   for a in records:
    if a['panel']!=panel:continue
    x=ref[a['id']]
    assert a['correct']==x['exact'if panel=='sq'else 'forced'],(m,a)
    assert (a['output']==x['answer']if panel=='sq'else a['rank']==x['rank']),(m,a)
  t=sorted(x['ms'] for x in records);sec=sum(t)/1000
  z=dict(qps=120/sec,correct_per_sec=sum(x['correct']for x in records)/sec,peak=max(x['peak'] for x in records),median=st.median(t),p95=t[113],cpu=st.mean(x['cpu_ms']for x in records))
  summary[m].append(z)
  print(z,flush=True)
(F/'speed.json').write_text(json.dumps({'trials':summary,'median':{m:{k:st.median(x[k]for x in rows)for k in rows[0]}for m,rows in summary.items()}},indent=1))


