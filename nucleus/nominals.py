"""Bounded nominal composition: lexical head constraints are not synonymy.
Unknown modifiers retain a distinct kind and a reviewable head hypothesis.
"""
from .model import Atom, Number, Ref, atom, encode
from .grounding import atoms, digest


def kind_domain(seed, kind):
    found=set();todo=[kind]
    while todo:
        k=todo.pop()
        if k not in found:
            found.add(k);todo.extend(seed['kinds'].get(k,()))
    return found


def shape(seed, label):
    words=label.split()
    if len(words)<2 or label in seed['kinds']:return None
    if 'of' in words:
        if len(words)==3 and words[1]=='of' and words[0] in seed['kinds'] and words[2] in seed['kinds']:
            return {'compound':label,'head':words[0],'modifiers':words[1:],
                    'modifier_roles':['relation','complement'],'licensed':True,'blocked':False}
        return None # 'of' binds to the left head; never guess the complement is the head.
    # Longest grounded suffix preserves existing compound identities.
    for i in range(1,len(words)):
        head=' '.join(words[i:])
        if head not in seed['kinds']:continue
        modifiers=words[:i];rules=seed.get('nominal_modifiers',{})
        domain=kind_domain(seed,head)
        mismatches=[w for w in modifiers if isinstance(rules.get(w),dict) and not domain.intersection(rules[w]['domains'])]
        blocked=bool(mismatches) or any(w in seed.get('non_head_modifiers',[]) or w.startswith(('non-','pseudo-')) for w in modifiers)
        return {'compound':label,'head':head,'modifiers':modifiers,
                'modifier_roles':[rules[w]['role'] if isinstance(rules.get(w),dict) else rules.get(w) for w in modifiers],
                'licensed':not blocked and all(w in rules for w in modifiers),
                'domain_mismatches':mismatches,'blocked':blocked}
    return None


def licensed_head_suffixes(seed, label):
    """Use existing nominal licensing for a retained, open description.

    The ordinary head is still a candidate; a longer licensed compound can
    own more of the same suffix. Nothing here licenses the remaining modifiers
    or creates a taxonomy edge. Stop at a blocked whole nominal.
    """
    spec=shape(seed,label)
    if not spec or spec['blocked']:return ()
    words=label.split()
    # Comma-delimited modifier lists retain punctuation in the exact label.
    # A blocked non-head modifier must not escape the existing contract just
    # because its source span includes a comma.
    prefix=[word.strip(',') for word in spec['modifiers']]
    if any(w in seed.get('non_head_modifiers',()) or w.startswith(('non-','pseudo-')) for w in prefix):return ()
    if len(words)>32:return (spec['head'],)
    result=[spec['head']]
    # Only suffixes of the exact owned label, not a newly synthesized label.
    # The same shape contract is used by the older fragment frontier.
    for i in range(1,len(words)-1):
        suffix=' '.join(words[i:])
        if len(suffix.split())>8:continue
        child=shape(seed,suffix)
        if (child and child['licensed'] and child['head']==spec['head']
                and not child['blocked']):
            result.append(suffix)
            break
    return tuple(dict.fromkeys(result))


def specialization(world, label, *, graph=None, at=None):
    """An attested descriptive compound may specialize its head by a known kind.

    A native subtype proof licenses the narrower reading, not string similarity.
    Never create a reverse edge or infer a type from an unknown modifier.
    """
    if label in world.seed['kinds']:return None
    words=label.split()
    if len(words)<2 or len(words)>4:return None
    if any(w in world.seed.get('non_head_modifiers',()) or w.startswith(('non-','pseudo-')) for w in words):return None
    at=world.step if at is None else at
    graph=world.kind_edges(at) if graph is None else graph
    candidates=[]
    from .model import Form
    for i in range(1,len(words)):
        sub=Ref(' '.join(words[:i]),'kind');head=Ref(' '.join(words[i:]),'kind')
        if sub.name not in world.seed['kinds'] and sub not in graph:continue
        if head.name not in world.seed['kinds'] and head not in graph:continue
        paths=world.type_paths(sub,at,graph);proof=paths.get(head)
        if not proof:continue
        # An explicit conflicting taxonomy cannot license composition.
        if any(t<=at and isinstance(n,Form) and n.op=='not' and
               isinstance(n.args[0],Atom) and n.args[0].predicate=='isa' and
               dict(n.args[0].roles).get('subject') in {sub,*paths} and
               dict(n.args[0].roles).get('kind') in {head,*paths}
               for t,n,_ in world.assertions):continue
        candidates.append((sub,head,proof))
    return candidates[0] if len(candidates)==1 else None


