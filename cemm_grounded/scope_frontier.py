"""Source-owned native binders and scope-preserving descriptive projections.

The adapter supplies an explicit binder boundary; the existing native composer
builds the body. No witness is made, no predicate is learned and no scoped
operand is asserted naked. This is a bounded experimental reader provider.
"""
from dataclasses import replace
from .model import Atom,Form,Ref,Var,atom,encode
from .language import Grounder,BE,HAVE,AUX,PRONOUN,ARTICLE,FUNCTION_WORDS,unresolved
from .meaning_graph import Choice
from .reading import explicit_category,open_attachment
from .operand_frontier import _positive_native, _operand_alternatives, ERRORS
from .grounding import constraints,atoms,collection_property_projections
from .reasoning import free_vars,WorkLimit,semantic_key
from .world import Gap

# Internal role placeholders are never admitted or used as source premises.
OWNER=Ref('@scope:owner','kind'); MEMBER=Ref('@scope:member','kind')
X=Var('@scope:owner','entity'); Y=Var('@scope:member','entity')


def swap(n,values):
    if n in values:return values[n]
    if isinstance(n,Atom):return atom(n.predicate,**{k:swap(v,values) for k,v in n.roles})
    if isinstance(n,Form):return Form(n.op,tuple(swap(c,values) for c in n.args),n.var,swap(n.domain,values))
    return n


def bare(n):
    if isinstance(n,Atom) and n.predicate=='qualified':
        r=dict(n.roles)
        if set(r)=={'content','occurrence'} and r['occurrence'] is False:return bare(r['content'])
    if isinstance(n,Form) and n.op=='and':return Form('and',tuple(bare(c) for c in n.args))
    return n


def both(nodes):
    nodes=tuple(dict.fromkeys(nodes));return nodes[0] if len(nodes)==1 else Form('and',nodes)


def expand_positive(world,n):
    """Apply the existing role contract only within positive local scope."""
    n=bare(n)
    if isinstance(n,Form) and n.op=='and':return both(expand_positive(world,c) for c in n.args)
    if isinstance(n,Form) and n.op in {'forall','exists'}:
        return Form(n.op,(expand_positive(world,n.args[0]),),n.var,n.domain)
    if isinstance(n,Atom):
        parts=collection_property_projections(world,n)
        return both((n,*parts))
    return n


def scoped_parts(node,*,limit=64):
    """Native positive weakening, retaining each binder and its domain.

    Unknown conjuncts may be omitted; a purpose's matrix is factual while its
    goal is not. Existential weakening keeps a shared witness in the combined
    projection. Other constructors (including time and modality) are opaque.
    Only whole, closed variable environments leave this function.
    """
    work=0
    def visit(n):
        nonlocal work
        work+=1
        if work>limit:raise WorkLimit('scoped_projection_budget')
        n=bare(n)
        if isinstance(n,Form) and n.op=='and':
            children=[visit(c) for c in n.args]
            primary=[p[0] for p in children if p]
            if not primary:return []
            return list(dict.fromkeys([both(primary),*(v for p in children for v in p)]))
        if isinstance(n,Form) and n.op in {'forall','exists'}:
            if n.domain is None or unresolved(n.domain):return []
            return [Form(n.op,(p,),n.var,n.domain) for p in visit(n.args[0])]
        if isinstance(n,Form) and n.op=='purpose' and unresolved(n):return visit(n.args[0])
        return [] if unresolved(n) or any(a.predicate=='qualified' and dict(a.roles).get('occurrence') for a in atoms(n)) else [n]
    candidates=tuple(dict.fromkeys(n for n in visit(node) if not free_vars(n)))
    return tuple(n for n in candidates if scope_entails(node,n,limit=limit*4))


def scope_entails(source,target,*,limit=256):
    """Separate structural check for positive weakening; never unwrap a binder."""
    work=0
    def check(a,b):
        nonlocal work
        work+=1
        if work>limit:raise WorkLimit('scope_entailment_budget')
        a,b=bare(a),bare(b)
        if semantic_key(a)==semantic_key(b):return True
        if isinstance(b,Form) and b.op=='and':return all(check(a,c) for c in b.args)
        if isinstance(a,Form) and a.op=='and':return any(check(c,b) for c in a.args)
        if isinstance(a,Form) and a.op=='purpose' and unresolved(a):return check(a.args[0],b)
        if isinstance(a,Form) and a.op in {'forall','exists'} and isinstance(b,Form) and a.op==b.op and a.var==b.var and a.domain==b.domain:
            return check(a.args[0],b.args[0])
        return False
    return not unresolved(target) and not free_vars(target) and check(source,target)


