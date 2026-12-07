"""Whole-source native composition before incomplete lexical fragments win.

The native decoder is an evidence provider, not a truth oracle. Review only
reference-independent descriptive units for which no full graph alternative
exists. Retain displaced fragments in the source receipt. Contextual decoding
can reuse previously owned descriptive roots, not guesses or scene witnesses.
"""
from .model import Ref, Atom, Form, encode, atom
from .grounding import atoms, constraints, resolve
from .language import Grounder, PRONOUN, unresolved
from .meaning_graph import Choice, mention_refs
from .reasoning import free_vars, WorkLimit, semantic_key
from .world import Gap

ERRORS=(Gap,WorkLimit,ValueError,TypeError,KeyError)
DEICTIC=PRONOUN|{'my','your','his','its','our','their','this','these','those','hers','ours','theirs','here','there','then'}

def full(c):
    return (c.lexical and not c.occurrence and not c.scope_open and not c.deferred
            and not unresolved(c.node) and not free_vars(c.node))

def describe(world,text,tokens):
    trial=world.fork();trial.diagnostics=False
    # Strict native decode, not partial composition or a source substitution.
    trial.continuous_partial=False
    node,occ=Grounder(trial).decode_words(tokens,text)
    node=resolve(trial,node,occurrence=occ)
    if (occ or unresolved(node) or free_vars(node) or not constraints(trial,node)
            or trial.entities!=world.entities or trial.claims!=world.claims
            or trial.events!=world.events or trial.history!=world.history
            or any(a.predicate=='qualified' and dict(a.roles).get('occurrence') for a in atoms(node))
            or any(isinstance(v,Ref) and v.sort in {'entity','agent'} for a in atoms(node) for _,v in a.roles)):
        raise Gap('whole_source_not_independent_description')
    if isinstance(node,Form) and node.op in {'question','request'}:raise Gap('whole_source_not_information')
    if any(a.predicate=='inquiry' for a in atoms(node)):raise Gap('whole_source_not_information')
    return node

def context_view(world,groups,limit,*,native_unification=False,evidence_context=None):
    """Admit only unanimously complete independent descriptive roots.

    Never use the reader's speculative scene or unknown lexical hypotheses.
    Context is a disposable parsing environment, not an admission authority.
    """
    if len(groups)>limit:return None,[]
    view=None if evidence_context is not None else world.fork();owners=[];entries=[]
    type_roots={}
    if native_unification:
        from .concept_frontier import independent_taxonomy
        for i,n in independent_taxonomy(world,groups,set(),native_unification=True):type_roots.setdefault(i,[]).append(n)
    for i,g in enumerate(groups):
        if not g:continue
        if all(full(c) and not c.bindings for c in g) and len({semantic_key(c.node) for c in g})==1:
            roots=[g[0].node]
        else:
            roots=type_roots.get(i,[])
        if not roots:continue
        if evidence_context is not None:
            entries.append((i,g[0].source,tuple(roots)));continue
        try:
            trial=view.fork();trial.step+=1;trial.input_id=f'hypothetical:source-review:{i}'
            trial.interpretation_refs.clear();trial.holes.clear()
            for root in roots:trial.admit(root,g[0].source)
            if trial.entities!=view.entities or trial.history!=view.history or trial.events!=view.events:continue
            view=trial;owners.append(i)
        except ERRORS:continue
    if evidence_context is not None:
        view,_,owners=evidence_context.view(entries);return view,list(owners)
    return view,owners

def review(world,text,group,groups,*,limit=32,native_unification=False,evidence_context=None):
    receipt={'status':'not_applicable','context_units':[],'displaced':[],'attempts':0}
    if world.chronological or any(full(c) for c in group):return group,receipt
    tokens=Grounder(world).tokens(text);low={str(t).casefold() for t in tokens}
    if not tokens or len(tokens)>96 or low&DEICTIC or text.rstrip().endswith(('?','!')):return group,receipt
    # A missing lexical sense or an explicitly scoped alternative is not
    # outranked by structural coverage. Preserve it without arbitration.
    if any(not c.lexical or c.occurrence or c.bindings or (c.scope_open and not c.deferred) for c in group):return group,receipt
    selected=tuple((t.start,t.end) for t in tokens)
    try:
        receipt['attempts']+=1;node=describe(world,text,tokens);context=[]
    except ERRORS as exc:
        receipt['failure']=str(exc)
        view,context=context_view(world,groups,limit,native_unification=native_unification,evidence_context=evidence_context)
        if not context:return group,receipt
        try:
            receipt['attempts']+=1;node=describe(view,text,tokens)
            if not constraints(world,node):raise Gap('source_review_context_constraints')
        except ERRORS as exc:
            receipt['context_failure']=str(exc);return group,receipt
    # An independently complete native composition explains the entire
    # source; partial lexical roots remain inspectable but cannot veto it.
    # A context-dependent decode stays provisional until its premise set can
    # be reconstructed by the independent proof system.
    receipt.update(status='contextual_composition' if context else 'whole_source_composition',context_units=context,
                   meaning=encode(node),displaced=[{'meaning':encode(c.node),'selected':c.selected,'deferred':c.deferred,'sense':c.sense} for c in group])
    choice=Choice(node,False,3.+len(selected)*.55,True,text,selected,
                  ((selected[0][0],selected[-1][1]),) if context else (),False,
                  'context_source_composition' if context else 'whole_source_composition')
    return (choice,),receipt


