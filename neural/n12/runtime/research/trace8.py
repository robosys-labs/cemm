"""Capture unchanged and revised decisions, with full audit hashes and independently edited source cuts."""
from pathlib import Path
import os,sys,json,csv,hashlib,inspect,linecache,concurrent.futures as cf
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
from check_panels import rows,digest,lock
root,d,f=map(Path,sys.argv[1:4]); name='n7' if root.name.lower()=='n7' else 'n8'
sys.path.insert(0,str(root.resolve()))
import grounded5 as g
import bilateral as bi
from alignment import qwords
from scoring import metric,norm
from engine import Machine
from dataclasses import asdict
reader=bi.Reader()
def hashobj(o):return hashlib.sha256(json.dumps(o,sort_keys=True,default=str).encode()).hexdigest()
def head(p):return {k:p.get(k) for k in ['text','weight','score','role','start','end','site','assumption','support','dependencies','request','expr','claim','anchors','relation']}
def run(case):
    row,kind,old=case
    m=Machine();m.retain(row['text']);before=m.dump()
    seen=[];chain=[];bindings=[];stages={};marked={}
    def hook(code,line):
        filename=Path(code.co_filename).name
        if code.co_name in ('_read','read','review'):
            seen.append([filename,line])
    def ret(code,offset,result):
        l=sys._getframe(1).f_locals
        if code is bi.binding.__code__:
            bindings.append(dict(slot=l['slot'],claims=[str(x) for x in l['claims']],filler=str(l['filler']),request=result[0].id,expr=result[1].id));return
        if code is g.solve.__code__:
            c=l.get('chart')
            if c:
                stages.update(request=l.get('req'),unknown=c.unknown,clauses={s:dict(raw=z.raw,terms=z.audit()) for s,z in c.clauses.items()},
                    facts=[dict(site=a.site,op=a.literal.atom.operator,roles=dict(a.literal.atom.args),positive=a.positive) for a in c.facts])
            return
        if code is bi.Reader._read.__code__:
            d=l['d'];p=l.get('p')
            route=dict(early=l['early'] is not None,exit=sys._getframe(1).f_lineno,returned=result.metrics['path'],
               validation=d.get('validation'),state=d.get('state'),unknown=d.get('unknown_weight'),hypotheses=d.get('hypotheses'),disputes=d.get('disputes'),
               candidates=[head(x) for x in d.get('candidates',[]) if isinstance(x,dict)],allowed=d.get('spans',[]),
               review=result.metrics.get('review'),accepted=l.get('accept'),native=l['native'].a)
            if p:
                base=l['starts'][0]
                route.update(spans=[dict(text=bi.surface(p,i,j),start=base+p.ms[i].start(),end=base+p.ms[j].end(),site=l['site'](i),end_site=l['site'](j),score=v) for i,j,v in p.spans])
            chain.append(route)
    mon=sys.monitoring
    mon.use_tool_id(4,'CEMM release audit')
    mon.register_callback(4,mon.events.LINE,hook);mon.register_callback(4,mon.events.PY_RETURN,ret)
    watched=[bi.Reader._read,bi.Reader.read,bi.review,g.solve,bi.binding]
    try:
        for fn in watched:
            code=fn.__code__
            mon.set_local_events(4,code,(mon.events.LINE if fn in watched[:3] else 0)|(mon.events.PY_RETURN if fn in [watched[0],*watched[3:]] else 0))
        z=reader.read(m,row['q'])
    finally:
        for fn in watched:mon.set_local_events(4,fn.__code__,0)
        mon.free_tool_id(4)
    assert m.dump()==before
    a=z.reply.a if z.reply.status=='guess' else ''
    if name=='n7':assert old['answer']==a and old['meta']['neural']==z.metrics.get('neural')
    path=chain[-1] if chain else {}
    # Independent rank including duplicates. Candidate ranks never enter inference.
    candidates=path.get('candidates',[])
    rank=[j+1 for j,y in enumerate(candidates) if norm(y['text'] or '')==norm(old['meta']['neural'] or '')]
    anchor=old['meta'].get('anchor')
    if not anchor:anchor=next((e['id'] for e in m._log if old['meta'].get('neural') and old['meta']['neural'] in e.get('raw','')),None)
    cuts=[];checksum=hashobj(asdict(z))
    for site in sorted(set(z.metrics['sites']+old['meta']['sites']+([anchor] if anchor else []))):
        h=Machine.load(before);h.withdraw(site,'document')
        b=h.dump();live=reader.read(h,row['q']);prior=reader.read(h,row['q'],asof=m.clock)
        assert b==h.dump()
        cuts.append(dict(removed=site,neural_site=site==anchor,selected=site in z.metrics['sites'],answer=live.reply.a,status=live.reply.status,
            sites=live.metrics['sites'],route=live.metrics['route'],prior_restored=hashobj(asdict(prior))==checksum))
    exit_line=path.get('exit')
    return dict(id=row['id'],q=row['q'],kind=kind,question_sha=hashobj(row['q']),text_sha=hashobj(row['text']),records=[(e['id'],e['meta']['start'],e['raw']) for e in m._log],
      refs=row['refs'],source='document',scope='local',old_neural=old['meta']['neural'],anchor=anchor,raw_native_rank=rank,
      chart=stages,passes=chain,execution=seen,native_bindings=bindings,exit_line=exit_line,
      exit_source=linecache.getline(bi.__file__,exit_line).strip() if exit_line else 'upstream decision',audit=checksum,
      selected=dict(answer=a,status=z.reply.status,correct=metric(a,row['refs'])[0],metrics=z.metrics),cuts=cuts)
