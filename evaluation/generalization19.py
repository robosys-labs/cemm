"""Frozen-runtime controlled lexical trial and unchanged external-source control.
No adaptation to these examples. Native lessons are reviewed pieces, not English
translations. All masks count every word, including relationship lexemes.
"""
import itertools,json,random,statistics,sys,time
from pathlib import Path
from cemm_grounded import Engine,Ref,Form,Number,atom,Gap
from cemm_grounded.model import encode
from cemm_grounded.reasoning import semantic_key
K=lambda x:Ref(x,'kind')
def kind(k):return {'type':'kind','name':k}
def prop(dim,v):return {'type':'property','dimension':dim,'value':v}
def action(frame,order=None):return {'type':'action','frame':frame,**({'role_order':order} if order else {})}
def check(e,n):
 a=e.ask_meaning(n);return {'status':a['status'],'complete':a['complete'],'verified':e.verify(a)}
def passed(a):return a['status']=='supported' and a['verified'] and a['complete']
def scenario(name,pieces,expected,foil,bands):return name,pieces,expected,foil,bands
SCENARIOS=[
 scenario('state1',[kind('router'),prop('online',True)],atom('state',subject=K('router'),dimension='online',value=True),atom('state',subject=K('router'),dimension='online',value=False),[1]),
 scenario('state2',[prop('open',False),kind('door')],atom('state',subject=K('door'),dimension='open',value=False),atom('state',subject=K('door'),dimension='open',value=True),[1]),
 scenario('action1',[kind('door'),action('close'),kind('person')],atom('close',subject=K('person'),object=K('door')),atom('close',subject=K('door'),object=K('person')),[2]),
 scenario('action2',[action('open'),kind('person'),kind('box')],atom('open',subject=K('person'),object=K('box')),atom('open',subject=K('box'),object=K('person')),[2]),
 scenario('place1',[kind('person'),kind('box'),action('place',['subject','object','destination']),kind('room')],atom('place',subject=K('person'),object=K('box'),destination=K('room')),atom('place',subject=K('person'),object=K('room'),destination=K('box')),[2,3]),
 scenario('place2',[action('place',['subject','object','destination']),kind('person'),kind('cup'),kind('room')],atom('place',subject=K('person'),object=K('cup'),destination=K('room')),atom('place',subject=K('person'),object=K('room'),destination=K('cup')),[2,3]),
 scenario('transfer1',[kind('heat pump'),kind('heat'),kind('room'),action('transfer',['subject','object','origin','destination']),kind('shore')],atom('transfer',subject=K('heat pump'),object=K('heat'),origin=K('room'),destination=K('shore')),atom('transfer',subject=K('heat pump'),object=K('heat'),origin=K('shore'),destination=K('room')),[3,4]),
 scenario('transfer2',[action('transfer',['subject','object','origin','destination']),kind('machine'),kind('water'),kind('river'),kind('lake')],atom('transfer',subject=K('machine'),object=K('water'),origin=K('river'),destination=K('lake')),atom('transfer',subject=K('machine'),object=K('water'),origin=K('lake'),destination=K('river')),[3,4]),
]
def masked():
 rng=random.Random(190427);rows=[];used=set();alphabets=['abcdeéfghijklmnñopqrstuvwxyzü','αβγδεζηθικλμνξοπρστυφχψω','абвгдежзиклмнопрстуфхцчшэюя']
 for name,pieces,expected,foil,bands in SCENARIOS:
  for band in bands:
   for mask in itertools.combinations(range(len(pieces)),band):
    words=[]
    for _ in pieces:
     while True:
      alpha=alphabets[len(used)%len(alphabets)];w=''.join(rng.choice(alpha) for _ in range(6))
      if w not in used:used.add(w);words.append(w);break
    text=' '.join(words)+'.';mapping=dict(zip(words,pieces))
    with Engine(language_adapter='native') as e:
     for i,w in enumerate(words):
      if i not in mask:e.bind_word(w,mapping[w])
     t=time.perf_counter();e.read(text);read_ms=(time.perf_counter()-t)*1000
     initial=e.grounding_report()['sources'][-1];qs=e.clarifications(limit=32);initial_claims=len(e.w.claims);prefoil=check(e,foil);prepositive=check(e,expected);replies=[];error=None
     try:
      for _ in mask:
       q=e.clarifications(limit=32)
       if not q:break
       q=q[0]
       if q['kind']!='native_word' or q['surface'] not in mapping:break
       reply={'piece':mapping[q['surface']]};e.respond(q,reply);replies.append({'surface':q['surface'],'piece':reply['piece']})
     except (Gap,KeyError,ValueError) as ex:error=str(ex)
     a=check(e,expected);b=check(e,foil);same=e.records[-1]['text']==text
     raw_exact=semantic_key(expected) in {semantic_key(n) for n,_ in e.w.claims.values()}
     # Boolean false is represented by a native signed proposition. Compare
     # the predeclared expected meaning using the same canonical algebra.
     exact=semantic_key(e.w.normalize(expected)) in {semantic_key(n) for n,_ in e.w.claims.values()}
     lexical=initial['lexical'];found={q['surface'] for q in qs if q['kind']=='native_word'};wanted={words[i] for i in mask}
     row={'scenario':name,'text':text,'mask':mask,'masked_fraction':band/len(pieces),'initial_known':lexical['recognized_tokens'],'initial_unknown':lexical['unrecognized_tokens'],'questions':qs,'question_exact':found==wanted,'initial_claims':initial_claims,'initial_read_ms':read_ms,'expected':encode(expected),'foil':encode(foil),'before_positive':prepositive,'before_foil':prefoil,'replies':replies,'answer':a,'foil_answer':b,'raw_exact':raw_exact,'exact':exact,'unchanged':same,'remaining':e.clarifications(limit=32),'gaps':e.w.gaps,'error':error}
     row['resolved']=exact and passed(a) and same and not row['remaining'] and not e.w.gaps and not passed(b) and not passed(prefoil) and not passed(prepositive) and found==wanted and lexical['recognized_tokens']==len(pieces)-band
     rows.append(row)
 return rows
