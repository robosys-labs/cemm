"""Resolve a descriptive mention by joining independently grounded facts.

Only a reference handle can be resolved. Two concrete people never become
the same individual merely because their descriptions agree. A modifier
describes the participant at mention time, before the event's own effects.
"""
from collections import defaultdict
from dataclasses import replace


def _traits(scene, world, entity):
    label = world.labels.get(entity)
    tags = scene.lex.word(label).tags if label else frozenset()
    return world.traits.get(entity, frozenset()) | tags


def _compatible(scene, world, ref, entity):
    if entity not in world.labels or entity in world.references:
        return False
    tags = _traits(scene, world, entity)
    words = [scene.lex.word(x) for x in ref.constraints if isinstance(x, str)]
    if any(t.has('person', 'unknown_person', 'person_ref') for t in words):
        if 'person' not in tags and tags & {'thing', 'place', 'location', 'food', 'container'}:
            return False
    return not any((t.has('male') and 'female' in tags) or
                   (t.has('female') and 'male' in tags) for t in words)


def _properties(rows, relations, x, stamp):
    return [(a[0], a[2], t.support) for a, t in rows.items()
            if len(a) == 3 and a[1] == x and a[0] in relations and t.time == stamp]


def _evidence(rows, x, properties):
    proof = []
    for rel, value, support in properties:
        row = rows.get((rel, x, value))
        if row is None:
            return None
        proof.extend((*row.support, *support))
    return tuple(proof)


def _owners(world, relation, features, dep, row, prior, now):
    """Return possible holders of the described object. A missing owner on
    any viable object leaves an open branch and cannot establish uniqueness.
    """
    possible = {dep}
    ref = world.references.get(dep)
    mods = _properties(now, features, dep, row.time)
    if ref:
        possible = {v for v, _ in ref.options}
        if not possible:
            possible = {x for n in ref.constraints for x in world.names.get(n, ())}
    result = defaultdict(list)
    for obj in sorted(possible):
        if obj in world.references:
            return {}
        evidence = _evidence(prior, obj, mods)
        if evidence is None:
            # A fresh modifier can refine an already grounded object. A
            # contradiction, or an unresolved choice, cannot be ignored.
            incompatible = any(any(a[:2] == (rel, obj) and a[2] != value
                                   for a in prior if len(a) == 3)
                               for rel, value, _ in mods)
            if incompatible:
                continue
            if ref:
                return {}
            evidence = ()
        links = [t for a, t in prior.items() if a[:2] == (relation, obj) and len(a) == 3]
        if not links or any(t.atom[2] in world.references for t in links):
            return {}
        for t in links:
            result[t.atom[2]].extend((*row.support, *evidence, *t.support))
    return result


def _resolve(scene, w, h, candidates, *, explicit=False, learn=False):
    ref = w.references[h]
    options = dict(ref.options)
    viable = [x for x in sorted(candidates) if (not options or x in options)
              and _compatible(scene, w, ref, x)]
    if len(viable) > 1 and not options:
        w.references[h] = replace(ref, options=tuple((v, 1/len(viable)) for v in viable))
    if len(viable) != 1:
        return False
    entity, = viable
    proof = tuple(dict.fromkeys(candidates[entity]))
    if explicit and learn and proof:
        return scene.learn_binding(w, h, entity, proof, learn)
    # A descriptive hypothesis can repair earlier rows without becoming
    # its own training label for salience or lexical preferences.
    return w.bind(h, entity, proof)


def _nominate(scene, w, keys, predicate):
    """An explicit name can replace an unnamed person's display label.

    Some constructions introduce the name itself as the object of the naming
    event. Only a fresh lexical object may yield its lookup key to the person.
    Never absorb an independently mentioned individual.
    """
    claims = defaultdict(list)
    for a, t in w.view(keys)[0].items():
        if a[0] == predicate and len(a) == 3 and a[1] in w.labels:
            claims[a[1]].append(t)
    if w.truncated:
        return
    for x, entries in claims.items():
        if len(entries) != 1 or not scene.lex.word(w.labels[x]).has('person'):
            continue
        row, = entries
        y = row.atom[2]
        name = w.labels.get(y, y)
        if y in w.references or x == y or scene.lex.word(name).has('person', 'person_ref'):
            continue
        aliases = w.names.get(name, ())
        if aliases:
            if aliases != (y,) or w.traits.get(y):
                continue
            if any(t < row.time and y in a[1:] for a, t in
                   ((r.atom, r.time) for r in w.live())):
                continue
            if any(t != row.time or role != 'object'
                   for t, role, obj, _ in w.mentions if obj == y):
                continue
            # Preserve the lexical record in the naming event. Future uses
            # of this label refer to the person, not to the literal word.
            w.names[name] = ()
        w.nominate(x, name, ('person',))
        w.labels[x] = name


