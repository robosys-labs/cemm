"""Source-owned native role composition for otherwise missing graph groups.

Identity of a model label is not its type. Explicit positive matrix operands
are composed using the native decoder and native semantic contracts, never a
question, target answer, or new lexical binding. No scene witnesses are made.
"""
import re
from itertools import product
from .language import Grounder,ARTICLE,BE,HAVE,AUX,PRONOUN,unresolved
from .meaning_search import SCOPE
from .model import Atom,Form,Ref,atom,encode
from .grounding import atoms,constraints,resolve,collection_property_projections
from .reasoning import WorkLimit,free_vars,semantic_key
from .world import Gap
from .composition import compose
from .reading import explicit_category,open_attachment,conjunction
from .situations import grounded_subtrees
from .meaning_graph import Choice

ERRORS=(Gap,WorkLimit,ValueError,TypeError,KeyError)


def _identifier(g,tokens,text):
    """An explicit mixed alphanumeric model label, not a numeric quantity.

    Token boundaries are not label boundaries: reconstruct the exact source
    slice. The legacy kind handle is only a descriptive identity placeholder.
    No type/instance/alias is inferred; the owning span remains deferred.
    """
    ts=tokens[1:] if tokens and str(tokens[0]).casefold() in ARTICLE else tokens
    if not ts:return None
    raw=text[ts[0].start:ts[-1].end]
    words=raw.split()
    if not 1<=len(words)<=5:return None
    if not all(re.fullmatch(r'[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*',w) for w in words):return None
    # At least one code-like source word mixes letters and digits, not just
    # a separate count. Require an uppercase letter as additional evidence.
    if not any(any(c.isdigit() for c in w) and any(c.isupper() for c in w) for w in words):return None
    if any(w.casefold() in g.w.forms or w.casefold() in ARTICLE|BE|HAVE|AUX|PRONOUN for w in words):return None
    # A label can include a conventional descriptive noun after the code.
    # Do not interpret that suffix as a proved type or strip it off.
    if raw[0].islower():return None
    return Ref(' '.join(raw.casefold().split()),'kind')


def _matrix_subject(world,ts,text,refs):
    g=Grounder(world);low=[str(t).casefold() for t in ts]
    if len(low)==1 and low[0] in refs:return [(r,((low[0],r),),False) for r in refs[low[0]]]
    if set(low)&PRONOUN:return []
    ident=_identifier(g,ts,text)
    if ident:return [(ident,(),True)]
    try:
        ref=explicit_category(g,ts)
        if ref and (low[0] in ARTICLE or ref.name in world.seed['kinds'] or ref in world.kind_edges() or str(ts[0])[:1].isupper()):return [(ref,(),False)]
    except ERRORS:pass
    return []


def _positive_native(world,owner,tail,text):
    trial=world.fork();trial.continuous_partial=True;g=Grounder(trial)
    n,o=compose(g,tail,text,anchor=owner) or g.anchored(owner,tail,text)
    n=resolve(trial,n,occurrence=o)
    if (o or free_vars(n) or trial.entities!=world.entities or trial.claims!=world.claims or trial.history!=world.history or trial.events!=world.events or not constraints(trial,n)):
        raise Gap('operand_native_scope')
    if any(a.predicate=='qualified' and dict(a.roles).get('occurrence') for a in atoms(n)):raise Gap('operand_native_occurrence')
    return n


def _possession_members(world,owner,tail,text):
    """Each explicitly delimited indefinite nominal owns its restrictor.

    Reuse native existential composition per member. A missing member meaning
    stays open; do not flatten a restricted instance into a universal claim.
    Only repeated indefinite determiners with explicit relative boundaries are
    eligible; other coordination attachments remain ambiguous.
    """
    low=[str(t).casefold() for t in tail]
    if len(low)<6 or low[0] not in HAVE or low[1] not in {'a','an'}:return None
    cuts=[i for i in range(2,len(low)-1) if low[i]=='and' and low[i+1] in {'a','an'}]
    if not cuts or len(cuts)>3 or any(w==',' for w in low):return None
    # All conjunctions must be explained by member boundaries, not by an
    # arbitrarily chosen division of a nested relative predicate.
    if low.count('and')!=len(cuts):return None
    chunks=[];start=1
    for stop in cuts+[len(tail)]:
        chunk=tail[start:stop];words=low[start:stop];start=stop+1
        rel=[i for i,w in enumerate(words) if w in {'that','which','who'}]
        if len(rel)!=1 or not 1<rel[0]<len(chunk)-1:return None
        # An indefinite inside a relative can itself be coordinated. With
        # another indefinite argument before the separator, abstain.
        if any(w in ARTICLE for w in words[rel[0]+1:]):return None
        chunks.append(chunk)
    roots=[];open_spans=[]
    for chunk in chunks:
        try:n=_positive_native(world,owner,[tail[0],*chunk],text)
        except ERRORS:
            # Preserve the member's open attachment, not a guessed type or
            # an assertion that all members of its head have the property.
            n=open_attachment(owner,chunk,'coordinated_association_member',relation='has')
            if isinstance(n,tuple):n=n[0]
        if unresolved(n):open_spans.append((chunk[0].start,chunk[-1].end))
        roots.append((n,False))
    if not any(not unresolved(n) for n,_ in roots):return None
    # Repeated determiners do not prove outer attachment: the second nominal
    # may instead belong inside the first relative's operand. Preserve the
    # outer reading as a candidate, not agreed possession.
    return conjunction(*roots)[0],tuple(open_spans)



