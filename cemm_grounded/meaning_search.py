"""Experimental meaning-first search over existing native contracts.

A source token is evidence, not a proposition. The search proposes local
semantic roots, tests them in isolated worlds, and ranks them. It is not a
second parser or an admission path. Every omitted span remains a dependency.
Scores are preferences, never truth probabilities; unsearched scope is open.
"""
from dataclasses import dataclass
from itertools import product
from .language import Grounder, ARTICLE, BE, HAVE, AUX, PRONOUN, FUNCTION_WORDS, alternate_frames, check_lexical_domains, explicit_past_surface, proper_name_words, nominal_surface, surface_frame_options, destination_role, bare_destination, lexical_frame
from .grounding import constraints, role_assignments, atoms
from .model import Ref, Var, Atom, Form, Number, atom, encode, decode
from .reasoning import semantic_key, WorkLimit
from .world import Gap
from .audit import verify_transitions
from .transitions import guard_checks, actual_instance, state_rows

# Structural boundary evidence only. No topic vocabulary, dependency trees,
# teacher annotations, or source-specific extraction templates.
JOIN={'and','or'}
SCOPE={'if','unless','whether','although','though','because','while','when','before','after','not','never','no','neither','nor','only','without','except','rather','instead','perhaps','maybe','possibly','almost'}
MARKERS=FUNCTION_WORDS-ARTICLE-JOIN
PUNCT={',',';',':','—','–','-'}
# Temporal adjuncts can qualify an existing relation without becoming
# part of the identity of its actor. They remain deferred source evidence.
TEMPORAL_ADJUNCTS={'once','previously','recently','already','sometimes','often','usually','then'}


def surface_evidence(tokens,indices,anchor=None):
    """Count content/role evidence, not the number of grammar tokens.

    Articles and punctuation do not outweigh the actor or relation. This is
    a ranking heuristic, not a probability or a scope/admission rule.
    """
    return sum(1.0 if i==anchor else .05 if str(tokens[i]).lower() in ARTICLE|PUNCT else .35 if str(tokens[i]).lower() in FUNCTION_WORDS|TEMPORAL_ADJUNCTS else .75 for i in set(indices))

@dataclass(frozen=True)
class Operand:
    ref: Ref
    indices: tuple
    count: int|None=None
    evidence: int=0
    binding: str=""

@dataclass(frozen=True)
class Candidate:
    node: Atom|Form
    indices: tuple
    anchor: int
    sense: str
    occurrence: bool=False
    prior: float=0.
    scope_open: bool=False
    lexical_support: bool=True
    bindings: tuple=()
    context_indices: tuple=()



