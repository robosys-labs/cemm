"""Project reconstructed clause structure through the native schema algebra.

This boundary consumes semantic roles and learned lexical tags, never English
forms.  It enriches the kernel without changing or replacing the source claim,
so later context may still revise identities and competing interpretations.
"""
from __future__ import annotations

from dataclasses import replace

from .nucleus import Epistemic
from .schema_algebra import SchemaAtom, literal


def _projection(family,predicate,arguments,confidence,uid,polarity=1):
    atom=SchemaAtom(family,literal(predicate),tuple(literal(x) for x in arguments),polarity)
    return atom.bind({},confidence,max(0.,1.-confidence),(),(uid,))


def _already(view,relation,subject,value,uid):
    def domain(identity):
        return {x for x,_ in view.k.binding_options(identity)} or {identity}
    target=domain(subject);rid=uid.split('.')[0]
    return any(row.relation==relation and row.value==str(value) and
               target.intersection(domain(row.subject)) and
               any(e.detail and e.detail[0]==rid for e in row.evidence)
               for row in view.k.states)


def reconstruct(view):
    """Complete locally expressed scalar-plus-modifier amount structures.

    The adapter may initially anchor the comparative modifier as ``amount``
    (for example NUMBER + MORE).  Preserve that modifier while promoting the
    adjacent scalar to the numeric port.  No surface form is named here; both
    the modifier and scalar come from learned lexical memory.
    """
    if not view.language:return
    updates={}
    for rid,pairs in view.inputs.items():
        text=view._text.get(rid,'')
        words=tuple(w for chunk in view.language.lexicon.chunks(text) for w in chunk)
        for claim,surfaces in pairs:
            raw=str(surfaces.get('amount') or '').casefold()
            if (not raw or view.language.scalar(raw) is not None or
                    not view.language.has(raw,'number','quantity','comparative')):
                continue
            positions=[i for i,w in enumerate(words) if w.form.casefold()==raw]
            heads=[i for i,w in enumerate(words) if view.language.lemma(w.form)==claim.op]
            if len(positions)!=1 or not heads:continue
            at=positions[0];head=max((i for i in heads if i<at),default=-1)
            candidates=[(w,view.language.scalar(w.form)) for w in words[head+1:at]
                        if view.language.scalar(w.form) is not None]
            if len(candidates)!=1:continue
            token,amount=candidates[0]
            number=view._entity(str(amount),'number',list(claim.proof))
            view.k.scalars[number]=amount
            roles=dict(claim.roles);modifier=roles.get('amount')
            roles['amount']=number
            if modifier is not None:roles['amount_modifier']=modifier
            updates[claim.uid]=replace(claim,roles=tuple(sorted(roles.items())))
            surfaces['amount']=token.form
            if modifier is not None:surfaces['amount_modifier']=raw
    if updates:
        from .constraints import replace_claims
        replace_claims(view,updates)


def attributes(view):
    """Turn any typed predicate complement into a state, irrespective of verb."""
    for claim in view.claims:
        if (claim.sign<0 or claim.context or claim.phase not in
                ('actual','completed','result','ongoing') or view._key(claim) in view.disputes):
            continue
        roles=dict(claim.roles);subject=roles.get('actor')
        if not subject:continue
        for relation in ('attribute','color'):
            value=roles.get(relation)
            if value is None or _already(view,relation,subject,value,claim.uid):continue
            projection=_projection('attribute',relation,(subject,value),
                                   claim.confidence,claim.uid)
            view.k.execute_projection(projection,evidence=claim.proof,time=claim.time,
                derived_from=claim.uid,epistemic=(Epistemic.OBSERVED
                if claim.origin=='perception' else Epistemic.REPORTED))


def intentions(view):
    """Link an attitude owner to its non-actual complement frame."""
    claims={c.uid:c for c in view.claims}
    for link in view.k.content_links:
        parent_uid=link.parent.removeprefix('frame:')
        child_id=link.child
        parent=claims.get(parent_uid);child=claims.get(child_id.removeprefix('frame:'))
        if not parent or not child or not view._has(parent.op,'goal','objective'):continue
        owner=dict(parent.roles).get('actor')
        if not owner:continue
        projection=_projection('intention','active',(owner,child_id),
            min(parent.confidence,child.confidence),parent.uid)
        view.k.execute_projection(projection,evidence=tuple(dict.fromkeys(
            (*parent.proof,*child.proof))),time=parent.time,derived_from=parent.uid,
            epistemic=Epistemic.REPORTED)


def perspectives(view):
    """Expose collective and member viewpoints without collapsing identity."""
    for claim in view.claims:
        actor=dict(claim.roles).get('actor')
        mention=view.k.mentions.get(actor)
        if (not mention or not view.language or
                not view.language.has(mention.label,'pron_plural','plural_ref')):
            continue
        options=view.k.binding_options(actor)
        if len(options)<2:continue
        group=view.k.new_collection(tuple(x for x,_ in options),label=mention.label,
                                    mode='collective',confidence=claim.confidence,
                                    evidence=mention.evidence)
        view.k.bindings[actor]=((group,1.),)
        view.k.mentions[actor]=replace(mention,bindings=((group,1.),))
        view.k.alternatives.pop(actor,None)
    for group,row in tuple(view.k.collections.items()):
        for member,weight in row.members:
            projection=_projection('perspective',row.mode,(group,member),
                                   row.confidence*weight,group)
            view.k.execute_projection(projection,evidence=row.evidence)