def _ambiguous_property_terms(world,node,tail,owned=None):
    """Keep relational versus opaque nominal meanings when a role proof is
    missing. Only source-exact adjacent nominal pairs qualify. This is a
    bounded expansion of existing native terms, not a guessed type or alias.
    """
    from .relational import contract,report
    low=[str(t).casefold() for t in tail];holes={}
    for a in atoms(node):
        if a.predicate!='property_of' or not contract(world,a) or report(world,a)[0] is not None:continue
        r=dict(a.roles);subject=r['subject'];prop=r['property']
        if not all(isinstance(v,Ref) and v.sort=='kind' for v in (subject,prop)):continue
        words=(subject.name+' '+prop.name).split()
        starts=[i for i in range(len(low)-len(words)+1) if low[i:i+len(words)]==words]
        if len(starts)!=1:continue
        i=starts[0];holes[a]=(Ref(' '.join(words),'kind'),(tail[i].start,tail[i+len(words)-1].end))
    if owned is not None:
        holes={a:(ref,span) for a,(ref,span) in holes.items()
               if all((t.start,t.end) in owned for t in tail if span[0]<=t.start<t.end<=span[1])}
    return holes


def _operand_alternatives(world,node,tail,limit,*,owned=None):
    holes=_ambiguous_property_terms(world,node,tail,owned)
    if 2**len(holes)>limit:raise WorkLimit('operand_alternative_budget')
    out=[]
    for options in product((False,True),repeat=len(holes)):
        n=_replace_values(node,{a:holes[a][0] for a,b in zip(holes,options) if b})
        if constraints(world,n):out.append(n)
    return tuple(dict.fromkeys(out)),tuple(span for _,span in holes.values())

def compose_operands(world,text,group,references,*,limit=8):
    result={'checks':0,'exhausted':False,'status':'not_applicable','roots':[]}
    if group or world.chronological or limit<1 or text.rstrip().endswith(('?','!')):return group,result
    g=Grounder(world);ts=g.tokens(text);low=[str(t).casefold() for t in ts];refs=references or {}
    if len(ts)<3 or len(ts)>96:return group,result
    report={f for x in world.seed.get('clause_frames',{}).values() for f in x['forms']}
    blocked=SCOPE|set(world.seed['modal_forms'])|set(world.seed.get('intent_forms',{}))|report|{'or','but',';',':','(',')','[',']','"','“','”','‘','’',"'",'every','each','all','some','many','most','few','any','other','only','also','?','!'}
    # 'also' is allowed only immediately after a source pronoun; preserve
    # the additive presupposition as an explicit deferred span.
    additive=len(low)>2 and low[0] in refs and low[1]=='also'
    if set(low)&(blocked-({'also'} if additive and low.count('also')==1 else set())):return group,result
    anchors=[i for i,w in enumerate(low) if i>0 and (w in HAVE or w in world.forms and world.seed['frames'][world.forms[w]].get('pattern')==['object'])]
    if not anchors:return group,result
    # Matrix anchor must be the first finite/known predicate, not an inner
    # relative or second verb after a discarded governing clause.
    i=anchors[0];prefix=ts[:i];subject=prefix[:-1] if additive and i==2 else prefix
    if any(w in BE|HAVE|AUX or w in world.forms and w not in world.seed['kinds'] or w in {'that','which','who',',','and'} for w in low[:i]):return group,result
    owners=_matrix_subject(world,subject,text,refs)
    if not owners:return group,result
    if len(owners)>limit:result['exhausted']=True;return group,result
    # Only expand the missing group through an identifier, explicit nominal
    # coordination, or additive reference. Other gaps use prior providers.
    if 'and' not in low and not additive and not any(open_id for _,_,open_id in owners):return group,result
    candidates=[]
    for owner,bindings,open_id in owners:
        result['checks']+=1;deferred=[]
        if open_id:deferred.append((subject[0].start,subject[-1].end))
        if additive:deferred.append((ts[1].start,ts[1].end))
        # Do not drop a failed competing owner interpretation. All alternatives
        # must be covered or no agreed graph group is emitted.
        try:
            members=_possession_members(world,owner,ts[i:],text) if low[i] in HAVE else None
            if members is not None:
                n,spans=members;deferred.extend(spans)
            else:n=_positive_native(world,owner,ts[i:],text)
            if not constraints(world,n) or free_vars(n):raise Gap('operand_native_constraints')
            if unresolved(n):
                if not any(not o and not unresolved(root) for root,o in grounded_subtrees(n)):raise Gap('operand_no_grounded_root')
                if members is None:deferred.append((ts[i].start,ts[-1].end))
            variants,spans=_operand_alternatives(world,n,ts[i:],limit-len(candidates)) if members is None else ((n,),())
            deferred.extend(spans)
            # Native role distribution makes the shared known property
            # consequences available across competing full-list meanings.
            for variant in variants:
                projected=collection_property_projections(world,variant)
                if projected:variant=Form('and',(variant,*projected))
                candidates.append(Choice(variant,False,3.+len(ts)*.55,True,text,tuple((t.start,t.end) for t in ts),tuple(dict.fromkeys(deferred)),members is not None,'native_operand_composition',bindings,(owner,)))
            if members is not None:
                # Keep an explicit competing open attachment instead of
                # incorrectly forcing the outer member division.
                alt=open_attachment(owner,ts[i:],'coordination_attachment_open')
                candidates.append(Choice(alt,False,-3.,False,text,tuple((t.start,t.end) for t in ts),((ts[i].start,ts[-1].end),),True,'open_coordination',bindings,(owner,)))
            if not variants or len(candidates)>limit:raise WorkLimit('operand_alternative_budget')
        except WorkLimit as exc:
            result['status']='exhausted';result['exhausted']=True;result['failure']=str(exc);return group,result
        except ERRORS as exc:
            result['status']='native_unresolved';result['failure']=str(exc);return group,result
    result.update(status='composed',roots=[encode(c.node) for c in candidates],deferred=[c.deferred for c in candidates],scope_open=any(c.scope_open for c in candidates))
    return tuple(candidates),result