def rebind_owned_matrix(world,text,group,*,limit=8):
    """Reuse an already owned matrix identity in the native composer.

    The graph can decode a nominal subject where the independent native
    decoder would introduce a scene witness. Pass that identity directly,
    not a rewritten sentence. A narrower category must independently imply
    the original matrix through a licensed native nominal contract. A failed
    or competing reading cannot be replaced by a preferred native parse.
    """
    from dataclasses import replace
    from .composition import compose
    from .external_learning import _source_context
    from .situations import descriptive_components
    from .language import BE
    from .nominals import shape
    info={'checks':0,'status':'not_applicable'}
    if world.chronological or limit<1 or len(group)!=1:return group,info
    c=group[0];n=c.node
    if not c.lexical or not c.deferred or c.occurrence or c.scope_open or c.bindings or not isinstance(n,Atom) or n.predicate!='isa':return group,info
    r=dict(n.roles);owner=r.get('subject');old=r.get('kind')
    if not all(isinstance(v,Ref) and v.sort=='kind' for v in (owner,old)):return group,info
    ts=Grounder(world).tokens(text);low=[str(t).casefold() for t in ts];selected=set(c.selected)
    if not ts or len(ts)>96 or text.rstrip().endswith(('?','!')):return group,info
    cuts=[i for i,w in enumerate(low) if w in BE and (ts[i].start,ts[i].end) in selected]
    if len(cuts)!=1 or cuts[0]<1:return group,info
    i=cuts[0]
    if any((t.start,t.end) not in selected for t in ts[:i+1]) or set(low[:i])&DEICTIC:return group,info
    trial=_source_context(world);trial.diagnostics=False;trial.continuous_partial=True;g=Grounder(trial)
    before=(trial.entities.copy(),trial.claims.copy(),trial.history.copy(),list(trial.events))
    info['checks']+=1
    try:
        if Ref(g.kind(ts[:i],allow_label=True),'kind')!=owner:return group,info
        node,occ=compose(g,ts[i:],text,anchor=owner) or g.anchored(owner,ts[i:],text)
        node=resolve(trial,node,occurrence=occ)
        if occ or free_vars(node) or not constraints(trial,node) or before!=(trial.entities,trial.claims,trial.history,trial.events):return group,info
        if any(a.predicate=='qualified' and dict(a.roles).get('occurrence') or any(isinstance(v,Ref) and v.sort in {'entity','agent'} for _,v in a.roles) for a in atoms(node)):return group,info
        roots=[p for p in descriptive_components(node,links=True) if not unresolved(p)]
        if n not in roots:
            # This is only a refinement of the very same subject and selected
            # category, not permission to change the matrix's meaning.
            refinements=[]
            for root in roots:
                if not isinstance(root,Atom) or root.predicate!='isa':continue
                rr=dict(root.roles);kind=rr.get('kind')
                if rr.get('subject')!=owner or not isinstance(kind,Ref) or kind.sort!='kind':continue
                spec=shape(world.seed,kind.name)
                if not spec or not spec['licensed'] or spec['blocked'] or spec['head']!=old.name:continue
                proof=world.fork();proof.step+=1;proof.input_id='hypothetical:owned-matrix';proof.admit(root,text)
                answer=proof.ask(n)
                if answer['status']=='supported' and answer['proof_verified']:refinements.append(root)
            if len(refinements)!=1:return group,info
        if not roots or semantic_key(node)==semantic_key(n):return group,info
        owned=tuple((t.start,t.end) for t in ts)
        info.update(status='native_owned_matrix',meaning=encode(node),previous=encode(n),unresolved=unresolved(node),subject=encode(owner))
        return (replace(c,node=node,selected=owned,deferred=c.deferred if unresolved(node) else (),anchors=(owner,),sense='native_owned_matrix'),),info
    except ERRORS as exc:
        info['failure']=str(exc);return group,info


