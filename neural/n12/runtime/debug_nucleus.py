"""Read-only, same-arena U9 diagnostic capture. No reference answers enter ask()."""
import argparse, dataclasses, enum, hashlib, json, math, sys
from pathlib import Path

from engine import Machine
from questions import ask
from nucleus.atoms import Kind, Ref
from scoring import norm

BASE = Path(__file__).resolve().parent
WATCH = {
    'engine': 'Machine.retain Machine.view View._step',
    'signals': 'encode',
    'atoms': 'Arena.occur Arena.subst Ledger.claim Ledger.holds',
    'questions': 'ask',
    'reading': 'generate _spans charts_for',
    'warrants': 'compile_request',
    'observations': 'project',
    'session': 'Session.__init__ Session.add Session.learned',
    'activation': 'Recall.at Recall.features typed_relation dependent_years plan apply description',
    'continuity': 'Context.refine',
    'competition': 'Competition.compete',
    'derivation': 'requested calculate render',
    'identities': 'ReadingGraph.propose ReadingGraph.note ReadingGraph.filler ReadingGraph.owned_topic local_role alias_description',
    'participant_features': 'ParticipantFeatures.features',
    'validation': 'validate_support binding'
}
WATCH = {mod+'.'+name for mod, names in WATCH.items() for name in names.split()}


def encode(x):
    if isinstance(x, Ref):
        return {'ref': f'{x.kind.name}/{x.id}', 'space': x.space}
    if isinstance(x, enum.Enum):
        return type(x).__name__+'.'+x.name
    if dataclasses.is_dataclass(x):
        return {f.name: encode(getattr(x, f.name)) for f in dataclasses.fields(x)}
    if isinstance(x, type):
        return x.__name__
    if isinstance(x, (list, tuple)):
        return [encode(y) for y in x]
    if isinstance(x, dict):
        return {str(k): encode(v) for k,v in x.items()}
    if isinstance(x, int) and abs(x) >= 2**53:
        return str(x)
    if isinstance(x, float) and not math.isfinite(x):
        return str(x)
    return x