def refine_existing(world,text,group,*,limit=8):
    """Run the same role check on already decoded positive collection roots.

    No new parse is attempted. Do not mistake a completed syntax tree for
    complete semantic grounding. Scope-bearing or partial roots stay intact.
    """
    from dataclasses import replace
    from .relational import contract
    result={'status':'unchanged','checks':0,'exhausted':False,'roots':[]}
    if world.chronological:return group,result
    ts=Grounder(world).tokens(text);owned={(t.start,t.end) for t in ts};out=[]
    eligible=False
    for c in group:
        spec=world.seed['frames'].get(c.node.predicate,{}) if isinstance(c.node,Atom) else {}
        roles=dict(c.node.roles) if isinstance(c.node,Atom) else {}
        if (c.scope_open or c.occurrence or not c.lexical or c.deferred or set(c.selected)!=owned or unresolved(c.node)
            or not any((contract(world,roles.get(r)) or {}).get('member_operator')=='and' for r in spec.get('distributive_property_roles',()) if isinstance(roles.get(r),Atom))):
            out.append(c);continue
        eligible=True;result['checks']+=1
        try:
            variants,spans=_operand_alternatives(world,c.node,ts,limit-len(out))
            for n in variants:
                projected=collection_property_projections(world,n)
                combined=Form('and',(n,*projected)) if projected else n
                from .meaning_graph import mention_refs
                out.append(replace(c,node=combined,deferred=spans,anchors=mention_refs(c)))
            if not variants or len(out)>limit:raise WorkLimit('operand_alternative_budget')
        except WorkLimit as exc:return group,{**result,'status':'exhausted','exhausted':True,'failure':str(exc)}
        except ERRORS as exc:return group,{**result,'status':'native_unresolved','failure':str(exc)}
    if eligible:
        result.update(status='refined',roots=[encode(c.node) for c in out],deferred=[c.deferred for c in out])
        return tuple(dict.fromkeys(out)),result
    return group,result


def _reverse_property_terms(world,node,tail,owned):
    """The lexical provider may already own a compound rather than a term.
    Activate the same native property relation in typed operand positions.
    Do not reinterpret a defined category, a repeated reference, or a
    licensed compound. The open role must be a genuine native dependency.
    """
    from .relational import head_relations,bind,report
    from .nominals import shape
    low=[str(t).casefold() for t in tail];found={};values=list(_native_values(node));graph=None
    for a in atoms(node):
        spec=world.seed['frames'].get(a.predicate) or world.seed.get('relations',{}).get(a.predicate)
        if not spec or a.predicate in {'isa','property_of','qualified'}:continue
        for role,ref in a.roles:
            if role not in spec.get('roles',{}) or not isinstance(ref,Ref) or ref.sort!='kind' or values.count(ref)!=1:continue
            words=ref.name.split();sh=shape(world.seed,ref.name)
            if len(words)!=2 or not sh or sh['licensed'] or sh['blocked']:continue
            if graph is None:graph=world.kind_edges()
            if ref in graph:continue
            bearer,head=map(lambda w:Ref(w,'kind'),words)
            if 'property_of' not in head_relations(world,head):continue
            starts=[i for i in range(len(low)-1) if low[i:i+2]==words and all((t.start,t.end) in owned for t in tail[i:i+2])]
            if len(starts)!=1:continue
            i=starts[0]
            try:term=bind(world,head,bearer,relation='property_of')
            except ERRORS:continue
            if report(world,term)[0] is None:found[ref]=(term,(tail[i].start,tail[i+1].end))
    return found


def _replace_values(node,replacements):
    if node in replacements:return replacements[node]
    if isinstance(node,Atom):return atom(node.predicate,**{k:_replace_values(v,replacements) for k,v in node.roles})
    if isinstance(node,Form):return Form(node.op,tuple(_replace_values(n,replacements) for n in node.args),node.var,_replace_values(node.domain,replacements))
    return node


def refine_nested(world,text,group,*,limit=8):
    """Reuse the M77 operand alternative algebra throughout owned native trees.

    Adjacent noun pairs with an open native property contract may be a term or
    a compound identity. Keep the same source scope and both hypotheses. No
    type edge, alias, or witness is introduced. Existing partial spans survive.
    A budget overflow cannot certify the old single reading.
    """
    from dataclasses import replace
    result={'status':'not_applicable','checks':0,'exhausted':False,'pairs':[]}
    if world.chronological or not group or text.rstrip().endswith(('?','!')):return group,result
    ts=Grounder(world).tokens(text)
    if not ts or len(ts)>96:return group,result
    # All compared readings must share descriptive ownership. Retain earlier
    # nonlexical/scope alternatives exactly; never use them to promote facts.
    if any(c.occurrence or c.scope_open or not c.lexical or free_vars(c.node) for c in group):return group,result
    pairs={};out=[]
    try:
        for c in group:
            holes=_ambiguous_property_terms(world,c.node,ts,set(c.selected))
            reverse=_reverse_property_terms(world,c.node,ts,set(c.selected))
            if not holes and not reverse:out.append(c);continue
            result['checks']+=1
            if 2**(len(holes)+len(reverse))>limit:raise WorkLimit('joint_operand_alternative_budget')
            variants,spans=_operand_alternatives(world,c.node,ts,limit,owned=set(c.selected))
            if not variants:raise Gap('joint_operand_no_valid_variant')
            pairs.update(holes)
            pairs.update({term:(ref,span) for ref,(term,span) in reverse.items()})
            spans=tuple(sorted(set(spans)|{span for _,span in reverse.values()}))
            for n in variants:
                for bits in product((False,True),repeat=len(reverse)):
                    candidate=_replace_values(n,{ref:reverse[ref][0] for ref,bit in zip(reverse,bits) if bit})
                    if not constraints(world,candidate):continue
                    out.append(replace(c,node=candidate,deferred=tuple(sorted(set(c.deferred)|set(spans))),operand_spans=spans))
        if not pairs:return group,result
        # If another provider already supplied the compound reading, mark its
        # same owned operand open as well; do not let a duplicate close it.
        normalized=[]
        for c in out:
            refs=set(_native_values(c.node));spans=set(c.deferred);owned=set(c.selected)
            extra={span for term,(ref,span) in pairs.items() if (term in refs or ref in refs) and all((t.start,t.end) in owned for t in ts if span[0]<=t.start<t.end<=span[1])}
            spans.update(extra)
            owned_spans=tuple(sorted(set(c.operand_spans)|extra))
            normalized.append(replace(c,deferred=tuple(sorted(spans)),operand_spans=owned_spans))
        out=list(dict.fromkeys(normalized))
        if len(out)>limit:raise WorkLimit('joint_operand_alternative_budget')
        result.update(status='retained',pairs=[{'relation':encode(a),'identity':encode(ref),'span':span} for a,(ref,span) in pairs.items()],alternatives=len(out))
        return tuple(out),result
    except WorkLimit as exc:return group,{**result,'status':'exhausted','exhausted':True,'failure':str(exc)}
    except ERRORS as exc:return group,{**result,'status':'unresolved','exhausted':True,'failure':str(exc)}


