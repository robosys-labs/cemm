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
    return (c.lexical and not c.occurrence and not c.scope_open and not c.context_paths and not c.deferred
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

def context_view(world,groups,limit):
    """Admit only unanimously complete independent descriptive roots.

    Never use the reader's speculative scene or unknown lexical hypotheses.
    Context is a disposable parsing environment, not an admission authority.
    """
    if len(groups)>limit:return None,[]
    view=world.fork();owners=[]
    for i,g in enumerate(groups):
        if not g or any(not full(c) or c.bindings for c in g):continue
        if len({semantic_key(c.node) for c in g})!=1:continue
        try:
            trial=view.fork();trial.step+=1;trial.input_id=f'hypothetical:source-review:{i}'
            trial.interpretation_refs.clear();trial.holes.clear();trial.admit(g[0].node,g[0].source)
            if trial.entities!=view.entities or trial.history!=view.history or trial.events!=view.events:continue
            view=trial;owners.append(i)
        except ERRORS:continue
    return view,owners

def review(world,text,group,groups,*,limit=32):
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
        view,context=context_view(world,groups,limit)
        if not context:return group,receipt
        try:
            receipt['attempts']+=1;node=describe(view,text,tokens)
            if not constraints(world,node):raise Gap('source_review_context_constraints')
        except ERRORS as exc:
            receipt['context_failure']=str(exc);return group,receipt
    # A structural review must not discard an already recovered temporal
    # qualification. The native adapter can return a bare stative root for
    # a past surface. Retain the original historical candidate instead.
    if any(isinstance(c.node,Form) and c.node.op=='past' for c in group) and not (isinstance(node,Form) and node.op=='past'):
        receipt['status']='temporal_scope_preserved';return group,receipt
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