def rank_projection(world,text,group,inventory):
    """Project only membership from an owned definite extremum selection.

    argmin/argmax over a domain returns a domain member. Comparative
    morphology supplies the dimension/sign; the source supplies identity.
    Neither magnitude, uniqueness, actual rank nor restricted population
    is verified. Retain those dependencies as open rather than assigning a
    fictitious subtype called 'largest X'. This reviews existing matrix
    fragments, not a new lexical search.
    """
    from .model import decode
    from .reading import open_attachment
    from .fragment_frontier import _blocked
    from .language import ARTICLE,BE,HAVE,AUX
    if world.chronological or inventory.get('exhausted'):return group,None
    if any(not c.lexical or c.occurrence or c.bindings or c.scope_open for c in group):return group,None
    g=Grounder(world);ts=g.tokens(text);low=[str(t).casefold() for t in ts]
    if not 5<=len(ts)<=48 or text.rstrip().endswith(('?','!')) or _blocked(world,low):return group,None
    if set(low)&{'every','each','all','some','any','no','and','or',',',':',';','that','who','which','"','“','”','(',')','according','perhaps','apparently','fiction','fictional','story','novel','picture','dream','game','simulation','imagination','model'}:return group,None
    cuts=[i for i,w in enumerate(low) if w in BE]
    if len(cuts)!=1 or low[cuts[0]]!='is':return group,None
    i=cuts[0]
    def partition(a,b):
        # Only noun-owned geographic/domain restrictors are retained here.
        # Arbitrary prepositional or attribution scopes are not projected.
        markers=[j for j in range(a,b) if low[j] in {'in','from','of'}]
        if len(markers)>1:return None
        j=markers[0] if markers else b
        if j<=a or (j<b and j+1==b):return None
        tail=low[j+1:b] if j<b else []
        reserved=BE|HAVE|AUX|set(world.seed['modal_forms'])|{'to','with','without','by','as','than','for','at','on','about','not'}
        if any(w in reserved for w in low[a:j]+tail):return None
        if any(w in world.forms and w not in world.seed['kinds'] for w in tail):return None
        if tail and any(not all(p.isalpha() for p in w.split('-')) for w in tail):return None
        return j
    def side(a,b):
        if low[a:a+1]!=['the'] or b-a<3:return None
        rank=low[a+1];stems=[]
        if rank.endswith('iest'):stems.append(rank[:-4]+'ier')
        if rank.endswith('est'):stems.append(rank[:-3]+'er')
        if rank.endswith('st'):stems.append(rank[:-2]+'r')
        dims={tuple(world.seed['comparatives'][s]) for s in stems if s in world.seed['comparatives']}
        if len(dims)!=1:return None
        j=partition(a+2,b)
        if j is None:return None
        # The category is explicit, but may be unknown; do not strip its
        # own modifiers or turn a hypothetical/fake category into its head.
        try:k=Ref(g.kind(ts[a+2:j],allow_label=True),'kind');label=Ref(g.kind(ts[a:j],allow_label=True),'kind')
        except ERRORS:return None
        return k,label,j,next(iter(dims))
    possibilities=[]
    for a,b,ra,rb,inverse in [(0,i,i+1,len(ts),True),(i+1,len(ts),0,i,False)]:
        ranked=side(a,b)
        if ranked is None or low[ra:ra+1]!=['the']:continue
        end=partition(ra+1,rb)
        if end is None:continue
        try:member=Ref(g.kind(ts[ra:end],allow_label=True),'kind')
        except ERRORS:continue
        category,rank_label,stop,dim=ranked
        if member==category or member==rank_label or world.compatibility(member,category.name) is False:continue
        # Do not derive membership without a native matrix fragment exactly
        # anchoring both nominal operands. No target probes enter this check.
        matrix=atom('isa',subject=rank_label if inverse else member,kind=member if inverse else rank_label)
        expected=set(range(a,stop))|set(range(ra,end))|{i}
        spans={(ts[j].start,ts[j].end) for j in expected}
        witnesses=[c for c in inventory['candidates'] if c['origin']=='native_island' and decode(c['meaning'])==matrix and set(map(tuple,c['selected']))==spans]
        if group:
            if any(c.node!=matrix or set(c.selected)!=spans for c in group):continue
        elif not witnesses:continue
        q=atom('isa',subject=member,kind=category)
        if not constraints(world,q):continue
        hole=open_attachment(member,ts,'rank_domain_and_extremum',operand=category,dimension=dim[0],direction=dim[1])
        root=Form('and',(q,hole));selected=tuple(sorted(spans));deferred=((ts[0].start,ts[-1].end),)
        possibilities.append((Choice(root,False,3.+len(selected)*.55,True,text,selected,deferred,False,'native_rank_projection',anchors=(member,)),{'status':'membership_only','meaning':encode(q),'rank_dimension':dim[0],'rank_direction':dim[1],'matrix':encode(matrix),'unresolved_spans':deferred,'closed':False}))
    if len(possibilities)!=1:return group,None
    c,receipt=possibilities[0];return (c,),receipt


