"""Bounded nominal composition: lexical head constraints are not synonymy.
Unknown modifiers retain a distinct kind and a reviewable head hypothesis.
"""
from .model import Atom, Form, Number, Ref, atom, decode, encode
from .grounding import atoms, digest


def kind_domain(seed, kind):
    found=set();todo=[kind]
    while todo:
        k=todo.pop()
        if k not in found:
            found.add(k);todo.extend(seed['kinds'].get(k,()))
    return found


def owned_modifier_rows(world, at=None):
    """Expose a noun's understood adjectives at its exact source occurrence.

    The whole open nominal remains its identity. Understanding one adjective
    does not settle the other modifiers, head category or physical referent.
    Only positive typed roles are visited; a quotation, goal, negation or
    hypothetical body cannot leak a property into the current world.
    """
    from .situations import (active_constituents,descriptive_addresses,
        active_occurrence_dependencies,scoped_owned_projection)
    from .transitions import role_types
    from .lexical_reconciliation import rank_labels,MIN_MARGIN
    at=world.step if at is None else at
    if not getattr(world,'active_reading',False):return
    for source,record in getattr(world,'active_roots',{}).items():
        seen=set()
        for address,part,deps,preferred,scope in active_constituents(world,source,record,at=at):
            for path,node in descriptive_addresses(part,address,links=True,event_scope=True):
                if not isinstance(node,Atom):continue
                spec=world.seed['frames'].get(node.predicate) or world.seed.get('relations',{}).get(node.predicate,{})
                types=role_types(spec) if spec else {}
                if node.predicate in {'state','isa'}:types={**types,'subject':'entity'}
                for role,value in node.roles:
                    if (types.get(role) in {None,'meaning','reference'} or
                            types[role].startswith('sort:')):
                        continue
                    introduction=()
                    if is_pending(value):
                        fields=dict(value.roles);identity=fields.get('identity')
                        if not isinstance(identity,Ref) or pending_compatibility(value,'entity') is not None:continue
                        label=identity.name
                    elif isinstance(value,Ref) and value in world.entities:
                        entity=world.entities[value];trace=world.traces.get(entity.introduction)
                        if (not entity.provisional or entity.declared_kind is None or trace is None
                                or trace.input_id!=source or trace.step>at):continue
                        identity=value;label=entity.declared_kind;introduction=(entity.introduction,)
                    else:continue
                    words=label.split()
                    if (len(words)<2 or any(w in world.seed.get('non_head_modifiers',())
                            or w.startswith(('non-','pseudo-')) for w in words)):
                        continue
                    occurrence=(*path,role)
                    checked=active_occurrence_dependencies(world,source,record,occurrence,deps,at)
                    if checked is None:continue
                    dependencies,_=checked;dependencies=tuple(dict.fromkeys((*dependencies,*introduction)))
                    # An initial adjective binds its own whole-noun bearer.
                    # Stop at the first unknown modifier instead of searching
                    # arbitrary compound interiors for property-like words.
                    for word in words[:-1]:
                        choices=rank_labels(word,world.seed['properties'],plurals=world.seed.get('plurals'))
                        if not choices or len(choices)>1 and choices[0]['score']-choices[1]['score']<MIN_MARGIN:break
                        selected=choices[0]
                        dimension,raw=world.seed['properties'][selected['target']]
                        value=decode(raw) if isinstance(raw,dict) else True
                        candidate=atom('state',subject=identity,dimension=dimension,value=value)
                        if raw is False:candidate=Form('not',(candidate,))
                        lesson=getattr(world,'property_lessons',{}).get(selected['target'])
                        key=(candidate,occurrence)
                        if key in seen:continue
                        seen.add(key)
                        owner={'source':source,'address':list(occurrence),'trace':record['trace'],
                            'reference_preferred':True,'nominal_modifier':{
                                'whole':encode(identity),'declared_label':label,'surface':word,'property':selected['target'],
                                'lexical':selected,'head_grounded':False},
                            'lexical_reconciliation':[{**selected,'category':'property',
                                'role_conditioned':True}] if selected['approximate'] else [],
                            'lexical_refs':(lesson['id'],) if lesson else ()}
                        if scope is not None:candidate=atom('described_part',content=candidate,context=scope[1])
                        candidate=scoped_owned_projection(world,candidate,owner)
                        yield candidate,dependencies,'active_owned_nominal_modifier',owner


