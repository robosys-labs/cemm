"""Paired attribution and source-level audits. Only run after predictions are closed."""
from pathlib import Path
import json,csv,sys
from collections import Counter
from check_panels import rows
from extra8 import panel
import numpy as np
d,f=map(Path,sys.argv[1:3])
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scoring import metric,norm
def read(path):return list(map(json.loads,(f/(path+'.jsonl')).read_bytes().splitlines()))
def write(name,obj):(f/(name+'.json')).write_text(json.dumps(obj,indent=1))
def pair(ids,left,right):
    left,right=map(lambda x:np.asarray(x,dtype=int),(left,right))
    z=np.stack([np.bincount(ids,weights=v) for v in [left,right,np.ones(len(left))]],axis=1)
    gen=np.random.default_rng(884)
    x,y,n=np.concatenate([z[gen.integers(len(z),size=(100,len(z)))].sum(1) for _ in range(100)]).T
    return dict(won=int((right>left).sum()),lost=int((left>right).sum()),delta=100*float(right.mean()-left.mean()),
        ci=np.percentile(100*(y-x)/n,[2.5,97.5]).tolist())
def extra():
    data=panel(f)
    ids=np.unique([z['text'] for z in data],return_inverse=True)[1]
    report={};all_hits={}
    for m in ['n2','n7','n8','mini']:
        a=read(m+'-extra')
        for x,y in zip(a,data,strict=True):
            assert x['id']==y['id'] and metric(x['answer'],y['refs'])==(x['exact'],x['f1'])
        hits=all_hits[m]=[int(x['exact']) for x in a]
        attempted=sum(x['status']=='guess' for x in a)
        report[m]=dict(n=len(a),passages=int(ids.max())+1,correct=sum(hits),accuracy=100*sum(hits)/len(a),wrong=attempted-sum(hits),
             held=len(a)-attempted,f1=100*float(np.mean([x['f1'] for x in a])))
        if m in ('n7','n8'):
            raw=[int(metric(x['meta'].get('neural') or '',r['refs'])[0]) for x,r in zip(a,data)]
            report[m]['proposal']=dict(exact=sum(raw),lost=sum(b and not c for b,c in zip(raw,hits)),gained=sum(c and not b for b,c in zip(raw,hits)))
    for m in report:report[m]['n8_vs']=pair(ids,all_hits[m],all_hits['n8'])
    write('extra',report);print(report)
def ledger():
    table=[];roles=[];seen=[];cases=[]
    totals=Counter();reasons={};states=Counter();flow=Counter()
    for k in ['sq','mc','race']:
        gold=rows(d,k)
        def by(m):return read(m+'-'+k)
        old=by('n7');first=by('first/n8');new=by('n8');only=by('off')
        target='exact' if k=='sq' else 'forced'
        for row,x,t,y,w in zip(gold,old,first,new,only,strict=True):
            assert row['id']==x['id']==y['id']==t['id']==w['id']
            p=x['meta']['projection'];q=y['meta']['projection']
            role=q.get('roles8',{});changed=y['meta'].get('resolution8',{})
            if role:
                totals['role attempts']+=1
                totals['roles '+role['outcome']]+=1
                if role['outcome']=='resolved':
                    totals['resolved ordinary correct']+=y['exact']
                    totals['resolved final meaning']+=y['meta']['route']=='meaning'
                    cases.append(dict(id=x['id'],question=row['q'],assessment=k,completion=role,answer=y['answer'],sites=y['meta']['sites'],
                         proof=y['meta'].get('meaning'),correct=y['exact'],previous=x['answer']))
            if p.get('failed7')=='missing role':
                outcome=role.get('outcome','no admissible request')
                states[outcome]+=1
                if role and role['attempts']:
                    sub=Counter(a.get('state') for a in role['attempts'])
                    missing=sorted({r for a in role['attempts'] for r in a.get('missing',[])})
                    detail=', '.join(missing) if missing else ', '.join(sorted(sub))
                else:detail='no decoded event'
                roles.append([k,x['id'],outcome,detail,int(x[target]),int(w[target]),int(y[target]),y['meta']['route']])
            if k!='sq':continue
            net=int(metric(x['meta'].get('neural') or '',row['refs'])[0])
            code=x['meta']['review']['decision']
            stage='lost' if net and not x['exact'] else 'recovered' if x['exact'] and not net else 'unchanged'
            for prefix,z in [('first',t),('final',y)]:
                if stage!='unchanged':
                    totals[prefix+' '+stage+' count']+=1
                    totals[prefix+' '+stage+' correct']+=z['exact']
                if z['exact']!=x['exact']:totals[prefix+(' gain' if z['exact'] else ' regression')]+=1
                if z['meta'].get('resolution8',{}).get('action')=='withhold':totals[prefix+' withhold']+=1
            if stage=='lost':
                cc=reasons.setdefault(code,Counter());cc['n']+=1;cc['correct']+=y['exact']
                cc['held']+=y['status']!='guess';cc['replaced']+=x['status']=='guess'
                flow[changed.get('result','prior decision')]+=1
            if stage!='unchanged' or x['exact']!=y['exact'] or t['exact']!=y['exact']:
                table.append([x['id'],stage,code,x['meta'].get('validation',''),x['status'],net,int(x['exact']),int(t['exact']),int(w['exact']),int(y['exact']),
                    changed.get('reach'),changed.get('result'),changed.get('action'),y['status'],y['meta']['route']])
    for name,header,data in [('lost-and-regained','ID Stage Original-check Original-validation N7-status Raw-correct N7-correct First-correct Roles-only-correct Final-correct Scope Decision Action Final-status Final-route',table),
                             ('role-ledger','Panel ID Resolution Missing-or-status N7 Roles-only N8 Route',roles)]:
        with (f/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as target:
            out=csv.writer(target);out.writerow(header.split());out.writerows(data)
    assert len(roles)==200
    write('completions',cases)
    print(totals,reasons,states,flow)
    write('attribution',dict(totals=totals,losses=reasons,original_roles=states,flow=flow))
    traces=[read(k+'-trace') for k in ['n7','first/n8','n8']]
    assert all(len(g)==217 for g in traces)
    for a,b,c in zip(*traces,strict=True):
        assert a['id']==b['id']==c['id'] and a['text_sha']==b['text_sha']==c['text_sha']
    for m in ['n7','first/n8','n8']:
        idx={x['id']:x for x in read(m+'-sq')}
        for x in read(m+'-trace'):
            y=idx[x['id']]
            assert (x['selected']['answer'],x['selected']['status'])==(y['answer'],y['status'])
            assert all(u['prior_restored'] for u in x['cuts'])
if __name__=='__main__':
    if 'extra' in sys.argv[3:]:extra()
    if 'ledger' in sys.argv[3:]:ledger()