def _native_values(node):
    yield node
    if isinstance(node,Atom):
        for _,v in node.roles:yield from _native_values(v)
    elif isinstance(node,Form):
        for n in node.args:yield from _native_values(n)
        yield from _native_values(node.domain)


def compose_addressed_operands(world,text,group,models,*,limit=8,budget=512,contexts=None,factorized=False):
    """Bounded local closure on native positive operand addresses.

    Each assignment has its own source span, role tree and teaching basis.
    Join only distinct addresses on the SAME original source tree with exact
    compatible source requirements. Singletons remain available even when a
    joint hypothesis is contradicted or the search is incomplete. The native
    graph remains the authority for path compatibility, and the proof engine
    computes consequences. No source rewrite or promotion to agreement.
    """
    from dataclasses import replace
    from itertools import combinations
    from .situations import descriptive_addresses
    from .meaning_graph import OperandHypothesis,factorable_operands
    from .acquisition import recursive_relational_candidates
    from .decoding_trace import unowned_quotation
    info={'checks':0,'matches':0,'joins':0,'addresses':0,'candidates':[],
          'exhausted':False,'work':0,'factor_bundles':0,'factor_members':0}
    tokens=Grounder(world).tokens(text)
    if world.chronological or unowned_quotation(tokens):return (),info
    out=[];seen=set()
    def spend(n=1):
        if info['work']+n>budget:info['exhausted']=True;return False
        info['work']+=n;return True
    def compatible(req):
        return len(dict(req))==len(set(req))
    def identity(c):
        return (c.node,c.source,c.bindings,c.anchors,c.selected,c.operand_spans)
    originals=[];roots=set()
    for c in group:
        if c.occurrence or c.scope_open or not c.lexical or c.conditional_head is not None or c.operand_hypotheses:continue
        key=(identity(c),c.requirements,c.learning_basis)
        if key not in roots:roots.add(key);originals.append(c)
    for c in originals:
        by_address={}
        for address,fragment in descriptive_addresses(c.node):
            if not address or not isinstance(fragment,Atom) or fragment.predicate!='unresolved_action':continue
            roles=dict(fragment.roles);surface=roles.pop('surface',None)
            if set(roles)!={'subject','object'} or not isinstance(surface,str):continue
            positions=[t for t in tokens if str(t).casefold()==surface.casefold()]
            if len(positions)!=1 or any(unresolved(v) or free_vars(v) for v in roles.values()):continue
            if not spend():break
            info['checks']+=1;info['addresses']+=1;span=(positions[0].start,positions[0].end)
            # Reuse already retained assignments on the same original tree.
            # Their exact teaching paths are checked again by graph/branch.
            candidates=by_address.setdefault(address,[])
            for old in group:
                if identity(old)!=identity(c):continue
                for h in old.operand_hypotheses:
                    if h.address==address and h.fragment==fragment and h.span==span and h not in candidates:
                        if not spend():break
                        candidates.append(h)
            if info['exhausted']:break
            found=recursive_relational_candidates(world,roles,models,limit=limit,contexts=contexts,max_work=max(0,budget-info['work']))
            info['work']+=found['work'];info['matches']+=found['work'];info['exhausted']|=found['exhausted']
            for row in found['candidates']:
                req=tuple(dict.fromkeys((*c.requirements,*row.get('source_requirements',()))))
                basis=tuple(dict.fromkeys((*c.learning_basis,*row.get('learning_basis',()))))
                if not compatible(req):continue
                h=OperandHypothesis(address,fragment,row['meaning'],span,req,basis)
                if h not in candidates:candidates.append(h)
            if info['exhausted']:break
        slots=[v for v in by_address.values() if v]
        if not slots:continue
        # Preserve local options before expanding products. Larger joins are
        # tried first after singletons, so a bounded search can still expose
        # a complete simultaneous interpretation when one is available.
        def retain(hs,packed=False):
            if not spend():return False
            if len(hs)>1:info['joins']+=1
            req=tuple(dict.fromkeys((*c.requirements,*(r for h in hs for r in h.requirements))))
            if not compatible(req):return True
            basis=tuple(dict.fromkeys((*c.learning_basis,*(r for h in hs for r in h.learning_basis))))
            key=(identity(c),hs,req,basis,packed)
            if key in seen:return True
            seen.add(key)
            choice=replace(c,sense='learned_nested_action',conditional_head=None,operand_hypotheses=hs,factorized=packed,
                           requirements=req,learning_basis=basis,
                           deferred=tuple(dict.fromkeys((*c.deferred,*(h.span for h in hs)))))
            # Existing assignments are still eligible for joining, but do not
            # consume additional graph alternative slots if already present.
            if any(identity(old)==identity(c) and old.operand_hypotheses==hs and old.requirements==req
                   and old.learning_basis==basis and old.factorized==packed for old in group):return True
            if len(out)>=limit:info['exhausted']=True;return False
            out.append(choice)
            if packed:info['factor_bundles']+=1;info['factor_members']+=len(hs)
            info['candidates'].append({'meaning':c.node,'retained_source_tree':c.node,'operand_hypotheses':[h.receipt() for h in hs],
                                       'source_requirements':req,'learning_basis':basis,'status':'factorized_operand_bundle' if packed else 'conditional_operand_assignment'})
            return True
        # The common deterministic case does not need any subset choices in
        # the global graph. Each member remains independently addressable in
        # the existing conditional proof context. Do not compress ambiguity.
        packed=tuple(options[0] for options in slots) if all(len(options)==1 for options in slots) else ()
        if factorized and factorable_operands(world,packed):
            if not retain(packed,packed=True) or info['exhausted']:break
            continue
        stop=False
        for options in slots:
            for h in options:
                if not retain((h,)):stop=True;break
            if stop:break
        if not stop:
            for size in range(len(slots),1,-1):
                for selected in combinations(slots,size):
                    for hs in product(*selected):
                        if not retain(tuple(hs)):stop=True;break
                    if stop:break
                if stop:break
        if stop or info['exhausted']:break
    return tuple(out),info


