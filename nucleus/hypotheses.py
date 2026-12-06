"""Bounded interpretation proposals ranked by the current native substrate.

Weights are normalized heuristic preferences over all eligible alternatives,
not calibrated truth probabilities. This module never admits a claim or effect.
"""
from math import exp, log1p
from .model import Atom, Form, Ref, atom, decode, encode
from .grounding import atoms, constraints, digest
from .transitions import effects, role_shape, role_types, guard_checks, validated_writes, actual_instance
from .world import Gap


def _finish(gap,rows,limit):
    for row in rows:
        row['score']=round(sum(row['features'].values()),8)
        row['evidence']=sorted(set(row['evidence']))
        row.update(target=gap['detail'].get('target',digest(gap)),input=gap['input'],step=gap['step'],
                   status='hypothesis',weight_kind='uncalibrated_eligible_alternatives')
        row['id']=digest([gap['input'],gap['detail'],row])
    rows.sort(key=lambda row:(-row['score'],row['id']))
    count=len(rows)
    if rows:
        denominator=sum(exp(row['score']-rows[0]['score']) for row in rows)
        for row in rows:
            row['weight']=exp(row['score']-rows[0]['score'])/denominator
            row['candidate_pool_size']=count
    retained=sum(row['weight'] for row in rows[:limit])
    for row in rows[:limit]:row['retained_mass']=retained;row['omitted_mass']=1.-retained
    return rows[:limit]


def _near(a,b):
    """One bounded spelling edit supplies a weak hint, never a word meaning."""
    if min(len(a),len(b))<4 or abs(len(a)-len(b))>1:return False
    if len(a)==len(b):return sum(x!=y for x,y in zip(a,b))==1
    if len(a)>len(b):a,b=b,a
    i=0
    while i<len(a) and a[i]==b[i]:i+=1
    return a[i:]==b[i+1:]


def _reference(world,gap,limit):
    rows=[];detail=gap['detail']
    if len(detail.get('alternatives',[]))>64:raise Gap('hypothesis_reference_budget')
    domains={d['variable']['name']:d for d in detail.get('domains',[])}
    for alternative in detail.get('alternatives',[]):
        meaning=decode(alternative['meaning'])
        if not constraints(world,meaning):continue
        scores=[];evidence=[];features={}
        for variable,name in alternative['bindings'].items():
            matching=[r for r in domains.get(variable,{}).get('domain',[]) if r['ref']['name']==name]
            if matching:
                scores.append(log1p(4*matching[0]['score']));evidence.append(matching[0]['introduced_by'])
        features['retrieval_context']=sum(scores)/max(1,len(scores))
        features['known_state_address']=0.;features['known_capability']=0.
        for node in atoms(meaning):
            roles=dict(node.roles);subject=roles.get('subject')
            if node.predicate=='state':
                values=world.values(subject,roles.get('dimension'),gap['step']-1)
                if values:
                    features['known_state_address']+=1.;evidence.extend(tr for _,tr in values)
            for tr,(claim,_) in world.claims.items():
                if world.traces[tr].step>=gap['step']:continue
                if isinstance(claim,Form) and claim.op=='capable' and any(a.predicate==node.predicate and dict(a.roles).get('subject')==subject for a in atoms(claim.args[0])):
                    features['known_capability']+=2.;evidence.append(tr)
        rows.append({'kind':'reference','bindings':alternative['bindings'],'candidate_meaning':encode(meaning),
                     'features':features,'evidence':evidence})
    return _finish(gap,rows,limit)


def marked_native_roles(spec, roles, *, patterns=False):
    """Activate native argument addresses from an owned, unresolved marker.

    Use existing frame contracts, not lexical action identity. Never drop
    an argument, invent a required role, or confuse a marker with a role.
    Multiple matching addresses are independent hypotheses.
    """
    attachment=roles.get('attachment')
    if not isinstance(attachment,Atom) or attachment.predicate!='marked_argument':
        return (roles,) if role_shape(spec,roles) else ()
    parts=dict(attachment.roles)
    if set(parts)!={'marker','value'} or not isinstance(parts['marker'],str):return ()
    marker=parts['marker'];plain={k:v for k,v in roles.items() if k!='attachment'}
    addresses=set()
    if marker in spec.get('marked_roles',{}):addresses.add(spec['marked_roles'][marker])
    addresses.update(r for r,a in spec.get('adjuncts',{}).items() if marker in a.get('markers',()))
    if patterns:
        # The native pattern already declares the same role address. Do
        # not require a duplicate marked_roles entry to activate it.
        pattern=spec.get('pattern',())
        addresses.update(b for a,b in zip(pattern,pattern[1:])
                         if isinstance(a,list) and marker in a and isinstance(b,str) and b in role_types(spec))
    out=[]
    for address in sorted(addresses):
        if address in plain:continue
        mapped={**plain,address:parts['value']}
        if role_shape(spec,mapped):out.append(mapped)
    return tuple(out)


