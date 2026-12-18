"""Decompose losses. Raw refers to the recorded top neural span prior to arbitration."""
from run11 import *
from collections import Counter
import csv
check()
def flow():
 output={}
 for k in panels:
  stats=Counter();frames=Counter();miss=Counter();details=Counter();reasons=Counter();groups=Counter()
  with (F/'pairs.csv').open()as f:
   rows=[r for r in csv.DictReader(f)if r['panel']==k]
  for r,z in zip(rows,load(F/f'n11-{k}.jsonl'),strict=True):
   t=z['meta'];turn=t.get('n10',{});fr=turn.get('frame11',{});state=fr.get('state','bypassed')
   frames[state]+=1;hit=int(r['n11']);old=int(r['n10']);mini=int(r['mini'])
   stats['wins']+=hit>old;stats['losses']+=hit<old
   if 'masked'in z:stats['masked_changes']+=hit!=int(r['masked'])
   if t['path']in ('frame11','history11'):
    stats['direct']+=1;stats['direct_correct']+=hit;stats['direct_net']+=hit-old
   if not hit and mini:groups[state]+=1
   if k not in ('sq','extra'):continue
   raw=int(r['raw']in ('1','True'));raw0=int(r['old_raw']in ('1','True'))
   stats['old_raw']+=raw0;stats['raw']+=raw;stats['raw_changed_correctness']+=raw!=raw0
   if raw0 and not old:
    stats['previous_losses']+=1;stats['recovered']+=hit
   if raw and not hit:
    miss[state]+=1;reasons[r['reason']or r['path']]+=1
    if fr.get('open'):details['unplaced_modifiers']+=1
    if turn and turn['branches'][0].get('live'):details['located']+=1
   if not raw and hit:stats['saved']+=1
   if not hit and mini:stats['mini_only_raw_already_correct']+=raw
  output[k]=dict(stats=stats,frames=frames,lost=miss,details=details,reasons=reasons,miniOnly=groups)
 (F/'flow.json').write_text(json.dumps(output,indent=1))
 print(output['sq'])
if __name__=='__main__':flow()