# Selected and annotated after the hash freeze, before any results. Source text
# is verbatim; the full meaning obligations are never weakened to fit the parser.
EXTERNAL=[
 ('density','https://www.usgs.gov/special-topics/water-science-school/properties-water','Ice is less dense than liquid water which is why your ice cubes float in your glass.',['ice less dense than liquid water','lower density explains floating of ice cubes in glass'],[],[]),
 ('atmosphere','https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/mars/','Mars has a thin atmosphere composed almost entirely of carbon dioxide.',['Mars has atmosphere','atmosphere thin','main composition carbon dioxide'],[],[]),
 ('solar','https://www.energy.gov/cmei/systems/solar-photovoltaic-performance-and-efficiency-basics','Not all of the sunlight that reaches a PV cell is converted into electricity. In fact, most of it is lost.',['not all incident sunlight converted into electricity','most incident sunlight lost','it refers to incident sunlight'],[],[]),
 ('hygiene','https://www.cdc.gov/clean-hands/faq/','Both bar and liquid soap work well to remove germs.',['bar and liquid soap each effective for removing germs'],[],[]),
 ('rings','https://science.nasa.gov/earth/facts/','Earth has no rings.',['Earth has zero rings'],[atom('count',subject=K('earth'),object=K('ring'),count=Number(0))],[atom('count',subject=K('earth'),object=K('ring'),count=Number(1))]),
 ('water','https://www.usgs.gov/special-topics/water-science-school/text-description-usgs-water-cycle-diagram','Pools store water.',['pools store water'],[atom('store',subject=K('pool'),object=K('water'))],[atom('store',subject=K('water'),object=K('pool'))]),
 ('gases','https://science.nasa.gov/moon/lunar-atmosphere/','The Moon’s atmosphere contains about one million billion (10^{15}) times fewer molecules per cubic centimeter than Earth’s does.',['lunar atmosphere has approximately 10^15 times fewer molecules per unit volume than terrestrial atmosphere'],[],[]),
]
def external():
 from benchmark import claims
 rows=[]
 for label,url,text,obligations,queries,foils in EXTERNAL:
  with Engine() as e:
   t=time.perf_counter();e.read(text);dt=(time.perf_counter()-t)*1000
   def safe(n):
    try:return {'query':encode(n),**check(e,n)}
    except (Gap,ValueError,KeyError) as ex:return {'query':encode(n),'status':'unknown','complete':False,'verified':False,'error':str(ex)}
   rows.append({'label':label,'url':url,'text':text,'obligations':obligations,'read_ms':dt,'sources':[{'text':r['text'],'claims':[encode(n) for n in claims(e,i)],'gaps':[g for g in e.w.gaps if g['step']==i]} for i,r in enumerate(e.records,1)],'grounding':e.grounding_report()['sources'],'probes':[safe(q) for q in queries],'foils':[safe(q) for q in foils]})
 return rows
def main():
 modes=sys.argv[2:] or ['external','native'];r={'profile':Engine.PROFILE,'summary':{}}
 if 'native' in modes:
  d=masked();r['native']=d;r['summary']['native']={str(f):{'cases':len(rs),'resolved':sum(x['resolved'] for x in rs),'exact_clarifications':sum(x['question_exact'] for x in rs),'initial_claims':sum(x['initial_claims'] for x in rs),'median_read_ms':round(statistics.median(x['initial_read_ms'] for x in rs),3)} for f in sorted({x['masked_fraction'] for x in d}) if (rs:=[x for x in d if x['masked_fraction']==f])}
 if 'external' in modes:
  x=external();r['external']=x;r['summary']['external']={'sentences':sum(len(y['sources']) for y in x),'status':{s:sum(z['status']==s for y in x for z in y['grounding']) for s in ['grounded','partial','unresolved']},'verified_positive':sum(passed(q) for y in x for q in y['probes']),'positive_total':sum(len(y['probes']) for y in x),'verified_foils':sum(passed(q) for y in x for q in y['foils']),'foil_total':sum(len(y['foils']) for y in x)}
 Path(sys.argv[1]).write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n');print(json.dumps(r['summary'],indent=2))
if __name__=='__main__':main()
