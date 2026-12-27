"""Project source spans through the learned constructions before entity binding."""
from dataclasses import replace
from .reconstruction import Anchor,frontier,collection

def tokenize(language,text):
    return tuple(w for chunk in language.lexicon.chunks(text) for w in chunk)


def semantic_operator(view,form,operations=None):
    """Address a surface predicate in the document's native event space.

    Forward reconstruction, inverse compilation, open alternatives, and
    proof coverage must not each choose a different lemma.  Reversible
    morphology therefore proposes a distribution, while the predicates that
    actually exist in this document provide semantic evidence.  A surface is
    redirected only when exactly one represented operation is compatible;
    otherwise its ordinary learned address remains live and uncertainty is
    preserved by the caller.
    """
    language=getattr(view,'language',None)
    raw=str(form).casefold()
    if language is None:return raw
    inventory=set(operations if operations is not None else
                  (claim.op for claim in view.claims))
    root=language.lemma(raw)
    knowledge=getattr(view,'knowledge',None)
    lexicon=getattr(knowledge,'lexicon',{})
    addressed=lexicon.get(raw,lexicon.get(root,root))
    if not inventory or addressed in inventory:return addressed
    probable={name for name,_ in language.probable_operator_meanings(raw)}
    morph=language.lexicon.morph
    aliases=getattr(view.k,'predicate_aliases',{})
    compatible=[]
    for operation in inventory:
        canonical=aliases.get(operation,operation)
        candidates={operation,canonical,*morph.lemmas(operation),
                    *morph.lemmas(canonical)}
        if (operation in probable or canonical in probable or
                addressed in candidates or root in candidates):
            compatible.append(operation)
    return compatible[0] if len(set(compatible))==1 else addressed

def nominal(words,start,end):
    """Find one contiguous nominal under a determiner, excluding clause operators."""
    # Determiners never head a nominal.  A word which is merely *capable* of
    # being an attribute, however, can still be the only overt noun (``across
    # the square``).  Strip such lexical modifiers only while another token
    # remains to serve as the head.  Treating the lexical tag as an absolute
    # syntactic decision erased complete path stages for ordinary polysemes.
    while start<end and words[start].has('drop','possessive'):
        start+=1
    while start<end-1 and words[start].has('attribute','color','number'):
        start+=1
    if start>=end:return None
    material=words[start:end]
    if any(w.has('comma','clause_link','relative','subject_ref','object_ref',
        'plural_ref','poss_ref','possessive','time_hint','aux','modal','cop','negation',
        'drop','skip') or w.role() or w.genitive for w in material):
        return None
    # Participles are not globally predicates.  Inside a relation-bounded
    # nominal, an inflected form followed by an independently viable head is a
    # modifier candidate (``through a painted arch``, ``over a sloping ramp``).
    # It remains an operator when it is terminal or when no nominal head follows.
    # This structural test preserves unfamiliar modifiers without a word list
    # and still rejects subordinate clauses whose subject/auxiliary cues are
    # caught above.
    nominal_tags={'person','animate','thing','food','container','place','noun_like'}
    for offset,word in enumerate(material):
        if not word.has('form:completed','form:ongoing'):continue
        followers=material[offset+1:]
        if not any((candidate.proper or candidate.tags & nominal_tags or
                    not candidate.known and not candidate.inflected) and
                   not candidate.role() for candidate in followers):
            return None
    return start,end


def coordinated_nominals(words,start,end):
    """Return the members of one coordinated NP in source order.

    Commas and a learned conjunction are structural separators, not nominal
    material.  The same operation is used before assertion grounding and
    while opening question ports, so a serial list cannot acquire a different
    identity on the inverse path.
    """
    conjunctions=[i for i in range(start,end) if words[i].has('together','conj')
                  and not words[i].has('contrast','consequence','alternative')]
    if not conjunctions:return ()
    commas=[i for i in range(start,end) if words[i].has('comma')]
    # A fronted setting ends at a comma but a serial nominal does not.  Learned
    # role/time features distinguish the two without inspecting its words.
    for boundary in commas:
        prefix=words[start:boundary]
        if any(w.role() or w.has('time','time_hint','discourse','sequence')
               for w in prefix):
            start=boundary+1
    separators=sorted(i for i in (*commas,*conjunctions) if start<=i<end)
    spans=[];left=start
    for right in separators:
        if right>left:spans.append((left,right))
        left=right+1
    if left<end:spans.append((left,end))
    parts=[]
    for left,right in spans:
        part=nominal(words,left,right)
        if part is None:return ()
        left,right=part
        label=' '.join(w.form for w in words[left:right]
                       if not w.has('comma','clause_link'))
        if not label:return ()
        proper=any(w.proper for w in words[left:right])
        parts.append((label,proper,(left,right)))
    if len(parts)<2 or len({label for label,_,_ in parts})!=len(parts):return ()
    return tuple(parts)


