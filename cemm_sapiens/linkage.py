"""Resolve interdependent roles from the preceding event or the prior state."""
from dataclasses import replace


def coordinated_placeholders(scene,left,right):
    """Resolve an omitted repeated noun inside a fully stated conjunct.

    This is local syntactic ellipsis, not discourse coreference: ``the long
    one ended`` repeats the subject head from the left conjunct, while ``in a
    big one`` repeats the object of the corresponding preposition.  Keeping
    the descriptors on the replacement lets ordinary entity reconciliation
    distinguish the two instances.
    """
    holes=[i for i,t in enumerate(right) if t.has('placeholder')]
    if len(holes)!=1:
        return right
    hole=holes[0]
    # A numeric placeholder that already modifies an overt noun is a scalar,
    # not an omitted nominal head ("one apple"). Replacing it with the prior
    # noun produced malformed phrases such as "apples apple" and erased the
    # amount.
    if hole+1<len(right) and scene.lex.noun(right[hole+1]):
        return right
    right_roots=scene.lex.roots(right,carry=True)
    left_roots=scene.lex.roots(left,carry=True)
    if not right_roots or not left_roots:
        return right
    rr,lr=right_roots[0],left_roots[0]
    source=()
    marker=next((right[i].role() for i in range(hole-1,-1,-1) if right[i].role()),'')
    if marker:
        starts=[i for i,t in enumerate(left[lr+1:],lr+1) if t.role()==marker]
        if starts:
            start=starts[-1]+1
            stop=next((i for i in range(start,len(left)) if left[i].role()),len(left))
            source=left[start:stop]
    elif hole<rr:
        source=left[:lr]
        relation=next((i for i,t in enumerate(source) if i and t.role()),None)
        if relation is not None:
            source=source[:relation]
    else:
        source=left[lr+1:]
    parts=scene.lex.parts(source)
    if not parts:
        return right
    return tuple(parts[-1].word if i==hole else t for i,t in enumerate(right))


def parallel_clauses(scene,row):
    """Expand relational ellipsis into two ordinary clauses.

    English commonly states two independent relations while omitting the
    repeated subject and predicate in the second conjunct::

        the cafe serves soup at noon and pasta in the evening
        Uma put the parcel on the sofa and the letter on the desk

    Treating the second half as extra arguments on the first event destroys
    the object/location pairing.  Expansion is conservative: both conjuncts
    must contain a matching relational marker (or time expression), and the
    right side must not already contain its own predicate.
    """
    row=tuple(row)
    joints=[i for i,t in enumerate(row) if t.has('together')]
    if len(joints)!=1:
        return
    j,=joints
    left,right=row[:j],row[j+1:]
    if not left or not right:
        return
    roots=scene.lex.roots(left)
    if not roots:
        return
    head=roots[0]
    # A genuine second predicate is already handled by Scene.segment.
    right_roots=scene.lex.roots(right,carry=True)
    if right_roots and any(right[k].known and not scene.lex.noun(right[k]) and not (
                           k and right[k-1].has('drop','definite','indefinite','attribute','color'))
                           for k in right_roots):
        return
    def markers(seq):
        return {t.role() for t in seq if t.role()} | (
            {'time'} if any(t.has('time_hint','before','after') for t in seq) else set())
    common=markers(left[head+1:]) & markers(right)
    if not common:
        return
    placeholders=[i for i,t in enumerate(right) if t.has('placeholder')]
    if (len(placeholders)==1 and not
            (placeholders[0]+1<len(right) and scene.lex.noun(right[placeholders[0]+1]))):
        left_mark=next((i for i,t in enumerate(left[head+1:],head+1)
                        if t.role() in common or t.has('time_hint')),len(left))
        right_mark=next((i for i,t in enumerate(right)
                         if t.role() in common or t.has('time_hint')),len(right))
        source=(left[head+1:left_mark] if placeholders[0]<right_mark
                else left[left_mark+1:])
        antecedents=scene.lex.parts(source)
        if antecedents:
            right=tuple(antecedents[-1].word if i==placeholders[0] else t
                        for i,t in enumerate(right))
    prefix=left[:head+1]
    return left,(*prefix,*right)