def is_pending(value):
    """A nominal dependency is an operand, never a proposed head fact."""
    return isinstance(value,Atom) and value.predicate=='unresolved_nominal'


def pending_compatibility(value, expected):
    """The nominal's expected category is a requirement, not type evidence.

    Keep semantic categories open while rejecting structural roles that an
    entity description cannot fill. In particular, an Atom here is not a
    proposition merely because the native algebra also uses Atom for claims.
    """
    if not is_pending(value):return NotImplemented
    roles=dict(value.roles)
    required={'identity','head','surface','expected','conceptual'}
    if (not required<=set(roles)<=required|{'start','end'}
            or any(not isinstance(roles[k],Ref) or roles[k].sort!='kind' for k in ('identity','head','expected'))
            or not isinstance(roles['surface'],str) or not roles['surface'] or roles['conceptual'] is not True
            or ('start' in roles)!=('end' in roles)):
        return False
    if 'start' in roles:
        if (any(not isinstance(roles[k],Number) or roles[k].unit or roles[k].value.denominator!=1 for k in ('start','end'))
                or roles['start'].value<0 or roles['end'].value<=roles['start'].value):return False
    if expected in {'meaning','quantity','reference'} or expected.startswith(('quantity:','sort:')):return False
    return None


def pending_semantic_roles(value):
    """The complete valid pending operand, excluding only source positions.

    This key does not settle its whole identity, modifier, candidate head or
    expected type. It is local to guarded model matching; the source AST and
    its provenance remain unchanged.
    """
    if pending_compatibility(value,'entity') is not None:return None
    return tuple((key,term) for key,term in value.roles if key not in {'start','end'})


def pending(world, label, words, expected='entity'):
    """Retain one bounded nominal before its containing clause closes.

    Surface boundaries come from the existing nominal constructor. Neither
    the candidate head nor the role's expected category is asserted here.
    Reviewed lexical or explicit source classification can settle the head.
    """
    spec=shape(world.seed,label)
    if not spec or spec['licensed'] or specialization(world,label) or grounded_head(world,{'reason':'unresolved_nominal_modifier','detail':spec}):return None
    words=tuple(words)
    surface=' '.join(str(word) for word in words) or label
    roles={'identity':Ref(label,'kind'),'head':Ref(spec['head'],'kind'),
           'surface':surface,'expected':Ref(expected,'kind'),'conceptual':True}
    if words and all(hasattr(word,'start') and hasattr(word,'end') and hasattr(word,'source') for word in words):
        source=words[0].source
        start=min(word.start for word in words);end=max(word.end for word in words)
        if (all(word.source==source for word in words) and isinstance(source,str)
                and 0<=start<end<=len(source)):
            roles.update(surface=source[start:end],start=Number(start),end=Number(end))
    return atom('unresolved_nominal',**roles)