def paths(view):
    """Preserve ordered origin, intermediate landmarks and destination."""
    for claim in view.claims:
        roles=dict(claim.roles)
        bare=roles.get('item')
        bare_place=False
        if bare and view.language:
            bare_place=any(view.language.has(word,'place','location_ref')
                           for word in str(view.display(bare)).casefold().split())
        route_depth=(int(bool(roles.get('origin')))+int(bool(roles.get('to')))+
                     sum(1 for port in roles if port=='location' or
                         port.startswith('location/landmark') and
                         not port.endswith('/relation')))
        relation=str(view.display(roles.get('relation'))).casefold() if roles.get('relation') else ''
        social_transfer=view._has(claim.op,'give','pass','transfer')
        directional=bool(roles.get('item') and roles.get('to') and view.language and
                         not social_transfer and
                         view.language.has(relation,'destination','inside','locative'))
        # Lexical motion knowledge is strong evidence, but a complete ordered
        # route is itself semantic evidence for a path-bearing event.  This
        # lets a new verb participate before its lexical class is learned,
        # while a lone ambiguous PP (``saw it from the porch``) is not enough
        # to manufacture motion.
        route_evidence=route_depth>=2 or directional
        # A lone recipient/source port on a transfer is a social role, not a
        # spatial route. Projecting ``gave it to Pat`` as a destination path
        # also asserted that the object was *located at Pat*, which then
        # survived beside a later physical location. An explicit multi-edge
        # route remains sufficient evidence even for an unfamiliar verb.
        if (view._has(claim.op,'give','pass','transfer') and
                not route_evidence and not roles.get('location') and
                not (bare_place and view._has(claim.op,'motion','travel'))):
            continue
        transfer=(view._has(claim.op,'move_item','give','pass','transfer') or
                  route_evidence and bool(roles.get('item')))
        self_motion=(bare_place and not roles.get('to') and not roles.get('location')
                     and view._has(claim.op,'motion','travel'))
        mover=(roles.get('item') if transfer and roles.get('item') and
               not self_motion else roles.get('actor'))
        if (not mover or claim.sign<0 or claim.context or
                claim.phase not in ('actual','completed','ongoing','result') or
                not (route_evidence or
                     view._has(claim.op,'motion','travel','move_item','locate'))):
            continue
        raw=[]
        if roles.get('origin'):raw.append(('origin',roles['origin'],''))
        if roles.get('location'):
            # A path is a recursively qualified nominal chain, not three
            # privileged surface slots.  ``across the yard through the gate``
            # is represented by location=yard and
            # location/landmark=gate; walk that chain so every material path
            # stage remains executable from either direction.
            port='location'
            while roles.get(port):
                place=roles[port]
                # The nested relation is stored on the parent edge: the
                # global relation leads into the base location, then
                # ``location/relation`` leads into
                # ``location/landmark``.  This convention scales to arbitrary
                # depth without flattening two different qualifiers.
                edge=('relation' if port=='location' else
                      port.rsplit('/landmark',1)[0]+'/relation')
                qualifier=(str(view.display(roles.get(edge))).casefold()
                           if roles.get(edge) else '')
                raw.append(('waypoint' if roles.get('origin') or roles.get('to') or
                            port!='location' else 'destination',place,qualifier))
                port+='/landmark'
        if roles.get('to'):
            qualifier=(relation if not roles.get('location') and view.language and
                       view.language.has(relation,'destination','prep:target') else '')
            raw.append(('destination',roles['to'],qualifier))
        elif bare_place and (self_motion or not transfer):
            raw.append(('destination',bare,''))
        # Multiple semantic roles can point to the same endpoint. Keep its
        # most informative stage once rather than manufacture a loop.
        ordered=[]
        for stage,place,qualifier in raw:
            if ordered and ordered[-1][1]==place:
                if stage=='destination':ordered[-1]=(stage,place,qualifier)
                continue
            ordered.append((stage,place,qualifier))
        for index,(stage,place,qualifier) in enumerate(ordered):
            arguments=('frame:'+claim.uid,mover,place,index,
                       *((qualifier,) if qualifier else ()))
            projection=_projection('path',stage,arguments,
                                   claim.confidence,claim.uid)
            view.k.execute_projection(projection,evidence=claim.proof,time=claim.time,
                                      derived_from=claim.uid)
            if (stage=='destination' and not any(
                    state.relation=='location' and state.subject==mover and
                    state.value==place and state.start==claim.time
                    for state in view.k.states)):
                # Endpoint entailment is supplied by the typed path itself.
                # This also lets an unfamiliar predicate with a complete
                # actor/patient/destination frame update the world before its
                # lexical class has been acquired.
                view._write('location',mover,place,claim,
                            qualifier=qualifier or relation)