def compose_learned_relations(world,text,group,models,*,limit=8,contexts=None,source_recovery=False,recursive_fragments=False,addressed=False,operand_budget=512,factorized=False):
    """Experimental early composition from acquired native relational trees.

    Only source-owned, unscoped descriptive action holes are eligible. The
    native nominal composer consumes the original operand, not rewritten text.
    Keep the original hole and competing interpretations; every new sense is
    explicitly nonlexical and depends on the exact unresolved action span.
    """
    from dataclasses import replace
    from .acquisition import recursive_relational_candidates
    from .grounding import constraints
    from .reasoning import free_vars
    from .decoding_trace import unowned_quotation
    def refs(n):
        if isinstance(n,Ref):return {n}
        if isinstance(n,Atom):return set().union(*(refs(v) for _,v in n.roles))
        if isinstance(n,Form):return set().union(*(refs(v) for v in n.args))
        return set()
    out=list(group);receipts=[];checks=0;exhausted=False
    if world.chronological or not models and not source_recovery:return group,{'checks':0,'candidates':[],'exhausted':False}
    tokens=Grounder(world).tokens(text)
    if unowned_quotation(tokens):return group,{'checks':0,'candidates':[],'exhausted':False}
    for c in group:
        if c.occurrence or c.scope_open or not isinstance(c.node,Atom) or c.node.predicate!='unresolved_action':continue
        r=dict(c.node.roles);surface=r.pop('surface',None);attachment=r.pop('attachment',None)
        if set(r)!={'subject','object'} or not isinstance(surface,str):continue
        positions=[i for i,t in enumerate(tokens) if str(t).casefold()==surface.casefold()]
        if len(positions)!=1 or positions[0]==0 or positions[0]+1>=len(tokens):continue
        i=positions[0];spans=(tokens[i].start,tokens[i].end)
        # A native source owner must have retained all of the actual operand
        # references. No participant can be synthesized by the learned tree.
        original=refs(r['object'])|refs(attachment)
        relations={dict(m['template'].roles)['object'].predicate for m in models
                   if isinstance(m['template'],Atom) and set(dict(m['template'].roles))==set(r)
                   and isinstance(dict(m['template'].roles)['object'],Atom)}
        role_maps=[r] if attachment is None else []
        for relation in sorted(relations):
            if checks>=limit:exhausted=True;break
            checks+=1;trial=world.fork();g=Grounder(trial)
            try:
                value=g.np(tokens[i+1:],text,as_kind=True,concept=True,allow_new=False,relation=relation)
                if refs(value)!=original or unresolved(value) or free_vars(value) or trial.entities!=world.entities or trial.claims!=world.claims:continue
                role_maps.append({**r,'object':value})
            except ERRORS:continue
        for mapped in role_maps:
            found=recursive_relational_candidates(world,mapped,models,limit=limit,contexts=contexts)
            exhausted|=found['exhausted']
            for row in found['candidates']:
                n=row['meaning']
                if n==c.node or not constraints(world,n):continue
                if len(receipts)>=limit:exhausted=True;break
                basis=tuple(row.get('learning_basis',()))
                if any(x.node==n and x.learning_basis==basis for x in out):continue
                # Do not improve the score by assuming a learned sense is
                # lexical evidence. The unresolved source verb remains a gap.
                out.append(replace(c,node=n,lexical=False,deferred=tuple(dict.fromkeys((*c.deferred,spans))),sense='learned_relational_sense',requirements=tuple(dict.fromkeys((*c.requirements,*row.get('source_requirements',basis)))),learning_basis=basis))
                receipts.append({**row,'source_fragment':c.node,'source_span':spans,'operand_span':(tokens[i+1].start,tokens[-1].end)})
    if recursive_fragments and not addressed and not exhausted:
        # Positive native conjuncts already own their participant identities.
        # Activate the action hole without re-parsing its surrounding clause,
        # replacing the source tree, or stripping its governing qualification.
        # A conditional head is separate from independent lexical siblings.
        from .situations import descriptive_components
        for c in group:
            if c.occurrence or c.scope_open or not c.lexical or c.conditional_head is not None:continue
            for fragment in descriptive_components(c.node):
                if fragment==c.node or not isinstance(fragment,Atom) or fragment.predicate!='unresolved_action':continue
                roles=dict(fragment.roles);surface=roles.pop('surface',None)
                if set(roles)!={'subject','object'} or not isinstance(surface,str):continue
                positions=[t for t in tokens if str(t).casefold()==surface.casefold()]
                if len(positions)!=1 or any(unresolved(v) or free_vars(v) for v in roles.values()):continue
                if checks>=limit:exhausted=True;break
                checks+=1;span=(positions[0].start,positions[0].end)
                found=recursive_relational_candidates(world,roles,models,limit=max(1,limit-len(receipts)),contexts=contexts)
                exhausted|=found['exhausted']
                for row in found['candidates']:
                    n=row['meaning'];basis=tuple(row.get('learning_basis',()));req=tuple(dict.fromkeys((*c.requirements,*row.get('source_requirements',()))))
                    if len(receipts)>=limit:exhausted=True;break
                    if any(x.node==c.node and x.conditional_head==n and x.learning_basis==basis and x.requirements==req for x in out):continue
                    out.append(replace(c,conditional_head=n,sense='learned_nested_action',deferred=tuple(dict.fromkeys((*c.deferred,span))),requirements=req,learning_basis=basis))
                    receipts.append({**row,'source_fragment':fragment,'source_span':span,'retained_source_tree':c.node,'conditional_head':n})
                if exhausted:break
            if exhausted:break
    operand_info=None
    if recursive_fragments and addressed:
        more,operand_info=compose_addressed_operands(world,text,group,models,limit=max(0,limit-len(receipts)),budget=max(0,operand_budget-max(1,checks)),contexts=contexts,factorized=factorized)
        out.extend(more);receipts.extend(operand_info['candidates'])
    if source_recovery and not exhausted:
        # A missing action tree is not evidence of a missing native meaning.
        # Enumerate exact source boundaries using existing nominal composition
        # and learned native role trees, not a new lexical action dictionary.
        more,detail=_recover_relational_operands(world,text,out,models,contexts or {},limit=max(0,min(limit-checks,operand_budget-checks-(operand_info['work'] if operand_info else 0)) if addressed else limit-checks),candidate_limit=max(0,limit-len(receipts)))
        out.extend(more);checks+=detail['checks'];receipts.extend(detail['candidates']);exhausted|=detail['exhausted']
    return tuple(out),{'checks':checks,'candidates':encode(receipts),'exhausted':exhausted or bool(operand_info and operand_info['exhausted']),**({'operand_work':operand_info['work'],'operand_checks':operand_info['checks'],'operand_matches':operand_info['matches'],'operand_joins':operand_info['joins'],'operand_exhausted':operand_info['exhausted'],'factor_bundles':operand_info['factor_bundles'],'factor_members':operand_info['factor_members']} if operand_info is not None else {})}