def binder_domains(n):
    if isinstance(n,Form):
        if isinstance(n.domain,Ref) and n.domain.sort=='kind':yield n.domain
        for c in n.args:yield from binder_domains(c)
    elif isinstance(n,Atom):
        for _,v in n.roles:yield from binder_domains(v)


def _nominal(g,words):
    known=explicit_category(g,words)
    if known:return known
    low=[str(t).casefold() for t in words]
    # Only an explicitly delimited indefinite nominal can own an opaque
    # multiword identity. It establishes no head or type equivalence.
    if low[:1] not in (['a'],['an']):return None
    low=low[1:]
    if not 1<=len(low)<=4 or any(not w.replace('-','').isalpha() or w in FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN or w in g.w.forms for w in low):return None
    return Ref(' '.join(low),'kind')


def _bind_indefinite(world,node,tail):
    # A directly owned object in a positive relation is existential, not
    # a claim of identity with a kind. Do not replace an equal term elsewhere.
    g=Grounder(world);low=[str(t).casefold() for t in tail]
    if low[1:2] not in (['a'],['an']):return node,()
    cut=low.index('to') if 'to' in low else len(tail)
    domain=_nominal(g,tail[1:cut]);matrix=node.args[0] if isinstance(node,Form) and node.op=='purpose' else node
    matrix=bare(matrix)
    if not domain or not isinstance(matrix,Atom) or matrix.predicate not in {'use','contain','carry','hold','own','has'}:return node,()
    roles=dict(matrix.roles)
    if roles.get('subject')!=OWNER or roles.get('object')!=domain:return node,()
    matrix=atom(matrix.predicate,**{**roles,'object':Y})
    body=Form('purpose',(matrix,node.args[1])) if isinstance(node,Form) and node.op=='purpose' else matrix
    spans=() if domain.name in world.seed['kinds'] or domain in world.kind_edges() else ((tail[1].start,tail[cut-1].end),)
    return Form('exists',(body,),Y,domain),spans


def _relative_possession(world,tail,text):
    """One source-owned nominal member with an explicit relative restrictor.

    A bare grounded plural entails existence, not an exact count. An explicit
    indefinite also binds a witness rather than asserting every member has
    the relative property. Nested competing relative attachments are withheld.
    """
    g=Grounder(world);low=[str(t).casefold() for t in tail]
    if low[0] not in {'has','have'}:return None
    cuts=[i for i,w in enumerate(low) if w in {'that','which','who'}]
    if len(cuts)>1:raise Gap('quantified_relative_attachment')
    cut=cuts[0] if cuts else len(tail)
    nominal=tail[1:cut];words=low[1:cut]
    if not nominal:return None
    plural=False
    if words[0] in {'a','an'}:domain=_nominal(g,nominal)
    elif len(words)==1 and g.nominal_head(words[0])!=words[0]:
        plural=True;domain=Ref(g.nominal_head(words[0]),'kind')
    else:return None
    if domain is None:return None
    body=atom('has',subject=OWNER,object=MEMBER);spans=[]
    if plural or domain.name not in world.seed['kinds'] and domain not in world.kind_edges():spans.append((nominal[0].start,nominal[-1].end))
    if cuts:
        rest=tail[cut+1:]
        if not rest:raise Gap('quantified_relative_attachment')
        # A plural group need not have a single member satisfying every
        # restriction. Retain its collective reading as an open dependency.
        # A complex attachment also cannot erase the explicitly owned head.
        try:
            if plural or any(str(t).casefold() in {'a','an','that','which','who','or','but'}|PRONOUN for t in rest):raise Gap('quantified_relative_attachment')
            n=_positive_native(world,MEMBER,rest,text)
            variants,holes=_operand_alternatives(world,n,rest,8)
            if not variants:raise Gap('quantified_relative_operands')
            return tuple(Form('exists',(swap(both((body,expand_positive(world,v))),{MEMBER:Y}),),Y,domain) for v in variants),tuple(spans)+holes
        except WorkLimit:raise
        except ERRORS:
            gap=open_attachment(MEMBER,tail[cut:],'collective_or_relative_scope_open')
            return (Form('exists',(swap(both((body,gap)),{MEMBER:Y}),),Y,domain),),tuple(spans)+((tail[cut].start,tail[-1].end),)
    return (Form('exists',(swap(body,{MEMBER:Y}),),Y,domain),),tuple(spans)