def _contextual_roles(scene,w,keys):
    """Bind an open participant when its event context selects one option.

    A description such as ``the pie on the bottom shelf`` may be decoded as
    an open pie role plus a location role.  If exactly one candidate pie has
    independently occurred with that location, the shared native event graph
    establishes identity. Alternatives remain on the reference record.
    """
    rows=w.view(keys)[0]
    groups=defaultdict(lambda:defaultdict(list))
    for atom,trace in rows.items():
        if len(atom)==4 and atom[0]=='ι':
            groups[atom[1]][atom[2]].append((atom[3],trace))
    resolved=0
    # A person described by a property of something they wear/hold is a
    # two-edge identity join: yellow <-color- shirt -owner-> baker.
    colors={scene.lex.roles[k] for k in ('color','attribute')}
    for event,edges in groups.items():
        descriptors=[x for role,items in edges.items() if role.startswith('descriptor_')
                     for x,_ in items if x not in w.references]
        for role,items in edges.items():
            for h,mention in items:
                ref=w.references.get(h)
                if not ref or h in w.bindings:
                    continue
                candidates=defaultdict(list)
                for descriptor in descriptors:
                    label=w.labels.get(descriptor,descriptor)
                    objects=[(a[1],t) for a,t in rows.items()
                             if len(a)==3 and a[0] in colors and a[2]==label]
                    for obj,property_trace in objects:
                        for a,owner_trace in rows.items():
                            if len(a)==3 and a[:2]==(scene.lex.roles['owner'],obj):
                                candidates[a[2]].extend((*mention.support,
                                    *property_trace.support,*owner_trace.support))
                viable={x:tuple(dict.fromkeys(p)) for x,p in candidates.items()
                        if not ref.options or x in dict(ref.options)}
                if len(viable)==1:
                    x=next(iter(viable))
                    if w.bind(h,x,viable[x]):
                        resolved+=1
    for event,edges in groups.items():
        contexts=[(x,t) for role,values in edges.items()
                  if role not in ('op','subject','cause','precedes')
                  for x,t in values if x not in w.references]
        if not contexts:
            continue
        for role,values in edges.items():
            if role in ('op','cause','precedes'):
                continue
            for h,mention in values:
                ref=w.references.get(h)
                if not ref or h in w.bindings or not ref.options:
                    continue
                support={}
                for candidate,_ in ref.options:
                    proof=[]
                    for other,other_edges in groups.items():
                        if other==event:
                            continue
                        parts={x for k,items in other_edges.items()
                               if k not in ('op','cause','precedes') for x,_ in items}
                        if candidate not in parts:
                            continue
                        matched=[t for x,t in contexts if x in parts]
                        if matched:
                            proof.extend((*mention.support,*(s for t in matched for s in t.support),
                                          *(s for items in other_edges.values() for _,t in items
                                            for s in t.support)))
                    if proof:
                        support[candidate]=tuple(dict.fromkeys(proof))
                if len(support)==1:
                    candidate=next(iter(support))
                    if w.bind(h,candidate,support[candidate]):
                        resolved+=1
    return resolved


def _comparative_roles(scene,w,keys):
    """Resolve a placeholder selected by an explicit scalar comparison."""
    rows=w.view(keys)[0]
    groups=defaultdict(lambda:defaultdict(list))
    for atom,trace in rows.items():
        if len(atom)==4 and atom[0]=='ι':
            groups[atom[1]][atom[2]].append((atom[3],trace))
    number=scene.lex.roles['number']
    count=0
    for event,edges in groups.items():
        op=edges.get('op',())
        subjects=edges.get('subject',())
        if not op or not subjects:
            continue
        comparatives=[(w.labels.get(x,x),t) for role in ('object','comparative')
                      for x,t in edges.get(role,())
                      if scene.lex.word(w.labels.get(x,x)).has('comparative')]
        if len(comparatives)!=1:
            continue
        mode,comparison_trace=comparatives[0]
        h,subject_trace=subjects[0]
        ref=w.references.get(h)
        if not ref or h in w.bindings:
            continue
        purposes={x for x,_ in edges.get('purpose',())}
        values=[]
        for other,prior in groups.items():
            if other==event or not prior.get('op') or scene.lex.similarity(
                    op[0][0],prior['op'][0][0])<.8:
                continue
            if purposes and not purposes.intersection(x for x,_ in prior.get('purpose',())):
                continue
            people=[x for x,_ in prior.get('subject',()) if x not in w.references]
            quantities=[x for x,_ in prior.get('object',()) if x not in w.references]
            if len(people)!=1 or len(quantities)!=1:
                continue
            q=quantities[0]
            labels=[a[2] for a in rows if len(a)==3 and a[:2]==(number,q)]
            label=labels[0] if len(labels)==1 else w.labels.get(q,q)
            amount=(float(label) if str(label).replace('.','',1).isdigit()
                    else scene.lex.quantities.get(str(label)))
            if amount is None:
                # An unmodified singular unit denotes one.
                amount=1. if not str(w.labels.get(q,q)).endswith('s') else None
            if amount is not None:
                values.append((amount,people[0],prior['op'][0][1]))
        if len(values)<2:
            continue
        target=(max(values) if mode in ('longer','more','greater','bigger','larger')
                else min(values))
        _,identity,trace=target
        if (not ref.options or identity in dict(ref.options)) and w.bind(
                h,identity,(*subject_trace.support,*comparison_trace.support,*trace.support)):
            count+=1
    return count