def contextual_action_activation(world, fragment, *, owners=(), limit=16, patterns=False, descriptive=False):
    """Native frame retrieval from an unresolved action's semantic operands.

    No surface alias, event, or capability is learned. Only retained marked
    arguments activate compatible native role contracts. Alternative owners
    must be supplied by the same source tree, not invented by this function.
    A missing type is not a contradiction. A compatible role is evidence for
    candidate generation, not verification of the unknown lexical sense.
    """
    if not isinstance(fragment,Atom) or fragment.predicate!='unresolved_action':return [],False
    roles=dict(fragment.roles);surface=roles.pop('surface',None)
    if not isinstance(surface,str) or not isinstance(roles.get('attachment'),Atom):return [],False
    original=roles.get('subject')
    if not isinstance(original,Ref) or original.sort!='kind':return [],False
    if len(world.seed['frames'])>256:return [],True
    rows=[]
    for owner in dict.fromkeys((original,*owners)):
        if not isinstance(owner,Ref) or owner.sort!='kind':continue
        for frame,spec in sorted(world.seed['frames'].items()):
            if (spec.get('stative') and not descriptive) or not spec.get('forms'):continue
            for mapped in marked_native_roles(spec,{**roles,'subject':owner},patterns=patterns):
                meaning=atom(frame,**mapped)
                if not constraints(world,meaning):continue
                # Role compatibility is contextual evidence, not a score
                # that certifies the verb's meaning or the subject's identity.
                fit={r:world.compatibility(v,role_types(spec)[r]) for r,v in mapped.items()}
                rows.append({'meaning':meaning,'surface':surface,'owner':owner,'original_owner':original,
                             'role_compatibility':fit,
                             'type_traces':{r:list(world.type_paths(v).get(Ref(role_types(spec)[r],'kind'),()))
                                            for r,v in mapped.items() if isinstance(v,Ref) and fit[r] is True},
                             'marker':dict(roles['attachment'].roles)['marker']})
                if len(rows)>limit:return rows[:limit],True
    return rows,False


def candidate_hypotheses(world,gap,limit=5):
    """Rank a retained action/reference gap without changing its native world.
    Exact role/known disjointness constraints eliminate impossible readings.
    Similar spelling, plausible transitions and co-occurrences remain defeasible.
    """
    if type(limit) is not int or not 1<=limit<=16:raise Gap('hypothesis_budget')
    if gap['reason']=='ambiguous_reference':return _reference(world,gap,limit)
    if not gap['reason'].startswith('unknown_action:'):return []
    if len(world.seed['frames'])>256:raise Gap('hypothesis_frame_budget')
    surface=gap['reason'].split(':',1)[1]
    if surface in {'and','or','the','a','an','which','that','to','of','in','until','before','after'}:return []
    from .reasoning import semantic_key
    fragment=decode(gap['detail'].get('meaning'))
    fragments={semantic_key(n):n for n in atoms(fragment)
               if n.predicate=='unresolved_action' and dict(n.roles).get('surface')==surface}
    if len(fragments)!=1:return []
    roles=dict(next(iter(fragments.values())).roles);roles.pop('surface')
    from .language import word_candidates
    from .acquisition import expected_action_candidates
    hints={c['frame']:c for c in word_candidates(world,surface)}
    for prefix,relation in world.seed.get('word_parts',{}).items():
        if not surface.startswith(prefix):continue
        for form,frame in world.forms.items():
            if _near(surface[len(prefix):],form):hints.setdefault(frame,{'relation':relation,'approximate':True})
    expected={c['frame']:c for c in expected_action_candidates(world,gap)}
    stems=set()
    for ending in ('ing','ed','ies','es','s'):
        if surface.endswith(ending) and len(surface)>len(ending)+2:
            stem=surface[:-len(ending)];stems.update((stem,stem+'e',stem[:-1] if len(stem)>1 and stem[-1]==stem[-2] else stem))
            if ending=='ies':stems.add(stem+'y')
    # Outcome observations are local, direct evidence, not inferred state or
    # remote future events. They may change a ranking, never establish causation.
    # Present state cannot rule out a future, possible or requested action.
    # Associate local pre/post observations only with an unscoped past-form
    # action candidate in an explicitly ordered episode.
    state_context=world.chronological and isinstance(fragment,Atom) and fragment.predicate=='unresolved_action' and surface.endswith('ed')
    step=gap['step'];rows=[]
    def observed(ref,slot,at):
        values=world.values(ref,slot,at)
        return [(v,tr) for v,tr in values if world.traces[tr].rule=='source_meaning' and world.traces[tr].step==at]
    source_roles=roles
    for frame,spec in world.seed['frames'].items():
        if spec.get('stative') or not spec['forms']:continue
        for roles in marked_native_roles(spec,source_roles):
            meaning=atom(frame,**roles)
            if not constraints(world,meaning):continue
            features={'typed_roles':0.,'word_parts':(.75 if hints[frame].get('approximate') else 2.) if frame in hints else 0.,
                      'inflection':2. if stems.intersection(spec['forms']) else 0.,'form_similarity':1.5 if any(_near(surface,f) for f in spec['forms']) else 0.,
                      'possible_change':0.,'guard_context':0.,'observed_agreement':0.,'observed_contradiction':0.,'experience':0.}
            evidence=[];reject=False
            for role,kind in role_types(spec).items():
                if role not in roles:continue
                ref=roles[role]
                if kind!='entity' and world.compatibility(ref,kind) is True:
                    features['typed_roles']+=.5
                    if isinstance(ref,Ref):evidence.extend(world.type_paths(ref).get(Ref(kind,'kind'),()))
            read=lambda r,d:world.values(r,d,step-1)
            guards=guard_checks(spec,roles,read) if state_context else []
            for guard in guards:
                if guard['status']=='violated':reject=True;break
                if guard['status']=='satisfied':
                    evidence.extend(guard['evidence']);features['guard_context']+=.5
            if reject:continue
            try:writes=validated_writes(world.seed,effects(world.seed,spec,roles,read),lambda r:actual_instance(world,r,step-1),read) if state_context else []
            except (Gap,KeyError,TypeError,ValueError):writes=[]
            for ref,slot,value,_ in writes:
                prior=world.values(ref,slot,step-1)
                if len({v for v,_ in prior})==1 and prior[0][0]!=value:
                    features['possible_change']+=.5;evidence.extend(tr for _,tr in prior)
                after=observed(ref,slot,step+1) if world.chronological else []
                if len({v for v,_ in after})==1:
                    features['observed_agreement' if after[0][0]==value else 'observed_contradiction']+=4. if after[0][0]==value else -6.
                    evidence.extend(tr for _,tr in after)
            if frame in expected:
                hint=expected[frame];features['experience']=2.*hint['support']/hint['opportunities'];evidence.extend(hint['evidence'])
            completed=surface.endswith('ed');forms=[f for f in spec['forms'] if f in world.seed['completed_forms']]
            chosen=forms[0] if completed and forms else spec['forms'][0]
            rows.append({'kind':'action','unknown_surface':surface,'surface':chosen,'frame':frame,'completed':completed and bool(forms),
                         'candidate_meaning':encode(meaning),'features':features,'evidence':evidence,
                         'word_relation':hints.get(frame,{}).get('relation')})
    return _finish(gap,rows,limit)


