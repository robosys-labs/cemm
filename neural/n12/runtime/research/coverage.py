"""Post-freeze tracing. Count contracts on questions and retained records separately."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from collections import Counter
from check_panels import rows
from engine import Machine
from bilateral import time_filter
from meaning_bridge import request,solve,frame,qwords,NEG,MODAL,_MASK,_PRONOUN
from reading import live
from frames import role_goal
d,f=map(Path,sys.argv[1:3])
out={}
for k in ['sq','mc','race']:
    data=rows(d,k)
    count=Counter();ids=[]
    for r in data:
        w=qwords(r['q'])
        count['total']+=1
        if not w or w[0] not in ('why','who','where') or time_filter(r['q']):continue
        count['question_prefix']+=1
        count['prefix_'+w[0]]+=1
        req=request(w)
        if not req:continue
        count['request']+=1;count['mode_'+req[0]]+=1
        m=Machine();m.retain(r['text']);v=m.view(0)
        _,lex=role_goal(v,w,'local')
        ev=next(iter(live(v,'local').values()))
        ops=[]
        for e in ev:
            raw=e['raw'].strip().rstrip('.!?')
            words=qwords(raw)
            if not words or len(words)>22:continue
            if set(words)&(_MASK|NEG|MODAL|_PRONOUN|{'and','but','because','earlier','later','before','after','yesterday'}) or any(c in raw for c in '“”";'):continue
            match=frame(words,lex)
            if match and all(len(t.split())<=4 for t in match[1].values()):ops.append(match)
        proof=solve(m,w,0,None,None,'local')
        if ops:count['any_candidate_event']+=1
        if proof:count['decision']+=1
        if proof and proof[0]:count['proven']+=1
        ids.append(dict(id=r['id'],mode=req[0],ops=[o[0] for o in ops],proved=bool(proof and proof[0])))
    print(k,count)
    out[k]=dict(summary=count,cases=ids)
(f/'coverage.json').write_text(json.dumps(out,indent=2))