def possession_focus(scene,w,slots,prior):
    """Prefer a known holder over repeated subject salience in a transfer.

    This proposal remains replaceable. An explicit actor, multiple possible
    patients or conflicting holders block the inference.
    """
    actors=[x for k,x in slots if k=='subject']
    patients=[x for k,x in slots if k=='object']
    if len(actors)!=1 or len(patients)!=1:
        return
    h,=actors
    ref=w.references.get(h)
    if not ref or len(ref.options)<2 or not ref.cues or ref.constraints:
        return
    patient=patients[0]
    if patient in w.references and len(w.references[patient].options)!=1:
        return
    x,source=w.identity(patient)
    candidates=[(a[2],t) for a,t in prior.items() if a[:2]==(scene.lex.roles['owner'],x)]
    if len(candidates)!=1:
        return
    owner,record=candidates[0]
    if owner not in dict(ref.options) or owner in w.references:
        return
    # A distinct transfer participant is required to support a holder cue.
    targets=[w.identity(y)[0] for k,y in slots if k=='target']
    if len(targets)!=1 or owner in targets or targets[0] in w.references:
        return
    features={y:{k:v for k,v in pairs if k not in ('subject','continuity')}
              for y,pairs in ref.cues}
    for y,f in features.items():
        f['possession']=float(y==owner)
    scores=scene.focus.rank(features)
    w.references[h]=replace(ref,options=tuple(scores.items()),
        cues=tuple((y,tuple(v.items())) for y,v in features.items()))
    best=max(scores,key=scores.get)
    if scores[best]>.69:
        w.bind(h,best,(*record.support,*source),replace=True)
    else:
        w.bindings.pop(h,None)


def prior_participant(w,scope,event,part):
    # Use the occurrence on the previous event, preserving any unresolved
    # handle. Looking up a surface string alone conflates same-named people.
    matches=[]
    for r in reversed(w.history.get(scope,())):
        if r.positive and r.atom[:2]==('ι',event) and r.atom[2] in (
                'target','object','location','origin','agent','instrument'):
            v=r.atom[3]
            x=w.identity(v)[0]
            if (x in w.names.get(part.form,()) or w.labels.get(x)==part.form or
                    (v in w.references and part.form in w.references[v].constraints) or
                    (v in w.references and part.has('person_ref','object_ref'))):
                matches.append(v)
    return matches[0] if len(set(matches))==1 else None


def coordinated_state(scene,row):
    """Recover the head of a parallel description from the local clause.

    Require two separate location phrases. With no second location, the
    conjunction could be between the objects of a single preposition.
    """
    if not (len(row)>=7 and row[0].has('expletive') and row[1].has('cop')):
        return
    joints=[i for i,t in enumerate(row) if t.has('together')]
    if len(joints)!=1 or any(t.has('neg','future','modal','irrealis') for t in row):
        return
    j,=joints
    left,right=row[:j],row[j+1:]
    a=next((k for k,t in enumerate(left) if t.role()=='location'),None)
    b=next((k for k,t in enumerate(right) if t.role()=='location'),None)
    if not a or not b or a<3 or not right[0].has('indefinite'):
        return
    noun=left[a-1]
    if not scene.lex.noun(noun) or noun.has('unknown_object','person_ref','object_ref'):
        return
    if right[b-1].has('placeholder') and any(t.has('color','attribute') for t in right[:b-1]):
        right=(*right[:b-1],noun,*right[b:])
    elif not scene.lex.noun(right[b-1]) or right[b-1].has('placeholder'):
        return
    if any(t.known and not scene.lex.noun(t) for t in right):
        return
    return left,(*left[:2],*right)