def owned_individual_rows(world, at=None):
    """Retain an introduced participant's explicit whole-noun description.

    An unfamiliar noun can introduce a discourse participant without proving
    its physical type. Its exact declared category nevertheless belongs to
    that positive source occurrence. Project it with the source's existing
    guards and scope; do not put it into the independent type graph or infer
    a compound's head. Frame role expectations are never used as categories.
    """
    from .situations import (active_constituents, descriptive_addresses,
                             scoped_owned_projection, active_occurrence_dependencies)
    from .transitions import role_types
    at=world.step if at is None else at
    if not getattr(world,'active_reading',False):return

    def participants(node,address,depth=0):
        if depth>16 or not isinstance(node,Atom):return
        # These envelopes own content rather than assert its participants.
        if node.predicate in {'unresolved_fragment','quotation','definition','intended',
                              'described','described_part','inquiry'}:return
        spec=world.seed['frames'].get(node.predicate) or world.seed.get('relations',{}).get(node.predicate,{})
        types=role_types(spec) if spec else {}
        for role,value in node.roles:
            path=(*address,role)
            if isinstance(value,Ref) and value.sort=='entity':
                yield path,value
            elif (isinstance(value,Atom) and types.get(role) not in {None,'meaning','reference'}
                    and not types[role].startswith('sort:')):
                yield from participants(value,path,depth+1)

    introduced_by_source={}
    for ref,entity in world.entities.items():
        trace=world.traces.get(entity.introduction)
        if (entity.provisional and entity.declared_kind is not None
                and trace is not None and trace.step<=at):
            introduced_by_source.setdefault(trace.input_id,{})[ref]=entity
    for source,record in getattr(world,'active_roots',{}).items():
        introduced=introduced_by_source.get(source,{})
        if not introduced:continue
        emitted=set()
        for address,part,deps,preferred,scope in active_constituents(world,source,record,at=at):
            for path,component in descriptive_addresses(part,address,links=True,event_scope=True):
                for occurrence,ref in participants(component,path):
                    entity=introduced.get(ref)
                    if entity is None or (ref,occurrence) in emitted:continue
                    checked=active_occurrence_dependencies(world,source,record,occurrence,deps,at)
                    if checked is None:continue
                    dependencies,_=checked;emitted.add((ref,occurrence))
                    category=Ref(entity.declared_kind,'kind')
                    node=atom('isa',subject=ref,kind=category)
                    ownership={'source':source,'address':list(occurrence),'trace':record['trace'],
                        'reference_preferred':True,
                        'declared_nominal':{'entity':encode(ref),'kind':encode(category),
                            'introduction':entity.introduction,'surface':entity.label,
                            'grounded_instance':False}}
                    if scope is not None:
                        node=atom('described_part',content=node,context=scope[1])
                    # Apply temporal ownership before category closure too:
                    # a past noun description cannot supply a current edge.
                    node=scoped_owned_projection(world,node,ownership)
                    yield node,tuple(dict.fromkeys((*dependencies,entity.introduction))),\
                        'active_owned_individual_nominal',ownership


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


def owned_head_shape(seed, nominal):
    """The syntactic head candidate of one retained nominal occurrence.

    Unfamiliar heads are allowed only for an already constructed pending
    operand. This supplies a conditional interpretation, never a seed kind
    or an independently asserted taxonomy edge.
    """
    if not is_pending(nominal) or pending_compatibility(nominal,'entity') is not None:return None
    fields=dict(nominal.roles);label=fields['identity'].name
    spec=shape(seed,label)
    if spec is not None:return spec
    words=label.split();head=fields['head'].name
    if (not 2<=len(words)<=8 or words[-1]!=head or
            any(not all(p.isalpha() for p in w.split('-')) for w in words)):
        return None
    from .language import FUNCTION_WORDS,BE,HAVE,AUX,PRONOUN,ARTICLE
    if any(w in FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN|ARTICLE for w in words):return None
    modifiers=words[:-1]
    blocked=any(w in seed.get('non_head_modifiers',()) or w.startswith(('non-','pseudo-')) for w in modifiers)
    return {'compound':label,'head':head,'modifiers':modifiers,
            'modifier_roles':[None]*len(modifiers),'licensed':False,
            'blocked':blocked,'head_unimplemented':True}


def retained_category_head(world, surface):
    """Use retained grammatical category slots to recognize a query noun."""
    from .lexical_reconciliation import rank_labels,MIN_MARGIN,record_selection
    labels=set()
    for record in getattr(world,'active_roots',{}).values():
        for node in atoms(record.get('root')):
            if node.predicate!='isa':continue
            spec=owned_head_shape(world.seed,dict(node.roles).get('kind'))
            if spec and not spec['blocked']:labels.add(spec['head'])
    candidates=rank_labels(surface,labels,plurals=world.seed.get('plurals'))
    if not candidates or len(candidates)>1 and candidates[0]['score']-candidates[1]['score']<MIN_MARGIN:return False
    record_selection(world,{**candidates[0],'category':'category_head','candidates':candidates})
    return True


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
    from .language import ARTICLE,BE,HAVE,AUX,PRONOUN,FUNCTION_WORDS
    parts=label.split()
    reserved=ARTICLE|BE|HAVE|AUX|PRONOUN|FUNCTION_WORDS|set(world.seed['modal_forms'])
    forbidden=(set(world.forms)-set(world.seed['kinds'])-set(world.seed['properties'])
               -set(world.seed.get('nominal_modifiers',{})))|set(world.seed['numbers'])
    # This lexical scope guard applies even with a familiar final noun. A
    # clause cannot become a nominal merely because it ends in "water".
    if (not 2<=len(parts)<=8 or any(word in reserved|forbidden
            or not all(part.isalpha() for part in word.split('-')) for word in parts)):
        return None
    spec=shape(world.seed,label)
    if spec is None and getattr(world,'active_reading',False):
        # The surrounding native role supplies a noun-phrase boundary. An
        # unfamiliar head is still an operand; its modifiers, taxonomy and
        # expected type remain obligations instead of prerequisites to use.
        if label in world.seed['kinds']:return None
        spec={'compound':label,'head':parts[-1],'modifiers':parts[:-1],
              'modifier_roles':[None]*(len(parts)-1),'licensed':False,'blocked':False}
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