def retain_pending(world, node, value, text):
    """Use the existing nominal learning target without losing attachment.

    A repeated compound shares one review question. Distinct occurrences keep
    their native attachments and spans so source coverage remains auditable.
    """
    if not is_pending(value):return
    roles=dict(value.roles);identity=roles['identity'];spec=shape(world.seed,identity.name)
    if not spec:
        # A source-owned unknown head still needs a retained receipt. The
        # head is a question, not a seeded type or a classification fact.
        if not getattr(world,'active_reading',False) or pending_compatibility(value,'entity') is False:return
        head=roles['head'].name;words=identity.name.split()
        modifiers=[w for w in words if w!=head]
        spec={'compound':identity.name,'head':head,'modifiers':modifiers,
              'modifier_roles':[None]*len(modifiers),'licensed':False,
              'blocked':any(w in world.seed.get('non_head_modifiers',()) or w.startswith(('non-','pseudo-')) for w in modifiers),
              'domain_mismatches':[]}
    target=digest([world.input_id,'nominal',identity.name]);attachment=encode(value)
    detail={**spec,'meaning':encode(node),'candidate':encode(atom('isa',subject=identity,kind=roles['head'])),
            'surface':roles['surface'],'attachment':attachment,'attachments':[attachment],
            'input':world.input_id,'target':target}
    if 'start' in roles and 'end' in roles:
        start,end=int(roles['start'].value),int(roles['end'].value)
        if 0<=start<end<=len(text) and text[start:end]==roles['surface']:
            detail['source_span']={'start':start,'end':end,'text':text[start:end]}
            detail['source_spans']=[detail['source_span']]
    prior=next((g for g in world.gaps if g['detail'].get('target')==target),None)
    if prior:
        previous=prior['detail'];previous.update(meaning=encode(node),surface=roles['surface'])
        attachments=previous.setdefault('attachments',[previous['attachment']] if 'attachment' in previous else [])
        if attachment not in attachments:attachments.append(attachment)
        previous.setdefault('attachment',attachment)
        if 'source_span' in detail:
            previous.setdefault('source_span',detail['source_span'])
            spans=previous.setdefault('source_spans',[])
            if detail['source_span'] not in spans:spans.append(detail['source_span'])
        return
    world.gaps.append({'step':world.step,'input':world.input_id,'text':text,'reason':'unresolved_nominal_modifier','detail':detail})


def references(node):
    return {r for a in atoms(node) if not is_pending(a) for _,r in a.roles if isinstance(r,Ref) and r.sort=='kind'}


def head_edges(world, at, graph):
    # Lexical relations depend on an attested nominal and its native proof,
    # not the truth of any embedded claim. Never add instance facts here.
    attested={}
    for tr,(node,_) in world.claims.items():
        if world.traces[tr].step>at:continue
        for ref in references(node):
            if ' ' in ref.name:attested.setdefault(ref,tr)
    for ref,tr in sorted(attested.items(),key=lambda row:(len(row[0].name.split()),row[0].name)):
        composed=specialization(world,ref.name,graph=graph,at=at)
        if composed:
            narrower,head,proof=composed
            edge=(narrower,tuple(dict.fromkeys((tr,*proof))))
            if edge not in graph.setdefault(ref,[]):graph[ref].append(edge)
        spec=shape(world.seed,ref.name)
        if spec and spec['licensed']:
            edge=(Ref(spec['head'],'kind'),tr)
            if edge not in graph.setdefault(ref,[]):graph[ref].append(edge)


def retain(world, node, text):
    refs=references(node)
    for r in sorted(refs,key=lambda x:x.name):
        spec=shape(world.seed,r.name)
        if not spec or spec['licensed'] or specialization(world,r.name):continue
        detail={**spec,'meaning':encode(node),'candidate':encode(atom('isa',subject=r,kind=Ref(spec['head'],'kind'))),'surface':r.name}
        detail['target']=digest([world.input_id,'nominal',r.name])
        if any(g['detail'].get('target')==detail['target'] for g in world.gaps):continue
        world.gaps.append({'step':world.step,'input':world.input_id,'text':text,'reason':'unresolved_nominal_modifier','detail':detail})


def grounded_head(world, gap, at=None):
    if gap['reason']!='unresolved_nominal_modifier':return False
    from .model import Atom, Form
    detail=gap['detail'];sub=Ref(detail['compound'],'kind');head=Ref(detail['head'],'kind')
    at=world.step if at is None else at
    # An explicit kind relation in later source text can settle the head
    # without treating it as an episode-wide lexical lesson. Preserve conflict.
    if head not in world.type_paths(sub,at):return False
    return not any(step<=at and isinstance(n,Form) and n.op=='not' and n.args[0]==atom('isa',subject=sub,kind=head) for step,n,_ in world.assertions)


def lesson_refs(world,node):
    labels={r.name for r in references(node)}
    labels.update(world.entities[r].kind for a in atoms(node) for _,r in a.roles if isinstance(r,Ref) and r in world.entities)
    found=set()
    for label in labels:
        if label in world.learned_kinds:found.add(world.learned_kinds[label])
        spec=shape(world.seed,label)
        if spec and spec['licensed']:
            found.update(world.learned_modifiers[w] for w in spec['modifiers'] if w in world.learned_modifiers)
            if spec['head'] in world.learned_kinds:found.add(world.learned_kinds[spec['head']])
    return sorted(found)
