"""Diagnostic benchmark, not a gate and not training data.

Enumerate every mask of the indicated size rather than selecting only
recoverable positions. Nonces are deterministically generated after the runtime
changes; target graphs and replies are independent of the parser. The five-word
cases contain an explicitly marked compound nominal, taught as a single kind.
"""
import itertools,json,random,statistics,string,time,sys
from pathlib import Path
from cemm_grounded import Engine,Gap,Ref,atom,Form
from cemm_grounded.model import decode
from cemm_grounded.reasoning import semantic_key

# Public USGS prose, unchanged; do not repair or supply lessons for this trial.
# https://www.usgs.gov/water-science-school/science/evaporation-and-water-cycle?page=1
# https://www.usgs.gov/special-topics/water-science-school/water-cycle
EXTERNAL=[('evaporation','Evaporation is the process that changes liquid water to gaseous water (water vapor). Water moves from the Earth’s surface to the atmosphere via evaporation.\n\nEvaporation occurs when energy (heat) forces the bonds that hold water molecules together to break. When you’re boiling water on the stove, you’re adding heat to liquid water.'),('water-cycle','Water moves naturally and because of human actions. Energy from the sun and the force of gravity drive the continual movement of water between pools. The sun’s energy causes liquid water to evaporate into water vapor. Evapotranspiration is the main way water moves into the atmosphere from the land surface and oceans.'),('water-cycle-simple','As it moves, water can change form between liquid, solid, and gas. Circulation mixes water in the oceans and transports water vapor in the atmosphere. Water moves between the atmosphere and the surface through evaporation, evapotranspiration, and precipitation.')]


def claims(e,step):
    return [n for tr,(n,o) in e.w.claims.items() if e.w.traces[tr].step==step and e.w.traces[tr].rule=='source_meaning']


def masked_cases(seed=161128,scenarios=None,compound='drinking glass'):
    rng=random.Random(seed);used=set()
    if scenarios is None:scenarios=[('machine','makes','box','cold'),('person','keeps','bottle','full'),('machine','keeps','box','closed'),('person','makes','door','open')]
    def nonce():
        while True:
            word='z'+''.join(rng.choice(string.ascii_lowercase) for _ in range(5))+'a'
            if word not in used:used.add(word);return word
    for size,n in [(2,4),(3,5),(4,5)]:
        for i,mask in enumerate(itertools.combinations(range(n),size)):
            s,v,o,p=scenarios[i%len(scenarios)]
            if n==5:o=compound
            base=[s,v,*o.split(),p];words=[nonce() if j in mask else w for j,w in enumerate(base)]
            subj,verb,obj,prop=words[0],words[1],' '.join(words[2:-1]),words[-1]
            text=f'A {subj} {verb} a {obj} {prop}.'
            patient=Ref(obj,'kind');condition=atom('state',subject=patient,dimension='open' if p=='closed' else p,value=True)
            if p=='closed':condition=Form('not',(condition,))
            subject=Ref(subj,'kind')
            expected=atom('cause',subject=subject,effect=atom('acquire_state',subject=patient,condition=condition)) if v=='makes' else atom('maintain',subject=subject,object=patient,condition=condition)
            categories={k:target for k,target in [(subj,s),(obj,o)] if k!=target}
            yield {'band':size/n,'mask':mask,'content_total':n,'masked_content':size,'all_word_mask_fraction':size/(n+2),'text':text,'expected':expected,'categories':categories,'verb':(verb,v),'property':(prop,p)}


def status(e):
    gaps=[g for g in e.w.gaps if g['step']==1]
    cs=claims(e,1)
    return 'graph' if cs and not gaps else 'partial' if cs or any(g['detail'].get('meaning') for g in gaps) else 'unresolved'