def _recover_relational_operands(world,text,existing,models,contexts,*,limit,candidate_limit):
    """Activate a learned native binary tree from source-owned operand spans.

    Open restrictions remain embedded in the original operand. A generalized
    head is computable only as a conditional premise with that full tree as
    its dependency, never an asserted location, modifier or lexical alias.
    """
    from .acquisition import recursive_relational_candidates
    from .grounding import constraints
    from .decoding_trace import unowned_quotation
    from .language import FUNCTION_WORDS
    from .reasoning import free_vars
    g=Grounder(world);ts=g.tokens(text);low=[str(t).casefold() for t in ts]
    info={'checks':0,'exhausted':False,'candidates':[]};out=[]
    if not 3<=len(ts)<=96 or text.rstrip().endswith(('?','!')) or unowned_quotation(ts):return out,info
    reports={f for x in world.seed.get('clause_frames',{}).values() for f in x['forms']}
    blocked=SCOPE|set(world.seed['modal_forms'])|set(world.seed.get('intent_forms',{}))|reports|{'or','but',';','(',')','[',']','every','each','all','any','?','!'}
    if set(low)&blocked:return out,info
    # The same native model may be acquired under more than one prefix path.
    # Each candidate keeps its own exact requirements and proof basis.
    eligible=[m for m in models if isinstance(m['template'],Atom) and set(dict(m['template'].roles))=={'subject','object'} and isinstance(dict(m['template'].roles)['object'],Atom)]
    native_specs={name:spec for name,spec in world.seed['frames'].items() if set(spec['roles'])=={'subject','object'} and not spec.get('effects') and spec.get('relational_arguments',{}).get('object')}
    if not eligible and not native_specs:return out,info
    def head(v):
        if isinstance(v,Atom):
            r=dict(v.roles)
            if v.predicate=='restricted' and set(r)=={'subject','content'} or v.predicate=='located' and set(r)=={'subject','location','relation'}:
                return head(r['subject'])
            # Descend only into native registered relational operands, not
            # arbitrary scoped content, negation or attribution.
            if v.predicate in world.seed.get('relations',{}):return atom(v.predicate,**{k:head(x) for k,x in v.roles})
        return v
    def spend():
        if info['checks']>=limit:info['exhausted']=True;return False
        info['checks']+=1;return True
    for i in range(1,len(ts)-1):
        surface=low[i]
        known=world.forms.get(surface)
        if not surface.isalpha() or surface in FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN or known and known not in native_specs:continue
        # A known finite predicate before this boundary belongs to another
        # matrix. Do not reinterpret its subordinate clause as a new action.
        if any(w in BE|HAVE|AUX|PRONOUN or w in world.forms and w not in world.seed['kinds'] or w in {'that','which','who',',','and'} for w in low[:i]):continue
        owners=_matrix_subject(world,ts[:i],text,{})
        if not owners:continue
        for owner,bindings,open_id in owners:
            if open_id or bindings:continue
            if known in native_specs:
                # A native role contract is the same activation address as an
                # acquired model. Do not wait for a learned pattern when the
                # native operation already owns the relational operand.
                if not spend():return out,info
                spec=native_specs[known];relation=spec['relational_arguments']['object']
                trial=world.fork();gg=Grounder(trial)
                try:
                    value=gg.np(ts[i+1:],text,as_kind=True,concept=True,allow_new=False,relation=relation)
                    core=head(value)
                    if (trial.entities!=world.entities or trial.claims!=world.claims or trial.history!=world.history or trial.events!=world.events or free_vars(value)
                            or not isinstance(core,Atom) or core.predicate!=relation or unresolved(core)):continue
                    root=atom(known,subject=owner,object=value);q=atom(known,subject=owner,object=core)
                    if not constraints(world,root) or not constraints(world,q):continue
                    if any(c.node==root for c in (*existing,*out)):continue
                    if len(out)>=candidate_limit:info['exhausted']=True;return out,info
                    span=(ts[i].start,ts[i].end);operand_span=(ts[i+1].start,ts[-1].end)
                    conditional=q if root!=q else None
                    c=Choice(root,False,-3.,False,text,tuple((t.start,t.end) for t in ts),(operand_span,),False,'native_relational_operand_recovery',(),(owner,),conditional_head=conditional)
                    out.append(c);info['candidates'].append({'meaning':root,'conditional_head':conditional,'status':'native_contract_hypothesis','source_span':span,'operand_span':operand_span,'recovered_boundary':True,'contract':known})
                except ERRORS:pass
                continue
            for m in eligible:
                pattern=m['template'];subject=dict(pattern.roles)['subject'];obj=dict(pattern.roles)['object']
                # A fallback boundary must have independent subject evidence.
                # Existing owned action fragments remain eligible even without
                # this extra evidence, via the ordinary matcher above.
                from .model import Var
                from .relational import kind_evidence
                context=contexts.get(m['id']);view=context[0] if context else world
                domain=next((d for d in m['domains'] if d['slot']==subject),None)
                if isinstance(subject,Var):
                    if not domain or not any(kind_evidence(view,owner,k.name,view.step)[0] is True for k in domain['kinds']):continue
                elif subject!=owner:continue
                if not spend():return out,info
                trial=world.fork();gg=Grounder(trial)
                try:
                    value=gg.np(ts[i+1:],text,as_kind=True,concept=True,allow_new=False,relation=obj.predicate)
                    if trial.entities!=world.entities or trial.claims!=world.claims or trial.history!=world.history or trial.events!=world.events or free_vars(value):continue
                    core=head(value)
                    if not isinstance(core,Atom) or core.predicate!=obj.predicate or unresolved(core):continue
                    found=recursive_relational_candidates(world,{'subject':owner,'object':core},[m],limit=1,contexts=contexts)
                    if not found['candidates']:continue
                    row=found['candidates'][0];root=atom(pattern.predicate,subject=owner,object=value)
                    if not constraints(world,root) or not constraints(view,root):continue
                    basis=tuple(row.get('learning_basis',()));req=tuple(row.get('source_requirements',basis));conditional=row['meaning'] if root!=row['meaning'] else None
                    if any(c.node==root and c.requirements==req and c.learning_basis==basis and c.conditional_head==conditional for c in (*existing,*out)):continue
                    if len(out)>=candidate_limit:info['exhausted']=True;return out,info
                    span=(ts[i].start,ts[i].end);operand_span=(ts[i+1].start,ts[-1].end)
                    deferred=(span,operand_span) if unresolved(value) else (span,)
                    c=Choice(root,False,-3.,False,text,tuple((t.start,t.end) for t in ts),deferred,False,'learned_relational_sense',(),(owner,),requirements=req,learning_basis=basis,conditional_head=conditional)
                    out.append(c);info['candidates'].append({**row,'meaning':root,'conditional_head':conditional,'source_fragment':atom('unresolved_action',subject=owner,object=value,surface=surface),'source_span':span,'operand_span':operand_span,'recovered_boundary':True})
                except ERRORS:continue
    return out,info


