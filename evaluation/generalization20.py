"""Frozen runtime evaluation. Source-word denominators are computed before each
read; no lessons in the ordinary-prose trial. All selected excerpts and gold
obligations fixed before either runtime executes; no outcome-based exclusions.
This is a purposive diagnostic sample, not a random population estimate.
"""
import importlib.util, json, sys, time, random, string, statistics, itertools
from pathlib import Path
from cemm_grounded import Engine,Ref,Form,Number,atom,Gap
from cemm_grounded.model import encode
from cemm_grounded.reading import split_units
from cemm_grounded.reasoning import semantic_key
# Load the *same* coverage instrument even against the archived M19 runtime.
spec=importlib.util.spec_from_file_location('cemm_grounded._coverage_eval',Path(__file__).resolve().parents[1]/'cemm_grounded'/'inspection.py')
coverage=importlib.util.module_from_spec(spec);spec.loader.exec_module(coverage)
K=lambda x:Ref(x,'kind')
# New unchanged source excerpts, selected after runtime20.sha256 was written.
# Each row has one or more sentence-level human semantic obligations. A null
# native probe is an unrepresented/unmapped obligation, not a passed case.
def probe(label,yes=None,no=None):return {'label':label,'query':yes,'foil':no}
EXTERNAL=[
 ('groundwater','https://www.usgs.gov/water-science-school/science/groundwater-flow-and-water-cycle',
  'Generally, water underground is more like water in a sponge. It occupies the spaces between soil and rock particles.',
  [[probe('water underground analogous to water in a sponge')], [probe('it refers to water underground; occupies spaces between soil and rock particles')]]),
 ('aquifer','https://www.usgs.gov/water-science-school/science/aquifers-and-groundwater',
  'Groundwater moves very slowly through low permeability materials such as clay and shale.',
  [[probe('groundwater moves through low-permeability materials; slowly; clay and shale examples')]]),
 ('solar','https://science.nasa.gov/sun/facts/',
  'The Sun is the largest object in our solar system. Its diameter is about 865,000 miles (1.4 million kilometers).',
  [[probe('Sun is an object',atom('isa',subject=K('sun'),kind=K('object')),atom('isa',subject=K('object'),kind=K('sun'))),probe('largest in our solar system')], [probe('its = Sun; approximate diameter in two equivalent units')]]),
 ('radiation','https://bsesc.energy.gov/energy-basics/heat-flow',
  'Radiation is heat energy that travels through space.',
  [[probe('radiation is heat energy',atom('isa',subject=K('radiation'),kind=K('heat energy')),atom('isa',subject=K('heat energy'),kind=K('radiation'))),probe('radiation/heat energy travels through space',atom('motion',subject=K('radiation'),route=K('space')),atom('go',subject=K('radiation'),destination=K('space')))] ]),
 ('convection','https://bsesc.energy.gov/energy-basics/heat-flow',
  'Warm air naturally rises within a space, while cooler air falls.',
  [[probe('warm air rises naturally within a space; cooler air falls; temporal association')]]),
 ('valley','https://www.weather.gov/lmk/fog_tutorial',
  'Valley fog is a type of radiation fog.',
  [[probe('valley fog is radiation fog',atom('isa',subject=K('valley fog'),kind=K('radiation fog')),atom('isa',subject=K('radiation fog'),kind=K('valley fog')))]]),
 ('steam','https://www.weather.gov/lmk/fog_tutorial',
  'Steam fog forms when cold air moves over warm water.',
  [[probe('steam fog forms during cold-air movement over warm water')]]),
 ('interest','https://www.consumerfinance.gov/ask-cfpb/what-is-a-credit-card-interest-rate-what-does-apr-mean-en-44/',
  'For credit cards, the interest rates are typically stated as a yearly rate. This is called the annual percentage rate (APR).',
  [[probe('credit card interest rates typically stated annually')],[probe('annual percentage rate (APR) names the preceding concept')]]),
 ('payment','https://www.consumerfinance.gov/ask-cfpb/what-is-a-credit-balance-on-my-credit-card-bill-en-42/',
  'A credit balance on your billing statement is an amount that the credit card company owes you.',
  [[probe('credit balance represents money owed to cardholder by credit card company')]])
]

def check(e,n):
    if n is None:return {'mapped':False,'status':'unmapped','verified':False,'proof_verified':False}
    try:
        a=e.ask_meaning(n)
        return {'mapped':True,'query':encode(n),'status':a.get('status'), 'complete':a.get('complete',False), 'proof_verified':a.get('proof_verified',False),'verified':a.get('status')=='supported' and e.verify(a)}
    except (Gap,ValueError,KeyError,TypeError) as ex:
        return {'mapped':True,'query':encode(n),'status':'error','verified':False,'proof_verified':False,'error':str(ex)}

