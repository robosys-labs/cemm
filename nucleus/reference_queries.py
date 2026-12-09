"""Finite reference alternatives remain constraints in native questions.

Decoder holes denote a bounded set of source-owned candidates. They are not
answer variables. Shared answers are obtained by asking the same selector of
every compatible candidate, using ordinary native conjunction and proof.
"""
from .model import Form, Ref, Var, encode
from .reasoning import free_vars, semantic_key, substitute
from .grounding import constraints


def constrain(world, node, domains=None, *, limit=128, max_alternatives=32):
    from .world import Gap
    available={**getattr(world,'_decode_open_domains',{}),**world.holes}
    if domains is not None:available.update(domains)
    variables=free_vars(node)
    missing=[v for v in variables if v.name.startswith('@hole') and v not in available]
    if missing:
        raise Gap('reference_domain_missing',{'variables':encode(sorted(missing,key=lambda v:v.name))})
    selected=[available[v] for v in variables if v in available]
    if not selected:return node,None
    selected.sort(key=lambda d:(len(d.candidates),d.variable.name))
    rows=[]
    for domain in selected:
        candidates=[]
        for ref,score,compatible in domain.candidates:
            if compatible is False:continue
            if not isinstance(ref,Ref) or ref not in world.entities:
                raise Gap('stale_reference_domain',{'variable':encode(domain.variable),'candidate':encode(ref)})
            candidates.append({'reference':encode(ref),'score':score,
                'compatible':compatible,'label':world.entities[ref].label,
                'introduced_by':world.entities[ref].introduction})
        if not candidates:raise Gap('incompatible_reference_domain',{'label':domain.label})
        rows.append({'variable':encode(domain.variable),'label':domain.label,
                     'expected':domain.expected,'candidates':candidates})
    solutions={};work=0

    def visit(index,current,bindings):
        nonlocal work
        if index==len(selected):
            solutions.setdefault(semantic_key(current),(current,dict(bindings)))
            if len(solutions)>max_alternatives:raise Gap('reference_query_budget',{'domains':rows,'work':work})
            return
        domain=selected[index]
        for ref,_,compatible in domain.candidates:
            if compatible is False:continue
            work+=1
            if work>limit:raise Gap('reference_query_budget',{'domains':rows,'work':work})
            candidate=substitute(current,{domain.variable:ref})
            if constraints(world,candidate):
                visit(index+1,candidate,{**bindings,domain.variable.name:encode(ref)})

    visit(0,node,{})
    if not solutions:raise Gap('incompatible_reference_domain',{'domains':rows})
    values=list(solutions.values())
    target=values[0][0] if len(values)==1 else Form('and',tuple(value for value,_ in values))
    receipt={'kind':'finite_reference_selection' if len(values)==1 else 'common_reference_information',
             'literal_query':encode(node),'selected_query':encode(target),
             'domains':rows,'alternatives':[{'query':encode(value),'bindings':bindings}
                                          for value,bindings in values],
             'reference_ambiguous':len(values)>1,'search_complete':True,'work':work,
             'selection':'compatible_owned_candidates; no unrestricted reference variable'}
    return target,receipt


def attach(answer, receipt):
    if receipt is None:return answer
    answer={**answer,'reference_resolution':receipt}
    answer.setdefault('query_interpretation',receipt)
    if receipt['reference_ambiguous']:
        # A proof of common information does not decide which individual was
        # intended. Keep that unresolved choice independent of useful support.
        answer['complete']=False
        answer['reference_ambiguous']=True
    return answer


def unavailable(world,node,exc):
    return {'status':'unknown','query':encode(node),'query_open':True,
            'query_gap':str(exc),'detail':exc.detail,'bindings':[],
            'complete':False,'native_complete':False,'proof_verified':False,
            'premise_derivation_valid':False,'projection':{},'trace':{},
            'gaps':list(world.gaps),'reference_ambiguous':True}
