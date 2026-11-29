"""Post-freeze holdout. No runtime edits, seed additions or source repairs.
Masks cover all positions, and exact obligations/foils are fixed before execution.
External source obligations are human annotations; graph retention alone is not comprehension.
"""
import itertools,random,string,sys,json,time,statistics,hashlib
from pathlib import Path
from cemm_grounded import Engine,Ref,Number,Form,atom,Gap
from cemm_grounded.model import encode,decode
from cemm_grounded.reasoning import semantic_key
from benchmark import claims,status
K=lambda x:Ref(x,'kind')
# These excerpts were selected after runtime freeze from six public agency pages
# to span simple counting, direction, measurement and nested relations. Selection
# is purposive rather than a statistically random corpus. No parser output was
# consulted during selection or annotation. Preserve contiguous source sentences.
EXTERNAL=[
 ('moon','https://science.nasa.gov/moon/facts/', 'The Moon is slowly moving away from Earth, getting about an inch farther away each year.',
  ['Moon moves away from Earth','slow movement','distance increase approximately one inch per year'],
  [atom('motion',subject=K('moon'),away_from=K('earth'))], [atom('go',subject=K('moon'),destination=K('earth'))]),
 ('earth','https://science.nasa.gov/earth/facts/', 'Earth has one moon.',
  ['Earth has exactly one moon'], [atom('count',subject=K('earth'),object=K('moon'),count=Number(1))], [atom('count',subject=K('earth'),object=K('moon'),count=Number(2))]),
 ('metrology','https://www.nist.gov/pml/owm/si-units-length','The speed of light in vacuum is 299 792 458 meters per second.',
  ['speed of light under vacuum condition is 299792458 m/s'], [], []),
 ('hygiene','https://www.cdc.gov/clean-hands/faq/index.html','Soap and water, worked into a lather, trap and remove germs and chemicals from hands.',
  ['soap and water in lather form','trap germs and chemicals','remove germs and chemicals from hands'], [], []),
 ('wind','https://www.energy.gov/cmei/systems/how-do-wind-turbines-work','Wind turns the propeller-like blades of a turbine around a rotor, which spins a generator, which creates electricity.',
  ['wind turns turbine blades around rotor','rotor spins generator','generator creates electricity'], [atom('create',subject=K('generator'),object=K('electricity'))], [atom('create',subject=K('electricity'),object=K('generator'))]),
 ('lightning','https://www.weather.gov/safety/lightning-science-thunder','Thunder is created when lightning passes through the air. The lightning discharge heats the air rapidly and causes it to expand.',
  ['thunder created when lightning passes through air','lightning discharge rapidly heats air','lightning discharge causes air expansion'], [atom('heat',subject=K('lightning discharge'),object=K('air'))], [atom('heat',subject=K('air'),object=K('lightning discharge'))]),
]

def check(e,n):
    a=e.ask_meaning(n)
    return {'query':encode(n),'complete':a.get('complete',False),'verified':e.verify(a),'status':a.get('status')}

def external():
    rows=[]
    for label,url,text,obligations,queries,foils in EXTERNAL:
        with Engine() as e:
            t=time.perf_counter();e.read(text);dt=(time.perf_counter()-t)*1000
            row={'label':label,'url':url,'text':text,'obligations':obligations,'read_ms':round(dt,3),
                 'sources':[{'text':r['text'],'claims':[encode(n) for n in claims(e,i)],'gaps':[g for g in e.w.gaps if g['step']==i]} for i,r in enumerate(e.records,1)],
                 'probes':[check(e,q) for q in queries],'foils':[check(e,q) for q in foils],
                 'clarifications':e.clarifications(limit=32),'grounding':[{k:v for k,v in r.items() if k in ('input','status','lexical')} for r in e.grounding_report()['sources']]}
            rows.append(row)
    return rows

# Hold out new lexical pairings and both directional marker aliases. Each
# combination is tested at two-thirds content masking, plus full-mask stress.
SCENARIOS=[('vehicle','travels','river','toward','toward'),('person','moves','room','towards','toward'),('device','travels','shore','away from','away_from'),('vehicle','moves','lake','away from','away_from')]

