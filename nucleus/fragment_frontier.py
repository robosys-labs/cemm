"""Source-owned partial evidence, never an alternate truth/admission engine.

The existing native proposal search is reused on connector-delimited islands.
Fragment roots are not asserted outside their containing scope. Only an exact
positive nominal spine with a conservatively bounded attachment can extend
ordinary working consensus; it remains deferred and cannot close the unit.
"""
from .language import Grounder, ARTICLE, BE, HAVE, AUX, PRONOUN, alternate_frames, unresolved
from .meaning_search import search, SCOPE
from .meaning_graph import Choice
from .model import Atom, Ref, Form, atom, encode
from .grounding import constraints, atoms
from .reasoning import WorkLimit, free_vars
from .world import Gap
from .nominals import shape

ERRORS=(Gap,WorkLimit,ValueError,TypeError,KeyError)
CONNECTORS={'when','while','if','unless','until','before','after','because','although','though','but',';'}
ATTACHMENTS={'with','from','in','on','at','between','over','under','within','through','for','to','by','of'}


def _blocked(world, words):
    return bool(set(words)&(SCOPE|set(world.seed['modal_forms'])|set(world.seed['non_head_modifiers'])|{'but','or','except','exception','exceptions','proviso','only','hypothetically','theoretically'}))


def recover(world,text,group,references,*,limit=16):
    """Bounded independent source evidence. All offsets are source-relative.

    Scopes and omitted material are retained even for an exact local root.
    Work counts provider calls (not internal proof work). No observations,
    target questions, lexical learning, or hypothetical effects enter here.
    """
    result={'candidates':[],'anchors':[],'checks':0,'exhausted':False,'promoted':False}
    if world.chronological or not 1<=limit<=32:return group,result
    g=Grounder(world);ts=g.tokens(text);low=[str(t).casefold() for t in ts]
    if not ts or len(ts)>96:return group,result
    from .decoding_trace import unowned_quotation
    if any(w in {'(',')','[',']','{','}'} for w in low) or unowned_quotation(ts):return group,result
    entries={};promotions=[]
    def record(node, ids, island, origin, bindings=(), **extra):
        if not ids or free_vars(node):return
        selected=tuple(dict.fromkeys((ts[i].start,ts[i].end) for i in ids))
        owned=set(ids);missing=tuple(dict.fromkeys((t.start,t.end) for i,t in enumerate(ts) if i not in owned))
        key=(node,selected,tuple(bindings),origin)
        entries[key]={'meaning':encode(node),'selected':selected,'unresolved_spans':missing,'island':[ts[island[0]].start,ts[island[1]-1].end],
                      'origin':origin,'bindings':[(p,encode(r)) for p,r in bindings],
                      'scope':'open','asserted':False,**extra}
    def scan(a,b):
        if result['checks']>=limit:result['exhausted']=True;return []
        result['checks']+=1
        fragment=text[ts[a].start:ts[b-1].end]
        try:raw=search(world,fragment,limit=64,_proposals=True,_graph=True,_reference_hints=references or {},_ordered_lexical=True,_category_wrappers=True)
        except ERRORS:return []
        if raw['exhausted']:result['exhausted']=True;return []
        # A tokenization boundary is not allowed to alter source ownership.
        if [str(t).casefold() for t in raw.get('tokens',())]!=low[a:b]:return []
        found=[]
        for p in raw.get('proposals',()):
            if not p.lexical_support or p.occurrence or p.scope_open or unresolved(p.node):continue
            ids=tuple(a+i for i in p.indices)
            if not constraints(world,p.node):continue
            # A bare structural marker is not a nominal operand. The legacy
            # lexical scan can mistake an unrecognized spatial marker for a
            # participant when it cannot close the full frame.
            if any(isinstance(v,Ref) and v.sort=='kind' and v.name in ATTACHMENTS for n in atoms(p.node) for _,v in n.roles):continue
            found.append((p,ids))
        # Prefer an island-complete ownership hypothesis to a partial anchor
        # inside its nominal. Keep every complete competing interpretation.
        complete=[(p,ids) for p,ids in found if set(ids)==set(range(a,b))]
        if complete:found=complete
        for p,ids in found:record(p.node,ids,(a,b),'native_island',p.bindings)
        return found
    # Full-source raw alternatives include candidates formerly rejected by
    # whole-clause scope review. Keep them inspectable, not automatically true.
    raw=scan(0,len(ts))
    if not group and not text.rstrip().endswith(('?','!')) and not _blocked(world,low):
        for p,ids in raw:
            if not isinstance(p.node,Atom) or p.node.predicate!='isa' or p.bindings or not ids:continue
            stop=max(ids)+1
            # The positive matrix owns a contiguous prefix. A with-PP with
            # explicit nominal determiner is an open restriction, not another
            # independent proposition. No head inference is licensed.
            if tuple(sorted(ids))!=tuple(range(stop)) or low[stop:stop+1]!=['with'] or stop+2>=len(ts) or low[stop+1] not in ARTICLE:continue
            tail=low[stop+2:];finite=(set(world.forms)-set(world.seed['kinds']))|BE|HAVE|AUX|PRONOUN
            if any(w in finite|CONNECTORS|{'and',',',':',';','that','which','who','rather','instead','but'} for w in tail):continue
            if any(w in {'?', '!'} for w in tail):continue
            selected=tuple((ts[i].start,ts[i].end) for i in ids)
            promotions.append(Choice(p.node,False,3.+len(ids)*.55,True,text,selected,((ts[stop].start,ts[-1].end),),False,'fragment_nominal_spine'))
    # Scope markers partition the source into candidate islands. The raw
    # material outside each island is always still owned by the same unit.
    cuts=[i for i,w in enumerate(low) if w in CONNECTORS or w==',']
    start=0
    for stop in cuts+[len(ts)]:
        if stop>start and (start!=0 or stop!=len(ts)):
            scan(start,stop)
        start=stop+1
    # A known native unary sense may have a missing modifier/adjunct. Keep
    # exact nominal candidates before its anchor; do not erase modifier
    # tokens or guess that a spatial phrase is a destination.
    for i,w in enumerate(low):
        if w not in world.forms or i==0:continue
        left=max((j+1 for j in cuts if j<i),default=0)
        right=min((j for j in cuts if j>i),default=len(ts))
        if left==i or low[left] in PRONOUN or _blocked(world,low[left:i]):continue
        if i+1<right and low[i+1] not in ATTACHMENTS:continue
        from .grounding_contracts import expression_contract,instantiate_contract
        expression=expression_contract(world.seed,w)
        surfaces=tuple(dict.fromkeys((world.forms[w],*alternate_frames(world.seed,w,world.forms[w]))))
        unary=([expression['id']] if set(expression['parameters'])=={'subject'} else []) if expression else [
            f for f in surfaces if set(world.seed['frames'][f]['roles'])=={'subject'}]
        if not unary:continue
        boundaries=[i]
        if i-left>1 and low[i-1].endswith('ly'):boundaries.append(i-1)
        for stop in boundaries:
            if result['checks']>=limit:result['exhausted']=True;break
            result['checks']+=1
            try:subject=Ref(g.kind(ts[left:stop],allow_label=True),'kind')
            except ERRORS:
                # A grounded adjective can also be a verb form. Native
                # nominal restrictions preserve that independent sense.
                trial=world.fork();gg=Grounder(trial)
                try:subject=gg.np(ts[left:stop],text,as_kind=True,concept=True,allow_new=False,allow_label=True)
                except ERRORS:continue
                if trial.entities!=world.entities or trial.claims!=world.claims or unresolved(subject):continue
            for f in unary:
                try:n=instantiate_contract(world,expression,{'subject':subject}) if expression else atom(f,subject=subject)
                except ERRORS:continue
                if constraints(world,n):record(n,tuple(range(left,stop))+(i,),(left,right),'open_unary_roles')
    # Preserve the lexical action contract even if no complete role set can
    # be decoded. A missing participant remains an open role, not a witness.
    # This allows a later scope resolver to reuse the sense anchor instead of
    # rerunning lexical analysis. Concept/action dual senses remain possible.
    anchors=[]
    for i,w in enumerate(low):
        if w not in world.forms:continue
        from .grounding_contracts import expression_contract
        expression=expression_contract(world.seed,w)
        if expression is not None:
            anchors.append({'surface':text[ts[i].start:ts[i].end],'span':[ts[i].start,ts[i].end],
                'frame':expression['id'],'roles':{key:row['type'] for key,row in expression['parameters'].items()},
                'grounding_contract':expression,'status':'open_contract','asserted':False})
            continue
        for f in dict.fromkeys((world.forms[w],*alternate_frames(world.seed,w,world.forms[w]))):
            spec=world.seed['frames'][f]
            anchors.append({'surface':text[ts[i].start:ts[i].end],'span':[ts[i].start,ts[i].end],
                            'frame':f,'roles':spec['roles'],'status':'open_contract','asserted':False})
    result['anchors']=anchors[:128]
    if len(anchors)>128:result['exhausted']=True
    # Retain nominal head hypotheses for explicit classification roots.
    # Unknown modifiers are not intersective by default. This is only a
    # possible subtype relation, separate from consensus and learning.
    def positive(n):
        if isinstance(n,Form) and n.op=='and':
            for c in n.args:yield from positive(c)
        elif isinstance(n,Atom) and n.predicate=='qualified' and dict(n.roles).get('occurrence') is False:
            yield from positive(dict(n.roles)['content'])
        elif isinstance(n,Atom) and n.predicate=='isa':yield n
    for c in group:
        if c.scope_open or c.occurrence or not c.lexical:continue
        for n in positive(c.node):
            r=dict(n.roles);category=r.get('kind')
            if not isinstance(category,Ref):continue
            spec=shape(world.seed,category.name)
            if not spec or spec['blocked'] or spec['licensed']:continue
            ids=tuple(i for i,t in enumerate(ts) if (t.start,t.end) in c.selected)
            if ids:record(atom('isa',subject=r['subject'],kind=Ref(spec['head'],'kind')),ids,(0,len(ts)),'open_nominal_head',c.bindings,requires=encode(atom('isa',subject=category,kind=Ref(spec['head'],'kind'))))
    # A coordinated modifier list may have a shared nominal head. Retain a
    # possible classification against each source-compatible antecedent, but
    # keep the unresolved modifiers attached. An unknown modifier may be
    # non-intersective, so even a known head is not an agreed fact.
    if not _blocked(world,low) and low.count('and')==1 and ',' in low:
        for i,w in enumerate(low):
            if w not in BE or low[i+1:i+2] not in (['a'],['an']):continue
            if i!=1 or low[0] not in (references or {}):continue
            start=low.index('and')+1
            if not i+2<start<len(ts):continue
            # All pre-head material must remain a modifier dependency, not
            # an independent finite clause or a second category determiner.
            finite=(set(world.forms)-set(world.seed['properties'])-set(world.seed['kinds']))|BE|HAVE|AUX|ARTICLE|PRONOUN
            if set(low[i+2:start])&finite:continue
            for j in range(start,len(ts)):
                if result['checks']>=limit:result['exhausted']=True;break
                result['checks']+=1
                try:head=Ref(g.kind(ts[j:],allow_label=True),'kind')
                except ERRORS:continue
                spec=shape(world.seed,head.name)
                if head.name not in world.seed['kinds'] and not (spec and spec['licensed']):continue
                for ref in references[low[0]]:
                    n=atom('isa',subject=ref,kind=head)
                    if constraints(world,n):record(n,(0,i,i+1,*range(j,len(ts))),(0,len(ts)),'coordinated_modifier_head',((low[0],ref),),requires='intersective_modifier_scope')
    # An adjective's superlative morphology can activate a native selection
    # dimension via an already grounded comparative. The class membership
    # of the named selection is a possible meaning, not a proven rank or
    # identity. No superlative vocabulary or source-specific noun is seeded.
    if len(low)>5 and low[0]=='the' and not _blocked(world,low):
        surface=low[1];stems=[]
        if surface.endswith('iest'):stems.append(surface[:-4]+'ier')
        if surface.endswith('est'):stems.append(surface[:-3]+'er')
        if surface.endswith('st'):stems.append(surface[:-2]+'r')
        comparisons={tuple(world.seed['comparatives'][x]) for x in stems if x in world.seed['comparatives']}
        cuts_be=[i for i,w in enumerate(low) if w in BE]
        if len(comparisons)==1 and len(cuts_be)==1:
            i=cuts_be[0]
            if i>2 and low[i+1:i+2]==['the']:
                stop=next((j for j in range(i+2,len(ts)) if low[j] in ATTACHMENTS),len(ts))
                if result['checks']<limit and stop>i+2:
                    result['checks']+=1
                    try:
                        category=Ref(g.kind(ts[2:i],allow_label=True),'kind');selected=Ref(g.kind(ts[i+2:stop],allow_label=True),'kind')
                        n=atom('isa',subject=selected,kind=category)
                        if constraints(world,n):record(n,tuple(range(stop)),(0,len(ts)),'open_rank_selection',requires='superlative_selection_identity',comparison=list(next(iter(comparisons))))
                    except ERRORS:pass
                elif stop>i+2:result['exhausted']=True
    # A complete source island can own an embedded action-like word as a
    # nominal. Remove only strictly smaller raw spans in that same island;
    # never eliminate a competing full-scope meaning on a score.
    owned=[x for x in entries.values() if not x['unresolved_spans'] or
           (x['origin']=='native_island' and {tuple(t) for t in x['selected']}=={(t.start,t.end) for t in ts if x['island'][0]<=t.start<t.end<=x['island'][1]})]
    retained=[x for x in entries.values() if x['origin']!='native_island' or not any(set(x['selected'])<set(y['selected']) for y in owned)]
    result['candidates']=retained[:128]
    if len(entries)>128:result['exhausted']=True
    if not result['exhausted'] and promotions and len({c.node for c in promotions})==1:
        group=tuple(promotions[:1]);result['promoted']=True
    return group,result