def coordinated_ordinal_nominals(words,start,end):
    """Expand mutually exclusive ordinal qualifiers over one shared head.

    ``the second and fourth dancers`` has one overt noun but denotes two
    independently ranked members.  This is not ordinary adjective
    coordination: two ordinal positions in the same sequence cannot both
    modify one bearer.  The invariant makes the expansion reliable without
    a phrase list or a question-side special case.
    """
    material=[(i,w) for i,w in enumerate(words[start:end],start)
              if not w.has('drop','comma')]
    ordinals=[(i,w) for i,w in material if w.has('ordinal')]
    if (len(ordinals)<2 or not any(w.has('conj','together')
                                   for _,w in material)):return ()
    head_at,head=material[-1]
    if head.has('ordinal','conj','clause_link') or head.role():return ()
    if not (head.proper or head.has('person','animate','thing','food','container',
                                    'place','noun_like') or not head.known):return ()
    if head_at<=ordinals[-1][0]:return ()
    residual=[w for i,w in material if i!=head_at and not
              w.has('ordinal','conj','together')]
    if residual:return ()
    return tuple((f'{word.form} {head.form}',head.proper,(at,at+1))
                 for at,word in ordinals)


def resultative_transition(language,word):
    """Whether a learned state form denotes a change rather than a copula.

    This feature test is shared by forward reconstruction, inverse query
    compilation, and proof coverage.  The lexical curriculum supplies the
    categories; the mechanism does not enumerate verbs or attributes.
    """
    root=language.lemma(word.form)
    tags=set(word.tags)|set(language.lexicon.paradigm_tags.get(root,()))
    # Semantic evidence learned on one member of an inflectional paradigm is
    # usable by its siblings.  Copular/stative evidence vetoes a transition;
    # otherwise any witnessed direct-state form licenses the family.
    return 'direct_state' in tags and not tags.intersection(('cop','stable'))


def result_state_value(language,words,pivot):
    """The predicative value of a resultative transition, if any.

    Shared by inverse query compilation and proof coverage so both sides
    apply the same result-value window: dual-tagged object nouns are
    patients rather than values (``turned off the light``), while genuine
    predicative words after either a particle or a plain verb remain
    candidates (``looked in the small bag`` -> ``small``).  Unknown
    untagged complements remain the compiler's own fallback, not a shared
    predicative value.
    """
    if pivot is None:
        return None
    end=next((i for i in range(pivot+1,len(words))
              if words[i].role() in ('before','after') or
              words[i].has('clause_link','comma')),len(words))
    return next((w for w in words[pivot+1:end]
                  if w.has('attribute','color') and
                  not w.has('drop','ordinal','noun_like')),None)

def maximal(language,words,rows):
    if len(rows)<2 or not any(w.has('conj','clause_link') for w in words):return rows
    from .binding import coordinated
    rows=coordinated(language,words,rows)
    required={language.lemma(w.form) for w in words if w.known and
              not w.has('aux','modal','drop','noun_like','clause_link')}
    if len(required)<2:return rows
    claims=[[(x['op'],tuple(sorted((k,str(v)) for k,v in x.items() if not k.startswith('_'))))
             for x in row.claims] for row in rows]
    keep=frontier(claims,required)
    total=sum(rows[i].confidence for i in keep)
    if total<=0 or len(keep)==len(rows):return rows
    return tuple(replace(rows[i],confidence=rows[i].confidence/total) for i in keep)

