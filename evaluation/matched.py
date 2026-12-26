"""Match open readers by passage and question, then diagnose the native path.

From the candidate root run python3 -B evaluation/matched.py baseline, followed
by python3 -B evaluation/matched.py candidate. Raw external panels are supplied
by the original U5 release, alongside the original alternate and RC3 packages.
Prediction workers receive no answer choices, references or score records.
"""
from __future__ import annotations
import argparse, collections, gzip, hashlib, json, os, signal, subprocess, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean

HERE=Path(__file__).resolve()
ROOT=HERE.parents[1]
MODES=('alt','lesson','u5','rc3','candidate')
AUDIT_LOCK='8a6f27395e415097ee5c96d8df8b0018f516b6a1ae7ff82ec753daaf1f40eaa5'
U5_LOCK='6e44c0c4cea2834acbd15609d3bc563b7a825d9765de17f9dbf749fe1faa1f88'
def encode(x):
    return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def digest(x):
    return hashlib.sha256(x).hexdigest()
def read(p):
    return json.loads(p.read_bytes())
def lines(p):
    with p.open() as f:yield from map(json.loads,f)
def save(p,obj):
    p.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n')
def identity(path,mode):
    modules=['cemm_core'] if mode in ('alt','lesson') else ['U5','u5lab'] if mode=='u5' else ['cemm_sapiens','cemm_core']
    files={str(p.relative_to(path)):digest(p.read_bytes()) for module in modules
        for p in (path/module).rglob('*') if p.suffix=='.py' or (p.parent.name=='nucleus' and p.suffix in ('.json','.npz'))}
    if not files:raise ValueError('empty model tree '+str(path))
    return digest(encode(files).encode())

def source(args):
    b=args.bundle
    records={x['id']:x for x in lines(b/'lab/test.jsonl')}
    assert len(records)==3575
    archive=read(args.alt/'squad_external_transfer_110_text_only.json')
    ids=[x['id'] for x in archive['items']]
    assert digest(json.dumps(ids).encode())==AUDIT_LOCK
    subset={x['source_id']:x for p in ('expanded','test') for x in lines(b/f'lab/{p}.jsonl') if x['source_id'] in ids}
    for x in archive['items']:
        sid=x['id']
        row=subset[sid]
        assert row['q']==x['question']
        records[sid]={**row,'panel':'audit','title':x['title'],'paragraph_id':x['paragraph_id']}
    assert len(records)==3607
    return records

def prepare(records,only_audit):
    by_text={}
    for key,x in records.items():
        audit=x.get('panel')=='audit'
        if only_audit and not audit:continue
        pg=x.get('paragraph_id','')
        d=by_text.setdefault((pg,x['text']),dict(text=x['text'],pg=pg,questions=[]))
        d['questions'].append((key,x['q']))
    return list(by_text.values())

def init(mode,reader):
    global Reader,mode_,u5
    mode_=mode
    def timeout(*args):raise TimeoutError('passage time budget exceeded')
    signal.signal(signal.SIGALRM,timeout)
    sys.path.insert(0,str(reader))
    if mode in ('alt','lesson'):
        from cemm_core import Sapiens as Reader
    elif mode=='u5':
        sys.path.insert(0,str(reader/'u5lab'))
        from run import run as u5
    else:
        from cemm_sapiens import Sapiens as Reader