def run_masked(cases=None):
    out=[]
    for case in masked_cases() if cases is None else cases:
        with Engine() as e:
            t=time.perf_counter();e.read(case['text']);elapsed=(time.perf_counter()-t)*1000
            initial=status(e);q0=e.clarifications(limit=32);initial_report=e.grounding_report()['sources'][0] if hasattr(e,'grounding_report') else None
            qs=[];error=None;t=time.perf_counter()
            for _ in range(8):
                q=e.clarifications(limit=32)
                if not q:break
                choice=None
                for item in q:
                    kind=item['kind'];label=item.get('subject',{}).get('name');verb,v=case['verb'];prop,p=case['property']
                    if kind=='category' and label in case['categories']:reply={'kind':case['categories'][label]}
                    elif kind=='action' and verb!=v and item.get('surface')==verb:reply={'definition':f'{verb} means {v}'}
                    elif kind=='property' and prop!=p and item.get('surface')==prop:reply={'property':p}
                    else:continue
                    choice=(item,reply);break
                if not choice:break
                try:e.respond(*choice);qs.append({'question':choice[0]['question'],'reply':choice[1]})
                except (Gap,ValueError,KeyError) as ex:error=str(ex);break
            expected=case['expected'];matched=semantic_key(expected) in {semantic_key(c) for c in claims(e,1)}
            a=e.ask_meaning(expected);verified=matched and e.verify(a)
            remaining=e.clarifications(limit=32)
            out.append({**{k:v for k,v in case.items() if k!='expected'},'initial':initial,'initial_questions':[q['kind'] for q in q0],
                        'initial_source_status':initial_report['status'] if initial_report else None,
                        'initial_lexical_recognized':initial_report['lexical']['recognized_tokens'] if initial_report else None,
                        'initial_read_ms':round(elapsed,3),'learning_and_verification_ms':round((time.perf_counter()-t)*1000,3),
                        'replies':qs,'matched':matched,'verified':verified,'resolved':verified and not remaining and not e.w.gaps,
                        'remaining':[q['question'] for q in remaining],'gaps':[g['reason'] for g in e.w.gaps],'error':error})
    return out


def run_external():
    results=[]
    for label,text in EXTERNAL:
        with Engine() as e:
            t=time.perf_counter();e.read(text);duration=(time.perf_counter()-t)*1000
            report={r['input']:r for r in e.grounding_report()['sources']} if hasattr(e,'grounding_report') else {}
            rows=[]
            for step,r in enumerate(e.records,1):
                cs=claims(e,step);gs=[g for g in e.w.gaps if g['step']==step]
                structural='graph' if cs and not gs else 'partial' if cs or any(g['detail'].get('meaning') for g in gs) else 'unresolved'
                row=report.get(r['id'],{})
                rows.append({'text':r['text'],'structural':structural,'source_status':row.get('status'),
                             'gaps':[g['reason'] for g in gs], 'lexical':{k:row['lexical'][k] for k in ('token_count','recognized_tokens')} if row else None})
            results.append({'source':label,'read_ms':round(duration,3),'sentences':rows})
    return results


def summary(rows,external):
    groups={}
    for band in sorted({r['band'] for r in rows}):
        rs=[r for r in rows if r['band']==band]
        groups[str(band)]={'cases':len(rs),'initial_graph_or_fragment':sum(r['initial']!='unresolved' for r in rs),
            'exact_graph_and_verified_answer':sum(r['verified'] for r in rs),'resolved':sum(r['resolved'] for r in rs),
            'median_read_ms':round(statistics.median(r['initial_read_ms'] for r in rs),3),
            'median_learning_and_verification_ms':round(statistics.median(r['learning_and_verification_ms'] for r in rs),3)}
    xs=[s for p in external for s in p['sentences']]
    return {'masked':groups,'external':{'sentences':len(xs),'structural_graph':sum(r['structural']=='graph' for r in xs),
             'partial':sum(r['structural']=='partial' for r in xs),'unresolved':sum(r['structural']=='unresolved' for r in xs),
             'read_ms':round(sum(p['read_ms'] for p in external),3)}}

if __name__=='__main__':
    rows=run_masked();ext=run_external();result={'profile':Engine.PROFILE,'summary':summary(rows,ext),'masked_cases':rows,'external':ext}
    if len(sys.argv)>1:Path(sys.argv[1]).write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps(result['summary'],indent=2))
