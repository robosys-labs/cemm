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



def _operand_alternatives(world,node,tail,limit):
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
    if 2**len(holes)>limit:raise WorkLimit('operand_alternative_budget')
    def substitute(value,choices):
        if value in choices:return choices[value]
        if isinstance(value,Atom):return atom(value.predicate,**{k:substitute(v,choices) for k,v in value.roles})
        if isinstance(value,Form):return Form(value.op,tuple(substitute(v,choices) for v in value.args),value.var,substitute(value.domain,choices))
        return value
    out=[]
    for options in product((False,True),repeat=len(holes)):
        n=substitute(node,{a:holes[a][0] for a,b in zip(holes,options) if b})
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