def run_passage(d):
    text=d['text']
    result=[]
    signal.alarm(45)
    try:
        if mode_!='u5':
            m=Reader()
            if mode_=='lesson':
                m.teach_association('pumpkin','Halloween',source='external-curriculum:pumpkin:Halloween')
            if d['pg'] and mode_ in ('alt','lesson'):m.read(text,source='squad:'+d['pg'])
            else:m.read(text)
        for key,q in d['questions']:
            try:
                if mode_=='u5':
                    a=u5((text,q))
                    v=a['validation']
                    trace=dict(answer=a['answer'] or None,status=a['status'],route=a['route'],mode=v['mode'],
                               supports=a['candidates'][0].get('support',[]) if a['candidates'] else [],
                               pool=a.get('validation',{}).get('proposed',0))
                elif mode_ in ('alt','lesson'):
                    a=m.ask(q)
                    trace=dict(answer=a.value,status=a.status,probability=a.probability,
                               query_predicate=a.query.predicate if a.query else None,
                               query_constraints=list(a.query.constraints) if a.query else [],
                               query_requested_role=a.query.requested_role if a.query else None,
                               evidence_count=len(a.evidence),missing=list(a.missing),
                               plans=int(bool(a.query and (a.query.predicate or a.query.constraints))),
                               alternatives=len(a.alternatives),claims=len(m.graph.propositions))
                else:trace=native(m,q)
                encode(trace)
                result.append(dict(id=key,**trace))
            except TimeoutError:raise
            except Exception as e:
                result.append(dict(id=key,status='error',answer=None,error=f'ask {e!r}'))
    except Exception as e:
        for key,q in d['questions'][len(result):]:
            result.append(dict(id=key,status='error',answer=None,error=f'read {e!r}'))
    finally:signal.alarm(0)
    return result

def work(args):
    mode=args.mode
    reader=args.reader.resolve()
    pre=identity(reader,mode)
    target=args.out/(mode+'.jsonl')
    with ProcessPoolExecutor(args.jobs,initializer=init,initargs=(mode,reader)) as pool,target.open('w') as f:
        for batch in pool.map(run_passage,lines(args.inputs)):
            for item in batch:print(encode(item),file=f)
    assert pre==identity(reader,mode)
    save(args.out/(mode+'.seal.json'),dict(reader=pre,prompts=digest(args.inputs.read_bytes()),predictions=digest(target.read_bytes()),
         python=sys.version.split()[0],protocol='open',items=sum(1 for _ in lines(target))))

def freeze(args,records,mode):
    model={'u5':args.bundle,'alt':args.alt,'lesson':args.alt,'rc3':args.rc3,'candidate':args.candidate}[mode]
    docs=prepare(records,mode in ('lesson','u5'))
    with tempfile.TemporaryDirectory() as tmp:
        src=Path(tmp)/'prompts'
        src.write_text(''.join(encode(r)+'\n' for r in docs))
        subprocess.run([sys.executable,'-B',str(HERE),'worker','--reader',str(model),'--mode',mode,
            '--inputs',str(src),'--out',str(args.out),'--jobs',str(args.jobs)],
            env={**os.environ,'PYTHONHASHSEED':'23','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'},check=True)
        print(mode,read(args.out/(mode+'.seal.json')),flush=True)