def align(language,words,proposals):
    """Anchor explicit syntactic obligations separately from the winning claims."""
    units=tuple(w.form for w in words)
    lemmas=tuple(language.lemma(w.form) for w in words)
    def head_index(data):
        projected=data.get('_source_head')
        if isinstance(projected,int) and 0<=projected<len(words):
            return projected
        surface=str(data.get('_surface_operator','')).casefold()
        hits=[i for i,(unit,lemma) in enumerate(zip(units,lemmas))
              if lemma==data['op'] or surface and unit==surface]
        return hits[0] if len(hits)==1 else None
    # Resolve mention boundaries before either clause commits its anchors.
    for data in proposals:
        i=head_index(data)
        if i is None:continue
        data['_source_head']=i
        # A subject relative following an explicit nominal takes the
        # nearest matching argument of the prior clause as its bearer.
        if (i>=2 and words[i-1].has('relative') and data.get('item') and
                words[i-2].has('thing','animate','noun_like','person')):
            for parent in proposals:
                if (parent is not data and parent.get('actor')==data.get('actor') and
                    words[i-2].form in (parent.get('to'),parent.get('item'),parent.get('location'))):
                    bearer=words[i-2].form
                    # Bind a quantified member, rather than its plural head,
                    # on both sides of the relative-clause boundary.
                    j=i-3
                    while j>=0 and words[j].has('definite','indefinite'):j-=1
                    if (j>0 and words[j].has('prep:possessor') and
                        parent.get('amount')==units[j-1] and language.scalar(units[j-1])==1):
                        port=next(p for p in ('to','item','location') if parent.get(p)==bearer)
                        bearer=parent[port]=' '.join(units[j-1:i-1])
                    data['actor']=bearer
                    data.pop('_same_actor',None)
                    break
    for data in proposals:
        op=data['op']
        i=head_index(data)
        if i is None or data.get('speaker') or data.get('condition'):continue
        structural_route=({word.role() for word in words[i+1:]}
                          >= {'origin','target'} if i is not None else False)
        if (not i or (not words[i].known and not data.get('_surface_operator') and
                      not structural_route) or words[i].has('aux','modal')):
            continue
        from .binding import orient
        orient(language,words,op,data)
        anchors=[]
        def demand(port,span):
            a=Anchor.at(port,units,*span)
            anchors.append(a)
            return a.surface
        # Determine subject membership before a surface name becomes a
        # landmark. A shared predicate follows the complete nominal group.
        start=max((j+1 for j,w in enumerate(words[:i]) if w.has('comma')),default=0)
        subject_end=i
        while subject_end and words[subject_end-1].has('cop','aux','modal'):
            subject_end-=1
        # The head of an overt English ``N of N`` subject is the nominal to
        # the left of the learned possessor/content marker.  Packed analyses
        # may provisionally promote the right-hand nominal (``jam was a
        # present``), but the source dependency is decisive: retain the
        # right-hand nominal as a dependent of the left-hand bearer.  Both
        # assertion and question inversion then address one native nominal
        # graph instead of relying on a later alias repair.
        subject_links=[j for j in range(start+1,subject_end-1)
                       if words[j].has('prep:possessor') and
                       words[j].role()=='possessor']
        if len(subject_links)==1:
            j=subject_links[0]
            head=nominal(words,start,j)
            dependent=nominal(words,j+1,subject_end)
            if head and dependent:
                current=' '.join(str(data.get('actor','')).casefold().split())
                head_surface=' '.join(units[slice(*head)])
                dependent_surface=' '.join(units[slice(*dependent)])
                if current in (head_surface.casefold(),dependent_surface.casefold()):
                    # Numeric heads denote a partitive individual/group; the
                    # complete phrase is its identity rather than a nominal
                    # descriptor (``one of the frogs``).
                    if any(words[k].has('number','quantifier')
                           for k in range(*head)):
                        data['actor']=demand('actor',(head[0],dependent[1]))
                    else:
                        data['actor']=demand('actor',head)
                        data['descriptor_possessor']=demand(
                            'descriptor_possessor',dependent)
        ordinal_members=coordinated_ordinal_nominals(words,start,subject_end)
        members=ordinal_members or coordinated_nominals(words,0,subject_end)
        if members and not words[i].has('cop'):
            if ordinal_members:
                actor_start=next((j for j in range(start,subject_end)
                                  if not words[j].has('drop')),start)
                demand('actor',(actor_start,subject_end))
            else:
                for _,_,span in members:demand('actor#member',span)
            data['_members']=[(label,proper) for label,proper,_ in members]
            data['actor']=(' '.join(units[j] for j in range(actor_start,subject_end))
                           if ordinal_members else
                           ' and '.join(label for label,_,_ in members))
            if ordinal_members:data.pop('actor_attribute',None)
            for role in ('location','item','to'):
                if (data.get(role) in {x for x,_,_ in members} and
                        data[role] not in units[i+1:]):
                    data.pop(role)
        # Another independently proposed predicate closes the argument span.
        predicates={x['op'] for x in proposals if x.get('_interpretation')==data.get('_interpretation')}
        end=next((j for j in range(i+1,len(words)) if words[j].has('comma','clause_link','relative')
                  or lemmas[j] in predicates and words[j].known and
                  not words[j-1].has('drop','possessive')),len(words))
        if (i>=2 and words[i-1].has('subject_ref') and words[i-2].has('time_hint')
            and data.get('actor','').split()[-1:]==[units[i-1]]):
            data['time']=units[i-2]
            data['actor']=units[i-1]
            if i>=3 and data.get('amount')==units[i-3]:data.pop('amount')
        if (i+1<end and words[i+1].has('plural_ref','object_ref') and
            not words[i+1].has('subject_ref') and words[i-1].has('together') and
            not data.get('item') and data.get('actor')==units[i+1]):
            data['_same_actor']=True
            data['item']=data.pop('actor')
        # A pronoun before a separately determined patient cannot be that
        # patient's possessive determiner.
        if (words[i].has('give','pass') and i+2<end and
            words[i+1].has('person_ref') and words[i+2].has('drop') and data.get('item')):
            data.setdefault('to',units[i+1])
        # A directional following a proper object of motion occupies its
        # own goal port. The name cannot absorb the destination.
        if (words[i].has('motion') and i+2<end and words[i+1].proper and
            words[i+2].has('direction') and not words[i+2].proper and
            data.get('item')==' '.join(units[i+1:i+3]) and not data.get('to')):
            data['item']=demand('item',(i+1,i+2))
            data['to']=demand('to',(i+2,i+3))
            data['_proper_roles']=(data.get('_proper_roles','')+' item').strip()
        boundaries=[j for j in range(i+1,end) if words[j].role()]
        phrases=[(j,nominal(words,j+1,b)) for j,b in zip(boundaries,boundaries[1:]+[end])]
        # A route with several overt marker+nominal edges is stronger
        # evidence than a shallow parse which happened to keep only its last
        # landmark.  Reconstruct the recursive path once and attach it to
        # every live interpretation.  The operation is licensed by learned
        # motion semantics or by an explicit origin/destination pair.
        path_edges=[(j,span) for j,span in phrases if span and
                    words[j].role() in ('origin','location','target')]
        routed=(len(path_edges)>=2 and (words[i].has('motion','travel','move_item','locate') or
                {words[j].role() for j,_ in path_edges}>={'origin','target'}))
        if routed:
            # Shallow construction hypotheses may already contain one nested
            # landmark.  A routed clause is stronger structural evidence and
            # is rebuilt from every overt marker in source order.  Remove the
            # stale recursive tail first, otherwise old and reconstructed
            # paths coexist and duplicate or reorder intermediate stages.
            for field in tuple(data):
                if (field.startswith('location/landmark') or
                        field=='location/relation'):
                    data.pop(field,None)
            patient=nominal(words,i+1,boundaries[0]) if boundaries else None
            if patient:
                data['item']=demand('item',patient)
                modifiers=[w.form for w in words[i+1:patient[1]-1]
                           if w.has('attribute','color')]
                if modifiers:data['item/modifier']=' '.join(modifiers)
            location_port='location';first_location=True
            for j,span in path_edges:
                role=words[j].role()
                if role=='origin':
                    surface=demand('origin',span);data['origin']=surface
                elif role=='target':
                    surface=demand('to',span);data['to']=surface
                else:
                    if first_location:
                        surface=demand(location_port,span)
                        data['location']=surface
                        data['relation']=demand('relation',(j,j+1))
                        first_location=False
                    else:
                        data[location_port+'/relation']=demand(
                            location_port+'/relation',(j,j+1))
                        location_port+='/landmark'
                        surface=demand(location_port,span)
                        data[location_port]=surface
                    modifiers=[w.form for w in words[j+1:span[1]-1]
                               if w.has('attribute','color')]
                    if modifiers:
                        data[location_port+'/modifier']=' '.join(modifiers)
                        if (data.get('location_attribute') in modifiers and
                                location_port!='location'):
                            data.pop('location_attribute',None)
        places=[(j,span) for j,span in phrases if span and (words[j].role()=='location' or
                words[j].has('prep:location') and words[j].has('near') and
                not data.get('agent') and words[span[1]-1].has('place','container'))]
        # Destination and origin use the same nominal scope as locations.
        for j,span in phrases:
            port={'target':'to','origin':'origin'}.get(words[j].role())
            if (port and span and span[1]-span[0]>1 and data.get(port)
                and words[span[0]].has('noun_like','place','thing')
                and not words[span[1]-1].proper):
                data[port]=demand(port,span)
        if places and data.get('location') and not routed:
            j,span=places[0]
            # Preserve the local marker, even if an outer modifier follows.
            # The nested landmark belongs to the first noun, never to its verb.
            if (len(places)>1 or span[1]-span[0]>1 or len(phrases)>1 or
                start and any(w.role()=='location' for w in words[:start])):
                original=data['location']
                data['location']=demand('location',span)
                data['relation']=demand('relation',(j,j+1))
                if words[i].has('cop'):
                    for derived in proposals:
                        if (derived.get('_interpretation')!=data.get('_interpretation') or
                            derived.get('op')!='state' or derived.get('actor')!=data.get('actor')
                            or derived.get('value')!=original):continue
                        derived['value']=data['location']
                        if derived.get('relation')=='location':
                            derived['qualifier']=data['relation']
                            derived['_alignment']=((Anchor.at('value',units,*span),
                                      Anchor.at('qualifier',units,j,j+1)),units,i)
                            derived['_head_lemma']=op
                port='location'
                for j,span in places[1:]:
                    data[port+'/relation']=demand(port+'/relation',(j,j+1))
                    port+='/landmark'
                    data[port]=demand(port,span)
        # An embedded nominal complement belongs to the landmark just
        # closed, rather than the matrix predicate's patient.
        if data.get('possessor'):
            from .obligations import local_host
            for j in boundaries:
                if words[j].role()!='possessor':continue
                parent=local_host([(a.path,a.start,a.end) for a in anchors],j)
                if parent and parent.split('/')[0] in ('location','origin','to'):
                    parts=tuple(data['possessor'].split())
                    starts=[l for l in range(j+1,end) if units[l:l+len(parts)]==parts]
                    if len(starts)!=1:continue
                    path=parent+'/possessor'
                    data[path]=demand(path,(starts[0],starts[0]+len(parts)))
                    data.pop('possessor')
                    break
        # Instrument and participant are distinct semantic roles.
        for j,span in phrases:
            if not span or words[j].role()!='instrument' or not data.get('instrument'):continue
            head=words[span[1]-1]
            if (head.has('person') or head.proper and not head.has('thing','place')) and (
                    words[i].has('travel','motion','remain') or not data.get('item')):
                data['companion']=demand('companion',span)
                data.pop('instrument')
        if data.get('_patient_group'):
            spans=[]
            for label,_ in data['_patient_group']:
                candidates=[(j,j+1) for j in range(i+1,len(words)) if units[j]==label]
                if len(candidates)!=1:break
                spans.append(candidates[0])
            if len(spans)==len(data['_patient_group']):
                for span in spans:demand('item#member',span)
        # Bind plain, overt arguments as well. References, type descriptions
        # and inflectional variants have separate provenance and aren't exact spans.
        for role in ('actor','item','location','to','instrument','particle'):
            name=data.get(role)
            if (name and ' ' in name and not any(a.path==role for a in anchors)
                    and language.scalar(name.split()[0])==1):
                parts=tuple(name.split())
                starts=[j for j in range(len(words)) if units[j:j+len(parts)]==parts]
                if len(starts)==1 and (starts[0]<i)==(role=='actor'):
                    demand(role,(starts[0],starts[0]+len(parts)))
            if (not name or any(a.path.partition('#')[0]==role for a in anchors)
                or units.count(name)!=1 or data.get('_same_actor') or
                data.get('_semantic_sources') or words[i].has('cop')):continue
            j=units.index(name)
            if j<i and role!='actor' or j>=i and role=='actor':continue
            if words[j].has('plural_ref','person_ref','object_ref','poss_ref','subject_ref',
                            'drop','placeholder','demonstrative','time_hint','singular_ref'):continue
            if words[j].genitive or j==i:continue
            if role=='particle' or words[j].proper or words[j].has('person','noun_like','container','thing','place','animate','food'):
                demand(role,(j,j+1))
        if anchors:
            data['_alignment']=(tuple(anchors),units,i)
    # A derived possession reading cannot convert an explicitly resolved
    # companion to a carried object.
    companions={(r.get('_interpretation'),r.get('actor'),r['companion']) for r in proposals if r.get('companion')}
    return [r for r in proposals if not (language.has(r['op'],'move_item') and
            (r.get('_interpretation'),r.get('actor'),r.get('item')) in companions and r['op'] not in lemmas)]