def external():
    out=[]
    for name,url,text,gold in EXTERNAL:
        units=split_units(text);assert len(units)==len(gold),(name,units)
        with Engine() as e:
            pres=[];elapsed=[]
            for unit in units:
                pres.append(coverage.source_coverage(e.w,unit));t=time.perf_counter();e.read(unit);elapsed.append((time.perf_counter()-t)*1000)
            report=e.grounding_report()['sources'];assert len(report)==len(units)
            for i,(unit,row,pre,obligations,ms) in enumerate(zip(units,report,pres,gold,elapsed)):
                checks=[{'obligation':p['label'],'positive':check(e,p['query']),'foil':check(e,p['foil'])} for p in obligations]
                # Full comprehension requires *every* prespecified obligation
                # to be verified. Unmapped obligations count against completion.
                out.append({'document':name,'url':url,'sentence':i+1,'text':unit,'initial_coverage':pre,'final_coverage':coverage.source_coverage(e.w,unit),'status':row['status'],'claims':row['claims'],'gaps':row['gaps'],'clarifications':row['clarification_ids'],'probes':checks,'read_ms':round(ms,3), 'all_obligations_verified':all(x['positive']['verified'] and not x['foil']['verified'] for x in checks)})
    return out

def summarize(rows):
    bands=[(0,20),(20,40),(40,60),(60,80),(80,101)]
    def group(rs):
        probes=[p for r in rs for p in r['probes']]
        return {'sentences':len(rs),'status':{s:sum(r['status']==s for r in rs) for s in ['grounded','partial','unresolved']},'all_obligations_verified':sum(r['all_obligations_verified'] for r in rs),'positive_verified':sum(p['positive']['verified'] for p in probes),'positive_proof_supported':sum(p['positive']['status']=='supported' and p['positive']['proof_verified'] for p in probes),'positive_mapped':sum(p['positive']['mapped'] for p in probes),'positive_total':len(probes),'foil_supported':sum(p['foil']['status']=='supported' and p['foil']['proof_verified'] for p in probes),'foil_total':sum(p['foil']['mapped'] for p in probes)}
    result=group(rows)
    for key in ('available_pct','nonfunction_available_pct'):
        result[key]={f'{a}-{min(b-1,100)}':group([r for r in rows if r['initial_coverage'][key] is not None and a<=r['initial_coverage'][key]<b]) for a,b in bands}
    return result

def shared_sense():
    # After freeze: new exact surface words and different operand combinations.
    # Full masking of three content positions gives 50% unknown words in the
    # first clause, 43% in the second (away from = two raw words). Other masks
    # keep at least the unknown relation; no hidden alias is supplied.
    rng=random.Random(203117);rows=[]
    scenarios=[('machine','shore','river'),('vehicle','lake','room'),('person','room','shore'),('water','river','lake')]
    for j,(subject,a,b) in enumerate(scenarios):
        for mask in [(False,False),(True,False),(True,True)]:
            nonce=lambda:'z'+''.join(rng.choice(string.ascii_lowercase) for _ in range(7))
            v=nonce();s=nonce() if mask[0] else subject;x=nonce() if mask[1] else a;y=nonce() if mask[1] else b
            # use exact article to license kind-level generic roles
            texts=[f'A {s} {v} toward a {x}.',f'A {s} {v} away from a {y}.']
            categories={k:t for k,t in [(s,subject),(x,a),(y,b)] if k!=t}
            with Engine() as e:
                pre=[];t=time.perf_counter()
                for text in texts:pre.append(coverage.source_coverage(e.w,text));e.read(text)
                elapsed=(time.perf_counter()-t)*1000
                before=e.clarifications(limit=32);initial_claims=len(e.w.claims);replies=[];error=None
                domain=next((q.get('contract_domain') for q in before if q['kind']=='action'),None)
                for _ in range(6):
                    qs=e.clarifications(limit=32)
                    q=next((q for q in qs if q['kind']=='category' and q.get('subject',{}).get('name') in categories),None)
                    if q:reply={'kind':categories[q['subject']['name']]}
                    else:
                        q=next((q for q in qs if q['kind']=='action' and q.get('surface')==v),None)
                        if not q:break
                        # Fixed oracle teaching; does not select from engine output.
                        reply={'definition':v+' means travels'}
                    try:e.respond(q,reply);replies.append({'question':q['question'],'reply':reply})
                    except (Gap,ValueError,KeyError) as ex:error=str(ex);break
                positives=[check(e,atom('motion',subject=K(s),**{r:K(p)})) for r,p in [('toward',x),('away_from',y)]]
                foils=[check(e,atom('go',subject=K(s),destination=K(p))) for p in (x,y)]
                resolved=all(p['verified'] for p in positives) and not any(f['verified'] for f in foils) and not e.clarifications() and not e.w.gaps
                rows.append({'text':texts,'initial_coverage':pre,'initial_claims':initial_claims,'domain':domain,'replies':replies,'positive':positives,'foils':foils,'resolved':resolved,'error':error,'read_ms':round(elapsed,3)})
    return rows

if __name__=='__main__':
    mode=sys.argv[2] if len(sys.argv)>2 else 'external';r={'profile':Engine.PROFILE}
    if mode=='external':r['rows']=external();r['summary']=summarize(r['rows'])
    else:
        r['rows']=shared_sense();r['summary']={'pairs':len(r['rows']),'resolved':sum(x['resolved'] for x in r['rows']),'singleton_motion_domains':sum(bool(x['domain']) and x['domain']['common_frames']==['motion'] for x in r['rows']),'initial_claims':sum(x['initial_claims'] for x in r['rows']),'median_read_ms':round(statistics.median(x['read_ms'] for x in r['rows']),3)}
    Path(sys.argv[1]).write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n');print(json.dumps(r['summary'],indent=2))