def reconsider_native_roles(reader,groups,rows,evidence,*,budget):
    """Reopen weakly grounded familiar frames using existing acquired trees.

    A role fit is not lexical evidence. Require an independently acquired
    paired descriptive pattern with identical participant bindings, and a
    strictly grounded alternate contract. Co-description supports a possible
    sense, never equivalence or a universal causal rule. No source is changed.
    """
    from dataclasses import replace
    from .concept_frontier import ConceptFrontier
    from .concepts import interaction
    from .situations import descriptive_addresses,replace_descriptive_address
    from .source_review import full
    from .decoding_trace import unowned_quotation
    from .reasoning import match,substitute
    from .acquisition import recursive_relational_candidates
    info={'work':0,'acquisition_work':0,'graph_attempts':0,'exhausted':False,'grounding':[],'hypotheses':[]}
    world=reader.base
    if world.chronological or evidence is None:return groups,info
    def charge(amount=1):
        if info['work']+amount>budget:info['exhausted']=True;return False
        info['work']+=amount;return True
    def leaves(n):
        return [(a,f) for a,f in descriptive_addresses(n) if isinstance(f,Atom) and f.predicate in world.seed['frames']]
    def paired(n):
        # Explicit positive co-description, not a pair of unrelated claims.
        ns=[f for _,f in leaves(n)]
        return [(a,b) for a in ns for b in ns if a.predicate!=b.predicate and a.roles==b.roles]
    def eligible(c):
        return full(c) and not c.bindings and not unowned_quotation(Grounder(world).tokens(c.source))
    frontier=ConceptFrontier(world,groups,{r['index'] for r in rows if r['graph_exhausted']},limit=max(1,budget),continuous=True,native_unification=True,evidence_context=evidence)
    # Index only positive paired exemplars; avoid inducing models on every
    # partially grounded sentence. Base models already belong to this episode.
    source_pairs={}
    for i,g in enumerate(groups):
        for c in g:
            if eligible(c):
                for a,b in paired(c.node):source_pairs.setdefault(a.predicate,set()).add(i)
    base_models=(reader._relational_models or {}).get('models',())
    base_pairs={a.predicate for m in base_models for a,b in paired(m['template'])}
    out=list(groups)
    for i,g in enumerate(groups):
        if rows[i]['graph_exhausted']:continue
        candidates=[];seen=set();reviewed=set();acquired=None;contexts={}
        for c in g:
            if not eligible(c):continue
            for address,fragment in leaves(c.node):
                if (address,fragment) in reviewed:continue
                reviewed.add((address,fragment))
                if not charge():break
                try:
                    view,owners=frontier.evidence_view(i)
                    report=interaction(view,fragment)
                except ERRORS:continue
                for role in report['roles']:
                    role['evidence_units']=sorted({owners[t] for t in role['evidence'] if t in owners})
                info['grounding'].append({'unit':i,'address':address,'meaning':encode(fragment),'status':report['status'],'roles':report['roles']})
                if report['status']!='underdetermined' or not any(r['status']=='unknown' for r in report['roles']):continue
                if not all(isinstance(v,Ref) and v.sort=='kind' for _,v in fragment.roles):continue
                possible_sources=source_pairs.get(fragment.predicate,set())-{i}
                if fragment.predicate not in base_pairs and len(possible_sources)<2:continue
                tokens=Grounder(world).tokens(c.source)
                spans=[(t.start,t.end) for t in tokens if world.forms.get(str(t).casefold())==fragment.predicate and (t.start,t.end) in c.selected]
                if len(spans)!=1:continue # no guessed occurrence or span
                span=spans[0]
                if acquired is None:
                    remaining=budget-info['work']
                    if remaining<=0:info['exhausted']=True;break
                    acquired,contexts=reader._prefix_models(groups,rows,evidence,budget=remaining,exclude_units=(i,),composed_examples=True) if len(possible_sources)>=2 else ({'models':[],'work':0,'graph_attempts':0,'exhausted':False},{})
                    charge(acquired['work']);info['acquisition_work']+=acquired['work'];info['graph_attempts']+=acquired['graph_attempts'];info['exhausted']|=acquired['exhausted']
                for m in (*base_models,*acquired['models']):
                    for old,new in paired(m['template']):
                        if old.predicate!=fragment.predicate:continue
                        if not charge():break
                        bindings=match(old,fragment)
                        if bindings is None or not all(d['kinds'] for d in m['domains']):continue
                        alternate=substitute(new,bindings)
                        if free_vars(alternate) or dict(alternate.roles)!=dict(fragment.roles):continue
                        # Reuse the existing model binder and exact type-domain
                        # dependency capture, not a second learner.
                        model={**m,'template':new}
                        found=recursive_relational_candidates(world,dict(alternate.roles),(model,),limit=1,contexts=contexts)['candidates']
                        if not found or any(x['state'] is not True for x in found[0]['fit']):continue
                        f=found[0];context=contexts.get(m['id']);fit_view=context[0] if context else view
                        try:
                            if interaction(fit_view,fragment)['status']!='underdetermined':continue
                            simulation=interaction(fit_view,alternate)
                        except ERRORS:continue
                        if simulation['status']!='compatible':continue
                        basis=list(f.get('learning_basis',()));req=list(f.get('source_requirements',()))
                        # The alternate frame's additional independent role
                        # proofs may differ from the model's learned domains.
                        deps=tuple(t for r in simulation['roles'] for t in r['evidence'])
                        trace=fit_view.explain_trace(deps)
                        hyp={t['input'] for t in trace.values() if str(t['input']).startswith('hypothetical')}
                        if context:
                            if not hyp<=context[1].keys():continue
                            for source in sorted(hyp):
                                guard,roots=context[1][source];req.append(guard);basis.extend(roots)
                        elif hyp:continue # base model only, no unowned role support
                        basis.extend(reader._base_learning_basis(trace))
                        req=tuple(dict.fromkeys(req))
                        # A stored compound assertion can retain its source
                        # receipt even if one child is subsequently disputed.
                        # Validate the independently owned descriptive leaves
                        # as well as the compound root, before and after use.
                        basis=tuple(dict.fromkeys((*basis,*((j,n) for j,root in basis for _,n in descriptive_addresses(root) if n!=root))))
                        if any(j==i for j,_ in (*req,*basis)) or not basis:continue
                        node=replace_descriptive_address(c.node,address,alternate)
                        if not constraints(world,node):continue
                        key=(node,req,basis)
                        if key in seen:continue
                        if len(candidates)>=8:info['exhausted']=True;break
                        seen.add(key)
                        from .meaning_graph import OperandHypothesis
                        h=OperandHypothesis(address,fragment,alternate,span,req,basis)
                        candidate=replace(c,node=node,lexical=False,sense='learned_role_reconsideration',deferred=(span,),requirements=req,learning_basis=basis,retrospective=any(j>i for j,_ in req),role_reconsideration=h)
                        candidates.append(candidate)
                        info['hypotheses'].append({'unit':i,**h.receipt(),'model':m['id'],'fit':encode(f['fit']),'alternate_simulation':simulation})
                    if info['work']>=budget:break
                if info['work']>=budget:break
            if info['work']>=budget:break
        if candidates:out[i]=tuple(dict.fromkeys((*g,*candidates)))
        if info['work']>=budget and i<len(groups)-1:info['exhausted']=True;break
    return out,info