def bind_group(view,members,label,proof):
    ids=[]
    for name,proper in members:
        existing=view.resolve(name,False)
        ids.append(existing[0] if len(existing)==1 else
                   view._entity(name,'member',proof,proper=proper))
    if None in ids or len(set(ids))!=len(members):return None
    gid=collection(view.k,ids,label,tuple(proof))
    view.labels.setdefault(gid,label)
    view.register(label,gid)
    return gid

def segments(language,words,rows):
    """Factor overt coordinated clauses when the sentence beam lost a predicate.

    Only split independent finite clauses with their own subject. Keep each
    clause's alternatives together, without a Cartesian expansion over worlds.
    Relative, modal, quoted and dependent clauses retain the original scope.
    """
    full=((0,len(words),rows),)
    def _governing(w):
        # Scope-bearing tokens block factoring only when they
        # govern a complement as finite verbs; a noun carrying an
        # attitude class (``her thoughts``) governs nothing.
        return (w.has('quote','modal','conditional','communication')
                or (w.has('relative') and not w.has('clause_link'))
                or (w.has('attitude','belief','report','goal')
                    and (w.has('form:completed','form:ongoing')
                         or (w.known and w.has('predicates','verb_like','say')))))
    if any(_governing(w) for w in words):return full
    cuts=[i for i,w in enumerate(words) if w.has('conj') and not w.has('alternative')]
    # A subjectless conjoined predicate (``and broke into pieces``)
    # stays attached to the preceding span, whose subject it shares.
    cuts=[i for i in cuts
          if not (i+1<len(words) and words[i+1].known
                  and words[i+1].has('form:completed','tense:past')
                  and not words[i+1].has('aux','cop'))]
    _subjectless=set()
    for i,w in enumerate(words):
        if w.has('conj') and i not in cuts:
            _subjectless.add(i)
    # A clause-link opener (``when down fell the Milk-pot``) also
    # factors when a finite verb follows it inside this span.
    # Reason/consequence openers (``because``) keep their scope:
    # factoring them would detach the reason from its host.
    for i,w in enumerate(words):
        if not w.has('clause_link') or w.has('conj'):continue
        if w.has('is_reason','is_consequence') or i in _subjectless:continue
        _end=next((k for k in range(i+1,len(words))
                   if words[k].has('conj')),len(words))
        if any(words[k].known and words[k].has('form:completed','tense:past')
               and not words[k].has('aux','cop') for k in range(i+1,_end)):
            cuts.append(i)
    cuts=sorted(set(cuts))
    if not cuts:return full
    spans=list(zip([0]+[i+1 for i in cuts],cuts+[len(words)]))
    heads=[]
    represented={c['op'] for row in rows for c in row.claims if c.get('op')}
    for lo,hi in spans:
        finite=[j for j in range(lo,hi) if words[j].known and
                words[j].has('form:completed','tense:past') and not words[j].has('aux')
                and not (j>lo and words[j-1].has('conj'))]
        if not finite:
            finite=[j for j in range(lo,hi) if not words[j].has('aux') and
                    language.lemma(words[j].form) in represented
                    and not (j>lo and words[j-1].has('conj'))]
        if len(finite)!=1:return full
        if finite[0]==lo:
            # A subjectless conjoined span (``and broke into
            # pieces``) inherits the previous span's subject in
            # the situation graph; factor it, do not abandon all.
            if not (lo>0 and words[lo-1].has('conj')):return full
            heads.append(language.lemma(words[finite[0]].form));continue
        subject=words[lo:finite[0]]
        _post=finite[0]+1
        _postponed=(_post<hi and (words[_post].has('drop')
                                  or words[_post].proper
                                  or words[_post].has('person','animate',
                                                      'subject_ref','thing',
                                                      'noun_like','place')))
        if (any(w.has('clause_link','relative','negation','aux') or w.role() for w in subject)
                and not _postponed):return full
        if (not any(w.proper or w.has('person','animate','subject_ref','thing')
                    for w in subject) and not _postponed):return full
        heads.append(language.lemma(words[finite[0]].form))
    # Predicate counts do not prove that the arguments of each finite clause
    # stayed inside that clause.  A packed row can contain both heads while a
    # later negator or complement has attached to the earlier head.  Factor
    # independently licensed finite clauses even in that case, then let the
    # shared situation graph reconnect discourse and causal links.  This is a
    # constituent-boundary invariant, not a preference for a second parse.
    factored=[]
    for (lo,hi),head in zip(spans,heads):
        phrase=' '.join(w.form.capitalize() if w.proper else w.form for w in words[lo:hi]
                        if not w.has('comma'))
        readings=language.statements(phrase)
        _shared_subject=bool(lo>0 and words[lo-1].has('conj')
                             and words[lo].has('form:completed','tense:past'))
        if not readings or (not _shared_subject
                and not any(c.get('actor') and c['op']==head for c in readings[0].claims)):
            return full
        factored.append((lo,hi,readings))
    return tuple(factored)