def symbol(x):
    if type(x) is int and x>0:
        data=x.to_bytes((x.bit_length()+7)//8,'big')
        if data[:1]==b'\x01':
            return dict(label=data[1:].decode(errors='replace'), code=str(x))
    return encode(x)


def snapshot(s):
    def edge(rel,x,y,sites,owner):
        return dict(rel=rel,x=encode(x),y=encode(y),sites=sites,owner=owner)
    def rows(index):
        return [edge(*e,owner) for owner,items in index.items() for e in items]
    return dict(edges=rows(s.index),negative=rows(s.blocked),disputes=s.issues,
                incomplete=s.incomplete,models=s.rules)


class Probe:
    """Observe actual returns, including unsuccessful projections and untouched routes."""
    def __init__(self):
        self.codes={}
        self.calls={}
        self.sessions=[]
        self.exits=[]
        self.views=[]
        self.events=[]

    def __call__(self,frame,event,value):
        if event not in ('call','return'):
            return
        code=frame.f_code
        if code not in self.codes:
            key=Path(code.co_filename).stem+'.'+code.co_qualname
            self.codes[code]=key if key in WATCH else ''
        k=self.codes[code]
        if not k:
            return
        if event=='call':
            self.calls.setdefault(k,dict(file=Path(code.co_filename).resolve().relative_to(BASE).as_posix(),
                                         line=code.co_firstlineno,count=0))['count']+=1
            return
        if k=='engine.Machine.view' and value is not None:
            self.views.append(value)
        elif k=='session.Session.__init__':
            self.sessions.append(frame.f_locals['self'])
        elif k=='observations.project':
            loc=frame.f_locals
            row=loc.get('row') or []
            pos=loc.get('v')
            token=row[pos] if isinstance(pos,int) and pos<len(row) else None
            self.exits.append(dict(site=loc.get('site',row[0].site if row else None),
                                   line=frame.f_lineno,token=token.raw if token else None,
                                   gap=token.gap if token else None))
        elif k=='validation.validate_support':
            self.calls[k]['accepted']=self.calls[k].get('accepted',0)+int(bool(value))
        elif k in ('derivation.calculate','activation.typed_relation','activation.plan','activation.description',
                   'derivation.requested','activation.apply','reading._spans','reading.generate'):
            self.events.append(dict(name=k,line=frame.f_lineno,returned=value is not None,
                                    task=value if k in ('activation.plan','derivation.requested') else None,
                                    answer=getattr(value,'a',None)))


def replay(before,q,site,clock):
    copy=Machine.load(before)
    copy.withdraw(site,source='document')
    current=ask(copy,q,0,audit=True)
    past=ask(copy,q,0,asof=clock,audit=True)
    return current,past


def capture(text,question,expected=(),limit=8):
    if not text.strip() or not question.strip() or limit<0:
        raise ValueError('Nonempty source and question required. Withdrawal limit must be nonnegative.')
    m=Machine()
    p=Probe()
    old=sys.getprofile()
    try:
        sys.setprofile(p)
        sites=m.retain(text)
        before=m.dump()
        reply=ask(m,question,0,audit=True)
    finally:
        sys.setprofile(old)
    if m.dump()!=before or any(v.history for v in p.views):
        raise RuntimeError('Unexpected mutation during diagnostic reading')
    if len(p.views)!=1:
        raise ValueError(f'Expected a single prose view, received {len(p.views)}')
    v=p.views[0]
    if any(s.view is not v for s in p.sessions):
        raise ValueError('Mixed source views')
    atoms={k.name:[(symbol if k==Kind.SYMBOL else encode)(x) for x in v.a.rows.get(k,())] for k in Kind}
    records=[]
    for site in sites:
        e=m.record(site)
        d=v.decisions.get(site)
        records.append(dict(site=site,start=e['meta']['start'],raw=e['raw'],owner=e['source'],
                            scope=e['meta']['scope'],doc=e['meta']['doc'],tokens=e['meta']['tokens'],
                            claim=encode(d.observation)['ref'] if d and d.observation else None))
    details=reply.details or {}
    candidates=details.get('candidates',[])
    support=list(dict.fromkeys(n for c in candidates[:1] for n in c.get('support',[])))
    order=support+[n for n in sites if n not in support]
    cuts=[]
    for n in order[:limit]:
        now,then=replay(before,question,n,m.clock)
        restored=(then.status,then.a,then.details)==(reply.status,reply.a,reply.details)
        new=(now.details or {}).get('candidates') or [{}]
        cuts.append(dict(site=n,support=n in support,answer=now.a,status=now.status,
                         after=new[0].get('support',[]),assumption=new[0].get('assumption'),
                         prior=then.a,restored=restored))
    # All reader invocations finished before references are consulted.
    refs=set(map(norm,expected))
    for call in p.calls.values():
        lines=(BASE/call['file']).read_text(encoding='utf-8-sig').splitlines()
        call['code']=lines[call['line']-1].strip()
    for e in p.exits+p.events:
        file=p.calls[e.get('name','observations.project')]['file']
        e['code']=(BASE/file).read_text(encoding='utf-8-sig').splitlines()[e['line']-1].strip()
    matches=[dict(rank=i,start=l,end=r,text=text[l:r],
                  site=next((x['site'] for x in records if x['start']<=l<x['start']+len(x['raw'])),None))
             for i,(l,r) in enumerate(details.get('spans',[]),1) if norm(text[l:r]) in refs]
    rank=matches[0]['rank'] if matches else None
    graph=getattr(v,'reading_graph',None)
    participants=[dict(encode(m),used=m.ref in graph.uses) for m in graph.mentions.values()] if graph else []
    relations=[dict(expr=ref,**fields) for ref,fields in graph.edges.items()] if graph else []
    return encode(dict(text=text,source=hashlib.sha256(text.encode()).hexdigest(),question=question,
                       participants=participants,projections=relations,
                       expected=list(expected),match=norm(reply.a or '') in refs if refs else None,rank=rank,matches=matches,
                       status=reply.status,answer=reply.a,result=details,records=records,cuts=cuts,
                       omitted=len(order)-len(cuts),space=v.a.space,writes=len(v.history),
                       calls=p.calls,events=p.events,exits=p.exits,sessions=[snapshot(s) for s in p.sessions],
                       atoms=atoms,asof=v.asof,at=v.at,build='U10',title='Local capture'))


def render(runs):
    notes=json.loads((BASE/'evaluation/diagnoses.json').read_text(encoding='utf-8-sig'))
    revisions=json.loads((BASE/'evaluation/diagnoses10.json').read_text(encoding='utf-8-sig'))
    runs=[dict(r,note=(revisions if r['build']=='U10' else notes).get(r.get('id'),notes.get(r.get('id')))) for r in runs]
    data=json.dumps(runs,ensure_ascii=True,allow_nan=False,separators=(',',':')).replace('<',r'\u003c')
    lab=BASE/'evidence10'
    measures={k:json.loads((lab/(k+'.json')).read_text(encoding='utf8'))
              for k in ('profile_u9','profile_final10','results','ember','150')
              if (lab/(k+'.json')).exists()}
    payload=json.dumps(measures,allow_nan=False).replace('<',r'\u003c')
    return ((BASE/'evaluation/nucleus.html').read_text(encoding='utf-8-sig')
            .replace('@@STAGES@@',(BASE/'evaluation/efficiency.js').read_text(encoding='utf-8-sig'))
            .replace('@@METRICS@@',payload).replace('@@RUNS@@',data))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    src=parser.add_mutually_exclusive_group(required=True)
    src.add_argument('--file',type=Path)
    src.add_argument('--text')
    src.add_argument('--demo',action='store_true')
    parser.add_argument('--question')
    parser.add_argument('--expected',action='append',default=[])
    parser.add_argument('--limit',type=int,default=8)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--json',type=Path)
    args=parser.parse_args()
    if args.demo:
        runs=json.loads((BASE/'evidence10/traces.json').read_text(encoding='utf8'))
    else:
        if not args.question:
            parser.error('A question is required for a new capture.')
        t=args.file.read_text(encoding='utf-8-sig') if args.file else args.text
        runs=[capture(t,args.question,args.expected,args.limit)]
    out=args.out or (BASE/'TRACES.html' if args.demo else Path('nucleus-local.html'))
    if args.file and args.file.resolve() in [f.resolve() for f in (out,args.json) if f]:
        parser.error('Choose a destination distinct from the input.')
    if args.json:
        args.json.write_text(json.dumps(runs,allow_nan=False),encoding='utf8')
    out.write_text(render(runs),encoding='utf8')
    print(out.resolve())


if __name__=='__main__':
    main()