def activate_nominal_matrix(world,text,group,*,limit=8):
    """Recover a source-owned conceptual matrix without requiring its type.

    First pass the exact subject handle to the native composer. If an open
    compound modifier list prevents composition, activate the existing head
    and state contracts in the native operand chart. Unknown modifiers are
    speculative (not working agreement); attachments remain owned gaps.
    """
    from .language import ARTICLE,BE,HAVE,AUX,FUNCTION_WORDS
    from .reading import activate_nominal_properties,open_attachment,RELATIVE
    from .composition import compose
    from .situations import descriptive_components
    from .nominals import shape
    from .meaning_search import SCOPE
    info={'status':'not_applicable','checks':0}
    if group or world.chronological or limit<1 or text.rstrip().endswith(('?','!')):return group,info
    g=Grounder(world);ts=g.tokens(text);low=[str(t).casefold() for t in ts]
    if not 4<=len(ts)<=64:return group,info
    # Scope cannot be erased to activate a candidate. These bounded matrix
    # islands have neither a governing operator nor a second finite clause.
    blocked=SCOPE|DEICTIC|set(world.seed['modal_forms'])|set(world.seed['non_head_modifiers'])|{'every','each','all','some','any','many','few','most','but',';','(',')','[',']','"','“','”','according','rather','instead','possibly','perhaps','maybe','only'}
    if set(low)&(blocked-{'not'}):return group,info
    cuts=[i for i,w in enumerate(low) if w in BE]
    if len(cuts)!=1 or low[cuts[0]] not in {'is','are'}:return group,info
    i=cuts[0];prefix=ts[:i];tail=ts[i+1:]
    signed='not' in low
    if signed and (low.count('not')!=1 or low[i+1:i+2]!=['not']):return group,info
    if not prefix or not tail:return group,info
    # Same identity construction as lexical search, with the actual source
    # number marking. No singularization of an arbitrary unknown subject.
    if low[i]=='is' and low[0] not in {'a','an'}:return group,info
    if low[i]=='are' and (low[0] in ARTICLE or g.nominal_head(low[i-1])==low[i-1]):return group,info
    reserved=FUNCTION_WORDS|BE|HAVE|AUX|DEICTIC|set(world.forms)
    if any(w in reserved and w not in ARTICLE and w not in world.seed['kinds'] for w in low[:i]):return group,info
    try:
        owner=Ref(g.kind(prefix,allow_label=True),'kind');spec=shape(world.seed,owner.name)
        # The source owns an exact conceptual label. It need not prove its
        # intrinsic compound head before a new description can use it.
        if not spec or spec['blocked'] or spec['licensed']:return group,info
        trial=world.fork();trial.continuous_partial=True;gg=Grounder(trial)
        info['checks']+=1
        relation_activations=[]
        try:
            n,o=compose(gg,ts[i:],text,anchor=owner) or gg.anchored(owner,ts[i:],text)
            n=resolve(trial,n,occurrence=o)
            if o or free_vars(n) or not constraints(trial,n) or trial.entities!=world.entities or trial.claims!=world.claims or trial.events!=world.events or trial.history!=world.history:raise Gap('nominal_matrix_scope')
            roots=list(descriptive_components(n))
            if signed:
                # A direct negative is eligible only when the native decoder
                # preserves its entire scope as a single signed classification.
                if not isinstance(n,Form) or n.op!='not' or len(n.args)!=1 or not isinstance(n.args[0],Atom) or n.args[0].predicate!='isa':return group,info
                roots=[n.args[0]]
            if not any(isinstance(p,Atom) and p.predicate=='isa' and dict(p.roles).get('subject')==owner for p in roots):raise Gap('nominal_matrix_no_classification')
            # A fully decoded owned matrix is an independently meaningful
            # description even if the subject's intrinsic head is unknown.
            # Keep that original semantic dependency without inventing type.
            hypothesis=False;mode='native_owned_identity_activation';checks=1
        except ERRORS as exc:
            info['native_failure']=str(exc)
            if signed:return group,info
            trial=world.fork();gg=Grounder(trial)
            words=low[i+1:];ends=[j for j,w in enumerate(words) if w in RELATIVE or j+1<len(words) and w.endswith(('ed','ing')) and words[j+1] in {'of','by','from','with','in','on','at','through','to','for'}]
            end=min(ends,default=len(tail))
            # Only an owned nominal prefix is eligible. The remainder is
            # neither deleted nor asserted; retain the original role span.
            if end<2:return group,info
            candidates=activate_nominal_properties(gg,owner,tail[:end],text,limit=limit)
            if len(candidates)!=1:return group,info
            n,head,hypothesis,spans,checks=candidates[0]
            if end<len(tail):
                attachment=tail[end:]
                n=Form('and',(n,open_attachment(owner,attachment,'classified_nominal_attachment',operand=head)))
                # Reuse the native unresolved-role tree, independently of
                # the modifier scope. A reduced marked clause is descriptive;
                # retrieval never performs an event or learns its word sense.
                start=1 if words[end] in RELATIVE else 0
                try:
                    trial2=trial.fork();gg2=Grounder(trial2)
                    part=gg2.pred(owner,attachment[start:],text,scoped=True)
                    # An explicit source-local lesson can make the old open
                    # marked predicate decodable. Keep that *same* owned
                    # descriptive relationship in the nominal preference.
                    # Do not require it to stay unresolved to survive replay.
                    # A learned finite event/passive is not a stative nominal
                    # complement; its controller and force remain open.
                    spec=trial2.seed['frames'].get(part.predicate,{}) if isinstance(part,Atom) else {}
                    surface=words[end+start] if end+start<len(words) else ''
                    lesson=trial2.learned_forms.get(surface)
                    marked=bool(spec.get('pattern') and isinstance(spec['pattern'][0],list)
                                and end+start+1<len(words) and words[end+start+1] in spec['pattern'][0])
                    learned_relation=(isinstance(part,Atom) and spec.get('stative') and not spec.get('effects')
                        and not spec.get('guards') and not spec.get('may_change')
                        and not spec.get('assign_result') and not spec.get('property_effect')
                        and lesson is not None and lesson in trial2.interpretation_refs
                        and marked and not unresolved(part))
                    safe=(isinstance(part,Atom) and dict(part.roles).get('subject')==owner
                          and constraints(trial2,part) and not free_vars(part)
                          and trial2.entities==trial.entities and trial2.claims==trial.claims
                          and trial2.events==trial.events and trial2.history==trial.history)
                    if safe and learned_relation:
                        n=Form('and',(n,part))
                        # The active-reader caller installs these markers only
                        # if this exact nominal candidate is selected.
                        info['lexical_dependencies']=list(dict.fromkeys(trial2.interpretation_refs))
                    elif (safe and part.predicate=='unresolved_action'
                            and isinstance(dict(part.roles).get('attachment'),Atom)):
                        n=Form('and',(n,part))
                        # For already hypothetical matrices, add native
                        # candidate relations to the online graph, preserving
                        # the original open alternative. Do not dilute a
                        # supported matrix by adding a nonlexical whole root.
                        if hypothesis:
                            from .hypotheses import contextual_action_activation
                            aa,overflow=contextual_action_activation(trial,part,limit=min(4,limit),patterns=True,descriptive=True)
                            if not overflow:relation_activations=aa
                            else:info['relation_activation_exhausted']=True
                except ERRORS:pass
            mode='native_property_activation'
        hole=open_attachment(owner,prefix,'intrinsic_subject_nominal',operand=owner)
        n=Form('and',(n,hole))
        if free_vars(n) or not constraints(trial,n):return group,info
        if any(a.predicate=='qualified' and dict(a.roles).get('occurrence') or any(isinstance(v,Ref) and v.sort in {'entity','agent'} for _,v in a.roles) for a in atoms(n)):return group,info
        selected=tuple((t.start,t.end) for t in ts);deferred=((ts[0].start,ts[-1].end),)
        info.update(status=mode,checks=info['checks']+checks,subject=encode(owner),meaning=encode(n),conditional=hypothesis,
                    relation_activations=encode(relation_activations))
        original=Choice(n,False,3.+len(selected)*.55,not hypothesis,text,selected,deferred,False,mode,anchors=(owner,))
        alternatives=[]
        for a in relation_activations:
            candidate=Form('and',(n,a['meaning']))
            if constraints(trial,candidate):alternatives.append(Choice(candidate,False,original.score,False,text,selected,deferred,False,'native_marked_description_activation',anchors=(owner,)))
        return (original,*alternatives),info
    except ERRORS as exc:
        info['failure']=str(exc);return group,info