def native(m,q):
    # Record the public outcome first. All counterfactual probes below are read-only.
    d=m.decide(q)
    tr=dict(answer=d.value,status=d.status,proof=getattr(d,'proof_hash',''),
            evidence=getattr(d,'evidence',()),program=d.program,missing=d.missing,
            alternatives=d.alternatives,observed_programs=len(d.program))
    if hasattr(d,'route'):tr.update(route=d.route)
    try:
        v=m.current
        tr.update(claims=len(v.claims),sentences=len(v.records),events=len(v.k.events),
            states=len(v.k.states),quantities=len(v.k.quantities),partials=len(v.k.partials),
            rejected=dict(collections.Counter(reason for _,reason in v.blocked)),
            verified=m.verify(q,d) if d.value is not None and d.status in ('supported','contradicted') else None)
        tr['vocab']=sorted({v.display(x) for x in v.labels if isinstance(v.display(x),str)})
        tr['predicates']=sorted({r.op for r in v.claims})
        from cemm_sapiens.questions import Compiler
        from cemm_sapiens.logic import _rows
        compiler=Compiler(v)
        requests=tuple(compiler.compile(q))
        tr.update(unknown=sorted(compiler.unknown),plans=len(requests))
        def explain(plan):
            cons=plan.constraints
            phase={c[1] for c in cons if c[0]=='phase'}
            signed={c[1][1] for c in cons if c[0]=='not' and c[1][0] in ('event','frame')}
            # A nonempty atomic domain is necessary but insufficient for the join.
            counts=[sum(1 for _ in _rows(v.k,c,phase,signed)) if c[0]!='compute' else None for c in cons]
            vacant=[c for c,count in zip(cons,counts) if count==0]
            if not vacant:status='incompatible_join_or_projection'
            elif any(c[0] in ('event','frame','phase') for c in vacant):status='absent_event_or_phase'
            elif any(c[0] in ('state','historical_state') for c in vacant):status='absent_state_binding'
            elif any(c[0] in ('quantity','historical_quantity') for c in vacant):status='absent_quantity'
            elif any(c[0] in ('role','frame_role') and c[-1]!='?answer' for c in vacant):status='absent_anchor_role'
            elif any(c[0] in ('role','frame_role') for c in vacant):status='absent_requested_role'
            else:status='other_absent_atom'
            anchors={x:v.display(x) for c in cons for x in c[1:] if isinstance(x,str) and x in v.labels}
            return dict(goals=cons,select=plan.select,aggregate=plan.aggregation,counts=counts,
                        gaps=len(vacant),stage=status,anchors=anchors)
        checks=[explain(r.plan) for r in requests]
        best=min(checks,key=lambda x:x['gaps']) if checks else None
        tr['best_attempt']=best
        if d.value is not None:stage='answered'
        elif d.status in ('disputed','unresolved','incomplete'):stage='policy_'+d.status
        elif not v.claims:stage='no_claims'
        elif not requests and compiler.unknown:stage='unbound_description'
        elif not requests:stage='no_construction'
        elif 'ordinal out of range' in d.missing:stage='ordinal_unavailable'
        else:stage=best['stage']
        tr['stage']=stage
        if hasattr(d,'route') and hasattr(m,'diagnose') and d.route in ('deferred','construction','alignment'):
            paths=m.diagnose(q)['paths']
            traced=paths.get(d.route,[])
            tr['executed_route']=d.route
            tr['alternative_programs']=len(traced)
            if traced:
                best=min(traced,key=lambda x:(not x['joint'],len(x['empty'])))
                tr['executed_attempt']=best
                if d.value is None and d.status=='unknown':tr['stage']=best['stage'].replace(' ','_')

    except Exception as e:
        tr.update(instrumentation_error=repr(e),stage='unclassified')
    return tr


def actual(x):
    if isinstance(x,bool):return 'yes' if x else 'no'
    return '' if x is None else str(x)

def verify_alt(args,mode,records,preds):
    src=args.alt/('squad_external_transfer_110_'+('text_only' if mode=='alt' else 'taught')+'.json')
    archived=read(src)
    payload=[]
    mismatches=[]
    for row in archived['items']:
        k=row['id']
        p=preds[k]
        rebuilt=dict(id=k,question=records[k]['q'],title=records[k]['title'],paragraph_id=records[k]['paragraph_id'],
             prediction=p['answer'],status=p['status'],**{name:p[name] for name in (
             'probability','query_predicate','query_constraints','query_requested_role','evidence_count','missing')})
        payload.append(rebuilt)
        if set(row['gold'])!=set(records[k]['refs']):mismatches.append(k)
    commitment=digest(json.dumps(payload,sort_keys=True).encode())
    return dict(recovered=commitment,archived=archived['prediction_commitment_before_gold'],
        identical=commitment==archived['prediction_commitment_before_gold'],reference_set_mismatch=mismatches)