def ordinals(view):
    """Bind ordinal modifiers to the nearest accounted semantic participant."""
    if not view.language:return
    claims={c.uid:c for c in view.claims}
    explicit=set()
    for claim in view.claims:
        roles=dict(claim.roles)
        if claim.op!='state' or str(view.display(roles.get('relation'))).casefold()!='ordinal':continue
        subject=roles.get('actor');value=roles.get('value')
        if not subject or not value:continue
        form=str(view.display(value)).casefold()
        word=view.language.lexicon.word(form)
        index=(-1 if word.has('last','latest','end') else
               view.language.lexicon.ordinal.get(form))
        if index is None:continue
        rid=claim.uid.split('.')[0];explicit.add(rid)
        projection=_projection('ordinal','sequence',
            (subject,int(index),'sequence:'+rid,'actor','frame:'+claim.uid),
            claim.confidence,claim.uid)
        view.k.execute_projection(projection,evidence=claim.proof,time=claim.time,
                                  derived_from=claim.uid)
    for rid,book in view.k.accounts.items():
        if rid in explicit:continue
        units=book.get('units',())
        coordinated_claims={link[1] for unit in units
                            for link in unit.get('links',())
                            if len(link)>=4 and link[0]=='coordination' and
                            link[2]=='actor' and link[1] in claims}
        ordinal=[]
        for unit in units:
            form=str(unit.get('surface','')).casefold()
            word=view.language.lexicon.word(form)
            if not word.has('ordinal'):continue
            index=(-1 if word.has('last','latest','end') else
                   view.language.lexicon.ordinal.get(form))
            if index is not None:ordinal.append((unit,int(index)))
        for modifier,index in ordinal:
            # A nominal ordinal can already be linked as the descriptor of an
            # event participant (``the second child washed ...``).  In that
            # case its bearer is explicit in the claim graph; walking forward
            # to the next linked token would attach the ordinal to an unrelated
            # adjective or object.  Preserve/reinforce the bearer constraint
            # directly and consume the modifier here.
            described=[]
            for link in modifier.get('links',()):
                if (len(link)>=4 and link[0]=='role' and
                        str(link[2]).endswith('_attribute') and link[1] in claims):
                    base=str(link[2])[:-len('_attribute')]
                    bearer=dict(claims[link[1]].roles).get(base)
                    if bearer:described.append((link[1],base,bearer))
            if described:
                for uid,role,subject in described:
                    prior=next((row for row in view.k.ordinals
                                if row.subject==subject and row.index==index and
                                row.episode==view.k.episode),None)
                    if any(row.subject==subject and row.index==index and
                           row.event=='frame:'+uid and row.role==role
                           for row in view.k.ordinals):continue
                    claim=claims[uid]
                    projection=_projection('ordinal','description',
                        (subject,index,prior.scope if prior else 'description:'+uid,
                         role,'frame:'+uid),
                        claim.confidence,uid)
                    view.k.execute_projection(projection,evidence=claim.proof,
                                              time=claim.time,derived_from=uid)
                continue
            # A shared-head ordinal coordination has already been resolved as
            # one collection by assertion grounding (``second and fourth
            # dancers``).  Its ordinal tokens qualify the collection members;
            # they cannot walk forward past the predicate and attach to the
            # following patient merely because the patient is the next
            # individually linked token in the accounting ledger.
            modifier_form=str(modifier.get('surface','')).casefold()
            if any((actor:=dict(claims[uid].roles).get('actor')) in
                   view.k.collections and modifier_form in
                   str(view.display(actor)).casefold().split()
                   for uid in coordinated_claims):
                continue
            candidates=[]
            for unit in units:
                distance=int(unit.get('start',0))-int(modifier.get('end',0))
                if distance<0:continue
                for link in unit.get('links',()):
                    if len(link)>=4 and link[0] in ('role','reference') and link[1] in claims:
                        candidates.append((distance,unit,link))
            if not candidates:continue
            _,unit,link=min(candidates,key=lambda x:(x[0],x[1].get('start',0)))
            uid,role,subject=link[1],link[2],link[3]
            claim=claims[uid]
            if subject not in view.k.entities and subject not in view.k.bindings:continue
            label=str(view.display(subject));unit_name=view.language.lemma(label.casefold())
            scope=next((value for old in reversed(view.claims[:view.claims.index(claim)])
                        for port,value in old.roles if port=='item' and
                        view.language.lemma(str(view.display(value)).casefold())==unit_name),subject)
            projection=_projection('ordinal','sequence',
                                   (subject,index,scope,role,'frame:'+uid),
                                   claim.confidence,uid)
            view.k.execute_projection(projection,evidence=claim.proof,time=claim.time,
                                      derived_from=uid)


def compose(view):
    attributes(view)
    intentions(view)
    perspectives(view)
    paths(view)
    ordinals(view)