def reconcile(scene, w, keys, learn):
    """Narrow reference choices in this branch using primary-scope evidence.

    The caller records ('descriptor', handle, item) for relational modifiers.
    Direct attributes and naming facts use the curriculum's relation symbols.
    The return value counts newly resolved references.
    """
    if w.truncated:
        return 0
    roles = scene.lex.roles
    if any(r.atom[0] == roles['name'] and r.time == w.now for r in w.history.get((), ())):
        _nominate(scene, w, keys, roles['name'])
    if not w.references:
        return 0
    contextual=_contextual_roles(scene,w,keys)+_comparative_roles(scene,w,keys)
    features = {roles[k] for k in ('color', 'attribute', 'age') if k in roles}
    labels = features | {'descriptor', roles['name']}
    eligible = {r.atom[1] for r in w.history.get((), ()) if
                r.atom[0] in labels and r.atom[1] in w.references}
    if not eligible:
        return contextual
    # A correction invalidates the evidence for a previous identification.
    # A subsequent physical transition by itself does not do so.
    if w.revisions:
        defeated = {s for scope, _, _, sources in w.revisions if not scope for s in sources}
        for h, (_, via) in tuple(w.bindings.items()):
            if h in eligible and defeated.intersection(via):
                del w.bindings[h]
    if len(w.bindings) == len(w.references):
        return 0
    count = contextual
    # A later explicit name can close an earlier owner role, enabling a
    # second identity join in the same pass. Never revisit a resolved handle.
    while True:
        current = w.view(keys)[0]
        if w.truncated:
            break
        links = defaultdict(list)
        for a, r in current.items():
            if len(a) == 3 and a[0] in labels and a[1] in w.references:
                links[a[1]].append(r)
        progress = False
        snapshots = {w.now: current}

        def at(t):
            if t not in snapshots:
                snapshots[t] = w.view(keys, time=t)[0]
            return snapshots[t]

        for h, rows in links.items():
            ref = w.references[h]
            names = [t for t in rows if t.atom[0] == roles['name']]
            if names:
                known = defaultdict(list)
                for t in names:
                    target = t.atom[2]
                    ids = (target,) if target in w.labels else w.names.get(target, ())
                    for x in ids:
                        known[x].extend(t.support)
                if _resolve(scene, w, h, known, explicit=True, learn=learn):
                    progress = True
                    break
                continue
            anchors = [t for t in rows if t.atom[0] == 'descriptor']
            if not anchors and (not ref.constraints or not any(
                    scene.lex.word(n).has('person', 'unknown_person')
                    for n in ref.constraints if isinstance(n, str))):
                continue
            stamp = min(t.time for t in anchors or rows)
            prior, now = at(stamp-1), at(stamp)
            if w.truncated:
                return count
            attrs = _properties(now, features, h, stamp)
            if not anchors and not attrs:
                continue
            tests = [_owners(w, roles['owner'], features, t.atom[2], t, prior, now)
                     for t in anchors if t.time == stamp]
            if attrs:
                tests.append({x: proof for x in w.labels
                              if 'person' in _traits(scene, w, x)
                              and (proof := _evidence(prior, x, attrs)) is not None})
            candidates = {x: tuple(p for t in tests for p in t[x])
                          for x in set.intersection(*(set(t) for t in tests))}
            if _resolve(scene, w, h, candidates):
                progress = True
                break
        if not progress:
            break
        count += 1
    return count