def conditional_nominal_support(world,query,limit=4):
    """Evaluate relevant open nominal premises using the native proof engine.

    A counterfactual proof is neither an admitted type nor verified source
    support. Each isolated fork tests one existing candidate (no combinations,
    no synthetic evidence in the actual world). Only return proofs that use
    both the assumed premise and genuine source evidence for the conclusion.
    """
    from .relational import active_gaps,kind_evidence
    from .nominals import references
    from .reasoning import semantic_key
    refs=references(query)
    if not refs:return []
    rows=[];seen=set();attempted=0
    for gap in active_gaps(world,world.step):
        if gap['reason']!='unresolved_nominal_modifier':continue
        detail=gap['detail']
        if detail.get('blocked'):continue
        candidate=decode(detail.get('candidate'))
        if not isinstance(candidate,Atom) or candidate.predicate!='isa':continue
        roles=dict(candidate.roles);sub=roles.get('subject');head=roles.get('kind')
        if not all(isinstance(r,Ref) and r.sort=='kind' for r in (sub,head)):continue
        if candidate in seen:continue
        seen.add(candidate)
        if sub not in refs and not any(kind_evidence(world,head,r.name,world.step)[0] is True for r in refs):continue
        if any(isinstance(n,Form) and n.op=='not' and semantic_key(n.args[0])==semantic_key(candidate) for _,n,_ in world.assertions):continue
        if attempted>=limit:break
        attempted+=1
        trial=world.fork();trial.step+=1;trial.input_id='counterfactual:'+digest(candidate)
        trial.interpretation_refs.clear();trial.holes.clear()
        try:
            trial.admit(candidate,'Counterfactual nominal premise (not source evidence).')
            answer=trial.ask(query)
        except Gap:continue
        if answer.get('status')!='supported' or not answer.get('proof_verified') or not answer.get('transition_audit',{}).get('valid'):continue
        trace=answer.get('trace',{});inputs={t['input'] for t in trace.values()}
        if trial.input_id not in inputs or gap['input'] not in inputs:continue
        rows.append({'status':'conditional','premise':encode(candidate),'conclusion':answer['query'],
                     'conditional_proof_verified':True,'support_verified':False,
                     'source_inputs':sorted(inputs-{'seed',trial.input_id}),
                     'target':detail.get('target'),'source_trace':{k:v for k,v in trace.items() if k in world.traces}})
    return rows