if __name__=='__main__':
    source=Path('n7runs') if name=='n7' else f
    assert lock(root)==json.loads((source/'lock.json').read_bytes())[name]
    data=rows(d,'sq')
    ref=list(map(json.loads,(source/'n7-sq.jsonl').read_bytes().splitlines()))
    cases=[]
    for row,z in zip(data,ref,strict=True):
        assert row['id']==z['id']
        if bool(metric(z['meta'].get('neural') or '',row['refs'])[0])!=bool(z['exact']):
            cases.append((row,'recovered' if z['exact'] else 'lost',z))
    assert len(cases)==217 and sum(k=='lost' for x,k,y in cases)==179
    if name=='n7':
        independent=dict(lock=digest(source/'lock.json'),baseline=digest(source/'n7-sq.jsonl'),split='inspected SQuAD',
            expected={r['id']:dict(text_sha=hashobj(r['text']),refs=r['refs'],q=r['q'],reference_offsets=[[a,r['text'].find(a)] for a in r['refs']]) for r,k,z in cases},
            analyst={'S236':'Locate book title under possessive nominal. Bind same-record named possessor. Exclude negated employment clause.',
            'S184':'Resolve hypothetical quantity under schooling premise. Do not promote a conditional amount to an actual observation.',
            'S160':'Identify modifier of entrepreneurship rate. Check pending clarification and attribution separately.',
            'S642':'Require the full story designation, not just the first name token.'})
        (f/'original.json').write_text(json.dumps(independent,indent=1))
        from debug_nucleus import capture,render
        for i in [236,184,160,642]:
            row=data[i-1]
            u=capture(row['text'],row['q'],row['refs'],limit=100)
            (f/('original-'+row['id']+'.json')).write_text(json.dumps(u,default=str))
            if i==236:(f/'original.html').write_text(render([u]),encoding='utf8')
    with cf.ProcessPoolExecutor(3) as pool,(f/(name+'-trace.jsonl')).open('w') as out:
        for i,r in enumerate(pool.map(run,cases,chunksize=1)):
            print(json.dumps(r,default=str),file=out,flush=True)
            if i%30==0:print(i,r['id'],r['exit_line'],flush=True)
    print('done',i+1)