def score(args,records):
    o=args.out
    preds={}
    checks={}
    sys.path.insert(0,str(args.bundle.resolve()/'U5'))
    from scoring import metric,norm
    audit=set(k for k,v in records.items() if v.get('panel')=='audit')
    overlap={records[k]['text'] for k in audit}
    expected={True:audit,False:set(records)}
    for mode in MODES:
        path=o/(mode+'.jsonl')
        if mode=='candidate' and (not path.exists() or args.phase=='baseline'):continue
        seal=read(o/(mode+'.seal.json'))
        limited=mode in ('u5','lesson')
        inputs=''.join(encode(p)+'\n' for p in prepare(records,limited)).encode()
        assert digest(inputs)==seal['prompts'] and digest(path.read_bytes())==seal['predictions']
        table={r['id']:r for r in lines(path)}
        assert set(table)==expected[limited] and len(table)==seal['items']
        preds[mode]=table
        if mode in ('alt','lesson'):checks[mode]=verify_alt(args,mode,records,table)
    u5file=args.bundle/'u5lab/test.predictions.gz'
    u5native=digest(u5file.read_bytes())
    assert u5native==U5_LOCK
    with gzip.open(u5file,'rt') as archive:
        for row in map(json.loads,archive):
            k=row['id']
            if k not in records:continue
            assert k not in preds['u5']
            preds['u5'][k]=dict(answer=row['answer'] or None,status=row['status'],route=row['route'],
                   mode=row['validation']['mode'],supports=row['candidates'][0].get('support',[]) if row['candidates'] else [])
    assert set(preds['u5'])==set(records)
    subsets=collections.defaultdict(list)
    summary={}
    compact={}
    for k,record in records.items():
        panel='audit' if k in audit else record['split']
        compact[k]=c=dict(id=k,panel=panel,source_id=record['source_id'],doc=digest(record['text'].encode())[:16])
        subsets[panel].append(k)
        if panel=='mc_test':subsets['mc_'+record['kind']].append(k)
        if panel=='audit':subsets['audit_'+record['split']].append(k)
        if panel=='squad_test' and record['text'] not in overlap:subsets['squad_unreviewed_paragraphs'].append(k)
        if panel=='squad_test' and record['source_id'] not in audit:subsets['squad_outside_audit_ids'].append(k)
        refs=record['refs']
        gold={norm(r) for r in refs if norm(r)}
        c['extractable']=any(' '+g+' ' in ' '+norm(record['text'])+' ' for g in gold)
        for mode,table in preds.items():
            if k not in table:continue
            row=table[k]
            a=row['answer']
            hit,f1=metric(actual(a),refs)
            c[mode]=detail=dict(exact=int(hit),f1=f1,answer=a,status=row['status'])
            if mode in ('rc3','candidate'):
                detail['route']=row.get('route','native')
                detail['stage']=('exact' if hit else 'nonmatching_answer') if a is not None else row.get('stage','error')
                detail['label_available']=bool(gold.intersection({norm(s) for s in row.get('vocab',[])}))
                detail['public_program']=bool(row.get('program'))
                if row.get('verified') is not None:detail['verified']=row['verified']
            if mode=='u5':
                detail['route']=row['mode']
                detail['support_count']=len(row['supports'])
    def evaluate(mode,ks):
        vals=[compact[k][mode] for k in ks]
        raw=[preds[mode][k] for k in ks]
        count=sum(v['answer'] is not None for v in vals)
        em=sum(v['exact'] for v in vals)
        stats=dict(n=len(ks),answered=count,exact=em,coverage_pct=round(100*count/len(ks),4),
                   em_pct=round(100*em/len(ks),4),f1_pct=round(100*mean(v['f1'] for v in vals),4),
                   precision_pct=round(100*em/count,4) if count else None,
                   statuses=collections.Counter(v['status'] for v in vals),
                   exact_by_status=collections.Counter(v['status'] for v in vals if v['exact']))
        if mode in ('rc3','candidate'):
            stats.update(trace_stage=collections.Counter(v['stage'] for v in vals),
                         answered_by_route=collections.Counter(v['route'] for v in vals if v['answer'] is not None),
                         exact_by_route=collections.Counter(v['route'] for v in vals if v['exact']),
                         label_available=sum(v['label_available'] for v in vals),
                         unrecovered_labels=sum(v['label_available'] and not v['exact'] for v in vals),
                         no_plan_despite_label=sum(v['label_available'] and not v['public_program'] for v in vals),
                         verified=sum(v.get('verified') is True for v in vals),
                         failed_replay=sum(v.get('verified') is False for v in vals),
                         public_programs=sum(v['public_program'] for v in vals),
                         instrumentation_errors=sum('instrumentation_error' in x for x in raw),
                         avg_claims_per_question=round(mean(r.get('claims',0) for r in raw),2))
        if mode in ('alt','lesson'):
            stats['plans']=sum(r.get('plans',0) for r in raw)
        if mode=='u5':
            stats['exact_by_mode']=collections.Counter(v['route'] for v in vals if v['exact'])
            stats['exact_with_multiple_records']=sum(v['support_count']>1 and v['exact'] for v in vals)
        return stats
    def compare(a,b,ks):
        wins=[k for k in ks if compact[k][a]['exact']>compact[k][b]['exact']]
        losses=[k for k in ks if compact[k][a]['exact']<compact[k][b]['exact']]
        info=dict(wins=len(wins),losses=len(losses),net_pp=round(100*(len(wins)-len(losses))/len(ks),3))
        if a in ('rc3','candidate'):
            info['loss_stage']=collections.Counter(compact[k][a]['stage'] for k in losses)
        if b=='u5':info['loss_to_mode']=collections.Counter(compact[k][b]['route'] for k in losses)
        return info
    for name,ks in subsets.items():
        modes=[mode for mode in preds if ks[0] in preds[mode]]
        summary[name]=dict(n=len(ks),paragraphs=len({compact[k]['doc'] for k in ks}),
            extractable=sum(compact[k]['extractable'] for k in ks),
            readers={m:evaluate(m,ks) for m in modes},
            delta={a+'_vs_'+b:compare(a,b,ks) for a in ('rc3','alt','candidate') for b in ('rc3','u5','alt')
                   if a in modes and a!=b and b in modes and not (a=='alt' and b=='rc3')})
    frozen=args.rc3/'results/common/predictions.jsonl'
    if frozen.exists():
        previous=list(lines(frozen))
        checks['rc3_replay']=dict(n=len(previous),same=sum(
            (r['answer'],r['status'],r.get('proof',''))==(preds['rc3'][r['id']]['answer'],preds['rc3'][r['id']]['status'],
                preds['rc3'][r['id']].get('proof','')) for r in previous))
    checks['u5_test_archive_sha256']=u5native
    checks['audit_overlap_test_ids']=sum(k not in audit and r['source_id'] in audit for k,r in records.items())
    checks['audit_overlap_test_docs']=len({r['text'] for k,r in records.items() if k not in audit and r['text'] in overlap})
    checks['audit_overlap_test_questions']=sum(k not in audit and r['text'] in overlap for k,r in records.items())
    checks['audit_allocations']=collections.Counter(records[k]['split'] for k in audit)
    checks['test_metric_sha256']=digest((args.bundle/'U5/scoring.py').read_bytes())
    save(o/'checks.json',checks)
    save(o/'summary.json',summary)
    (o/'comparison.jsonl').write_text(''.join(encode(row)+'\n' for row in compact.values()))
    for group in ('mc_test','squad_test','audit','squad_unreviewed_paragraphs'):
        print(group,summary[group]['n'],[(name,r['answered'],r['exact'],r['f1_pct'])
              for name,r in summary[group]['readers'].items()])
    print('checks',checks)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('phase',choices=('baseline','candidate','score','worker','alt','rc3','u5','lesson'))
    p.add_argument('--bundle',type=Path,default=ROOT.parent/'bundle')
    p.add_argument('--alt',type=Path,default=ROOT.parent/'alternate'/'cemm-sapiens-1.1.0')
    p.add_argument('--rc3',type=Path,default=ROOT.parent/'next')
    p.add_argument('--candidate',type=Path,default=ROOT)
    p.add_argument('--out',type=Path,default=ROOT/'results'/'matched')
    p.add_argument('--jobs',type=int,default=4)
    p.add_argument('--reader',type=Path)
    p.add_argument('--mode')
    p.add_argument('--inputs',type=Path)
    args=p.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    if args.phase=='worker':return work(args)
    records=source(args)
    modes={'baseline':('alt','lesson','u5','rc3'),'score':()}.get(args.phase,(args.phase,))
    for mode in modes:freeze(args,records,mode)
    if args.phase in ('score','baseline','candidate'):score(args,records)
if __name__=='__main__':main()