def activate_source(world,text,index=None,*,context=None,limit=96,role_limit=64):
    """Source-addressed lexical and nominal activation before proposition search.

    A mention licenses a *candidate operand*, never an entity introduction,
    type assertion or event. Preserve competing native senses and open role
    requirements. Span ownership survives failure of every clause decoder.
    """
    from .inspection import lexical_index
    g=Grounder(world);ts=g.tokens(text);low=[str(t).casefold() for t in ts]
    out={'mentions':[], 'anchors':[], 'open_contracts':[], 'nominal_constraints':[], 'exhausted':False}
    if world.chronological or getattr(world,'language_adapter','en')!='en' or not ts or len(ts)>limit:return out
    index=lexical_index(world) if index is None else index
    context=context or {};prior=context.get('@nominal_sources',{});group_sources=context.get('@group_sources',{})
    prior_labels={r.name:r for r in prior}
    category_sources=context.get('@category_sources',{})
    attention=context.get('@attention',{})
    from .meaning_graph import attention_receipt
    out['prior_attention']=attention_receipt(attention)
    def span(a,b):return (ts[a].start,ts[b-1].end)
    def label(a,b):return text[ts[a].start:ts[b-1].end]
    def alpha(w):return bool(w) and all(x.isalpha() for x in w.split('-'))
    modal=set(world.seed['modal_forms']);nonhead=set(world.seed.get('non_head_modifiers',()))
    discourse={'this','these','those','my','your','his','her','its','our','their','here','there','then'}
    fence=FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN|PUNCT|SCOPE|modal|discourse|TEMPORAL_ADJUNCTS|{w for table in ('spatial_relation_surfaces','topology_surfaces','direction_surfaces','open_locative_attachments') for w in world.seed.get(table,{}) if ' ' not in w}
    def nominal_word(w):
        return alpha(w) and w not in fence and (w not in world.forms or w in world.seed['kinds']) and w not in world.seed['completed_forms']
    mentions={}
    def mention(a,b,reason,*,count=None):
        if not 0<=a<b<=len(ts) or not all(nominal_word(w) for w in low[a:b]):return
        # A single bare known property need not be a nominal sense.
        if reason=='lexical_kind' and low[a] in world.seed.get('properties',{}) and b-a==1:return
        if b-a==1 and low[a] in world.seed.get('quantity_surfaces',{}):return
        if reason!='lexical_kind' and (low[b-1] in world.seed.get('properties',{}) or low[b-1] in nonhead):return
        try:r=Ref(g.kind(ts[a:b],allow_label=True),'kind')
        except Gap:return
        if world.compatibility(r,'entity') is False:return
        # Unknown inflected verbs at the edge of a candidate nominal do not
        # count as independent evidence for a noun reading.
        if r.name not in world.seed['kinds'] and reason!='lexical_kind':
            if low[b-1].endswith(('ed','ing')):return
            # A post-head adverb cannot close a compound noun merely because
            # its action has not yet been composed. Keep the shorter nominal
            # and the modifier's scope alternative independently addressable.
            if b-a>1 and low[b-1].endswith('ly') and g.nominal_head(low[b-1]) not in world.seed['kinds']:return
        key=(r,span(a,b));row=mentions.setdefault(key,{'reference':encode(r),'span':span(a,b),'surface':label(a,b),'reasons':[], 'asserted':False})
        if reason not in row['reasons']:row['reasons'].append(reason)
        if r in prior:row['prior_units']=prior[r]
        if count is not None:row['count_hypothesis']=count
    # The existing lexical index supplies native meanings. No extra vocabulary
    # or distributional proxy is introduced. Preserve overlapping senses.
    for a in range(len(ts)):
        for b in range(a+1,min(len(ts),a+4)+1):
            if not all(alpha(w) or w.isdecimal() for w in low[a:b]):break
            surface=' '.join(low[a:b]);senses=index.get(surface,())
            if not senses and b-a==1:
                senses=[x for x in index.get(g.nominal_head(low[a]),()) if x['role']=='kind']
            senses=[x for x in senses if x['role']!='function']
            if surface in prior_labels:mention(a,b,'contextual_nominal')
            if not senses:continue
            out['anchors'].append({'span':span(a,b),'surface':label(a,b),'senses':senses})
            if any(x['role']=='kind' for x in senses):mention(a,b,'lexical_kind')
    # Delimited source operands survive even when their head has no known
    # category. The same Grounder.kind constructor used by search owns them.
    role_markers={m for spec in world.seed['frames'].values() for m in spec.get('marked_roles',{})}
    role_markers|={m for spec in world.seed['frames'].values() for part in spec.get('pattern',()) if isinstance(part,list) for m in part}
    role_markers|={'of'}|set(world.seed.get('topology_surfaces',{}))
    for i,w in enumerate(low):
        if w not in ARTICLE|role_markers and g.number(w) is None:continue
        a=i+1;count=g.number(w)
        explicit=a<len(ts) and low[a] in ARTICLE
        if explicit:a+=1
        if a<len(ts) and g.number(low[a]) is not None:count=g.number(low[a]);a+=1
        b=a
        while b<len(ts) and b-a<4 and nominal_word(low[b]):b+=1
        if b<len(ts) and b-a==4 and nominal_word(low[b]):continue
        if b>a and (w!='to' or explicit or ' '.join(low[a:b]) in prior_labels or ' '.join(low[a:b]) in world.seed['kinds']):mention(a,b,'delimited_nominal',count=count)
    # A native operation provides a local address for an opaque operand before
    # it has a learned category. Use its declared pattern, not proximity alone.
    for i,w in enumerate(low):
        if w not in world.forms:continue
        for f in surface_frame_options(world,w,ts[i+1:]):
            spec=world.seed['frames'][f];pattern=spec.get('pattern',())
            if not pattern or not isinstance(pattern[0],str) or pattern[0] not in spec['roles']:continue
            expected=spec['roles'][pattern[0]]
            if expected in {'meaning','reference','quantity'} or expected.startswith(('sort:','quantity:')):continue
            a=i+1
            if a<len(ts) and low[a] in ARTICLE:a+=1
            b=a
            while b<len(ts) and b-a<4 and nominal_word(low[b]):b+=1
            if (b>a and not any(w in world.seed.get('direction_surfaces',{}) for w in low[a:b])
                    and not any(g.nominal_head(w) in world.seed['kinds'] for w in low[a:b-1])
                    and (b==len(ts) or not nominal_word(low[b]))):mention(a,b,'native_role_nominal')
    # Native valency supplies bare operands too; do not lose an operand
    # understood by Grounder merely because it lacks a nominal determiner.
    for i,w in enumerate(low):
        if w not in world.forms:continue
        end=next((k for k in range(i+1,len(ts)) if low[k] in PUNCT|JOIN|SCOPE),len(ts))
        tail=ts[i+1:end]
        for frame in surface_frame_options(world,w,tail):
            try:ref=bare_destination(world,world.seed['frames'][frame],tail)
            except Gap:continue
            if ref is None:continue
            a=i+1;key=(ref,span(a,end))
            row=mentions.setdefault(key,{'reference':encode(ref),'span':span(a,end),'surface':label(a,end),'reasons':[], 'asserted':False})
            if 'native_bare_locative' not in row['reasons']:row['reasons'].append('native_bare_locative')
    out['mentions']=list(mentions.values())
    # Activate every native operation contract with its exact source address.
    # Candidate role fillings are compatibility evidence only; unresolved
    # roles remain open. Neither argument order nor co-occurrence is proof.
    refs=[(decode(m['reference']),m) for m in out['mentions']]
    # Explicit names already introduced in the native source situation
    # activate their instance coordinates, not another opaque noun kind.
    # Leave collisions and competing lexical senses to ordinary search.
    named=[]
    if getattr(world,'situated_reading',False):
        labels={}
        for r,e in world.entities.items():
            if e.display:labels.setdefault(e.label,[]).append(r)
        for i,w in enumerate(low):
            if not str(ts[i])[0].isupper() or i and low[i-1] in ARTICLE or w in world.seed['kinds'] or w in world.forms:continue
            for b in range(i+1,min(len(ts),i+12)+1):
                matches=labels.get(nominal_surface(low[i:b]),())
                if len(matches)!=1 or not proper_name_words(ts[i:b]):continue
                r=matches[0];address=span(i,b)
                refs=[(k,m) for k,m in refs if tuple(m['span'])!=address or k.sort!='kind']
                row={'reference':encode(r),'span':address,'surface':label(i,b),'reasons':['named_identity'],'asserted':False}
                refs.append((r,row));named.append(row)
    out['named_references']=named
    # Reference hypotheses are activated even when their source unit had no
    # proposition. A counted plural domain supports a possible plural
    # antecedent; it is not a group existence or instance assertion.
    for i,w in enumerate(low):
        if w not in PRONOUN:continue
        candidates=list(context.get(w,()))
        if w in {'they','them'}:candidates.extend(group_sources)
        for r in dict.fromkeys(candidates):
            evidence=group_sources.get(r,()) if w in {'they','them'} else context.get('@activation_sources',{}).get(r,())
            refs.append((r,{'reference':encode(r),'span':span(i,i+1),'surface':label(i,i+1),
                'reasons':['contextual_reference'],'prior_units':prior.get(r,[]),'reference_sources':list(evidence),'asserted':False}))
    # Resolve demonstratives as source-local category references, not aliases.
    for i,w in enumerate(low[:-1]):
        if w not in {'this','these','those'}:continue
        b=i+1
        while b<len(ts) and b-i<=4 and nominal_word(low[b]):b+=1
        if b==i+1:continue
        try:label_ref=Ref(g.kind(ts[i+1:b],allow_label=True),'kind')
        except Gap:continue
        for r,owners in category_sources.get(label_ref,()):
            refs.append((r,{'reference':encode(r),'span':span(i,b),'surface':label(i,b),
                'reasons':['contextual_reference'],'prior_units':list(dict.fromkeys(x['unit'] for x in owners)),
                'reference_sources':owners,'asserted':False}))
    out['reference_hypotheses']=[m for _,m in refs if 'contextual_reference' in m['reasons']]
    for i,w in enumerate(low):
        if w not in world.forms:continue
        end=next((k for k in range(i+1,len(ts)) if low[k] in PUNCT|JOIN|SCOPE),len(ts))
        local_tail=ts[i+1:end]
        for f in surface_frame_options(world,w,local_tail):
            spec=world.seed['frames'][f];roles={}
            # Explicit optional arguments use the same native role contract.
            # An overt role may stay open; an absent optional role is not invented.
            types={**spec['roles'],**{role:item['kind'] for role,item in spec.get('adjuncts',{}).items()
                if any(marker in low[i+1:end] for marker in item.get('markers',()))}}
            for role,expected in types.items():
                candidates=[]
                if expected not in {'meaning','reference','quantity'} and not expected.startswith(('sort:','quantity:')):
                    for r,m in refs:
                        a,b=m['span'];left=b<=ts[i].start;right=a>=ts[i].end
                        if not left and not right or role=='subject' and not left or role!='subject' and not right:continue
                        fit=world.compatibility(r,expected)
                        if fit is False:continue
                        distance=ts[i].start-b if left else a-ts[i].end
                        # Role-marker evidence belongs to the native frame's
                        # declared argument pattern, not a guessed relation.
                        pattern=spec.get('pattern',());markers=set()
                        for j,part in enumerate(pattern[:-1]):
                            if isinstance(part,list) and pattern[j+1]==role:markers.update(part)
                        markers.update(k for k,v in spec.get('marked_roles',{}).items() if v==role)
                        markers.update(spec.get('adjuncts',{}).get(role,{}).get('markers',()))
                        before=[str(t).casefold() for t in ts if t.end<=a]
                        if before and before[-1] in ARTICLE:before=before[:-1]
                        # A native containment surface can satisfy a frame's
                        # location marker, but never its object/source role.
                        if expected=='place' and 'in' in markers:
                            markers.update(k for k,v in world.seed.get('topology_surfaces',{}).items() if v=='inside' and ' ' not in k)
                        marker=before[-1] if before and before[-1] in markers else None
                        row={'reference':encode(r),'span':m['span'],'fit':fit,'marker':marker,'prior_units':m.get('prior_units',[]),
                             'reference_sources':m.get('reference_sources',[]),'basis':m['reasons'],'prior_activation':round(attention.get(r,0.),6)}
                        row['role_activation']=round(attention.get(('role',f,role,r),0.)+.5*attention.get(('requires',r,expected),0.)+attention.get(r,0.),6)
                        candidates.append((not bool(marker) if markers else False,distance,fit is not True,repr(r),row))
                # Source ownership is evaluated by the joint native composer.
                # Do not truncate a role domain before ownership is known: a
                # crowded nearby span can otherwise hide the actual controller.
                # Attention orders work, never supplies a type or deletes a
                # competing reading. Overflow is explicitly an open domain.
                retained=sorted(candidates,key=lambda v:(v[0],-v[-1]['role_activation'],v[2],v[1],v[3]))
                if len(retained)>limit:
                    out['exhausted']=True
                    retained=retained[:limit]
                roles[role]={'requires':expected,'candidates':[v[-1] for v in retained],'open':True,'candidate_count':len(candidates),'domain_complete':len(retained)==len(candidates)}
            out['open_contracts'].append({'frame':f,'span':span(i,i+1),'roles':roles,'asserted':False,'prior_activation':round(attention.get(('frame',f),0.),6)})
    out['role_frontier']=role_frontier(world,ts,out,attention,limit=min(limit,role_limit,64))
    # Known descriptive restrictions inside a definite, positive matrix NP
    # are already semantic material. They need not wait for the matrix's
    # unknown predicate/value. Keep the complete remaining bearer label,
    # exact modifier ownership and unresolved rest; do not equate kinds.
    # This bounded projection deliberately does not cross modal, reported,
    # conditional, negative or disjunctive scope.
    report_forms={f for spec in world.seed.get('clause_frames',{}).values() for f in spec['forms']}
    unsafe=SCOPE|modal|nonhead|report_forms|{'or','but','according','allegedly','supposedly','fictional','fiction','story','dream','pretend','hypothetical','imagine','suppose','fake','former','apparent','possible','imaginary','"','“','”','‘','’',"'",';','?','!'}
    cuts=[i for i,w in enumerate(low) if w in BE]
    if low[0]=='the' and len(cuts)==1 and 3<=cuts[0]<len(ts)-1 and low[cuts[0]] in {'is','are'} and not set(low)&unsafe and not text.rstrip().endswith(('?','!')):
        cut=cuts[0];mods=[];a=1
        known=world.seed.get('properties',{});phase=world.seed.get('phase_descriptors',{})
        while a<cut-1:
            w=low[a]
            if w in known and w not in world.seed['kinds'] or 'prefix' in phase.get(w,()):mods.append(a);a+=1
            elif w==',' and mods:a+=1
            else:break
        if mods and a<cut and all(nominal_word(w) and w not in nonhead and not w.startswith(('non-','pseudo-')) for w in low[a:cut]):
            try:
                owner=Ref(g.kind(ts[a:cut],allow_label=True),'kind')
                trial=world.fork();gg=Grounder(trial);nodes=[]
                from .reasoning import free_vars
                for i in mods:
                    n=gg.pred(owner,[ts[cut],ts[i]],text,scoped=True)
                    if free_vars(n) or not constraints(trial,n) or not isinstance(n,Atom) or n.predicate not in {'isa','state'} or dict(n.roles).get('subject')!=owner:raise Gap('activation_modifier_not_state')
                    nodes.append(n)
                if trial.entities!=world.entities or trial.claims!=world.claims:raise Gap('activation_modifier_mutation')
                if nodes:
                    used={0,*mods,*range(a,cut)}
                    # The exact suffix labels are reference hypotheses for
                    # this definite source address only, not global aliases.
                    aliases=[]
                    for j in range(a+1,cut-1):
                        alias=g.kind(ts[j:cut],allow_label=True)
                        if alias!=owner.name:aliases.append(alias)
                    out['nominal_constraints'].append({'owner':encode(owner),'mention_span':span(0,cut),'aliases':aliases,
                        'meaning':encode(nodes[0] if len(nodes)==1 else Form('and',tuple(nodes))),
                        'selected':[span(j,j+1) for j in sorted(used)], 'deferred':[span(j,j+1) for j in range(len(ts)) if j not in used], 'asserted':False})
            except (Gap,WorkLimit,TypeError,ValueError,KeyError):pass
    return out