def inventory(words,labels):
    """Map proposed co-fillers back to disjoint mentions, in source order."""
    from .reconstruction import components
    units=tuple(w.form for w in words)
    spans=[]
    left=0
    for label in labels:
        hits=[(i,j) for i in range(left,len(units)) for j in range(i+1,
              min(len(units),i+len(label.split()))+1) if ' '.join(units[i:j])==label.casefold()]
        if len(hits)!=1:return ()
        spans.append(hits[0])
        left=hits[0][1]
    joins={i for i,w in enumerate(words) if w.has('together','comma')}
    return components(spans,joins)

def instrument_request(language,words):
    """Invert the taught use relation when the question asks about an actual act."""
    if not words or language.lexicon.request(words)[0]!='object':return None
    model=language.scene.lex.data.get('semantic_compositions',{}).get('episode_model',{})
    use=model.get('use_operator')
    if not use or not model.get('affordance_relation'):return None
    aux=[j for j,w in enumerate(words) if w.has('aux') and not w.has('modal')]
    if len(aux)!=1 or any(w.has('neg','negative','modal') for w in words):return None
    positions=[j for j,w in enumerate(words[:-2]) if language.lemma(w.form)==language.lemma(use)
               and words[j+1].has('goal_link')]
    if len(positions)!=1:return None
    j=positions[0]
    actor=' '.join(w.form for w in words[aux[0]+1:j] if not w.has('drop','skip'))
    if not actor:return None
    fields={'actor':actor}
    complement=list(words[j+3:])
    particles=[w for w in complement if w.has('verb_particle') and not w.has('conj')]
    if len(particles)==1 and complement and particles[0] in (complement[0],complement[-1]):
        fields['particle']=particles[0].form
        complement.remove(particles[0])
    patient=' '.join(w.form for w in complement if not w.has('drop','skip'))
    if patient:fields['item']=patient
    return language.lemma(words[j+2].form),fields
