"""Frozen-runtime trials: constructed recursive concept dependencies and fresh public prose.
All gold obligations fixed before running either version. No vocabulary lessons.
Unmapped obligations count as failures. Grounding is measured before each read.
"""
import sys, json, random, hashlib
from pathlib import Path
from cemm_grounded import Engine, Ref, atom
from cemm_grounded.model import encode
from cemm_grounded.inspection import source_coverage
from cemm_grounded.reading import split_units
from diagnose21 import check, source_reasoner, fingerprints
K=lambda name:Ref(name,'kind')
def isa(s,k):return atom('isa',subject=K(s),kind=K(k))
def motion(s,r):return atom('motion',subject=K(s),route=K(r))
def probe(label,p=None,f=None):return {'label':label,'query':p,'foil':f}
EXTERNAL=[
 ('NASA comet','https://science.nasa.gov/eclips/resources/glossary/',
  'A comet is a small object found in the solar system. It is made mostly of ice, cosmic dust, and rock.',
  [[probe('comet is an object',isa('comet','object'),isa('object','comet')),probe('small size'),probe('found in the solar system')],
   [probe('it refers to comet; material composition and predominance of ice, cosmic dust and rock')]]),
 ('NOAA tsunami','https://www.noaa.gov/explainers/us-tsunami-warning-system',
  'A tsunami is one of the most powerful and destructive natural forces. It is a series of waves caused by a large and sudden displacement of the ocean.',
  [[probe('tsunami is a natural force',isa('tsunami','natural force'),isa('natural force','tsunami')),probe('high power and destructiveness')],
   [probe('it refers to tsunami; series of waves'),probe('large sudden ocean displacement causes those waves')]]),
 ('DOE battery','https://www.energy.gov/science/doe-explainsbatteries',
  'Batteries and similar devices accept, store, and release electricity on demand.',
  [[probe('batteries and similar devices accept electricity'),probe('store electricity'),probe('release electricity on demand')]])]
def generated():
    rng=random.Random(240511)
    nonce=lambda:'z'+''.join(rng.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(7))
    out=[]
    for head in ('space','air','room','river'):
        a,b=nonce(),nonce();compound=b+' '+head
        out.append(('motion_dependency',[f'A machine travels through {compound}.',f'{compound.capitalize()} is {head}.'],[(0,probe('original motion',motion('machine',compound),atom('go',subject=K('machine'),destination=K(compound)))),(1,probe('later classification',isa(compound,head),isa(head,compound)))]))
    for head in ('space','air','water','device'):
        a,b,c=nonce(),nonce(),nonce();compound=b+' '+head
        out.append(('recursive_dependency',[f'A {a} is {compound}.',f'A {c} is {a}.',f'{compound.capitalize()} is {head}.'],[(0,probe('first classification',isa(a,compound),isa(compound,a))),(1,probe('recursive classification',isa(c,head),isa(head,c)))]))
    for child,head in [('heat','energy'),('ice','solid'),('machine','device'),('air','gas')]:
        a,b=nonce(),nonce()
        out.append(('constituent_dependency',[f'A {a} is {b} {head}.',f'{b.capitalize()} is {child}.'],[(0,probe('inherited category',isa(a,head),isa(head,a))),(0,probe('constituent identity',isa(a,b),isa(b,a)))]))
    return out

def evaluate(texts,obligations):
    with Engine() as e:
        reads=[];initial=[]
        for i,t in enumerate(texts):
            cov=source_coverage(e.w,t);e.read(t)
            row=e.grounding_report()['sources'][-1]
            reads.append({'text':t,'input':row['input'],'before':cov,'immediate_status':row['status']})
            view=source_reasoner(e,row['input'])
            for index,p in obligations:
                if index==i: initial.append(score(e,view,p,index))
        final=[]
        for index,p in obligations:
            final.append(score(e,source_reasoner(e,reads[index]['input']),p,index))
        for r,row in zip(reads,e.grounding_report()['sources']):
            r['final_status']=row['status'];r['after']=source_coverage(e.w,r['text']);r['gaps']=row['gaps']
        return {'reads':reads,'initial_probes':initial,'final_probes':final,'all_verified':all(p['passed'] for p in final),'actual_events':len(e.w.events),'concrete_entities':len(e.w.entities)}
def score(e,view,p,index):
    yes,no=check(e,p['query'],view),check(e,p['foil'],view)
    return {'source_index':index,'obligation':p['label'],'positive':yes,'foil':no,'passed':yes['source_support'] and yes['complete_verified'] and not no['sound_support']}
def summarize(rows):
    reads=[x for r in rows for x in r['reads']];a=[p for r in rows for p in r['initial_probes']];b=[p for r in rows for p in r['final_probes']]
    def counts(rs):
        return {'words':sum(r['before']['word_count'] for r in rs),'available':sum(r['before']['available_words'] for r in rs),'content_words':sum(r['before']['nonfunction_words'] for r in rs),'content_available':sum(r['before']['available_nonfunction_words'] for r in rs)}
    return {'cases':len(rows),'all_verified_cases':sum(r['all_verified'] for r in rows),'sentences':len(reads),'coverage':counts(reads),'first_sentence_coverage':counts([r['reads'][0] for r in rows]),'initial_verified':sum(p['passed'] for p in a),'final_verified':sum(p['passed'] for p in b),'obligations':len(b),'mapped':sum(p['positive']['mapped'] for p in b),'mapped_foils':sum(p['foil']['mapped'] for p in b),'supported_foils':sum(p['foil']['sound_support'] for p in b),'actual_events':sum(r['actual_events'] for r in rows),'concrete_entities':sum(r['concrete_entities'] for r in rows),'final_status':{s:sum(x['final_status']==s for x in reads) for s in ['grounded','partial','unresolved']}}
if __name__=='__main__':
    result={'profile':Engine.PROFILE,'runtime_sha256':fingerprints(),'evaluator_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'evaluation_note':'Constructed mechanism trial plus small purposive external sample selected after runtime freeze; not a representative estimate. Source-backed proofs only; no explicit lessons.'}
    for name,scenarios in [('constructed',[(n,None,t,g) for n,t,g in generated()]),('external',[(n,u,split_units(t),[(i,p) for i,ps in enumerate(g) for p in ps]) for n,u,t,g in EXTERNAL])]:
        rows=[]
        for n,u,t,g in scenarios:
            r=evaluate(t,g);r.update(case=n,url=u);rows.append(r)
        result[name]={'summary':summarize(rows),'rows':rows}
    Path(sys.argv[1]).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps({n:result[n]['summary'] for n in ('constructed','external')},indent=2))