def directional():
    rng=random.Random(182628);used=set();rows=[]
    def nonce():
        while True:
            x='q'+''.join(rng.choice(string.ascii_lowercase) for _ in range(6))+'a'
            if x not in used:used.add(x);return x
    for subject,verb,target,marker,role in SCENARIOS:
        for n in (0,2,3):
            for mask in itertools.combinations(range(3),n):
                actual=[subject,verb,target];words=[nonce() if i in mask else v for i,v in enumerate(actual)]
                s,v,t=words;text=f'A {s} {v} {marker} a {t}.';expected=atom('motion',subject=K(s),**{role:K(t)})
                foil=atom('go',subject=K(s),destination=K(t)); opposite=atom('motion',subject=K(s),**{('away_from' if role=='toward' else 'toward'):K(t)})
                with Engine() as e:
                    ts=time.perf_counter();e.read(text);elapsed=(time.perf_counter()-ts)*1000
                    init=status(e);qs=e.clarifications(limit=32);before_foil=check(e,foil)['complete']; before_opposite=check(e,opposite)['complete'];before_claims=[encode(x) for x in claims(e,1)]
                    replies=[];error=None
                    for _ in range(6):
                        q=e.clarifications(limit=32)
                        if not q:break
                        selected=None
                        for a in q:
                            label=a.get('subject',{}).get('name')
                            if a['kind']=='category' and label in (s,t) and label not in (subject,target):r={'kind':subject if label==s else target}
                            elif a['kind']=='action' and a.get('surface')==v and v!=verb:r={'definition':v+' means '+verb}
                            else:continue
                            selected=(a,r);break
                        if not selected:break
                        try:e.respond(*selected);replies.append({'question':selected[0]['question'],'reply':selected[1]})
                        except (Gap,ValueError,KeyError) as ex:error=str(ex);break
                    matched=semantic_key(expected) in {semantic_key(x) for x in claims(e,1)}
                    proof=check(e,expected);negative=check(e,foil)['complete'] or check(e,opposite)['complete']
                    remaining=e.clarifications(limit=32)
                    rows.append({'text':text,'mask':mask,'masked_content_fraction':n/3,'initial':init,'initial_read_ms':round(elapsed,3),
                        'initial_questions':qs,'initial_claims':before_claims,'initial_false_arrival_or_direction':before_foil or before_opposite,
                        'replies':replies,'expected':encode(expected),'matched':matched,'verified':proof['verified'],
                        'resolved':matched and proof['verified'] and not remaining and not e.w.gaps and not negative and not before_foil and not before_opposite,
                        'false_arrival_or_direction':negative,'remaining':remaining,'error':error,'gaps':[g['reason'] for g in e.w.gaps]})
    return rows

def main():
    e=external();d=directional()
    bands={str(n):{'cases':len(rs),'resolved':sum(r['resolved'] for r in rs),'retained':sum(r['initial']!='unresolved' for r in rs),'false_direction_or_arrival':sum(r['false_arrival_or_direction'] or r['initial_false_arrival_or_direction'] for r in rs),'median_read_ms':round(statistics.median(r['initial_read_ms'] for r in rs),3)} for n in (0,2/3,1) if (rs:=[r for r in d if r['masked_content_fraction']==n])}
    out={'profile':Engine.PROFILE,'external':e,'directional':d,'summary':{'directional':bands,'external_sentences':sum(len(x['sources']) for x in e),'external_source_status':{s:sum(r['status']==s for x in e for r in x['grounding']) for s in ('grounded','partial','unresolved')},'external_native_probes_verified':sum(r['verified'] for x in e for r in x['probes']),'external_native_probes_total':sum(len(x['probes']) for x in e),'external_false_foils':sum(r['complete'] for x in e for r in x['foils'])}}
    Path(sys.argv[1]).write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n');print(json.dumps(out['summary'],indent=2))
if __name__=='__main__':main()
