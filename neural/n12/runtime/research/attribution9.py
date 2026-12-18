from run9 import *
from collections import Counter,defaultdict
check()
stats=defaultdict(Counter)
for k in panels[:3]:
 data=dataset(k)
 for r,a,b,c in zip(data,load(B/f'n8-{k}.jsonl'),load(F/f'n9-{k}.jsonl'),load(B/f'mini-{k}.jsonl'),strict=True):
  info=b['meta'];d=info.get('n9');v=d['result'] if d else {}
  f='exact'if k=='sq'else 'forced'
  old,new=a[f],b[f];change='gain'if new>old else 'loss'if new<old else 'both'if new else 'neither'
  if d and v['action']!='retain':
   pred=d['proposed']
   stats[v['validation']][change]+=1
   stats['predicate_fit.'+str(pred['predicate_fit'])][change]+=1
   stats['role_fit.'+str(pred['role_fit'])][change]+=1
   stats['role.'+str(pred['role'])][change]+=1
   stats['temporal.'+str('previous'in pred['branch']or 'future'in pred['branch'])][change]+=1
  if k!='sq':continue
  neural=metric(info.get('neural')or '',r['refs'])[0]
  if neural and not new:
   stats['rejected'][info.get('path')]+=1
   stats['rejected.old'][str(old)]+=1
   stats['rejected.action'][v.get('action','skip')]+=1
  if not old and c[f]:
   stats['miniOnly'][v.get('action','skip')]+=1
   stats['miniOutcome'][change]+=1
  if not old:
   stats['before_wrong'][v.get('action','skip')]+=1
  if not old and neural:
   stats['rejectedN8'][v.get('action','skip')]+=1
  if d and v['action']=='bind':
   stats['where'][str(d['base']['site']==d['proposed']['site'])]+=1
(F/'attribution.json').write_text(json.dumps(stats,indent=1))
print(dict(stats))