def role_frontier(world,ts,chart,attention,*,limit=64):
    """Native open terms over local role domains, prior to clause decoding.

    A variable is a missing operand, not an existential assertion. Source
    boundaries and native compatibility restrict domains; attention orders
    them. Scope remains open even if all operands have candidates.
    """
    low=[str(t).casefold() for t in ts];ix={t.start:i for i,t in enumerate(ts)};ends={t.end:i+1 for i,t in enumerate(ts)}
    frames=sorted(chart['open_contracts'],key=lambda f:(f['span'],-f['prior_activation'],f['frame']));positions=sorted({ix[f['span'][0]] for f in frames})
    out={'terms':[],'checks':0,'exhausted':chart['exhausted'],'asserted':False}
    if out['exhausted']:return out
    connectors=PUNCT|JOIN|SCOPE|{'which','who','that','as','but'}
    wrappers=AUX|BE|HAVE|set(world.seed['modal_forms'])|{'not'}|TEMPORAL_ADJUNCTS
    controllers={}
    scope_words=SCOPE|set(world.seed['modal_forms'])|set(world.seed['non_head_modifiers'])|{w for sp in world.seed.get('clause_frames',{}).values() for w in sp['forms']}|{'or','but','that','which','who','as','according','\"',"'",'“','”','‘','’'}
    for f in frames:
        j=ix[f['span'][0]];prev=max((k for k in positions if k<j),default=-1);nxt=min((k for k in positions if k>j),default=len(ts))
        shared=prev>=0 and bool(low[prev+1:j]) and all(w in {',','and'} for w in low[prev+1:j])
        # An immediately coordinated predicate may resume the preceding
        # controller even when that predicate had its own object. The
        # source composer still has to prove the lane boundaries and scope.
        if getattr(world,'situated_reading',False) and prev>=0 and low[j-1]=='and':shared=True
        boundary=max((k for k in range(j) if low[k] in connectors),default=-1)
        right=min((k for k in range(j+1,nxt) if low[k] in connectors),default=nxt)
        domains={};spec=world.seed['frames'][f['frame']]
        for role,d in f['roles'].items():
            candidates=[]
            for c in d['candidates']:
                a=ix.get(c['span'][0]);b=ends.get(c['span'][1]);r=decode(c['reference'])
                if a is None or b is None:continue
                if role=='subject':
                    # A known nominal head can remain a controller hypothesis
                    # even if a following adverb-shaped fragment has no sense.
                    # Its scope is unresolved, not assumed to be manner.
                    middle=low[b:j]
                    open_modifier=(getattr(world,'situated_reading',False) and len(middle)==1
                        and middle[0].endswith('ly') and middle[0] not in scope_words|JOIN|PUNCT
                        and middle[0] not in world.seed['kinds'] and middle[0] not in world.forms
                        and 'lexical_kind' in c['basis'] and world.compatibility(r,d['requires']) is True)
                    if not (a>max(prev,boundary) and b<=j and (all(w in wrappers for w in middle) or open_modifier)):continue
                    if open_modifier:c={**c,'open_modifier':True}
                else:
                    if not j<a<b<=right:continue
                    lead=a-1 if low[a-1] in ARTICLE else a
                    if c['marker']:
                        if lead<=j or low[lead-1]!=c['marker']:continue
                    elif (lead!=j+1 or not spec.get('pattern') or spec['pattern'][0]!=role):
                        if not (lead==a==j+1 and b==a+1 and destination_role(spec)==role and low[a] in world.seed.get('bare_locative_surfaces',())):continue
                score=attention.get(('role',f['frame'],role,r),0.)+c.get('prior_activation',0.)+.5*attention.get(('requires',r,d['requires']),0.)
                candidates.append({**c,'role_activation':round(score,6),'inherited':False})
            if role=='subject' and shared and not candidates:
                candidates=[{**c,'inherited':True} for c in controllers.get(prev,()) if world.compatibility(decode(c['reference']),d['requires']) is not False]
            candidates.sort(key=lambda c:(-c['role_activation'],-(c['span'][1]-c['span'][0]),repr(c['reference'])))
            domains[role]=candidates
            if role=='subject':controllers.setdefault(j,[]).extend(c for c in candidates if c not in controllers.get(j,[]))
        if not any(domains.values()):continue
        roles=list(domains);choices=[domains[r] or [None] for r in roles]
        for branch in product(*choices):
            if out['checks']>=limit:out['exhausted']=True;return out
            out['checks']+=1
            bound={r:c for r,c in zip(roles,branch) if c is not None}
            spans=[tuple(c['span']) for c in bound.values()]
            if any(a<d and c<b for i,(a,b) in enumerate(spans) for c,d in spans[i+1:]):continue
            try:term=lexical_frame(world,low[j],f['frame'],{r:decode(bound[r]['reference']) if r in bound else Var('@source:'+str(j)+':'+r,'any') for r in roles})
            except (Gap,ValueError,TypeError,KeyError):continue
            if not constraints(world,term):continue
            receipt={'frame':f['frame'],'anchor':f['span'],'meaning':encode(term),'bound':bound,
                'requirements':{r:f['roles'][r]['requires'] for r in roles},'open_roles':[r for r in roles if r not in bound],'scope_tokens':[(i,w) for i,w in enumerate(low) if w in scope_words],
                'activation':round(sum(c['role_activation'] for c in bound.values())+f['prior_activation'],6),'scope_open':True,'asserted':False}
            # A lexical modal with a directly addressed controller is an
            # operator over the incomplete native term, not a reason to drop
            # it. Reuse the normal native modal constructor; the remaining
            # scope and quantity/attachment spans remain deferred.
            used={j}
            for c in bound.values():
                k=ix[c['span'][0]];end=ends[c['span'][1]];used.update(range(k,end))
                if k and low[k-1] in ARTICLE:used.add(k-1);k-=1
                if k and c.get('marker')==low[k-1]:used.add(k-1)
            subject=bound.get('subject')
            if subject is not None and not subject['inherited'] and len(positions)==1:
                a=ix[subject['span'][0]];b=ends[subject['span'][1]];prefix=low[:a];middle=low[b:j]
                if (all(w in ARTICLE or Grounder(world).number(w) is not None for w in prefix)
                        and len(middle)==1 and middle[0] in world.seed['modal_forms']
                        and all(i==b for i,_ in receipt['scope_tokens'])):
                    trial=world.fork();g=Grounder(trial)
                    scoped=g.wrap_modal(middle[0],world.seed['modal_forms'][middle[0]],term)
                    used.add(b);receipt['scoped_meaning']=encode(scoped)
            receipt['selected']=[(ts[i].start,ts[i].end) for i in sorted(used)]
            receipt['deferred']=[(t.start,t.end) for i,t in enumerate(ts) if i not in used]
            out['terms'].append(receipt)
    return out