def relative_clauses(scene,row):
    """Separate a trailing subject relative only with an independent predicate
    to its left and no explicit subject in its body. Unsupported embedded
    subject relatives are left to the ordinary parser.
    """
    row=tuple(row)
    # A complementizer clause after a plain (non-attitude) verb owns its
    # subject and predicate ("they agreed that the Fox should choose the
    # course"); flattening makes the matrix verb swallow the embedded
    # arguments, and the medial-relative path below misreads the
    # complementizer as a defining relative.  Attitude/report verbs keep
    # their scoped content path, so this check comes first.
    comp=next((i for i,t in enumerate(row)
               if i>=1 and t.form.casefold()=='that'
               and (row[i-1].known or row[i-1].inflected)
               and not row[i-1].has('attitude','belief','report','communication',
                                     'say','aux','cop','modal')),None)
    if comp is not None:
        tail=row[comp+1:]
        has_subject=any(t.proper or t.has('person','animate','thing','place',
                                           'noun_like','person_ref','subject_ref')
                        for t in tail[:3])
        has_predicate=any(t.has('modal') or
                          ((t.known or t.inflected) and not t.has('aux','cop'))
                          for t in tail)
        if len(row[:comp])>=2 and has_subject and has_predicate:
            yield row[:comp],'',None
            yield tail,'seq',None
            return
    # Parenthetic subject relatives interrupt, but do not replace, the matrix
    # clause (``a child, who was tired, closed the door``).  Reconstruct both
    # clauses with the same overt nominal.  This is deliberately expressed in
    # terms of learned comma/relative/role categories: no word or story is
    # privileged, and the relative remains an ordinary competing clause.
    commas=[i for i,t in enumerate(row) if t.has('comma')]
    for opening,closing in zip(commas,commas[1:]):
        if opening+2>=closing or not row[opening+1].has('relative','defining'):
            continue
        antecedent=row[:opening]
        tail=row[closing+1:]
        if not antecedent or not tail:
            continue
        # Discard only a fronted setting.  Its preposition has already marked
        # a role, while the first entity-like token begins the shared nominal.
        start=0
        if antecedent[0].role():
            start=next((i for i,t in enumerate(antecedent[1:],1)
                        if t.proper or t.has('person','animate','thing','place',
                                             'placeholder','person_ref','plural_ref',
                                             'definite','indefinite')),0)
        subject=antecedent[start:]
        if not subject:
            continue
        embedded=(*subject,*row[opening+2:closing])
        matrix=(*subject,*tail)
        yield embedded,'relative',subject[-1]
        if any(t.inflected and not t.has('aux','cop','modal')
               for t in subject):
            # The subject already contains its finite predicate:
            # yield it whole instead of re-segmenting subject+tail,
            # which can sever a coordinated nominal span inside the
            # intact clause at a later conjunction.  The tail after
            # the parenthetic keeps its own segmentation.
            yield subject,'',subject[-1]
            for seg,link in scene.segment(tail):
                yield seg,link or 'seq',subject[-1]
        else:
            for seg,link in scene.segment(matrix):
                yield seg,link,subject[-1]
        return
    # A medial defining relative contains two predicates but one overt matrix
    # nominal ("the first that went off met a man"; "the key that the girl
    # found fell").  Flattening the span makes the embedded predicate become
    # the matrix actor.  Generate the two executable clauses instead.  The
    # rule is expressed only in learned token classes and remains ambiguous
    # when a unique matrix boundary cannot be found.
    comma=next((i for i,t in enumerate(row) if t.has('comma')),len(row))
    defining=next((i for i,t in enumerate(row[:comma])
                   if i>=1 and t.has('defining','relative')),None)
    if defining is not None:
        left=row[:defining]
        right=row[defining+1:comma]
        candidates=[]
        for i,t in enumerate(right):
            if not (t.known or t.inflected) or t.has('aux','cop','modal'):
                continue
            if i and right[i-1].has('drop','definite','indefinite','attribute','color'):
                continue
            if scene.lex.noun(t) and not t.has('verb_like','predicates','introduce','motion'):
                continue
            if t.has('number','quantifier') and not t.has(
                    'verb_like','predicates','motion','travel','action'):
                continue
            candidates.append(i)
        if left and len(candidates)>=2:
            first,matrix=candidates[0],candidates[-1]
            if first==0:
                embedded=(*left,*right[:matrix])
            else:
                embedded=(*right[:matrix],*left)
            matrix_clause=(*left,*right[matrix:])
            yield embedded,'relative',left[-1]
            yield matrix_clause,'matrix',left[-1]
            if comma<len(row):
                for seg,link in scene.segment(row[comma+1:]):
                    yield seg,link,None
            return
        # Relative attached to a participant of an already headed reduced
        # clause: "running to the ropes that bound him, she ...".  The
        # relative describes the nominal; it must not replace the clause head.
        left_frames=scene.lex.parse(left,carry=True)
        right_frames=scene.lex.parse(right,carry=True)
        if (comma<len(row) and left_frames and right_frames and
                left_frames[0].head.form and right_frames[0].head.form):
            nominal=scene.lex.parts(left)
            if nominal:
                yield left,'',None
                yield (nominal[-1].word,*right),'relative',nominal[-1].word
                for seg,link in scene.segment(row[comma+1:]):
                    yield seg,link,None
                return
    # Zero subject relative: ``the key the girl found had a square tag``.
    # Materialize the embedded event, then let a role-typed anaphor carry its
    # object into the matrix clause. This avoids treating ``found`` as the
    # matrix head or collapsing both predicates into one event.
    if (len(row)>=7 and row[0].has('drop','definite') and scene.lex.noun(row[1])):
        second=next((i for i,t in enumerate(row[2:],2)
                     if t.has('drop','definite','indefinite')),None)
        if (second is not None and second+1<len(row) and
                row[second+1].has('person','person_ref','unknown_person')):
            first_op=next((i for i in range(second+1,len(row))
                           if row[i].known or row[i].inflected),None)
            matrix=next((i for i in range((first_op or second)+1,len(row))
                         if row[i].has('own_state','cop') or
                         row[i].known and not row[i].has('aux')),None)
            if first_op is not None and matrix is not None:
                embedded=(*row[second:first_op+1],*row[:2])
                anaphor=replace(row[1],tags=row[1].tags|{'object_ref'})
                yield embedded,'',None
                yield (anaphor,*row[matrix:]),'seq',None
                return
    segmented=list(scene.segment(row))
    if len(segmented)>1 and not any(t.has('relative','defining') for t in row):
        previous=segmented[0][0]
        yield previous,segmented[0][1],None
        for chunk,link in segmented[1:]:
            chunk=coordinated_placeholders(scene,previous,chunk)
            yield chunk,link,None
            previous=chunk
        return
    parallel=parallel_clauses(scene,row)
    if parallel:
        for sub in parallel:
            yield sub,'',None
        return
    parallel=coordinated_state(scene,row)
    if parallel:
        for sub in parallel:
            yield sub,'',None
        return
    for i,t in enumerate(row):
        if i<2 or not t.has('defining') or not t.has('relative'):
            continue
        left=tuple(row[:i])
        if left[-1].has('comma'):
            left=left[:-1]
        if not left or left[-1].has('say','report','attribution','belief','cop'):
            continue
        if any(x.has('report','say','belief','attribution') for x in left):
            continue
        right=row[i+1:]
        while right and right[0].has('sequence','discourse','comma'):
            right=right[1:]
        if not right or not (right[0].known or right[0].inflected) or right[0].has('object_ref','person_ref'):
            continue
        before=list(scene.segment(left))
        if not before:
            continue
        frames=scene.lex.parse(before[-1][0],carry=len(before)>1)
        if not frames or not frames[0].head.known or not any(
            role!='subject' and p.word is left[-1] for role,p in frames[0].roles):
            continue
        for seg,link in before:
            yield seg,link,None
        for j,(seg,link) in enumerate(scene.segment(right)):
            yield seg,link,left[-1] if not j else None
        return
    for seg,link in scene.segment(row):
        yield seg,link,None