def compose_scope(world,text,group,*,limit=8):
    d={'status':'not_applicable','checks':0,'exhausted':False,'roots':[]}
    if world.chronological or text.rstrip().endswith(('?','!')):return group,d
    g=Grounder(world);ts=g.tokens(text);low=[str(t).casefold() for t in ts]
    if not 3<=len(ts)<=96:return group,d
    # Inspect a closed nested attachment as well: a new indefinite after a
    # relative predicate can attach at more than one level. Do not accept a
    # single inherited parse as proof of a closed scope.
    if group:
        rel=[i for i,w in enumerate(low) if w in {'that','which','who'}]
        cuts=[i for i in range(len(low)-1) if low[i]=='and' and low[i+1] in {'a','an'}]
        if len(rel)>=2 and any(rel[0]<i<rel[-1] for i in cuts) and any(w in HAVE for w in low[:rel[0]]):
            if all(not c.scope_open and not c.occurrence for c in group):
                out=tuple(replace(c,scope_open=True,deferred=tuple(dict.fromkeys((*c.deferred,(ts[rel[0]].start,ts[-1].end))))) for c in group)
                return out,{**d,'status':'nested_attachment_open','checks':len(out),'roots':[encode(c.node) for c in out]}
        return group,d
    if low[0] not in {'each','every'}:return group,d
    # Scope-bearing words are handled by the native recursive adapter; never
    # erase negation, disjunction, modality, or a separate reporting clause.
    if set(low)&({'if','unless','although','though','because','but','or',';',':','(',')','"','“','”','not','never','only','except','when','while','during','before','after','together','collectively','combined'}|set(world.seed['modal_forms'])):return group,d
    cuts=[i for i in range(2,len(low)) if low[i] in BE|HAVE or low[i] in world.forms and low[i] not in world.seed['completed_forms']]
    if not cuts:return group,d
    cut=cuts[0];domain=explicit_category(g,ts[1:cut]);tail=ts[cut:]
    if domain is None or low[cut] in {'had','was','were'}:return group,d
    if set(low)&PRONOUN and not (low[cut] in {'has','have'} and any(w in {'that','which','who'} for w in low[cut+1:]) and not set(low[:cut+1])&PRONOUN):return group,d
    d['checks']=1
    try:
        member=_relative_possession(world,tail,text)
        if member is None:
            if low[cut] in HAVE:raise Gap('quantified_possession_scope')
            n=_positive_native(world,OWNER,tail,text)
            variants,holes=_operand_alternatives(world,n,tail,limit)
            # The body must actually refer to the source binder. Keep native
            # purpose and other scopes; no local projection into their goals.
            bound=[_bind_indefinite(world,v,tail) for v in variants]
            holes=tuple(dict.fromkeys((*holes,*(span for _,spans in bound for span in spans))))
            variants=tuple(expand_positive(world,v) for v,_ in bound)
        else:variants,holes=member
        if not variants or len(variants)>limit:raise WorkLimit('scope_alternative_budget')
        out=[]
        for n in variants:
            if not any(OWNER in dict(a.roles).values() for a in atoms(n)):raise Gap('scope_unowned_body')
            root=Form('forall',(swap(n,{OWNER:X}),),X,domain)
            if free_vars(root) or not constraints(world,root):raise Gap('scope_native_constraints')
            deferred=list(holes)
            if domain.name not in world.seed['kinds'] and domain not in world.kind_edges():deferred.append((ts[1].start,ts[cut-1].end))
            if unresolved(root) or any(k.name not in world.seed['kinds'] and k not in world.kind_edges() for k in binder_domains(n)):deferred.append((tail[0].start,tail[-1].end))
            out.append(Choice(root,False,3.+len(ts)*.55,True,text,tuple((t.start,t.end) for t in ts),tuple(dict.fromkeys(deferred)),False,'native_quantified_scope'))
        return tuple(out),{**d,'status':'composed','roots':[encode(c.node) for c in out]}
    except WorkLimit as exc:return group,{**d,'status':'exhausted','exhausted':True,'failure':str(exc)}
    except ERRORS as exc:return group,{**d,'status':'native_unresolved','failure':str(exc)}