def addressed_roles(chart):
    """Independently addressed roles shared by the retained local domain.

    Missing, exhausted and conflicting role domains are not evidence. This
    is a preference/learning input, never a proof of a role or a category.
    """
    frontier=chart.get('role_frontier',{})
    if frontier.get('exhausted'):return
    lanes={}
    for term in frontier.get('terms',()):
        lanes.setdefault(tuple(term['anchor']),[]).append(term)
    for anchor,terms in lanes.items():
        if {f['frame'] for f in chart.get('open_contracts',()) if tuple(f['span'])==anchor}!={t['frame'] for t in terms}:continue
        roles=set.intersection(*(set(t['requirements']) for t in terms))
        for role in sorted(roles):
            vals=[t['bound'].get(role) for t in terms]
            if any(c is None or 'contextual_reference' in c['basis'] for c in vals):continue
            addresses={(decode(c['reference']),tuple(c['span'])) for c in vals}
            requirements={t['requirements'][role] for t in terms}
            if len(addresses)!=1 or len(requirements)!=1:continue
            yield role,vals[0],next(iter(requirements)),terms


def search(world,text,*,limit=128,max_tokens=96,rank_limit=8,observed_after=(),_proposals=False,_graph=False,_surface_hints=None,_reference_hints=None,_ordered_lexical=False,_anchor=None,_category_wrappers=False,_reference_scope=False):
    """Bounded proposal/simulation. No mutation or persistent source admission.

    One winner per source unit is an intentionally limited experiment. The
    caller can inspect competing candidates and the unowned source spans.
    """
    if not 1<=limit<=512 or not 1<=rank_limit<=32:raise Gap('meaning_search_budget')
    observations=[]
    for n in observed_after:
        rows=state_rows(world.normalize(n))
        if rows is None or any(not actual_instance(world,r) for r,_,_ in rows):raise Gap('meaning_search_observation')
        observations.extend(rows)
    if len(observations)>16 or len({(r,d) for r,d,_ in observations})!=len(observations):raise Gap('meaning_search_observation_budget')
    g=Grounder(world);tokens=g.tokens(text);low=[str(t).lower() for t in tokens]
    result={'status':'unresolved','ranked':[],'winner':None,'attempted':0,'rejected':{},'exhausted':False,'support_verified':False}
    def reject(reason):result['rejected'][reason]=result['rejected'].get(reason,0)+1
    if not tokens or len(tokens)>max_tokens or text.rstrip().endswith('?'):
        reject('source_force_or_budget');return result
    # Parenthetical content retains exact ownership. Never allow an inner
    # quoted etymology, side comment or abbreviation to choose the main sense.
    active=[];depth=0
    for i,w in enumerate(low):
        if w in {'(','[','{'}:depth+=1
        elif w in {')',']','}'}:
            depth-=1
            if depth<0:reject('unbalanced_scope');return result
        elif depth==0:active.append(i)
    if depth:reject('unbalanced_scope');return result
    # Only a contiguous internal apostrophe-s can be a genitive.
    # A genuine quote remains a scope barrier (including a closing quote).
    genitives={i for i in active if low[i]=="'" and 0<i<len(low)-2 and low[i+1]=='s'
               and low[i-1].isalpha() and low[i+2].isalpha()
               and tokens[i-1].end==tokens[i].start and tokens[i].end==tokens[i+1].start
               and tokens[i+1].end<tokens[i+2].start}
    if any(low[i] in {'"','“','”','‘','’',"'"} and i not in genitives for i in active):
        reject('unowned_quotation');return result
    blocked=set(world.seed['non_head_modifiers'])|SCOPE|set(world.seed['modal_forms'])
    report_forms={f for x in world.seed.get('clause_frames',{}).values() for f in x['forms']}
    intent_forms=set(world.seed.get('intent_forms',{}))
    # Span chart is source local and cached. Entity/type identity may be open;
    # an unknown category is not a new world type or invented witness.
    chart={}
    def operand(ids,*,kind_only=False,count_allowed=False):
        ids=tuple(ids);key=(ids,kind_only,count_allowed)
        if key in chart:return chart[key]
        words=[low[i] for i in ids];out=[]
        if not words:return ()
        nums=None;body=words
        if words[0] in ARTICLE:body=words[1:]
        if count_allowed and body and g.number(body[0]) is not None:
            nums=g.number(body[0]);body=body[1:]
        if not body or any(x in blocked or x in JOIN|MARKERS|BE|HAVE|AUX for x in body):return ()
        label=nominal_surface(body)
        if not kind_only and nums is None:
            if len(body)==1 and body[0] in {'i','me','you'}:
                ref=world.speaker if body[0] in {'i','me'} else world.addressee
                if ref is not None:out.append(Operand(ref,ids,None,2))
                chart[key]=tuple(out);return chart[key]
            if len(body)==1 and body[0] in (_reference_hints or {}):
                out.extend(Operand(ref,ids,None,1 + (2 if body[0] in {'he','she','him','her'} and world.compatibility(ref,'living thing') is True else 0),body[0]) for ref in _reference_hints[body[0]])
                chart[key]=tuple(out);return chart[key]
            for ref,e in world.entities.items():
                if e.label==label and (not e.provisional or getattr(world,'situated_reading',False)) and not (getattr(world,"situated_reading",False) and words[0] in {"a","an"}):out.append(Operand(ref,ids,None,2))
            if out:chart[key]=tuple(out);return chart[key]
        # A personal possessive is a reference dependency, not a compound
        # category named "his box". The recursive native operand constructor
        # must own its possessor and association before it can fill a role.
        if any(x in PRONOUN for x in body) or body[0] in {'my','your','his','her','its','our','their'}:return ()
        try:
            # Preserve the whole nominal identity. A familiar suffix alone is
            # not proof that an unfamiliar modifier is intersective.
            # Keep an exact genitive identity, without asserting possession
            # or renaming it to its head. Likewise retain an opaque compound
            # of-operand rather than guessing its internal relation.
            if len(body)>=4 and body.count("'")==1 and body[body.index("'")+1:body.index("'")+2]==['s'] and all(x.isalpha() for x in body if x!="'"):
                category=' '.join(body).replace(" ' s ","'s ")
            else:category=g.kind(([words[0]] if words[0] in ARTICLE else [])+body,allow_label=True)
            r=Ref(category,'kind');known=category in world.seed['kinds'] or r in world.kind_edges()
            out.append(Operand(r,ids,nums,int(known)))
        except Gap:pass
        chart[key]=tuple(out);return chart[key]

    def fence(i):
        w=low[i]
        return w in PUNCT|MARKERS|JOIN|blocked|BE|HAVE|AUX|PRONOUN or w in world.forms and w not in world.seed['kinds']
    def prefix(ids):
        # A nominal may start with an article/number. Find its maximal run
        # before a semantic fence. Alternative attachment cuts remain explicit.
        if not ids:return ()
        out=[]
        for j,i in enumerate(ids):
            w=low[i]
            if j and (fence(i) or w in ARTICLE):break
            if not j and (w in PUNCT|MARKERS|JOIN|blocked|BE|HAVE|AUX):break
            out.append(i)
        return tuple(out)
    def left_operands(ids):
        # Candidate nominal spans immediately preceding a sense anchor. A
        # comma, conjunction or operator closes a structural island. Earlier
        # comma-separated names are retained as scope alternatives, not aliases.
        cuts=[j for j,i in enumerate(ids) if low[i] in PUNCT|JOIN]
        spans=[];start=0
        for j in cuts+[len(ids)]:
            chunk=ids[start:j];start=j+1
            if not chunk:continue
            # An explicitly marked contextual preface is not a participant.
            if low[chunk[0]] in MARKERS:continue
            # Use the maximal terminal nominal suffix; do not skip through
            # modality, negation, another verb, or infinitival scope.
            at=0
            for k,i in enumerate(chunk):
                if low[i] in ARTICLE or low[i] in PRONOUN:at=k
            part=tuple(chunk[at:])
            while len(part)>1 and low[part[-1]] in TEMPORAL_ADJUNCTS:part=part[:-1]
            if any(fence(i) for i in part if low[i] not in PRONOUN):continue
            spans.extend(operand(part))
        return spans

    proposed=[]
    def bind(*operands):
        return tuple((o.binding,o.ref) for o in operands if o.binding)

    def add(node,ids,anchor,sense,occ=False,prior=0.,scope_open=False,lexical=True,bindings=(),context_indices=()):
        if lexical and isinstance(node,Atom) and sense in world.seed['frames']:
            try:node=lexical_frame(world,low[anchor],sense,dict(node.roles))
            except Gap as exc:reject(str(exc));return
        # Descriptive graph proposals preserve explicitly past scope rather
        # than converting a report into a present-tense fact or occurrence.
        if _graph and not world.chronological and lexical and not occ and explicit_past_surface(world,low[anchor]) and (isinstance(node,Atom) or node.op in {'and','or','not'}) and not (isinstance(node,Atom) and (node.predicate=='unresolved_action' or node.predicate=='unresolved_fragment' and not isinstance(dict(node.roles).get('content'),(Atom,Form)))):
            node=Form('past',(node,))
        if len(proposed)>=limit:result['exhausted']=True;return
        proposed.append(Candidate(node,tuple(sorted(set(ids)|{anchor})),anchor,sense,occ,prior,scope_open,lexical,bindings,context_indices))

    for pos,i in enumerate(active):
        w=low[i];before=active[:pos];after=active[pos+1:]
        if _anchor is not None and before:continue
        if not before and _anchor is None:continue
        # Unary frames have no right participant; native arity is authoritative.
        if not after and _reference_hints is None:continue
        lexical=w in BE|HAVE or w in world.forms
        # A novel action sense is only proposed for an exact situated
        # participant--open-word--participant island. Inflection supplies a
        # weak event hypothesis, never a learned lexical identity.
        hints=(_surface_hints or {}).get(w,())
        unknown_action=(not lexical and w.isalpha() and len(w)>3 and (w.endswith('ed') or hints) and w not in world.seed['kinds'] and w not in blocked|MARKERS|JOIN|ARTICLE|PRONOUN)
        if not lexical and not unknown_action:continue
        prior_words={low[j] for j in before}
        if prior_words&(blocked|report_forms|intent_forms|{'please'}) or before and low[before[-1]] in {'to'}|AUX:
            reject('governing_scope');continue
        subjects=[Operand(_anchor,(),None,2)] if _anchor is not None else left_operands(before)
        if not subjects:continue
        # A nonadjacent left operand has competing ownership. Score it, but
        # cannot certify it. No arbitrary selection of a subject from a list.
        first=prefix(after)
        if _graph and not world.chronological and after and lexical and w in world.forms:
            # An action contract supplies the role of a short unmarked
            # destination (e.g. a motion verb with an omitted preposition).
            # A preposed unknown adverb is an OPEN scope dependency, never
            # silently part of that destination's nominal identity.
            surface=low[after[0]]
            adjunct=(len(after)>1 and surface.endswith('ly') and surface.isalpha()
                     and surface not in world.seed['kinds'] and surface not in world.forms)
            bare=after[1:] if adjunct else after
            owns_motion=False
            options=surface_frame_options(world,w,[tokens[k] for k in after])
            for frame in options:
                spec=world.seed['frames'][frame];pattern=spec.get('pattern',[])
                if len(pattern)!=2 or not isinstance(pattern[0],list) or set(spec['roles'])!={'subject',pattern[1]} or spec['roles'][pattern[1]]!='place':continue
                # Without an explicit marker, only a declared destination
                # facet licenses this alternative. Do not infer a place type.
                marked=bool(bare and low[bare[0]] in pattern[0]);facet=pattern[1] in spec.get('selection_facets',{}).get('place',())
                if not marked and not facet:continue
                part=prefix(bare[1:] if marked else bare)
                if not part or tuple(part)!=tuple(bare[1:] if marked else bare):continue
                if not marked and (len(part)!=1 or low[part[0]] in blocked|FUNCTION_WORDS|PRONOUN
                        or len(options)>1 and low[part[0]] not in world.seed.get('bare_locative_surfaces',())):continue
                if marked and not adjunct:continue # existing explicit-marker branch below
                for subj in subjects:
                    if subj.indices!=tuple(before):continue
                    for obj in operand(part):
                        node=atom(frame,**{'subject':subj.ref,pattern[1]:obj.ref})
                        if not constraints(world,node):continue
                        ids=subj.indices+((bare[0],) if marked else ())+obj.indices
                        add(node,ids,i,frame,prior=4.+subj.evidence+obj.evidence,scope_open=adjunct,bindings=bind(subj,obj))
                        owns_motion=True
            if owns_motion:continue
        if _graph and not world.chronological and not first and after and lexical and w in world.forms:
            # A frame may begin with a preposition, e.g. live IN a place.
            # Read its declared role pattern rather than require an unmarked
            # object before any marker. Do not invent role labels.
            for frame in surface_frame_options(world,w,[tokens[k] for k in after]):
                spec=world.seed['frames'][frame];pattern=spec.get('pattern',[])
                if len(pattern)!=2 or not isinstance(pattern[0],list) or low[after[0]] not in pattern[0] or set(spec['roles'])!={'subject',pattern[1]}:continue
                part=prefix(after[1:])
                if len(part)>1 and low[part[-1]].endswith(('ed','ing')) and 1+len(part)<len(after) and low[after[1+len(part)]] in MARKERS:part=part[:-1]
                for subj in subjects:
                    adjacent=not before or subj.indices==tuple(before)
                    if not adjacent:continue
                    for obj in operand(part):
                        node=atom(frame,**{'subject':subj.ref,pattern[1]:obj.ref})
                        if constraints(world,node):add(node,subj.indices+(after[0],)+obj.indices,i,frame,prior=4.+subj.evidence+obj.evidence,bindings=bind(subj,obj))
        if not first:
            if after or not lexical or w in BE|HAVE:continue
            for frame in surface_frame_options(world,w,[tokens[k] for k in after]):
                spec=world.seed["frames"][frame]
                if len(spec["roles"])!=1 or "meaning" in spec["roles"].values():continue
                for subject in subjects:
                    if subject.indices!=tuple(before):continue
                    for n in role_assignments(world,frame,[subject.ref],limit=64):
                        completed=world.chronological and w in world.seed["completed_forms"] and not spec.get("stative") and actual_instance(world,subject.ref,world.step)
                        add(n,subject.indices,i,frame,completed,prior=2.+subject.evidence,bindings=bind(subject))
            continue
        # Exact category alternative ownership is itself a hypothesis if the
        # connective occurs after an unresolved modifier. Preserve both
        # analyses; never unwrap an alternative into a positive assertion.
        rest=after[len(first):];alternative=None;alt_open=False;wrapper=()
        # The existing seed describes category wrappers as native subtype
        # relations. Consume their operand, not the word "kind" as a type.
        if _category_wrappers and w in BE and len(first)==2 and low[first[0]] in ARTICLE and rest:
            relation=world.seed.get('nominal_relations',{}).get(low[first[1]],{})
            if relation.get('relation')=='subtypes_of' and low[rest[0]]==relation.get('marker'):
                tail=prefix(rest[1:])
                if tail:
                    wrapper=first+(rest[0],);first=tail;rest=rest[1+len(tail):]
        if unknown_action and (rest or len(subjects)!=1 or subjects[0].indices!=tuple(before) or not actual_instance(world,subjects[0].ref) or not all(actual_instance(world,o.ref) for o in operand(first)) or not operand(first)):
            continue
        for k,j in enumerate(rest):
            if low[j]=='or' and k+1<len(rest) and low[rest[k+1]] in ARTICLE:
                if any(low[x] in {'that','which','who',',',';'} for x in rest[:k]):break
                tail=rest[k+1:]
                # Seeded type/kind/sort-of wrappers are ordinary category
                # operators. Consume their explicit operand, not the wrapper.
                skip=0
                if len(tail)>=4 and low[tail[0]] in ARTICLE and low[tail[1]] in world.seed.get('nominal_relations',{}) and low[tail[2]]=='of':skip=3
                second=prefix(tail[skip:]);opts=list(operand(second,kind_only=True))
                follow=tail[skip+len(second):]
                if len(second)>1 and follow and low[follow[0]] in MARKERS and low[second[-1]].endswith(('ed','ing')):
                    opts.extend(operand(second[:-1],kind_only=True))
                if opts:alternative=(j,tail[:skip],opts);alt_open=k>0
                break
        if w in BE and len(subjects)>1 and 'or' in prior_words and not prior_words.intersection(set(world.forms)|BE|HAVE):
            for o in operand(first,kind_only=True):
                if low[first[0]] not in ARTICLE:continue
                ns=tuple(atom('isa',subject=s.ref,kind=o.ref) for s in subjects)
                if len(set(ns))>1:
                    add(Form('or',tuple(dict.fromkeys(ns))),tuple(j for s in subjects for j in s.indices)+tuple(j for j in before if low[j] in JOIN)+o.indices,i,'classification.subject_alternative',prior=4.,scope_open=True,bindings=bind(*subjects))
            continue
        # Multiple bindings of exactly the same source pronoun are role
        # uncertainty, not an unowned grammatical scope. Keep all bindings.
        same_reference_span=(_reference_scope and len(subjects)>1 and all(o.binding for o in subjects)
                             and len({(o.indices,o.binding) for o in subjects})==1)
        for s in subjects:
            adjacent=not before or s.indices[-1]==before[-1] or all(low[j] in TEMPORAL_ADJUNCTS for j in before if j>s.indices[-1]);scope_open=not adjacent or (len(subjects)>1 and not same_reference_span)
            subject_fit=(1.5 if adjacent else 0.)+s.evidence*1.1
            # Explicitly governed scope before the chosen participant is not
            # erased by choosing a smaller span. For local earlier independent
            # clauses only the hypothesis, not a fact, is returned.
            if w in BE:
                # Be has state and classification senses. Native properties
                # are competitors; article evidence favors category identity.
                opts=list(operand(first,kind_only=True))
                if _graph and len(first)>1 and rest and low[rest[0]] in MARKERS and low[first[-1]].endswith(('ed','ing')):
                    # A postnominal participle competes with the compound
                    # reading. The known head and evidence boundary rank it;
                    # no new lexical category or subtype is asserted.
                    opts.extend(operand(first[:-1],kind_only=True))
                for o in opts:
                    n=atom('isa',subject=s.ref,kind=o.ref);ids=s.indices+wrapper+o.indices
                    plural_category=(w in {'are','were'} and g.singular(low[first[-1]])!=low[first[-1]] and low[first[-1]] not in world.seed['properties'])
                    if not wrapper and low[first[0]] not in ARTICLE and not o.evidence and not (_graph and not world.chronological and plural_category):continue
                    prior=2.+(.5 if low[first[0]] in ARTICLE else 0.)+subject_fit
                    if _graph:prior+=1.5*o.evidence
                    if alternative:
                        j,alt_wrapper,others=alternative
                        for other in others:
                            alt=atom('isa',subject=s.ref,kind=other.ref)
                            boundary_bonus=1.5 if len(other.indices)<max(len(x.indices) for x in others) else 0.
                            add(Form('or',(n,alt)),ids+(j,)+tuple(alt_wrapper)+other.indices,i,'classification.alternative',prior=prior+1.+boundary_bonus,scope_open=scope_open or alt_open,bindings=bind(s,o,other))
                        if not alt_open:continue
                    # A bare or/and immediately after the operand owns an
                    # unresolved coordinated category; no single fact.
                    if rest and low[rest[0]] in JOIN:continue
                    if _graph and not world.chronological and plural_category and len(first)>1 and low[first[0]] not in ARTICLE and not any(low[j] in world.seed['non_head_modifiers'] or low[j].startswith(('non-','pseudo-')) for j in first[:-1]):
                        # Plural agreement identifies a probable nominal head;
                        # modifiers are still unknown dependencies. Keep the
                        # full identity AND the proposed classification head
                        # in one provisional interpretation, never a new alias.
                        head=Ref(g.nominal_head(low[first[-1]]),'kind')
                        if head!=o.ref:
                            n=Form('and',(n,atom('isa',subject=s.ref,kind=head),atom('unresolved_fragment',subject=s.ref,surface=' '.join(low[j] for j in first[:-1]),reason='nominal_modifier_scope')))
                    add(n,ids,i,'classification',prior=prior,scope_open=scope_open or bool(alternative),bindings=bind(s,o))
                if len(first)==1 and low[first[0]] in world.seed['properties']:
                    dim,val=world.seed['properties'][low[first[0]]]
                    # Seed property values may be serialized native terms (e.g.
                    # colors). Decode at the semantic boundary, as Grounder does.
                    # Reuse the native predicate composer for a whole property
                    # list. A disjunction stays a disjunction, not facts.
                    if rest and low[rest[0]] in JOIN:
                        if not _graph or world.chronological:continue
                        trial=world.fork()
                        try:
                            node=Grounder(trial).pred(s.ref,[tokens[i],*(tokens[j] for j in after)],text,scoped=True)
                            if constraints(trial,node) and trial.entities==world.entities and trial.claims==world.claims:add(node,s.indices+tuple(after),i,'state.coordinated',prior=4.+subject_fit,scope_open=scope_open,bindings=bind(s))
                        except (Gap,WorkLimit,ValueError,TypeError,KeyError):pass
                        continue
                    if isinstance(val,dict):val=decode(val)
                    add(world.normalize(atom('state',subject=s.ref,dimension=dim,value=val)),s.indices+first,i,'state',prior=4.+subject_fit,scope_open=scope_open,bindings=bind(s))
            elif w in HAVE:
                # Possession is a native relation even for an opaque bare
                # object. The determiner is evidence for identity, not a gate.
                # Never erase perfect aspect or a coordinated alternative.
                if _graph and not world.chronological and low[first[0]] not in world.seed['completed_forms'] and low[first[0]] not in world.forms and not (low[first[0]].endswith(('ed','ing')) and low[first[0]] not in world.seed['kinds']):
                    parts=[first];tail=rest;join=None;join_ids=[];valid=True
                    while tail and low[tail[0]] in JOIN|{','}:
                        marker=low[tail[0]];join_ids.append(tail[0]);tail=tail[1:]
                        if marker==',' and tail and low[tail[0]] in JOIN:
                            marker=low[tail[0]];join_ids.append(tail[0]);tail=tail[1:]
                        if marker in JOIN:
                            if join is not None and join!=marker:valid=False;break
                            join=marker
                        nxt=prefix(tail)
                        if not nxt:valid=False;break
                        parts.append(nxt);tail=tail[len(nxt):]
                    if len(parts)>1 and join is None:valid=False
                    if tail and low[tail[0]] in JOIN:valid=False
                    if valid and not any(g.number(low[p[1] if low[p[0]] in ARTICLE and len(p)>1 else p[0]]) is not None for p in parts):
                        choices=[operand(p,kind_only=True) for p in parts]
                        if all(choices):
                            for objs in product(*choices):
                                nodes=tuple(atom('has',subject=s.ref,object=o.ref) for o in objs)
                                node=nodes[0] if len(nodes)==1 else Form(join,nodes)
                                ids=s.indices+tuple(j for o in objs for j in o.indices)+tuple(join_ids)
                                # Unknown bare operands may be unrecognized
                                # participles. Retain that uncertainty locally.
                                open_aspect=not objs[0].evidence and low[first[0]] not in ARTICLE
                                # The same form already occurred as a source-owned
                                # nominal. Its sense is usable in this context,
                                # not a permanent noun classification.
                                contextual_nominal=open_aspect and objs[0].ref in (_reference_hints or {}).get('@nominal',())
                                if open_aspect and not contextual_nominal:
                                    node=atom('unresolved_fragment',subject=s.ref,content=node,
                                              surface=' '.join(low[j] for j in first),reason='possession_or_perfect')
                                # A past-qualified possession is not proof of current
                                # possession. Preserve the native temporal operator.
                                if w=='had' and any(low[j] in {'once','previously'} for j in before if j>s.indices[-1]):
                                    node=Form('past',(node,))
                                if constraints(world,node):add(node,ids,i,'possession',prior=3.+subject_fit,scope_open=scope_open,bindings=bind(s,*objs),context_indices=objs[0].indices if contextual_nominal else ())
                for o in operand(first,kind_only=True,count_allowed=True):
                    if o.count is None:continue
                    n=atom('count_bound',subject=s.ref,object=o.ref,count=Number(o.count),order=Ref('minimum','order'))
                    if rest and low[rest[0]] in JOIN:
                        if not _graph:continue
                        # Reapply the same native operand contract to a
                        # coordinated slot; the connective owns its scope.
                        nodes=[n];ids=list(s.indices+o.indices);tail=rest;op=low[tail[0]];valid=True
                        while tail and low[tail[0]] in JOIN:
                            if low[tail[0]]!=op:valid=False;break
                            nxt=prefix(tail[1:]);choices=[a for a in operand(nxt,kind_only=True,count_allowed=True) if a.count is not None]
                            if len(choices)!=1:valid=False;break
                            other=choices[0];nodes.append(atom('count_bound',subject=s.ref,object=other.ref,count=Number(other.count),order=Ref('minimum','order')))
                            ids.extend((tail[0],*other.indices));tail=tail[1+len(nxt):]
                        if valid and len(nodes)>1:add(Form(op,tuple(nodes)),ids,i,'possession.quantity',prior=4.+subject_fit,scope_open=scope_open,bindings=bind(s))
                        continue
                    add(n,s.indices+o.indices,i,'possession.quantity',prior=4.+subject_fit,scope_open=scope_open,bindings=bind(s))
            else:
                # Every attested native frame for the anchor competes. Role
                # allocation uses the existing type constraints, not POS tags.
                senses=(surface_frame_options(world,w,[tokens[k] for k in after]) if lexical else
                        tuple(f for f,sp in world.seed['frames'].items() if len(sp['roles'])==2 and not sp.get('stative') and sp.get('forms') and (w.endswith('ed') or f in hints)))
                for frame in senses:
                    spec=world.seed['frames'][frame]
                    if 'meaning' in spec['roles'].values() or len(spec['roles'])>4:continue
                    parts=[operand(first)]
                    j=len(first)
                    # Marker inventory comes from the frame's lexical valency.
                    markers={m for p in spec.get('pattern',[]) if isinstance(p,list) for m in p}|set(spec.get('marked_roles',{}))
                    mark_ids=[]
                    while j<len(after) and low[after[j]] in markers and len(parts)<3:
                        mark_ids.append(after[j]);j+=1;piece=prefix(after[j:])
                        if not piece:break
                        parts.append(operand(piece));j+=len(piece)
                    if len(spec['roles'])==1:continue  # open in this prototype
                    if len(parts)+1!=len(spec['roles']) or any(not p for p in parts):continue
                    for objs in product(*parts):
                        args=(s,)+objs
                        if any(x.count is not None for x in args):continue
                        # Exact known lexical valency may constrain roles, rather than
                        # rank a physically possible reversal as an interpretation.
                        # Unknown senses, incomplete islands and chronological
                        # simulation retain the original enumeration.
                        order=['subject']+[p for p in spec.get('pattern',[]) if isinstance(p,str) and p in spec['roles'] and p!='subject']
                        pattern_markers=[part for part in spec.get('pattern',()) if isinstance(part,list)]
                        exact_markers=(len(mark_ids)==len(pattern_markers)
                            and all(low[index] in expected for index,expected in zip(mark_ids,pattern_markers)))
                        exact=(_ordered_lexical and lexical and not world.chronological and not scope_open
                               and s.indices==tuple(before) and (j==len(after) or
                               j<len(after) and low[after[j]] in {'to','for','of','with','that','which','who'}
                               and not set(low[k] for k in after[j:])&(SCOPE|JOIN|set(world.seed['modal_forms']))) and len(order)==len(spec['roles'])
                               and set(order)==set(spec['roles']) and len(order)==len(args)
                               and exact_markers
                               and all(isinstance(p,(str,list)) for p in spec.get('pattern',[])))
                        try:nodes=role_assignments(world,frame,[x.ref for x in args],order=order if exact else None,limit=64)
                        except Gap as exc:reject(str(exc));continue
                        ids=tuple(x for a in args for x in a.indices)+tuple(mark_ids)
                        for n in nodes:
                            roles=dict(n.roles)
                            # Existing lexical valency gives a weak ordering
                            # preference, while actual types can rule it out.
                            order=['subject']+[p for p in spec.get('pattern',[]) if isinstance(p,str) and p in spec['roles'] and p!='subject']
                            match=sum(roles.get(r)==a.ref for r,a in zip(order,args))
                            completed=not scope_open and world.chronological and (w in world.seed['completed_forms'] or unknown_action) and not spec.get('stative') and all(actual_instance(world,a.ref,world.step) for a in args)
                            add(n,ids,i,frame,completed,prior=1.+match+subject_fit,scope_open=scope_open,lexical=lexical,bindings=bind(*args))
        if result['exhausted']:break

    if _proposals:
        return {**result,"proposals":tuple(proposed),"tokens":tokens}

    # Simulate native roots; no query target influences generation or scoring.
    # Repeated semantic candidates are deduplicated after scoring, not before.
    # Each simulation sees the same pre-state and is discarded afterwards.
    ranked={}
    for p in proposed:
        result['attempted']+=1
        if not constraints(world,p.node):reject('native_constraints');continue
        features={'surface_anchor':3. if p.lexical_support else -3.,'consumed_evidence':surface_evidence(tokens,p.indices,p.anchor),'lexical_valency':p.prior,'typed_fit':0.,'guard_fit':0.,'state_change':0.,'open_scope':-4. if p.scope_open else 0.,'contradiction':0.,'observed_outcome':0.}
        spec=world.seed['frames'].get(p.sense);roles=dict(p.node.roles) if isinstance(p.node,Atom) else {}
        if spec:
            features['typed_fit']=sum(.8 if world.compatibility(roles[r],k) is True else -.7 for r,k in spec['roles'].items() if k!='entity')
            if p.occurrence:
                guards=guard_checks(spec,roles,lambda r,d:world.values(r,d,world.step))
                if any(x['status']=='violated' for x in guards):reject('native_guard_violation');continue
                features['guard_fit']=sum(.7 for x in guards if x['status']=='satisfied')
        trial=world.fork();trial.step+=1;trial.input_id='hypothetical:meaning-search';trial.interpretation_refs.clear();trial.holes.clear()
        try:
            trial.admit(p.node,text,occurrence=p.occurrence)
            audit=verify_transitions(trial)
            if not audit['valid']:reject('native_transition_audit');continue
        except (Gap,WorkLimit,ValueError,TypeError,KeyError) as exc:reject('simulation:'+str(exc));continue
        # Changes are actual simulated native writes, not a language reward.
        if p.occurrence:
            features['state_change']=min(2.,sum(len(v) for v in trial.history.values())-sum(len(v) for v in world.history.values()))*.4
        # Compare against independent supplied AFTER observations, not the
        # evaluation question and not the just-admitted hypothesis itself.
        # An observation already true before the trial earns no agreement.
        if p.occurrence:
            for ref,slot,value in observations:
                prior={v for v,_ in world.values(ref,slot,world.step)}
                after={v for v,_ in trial.values(ref,slot,trial.step)}
                if after=={value} and prior!={value}:features['observed_outcome']+=5.
                elif after and value not in after:features['observed_outcome']-=5.
        # A contradiction in prior knowledge is a penalty, not a ban on new
        # knowledge. No self-confirming proof from the hypothesized root is
        # used as a score. Native admission checks consistency/contracts.
        if isinstance(p.node,Atom) and p.node.predicate=='isa':
            if world.compatibility(roles['subject'],roles['kind'].name) is False:features['contradiction']=-4.
        score=sum(features.values());selected=set(p.indices);spans=[];start=None
        # Gaps carry original offsets, including parentheticals and modifiers.
        for j in range(len(tokens)+1):
            if j<len(tokens) and j not in selected:
                if start is None:start=j
            elif start is not None:
                spans.append((tokens[start].start,tokens[j-1].end));start=None
        row={'meaning':encode(p.node),'sense':p.sense,'score':round(score,6),'features':features,'scope_open':p.scope_open,'lexical_support':p.lexical_support,'surface':low[p.anchor],'occurrence':p.occurrence,'selected':[(tokens[j].start,tokens[j].end) for j in p.indices],'deferred':spans,'simulation_valid':True,'support_verified':False}
        # Existing nominal contracts generate a possible missing premise.
        # It is never inserted into the base simulation or persistent world.
        from .nominals import shape
        premises=set()
        for a in atoms(p.node):
            for _,ref in a.roles:
                if isinstance(ref,Ref) and ref.sort=='kind':
                    sh=shape(world.seed,ref.name)
                    if sh and not sh['blocked'] and not sh['licensed'] and world.compatibility(ref,sh['head']) is not True:
                        premises.add(atom('isa',subject=ref,kind=Ref(sh['head'],'kind')))
        row['possible_premises']=[encode(n) for n in sorted(premises,key=repr)]
        key=semantic_key(p.node),p.occurrence
        if key not in ranked or row['score']>ranked[key]['score']:ranked[key]=row
    rows=sorted(ranked.values(),key=lambda x:(-x['score'],repr(x['meaning'])))
    result['ranked']=rows[:rank_limit];result['candidate_count']=len(rows)
    if rows and not result['exhausted']:
        margin=rows[0]['score']-rows[1]['score'] if len(rows)>1 else None
        result['margin']=margin
        if not rows[0]['lexical_support'] and rows[0]['features']['observed_outcome']<=0:
            result['status']='unknown_sense_requires_evidence'
        elif margin is None or margin>=.75:
            result['winner']=rows[0];result['status']='preferred_hypothesis'
        else:result['status']='ambiguous'
    return result


def fork_hypothesis(world, text, candidate, *, assumptions=()):
    """Materialize a preferred interpretation only in a disposable world.

    Conditional proofs are useful for comparison, not certification of the
    linguistic hypothesis. Explicit assumptions must have been proposed by
    this candidate; no guessed premise leaks into the original state.
    """
    if not candidate or candidate.get('support_verified') is not False:
        raise Gap('meaning_search_candidate')
    allowed=[decode(p) for p in candidate.get('possible_premises',())]
    if any(p not in allowed for p in assumptions):raise Gap('unproposed_meaning_premise')
    trial=world.fork();trial.step+=1;trial.input_id='hypothetical:meaning-search';trial.interpretation_refs.clear();trial.holes.clear()
    node=decode(candidate['meaning'])
    # Keep the original omitted spans inside the hypothetical native root.
    from .situations import admit_source_meaning
    refs=[dict(a.roles).get('subject') for a in atoms(node)]
    owner=refs[0] if refs and isinstance(refs[0],Ref) and all(r==refs[0] for r in refs) else None
    gaps=[]
    for a,b in candidate['deferred']:
        if not 0<=a<b<=len(text):raise Gap('meaning_search_span')
        roles={'surface':text[a:b],'start':Number(a),'end':Number(b),'reason':'meaning_search_attachment'}
        if owner is not None:roles['subject']=owner
        gaps.append(atom('unresolved_fragment',**roles))
    root=Form('and',(node,*gaps)) if gaps else node
    admit_source_meaning(trial,root,text,set(trial.entities),candidate['occurrence'])
    for p in assumptions:
        trial.step+=1;trial.input_id='hypothetical:meaning-premise';trial.admit(p,'Hypothetical nominal premise, not source evidence.')
    return trial
