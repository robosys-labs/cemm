"""Source independence for grammar, predicate and effect induction.

A replay can rehearse a *shape*.  It cannot certify its own referents.
The same observed role filling under a new document name is still one
demonstration.  Keep raw observations for reversible attribution.
"""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Admission:
    intact: bool
    closed: bool
    referenced: bool
    settled: bool
    factual: bool
    derived: bool
    reflexive_collision: bool

    @property
    def objections(self):
        return tuple(reason for reason, problem in (
            ('broken', not self.intact), ('incomplete', not self.closed),
            ('contextual', self.referenced), ('ambiguous', not self.settled),
            ('nonfactual', not self.factual), ('derived', self.derived),
            ('collision', self.reflexive_collision)) if problem)

    @property
    def transferable(self):
        return not self.objections

    @property
    def groundable(self):
        # Independent observation can complete a partial account. Nothing
        # permits teaching a denied, contextual or model-derived claim.
        return all(x == 'incomplete' for x in self.objections)


def independent(pairs):
    """Maximum number of source-disjoint, binding-disjoint demonstrations.

    Distinct counts alone overstate support when e.g. three bindings all
    appear in one document and the remaining documents repeat just one.
    """
    graph={}
    for source,binding in pairs:
        if source and binding:
            graph.setdefault(source, set()).add(binding)
    # Find augmenting paths using an explicit queue to avoid stack depth.
    claimed={}
    for root in graph:
        queue=[root]
        paths={root:None}
        for parent in queue:
            for value in graph[parent]:
                if value not in claimed:
                    while True:
                        claimed[value]=parent
                        if parent==root:break
                        parent,value=paths[parent]
                    break
                node=claimed[value]
                if node not in paths:
                    paths[node]=(parent,value)
                    queue.append(node)
            else:continue
            break
    return len(claimed)


def practice(samples):
    """Structural familiarization saturates on the first rereading.

    Aggregate the *first* rating of each input, so rescoring a candidate
    with a changed parser cannot turn feedback into a new observation.
    """
    seen={}
    count=0
    for sample,quality in samples:
        count+=1
        seen.setdefault(sample,quality)
    if count<2:return ()
    if len(seen)==1:return tuple(seen.values())*2
    return tuple(seen.values())


def admission(view,record,claims,derived_sources):
    """Link admission to the sealed occurrence, including all co-readings."""
    factual=all(c.sign>0 and c.phase in ('actual','completed','result')
                and c.tense!='future' and not c.context for c in claims)
    settled=bool(claims) and all(not c.interpretation and not c.missing_roles and
        c.uid not in view.unsettled and (c.uid not in view.attachments or view.attachments[c.uid][1])
        for c in claims)
    derived=any(e.channel in ('induced_effect','semantic_support','schema_projection') or
                (e.channel in ('lesson','semantic_rule') and
                 (e.source in derived_sources or e.source.startswith('learned:semantic:')))
                for c in claims for e in c.proof)
    collision=any(roles.get('actor') and roles.get('actor') in
                  (roles.get('item'),roles.get('to')) for roles in (dict(c.roles) for c in claims))
    if record.kind!='text':
        return Admission(True,True,False,settled,factual,derived,collision)
    account=view.k.account(record.key)
    return Admission(account['intact'],account['targets_complete'],
                     bool(account['references']),settled,factual,derived,collision)


def audit(view,derived_sources):
    groups={}
    for c in view.claims:
        groups.setdefault(c.uid.split('.')[0],[]).append(c)
    return {r.key:admission(view,r,groups[r.key],derived_sources)
            for r in view.records if r.key in groups}


def paired_records(surface_ids,observation_ids,changed):
    """Each pair is visited once on arrival of either independent witness."""
    live=set(changed)
    for left in surface_ids:
        for right in observation_ids:
            if left!=right and (left in live or right in live):
                yield left,right


def grounded_pairs(view,admission,changes):
    """Yield surface and state occurrences bound to the same arguments.

    A different record from the same predicate cannot validate that
    predicate. Text feedback precedes or follows its form within a single
    source. Independently recorded perceptions can arrive at any turn.
    """
    records={r.key:r for r in view.records}
    heads={}
    surfaces={}
    states={}
    for c in view.claims:
        rid=c.uid.split('.')[0]
        heads.setdefault(rid,set()).add(c.op)
        if c.op=='state' and admission[rid].transferable:
            ports=dict(c.roles)
            if all(x in ports for x in ('actor','relation','value')):
                states.setdefault(rid,[]).append((c,ports['actor'],
                    str(view.display(ports['relation'])),ports['value']))
        elif c.op!='state' and c.origin=='text' and admission[rid].groundable:
            values=[v for k,v in c.roles]
            inverse={v:k for k,v in c.roles if values.count(v)==1}
            surfaces.setdefault(rid,[]).append((c,inverse))
    for left,right in paired_records(surfaces,states,changes):
        if records[right].kind=='text' and records[left].source!=records[right].source:continue
        for c,inverse in surfaces[left]:
            if c.op in heads[right]:continue
            for state,subject,relation,value in states[right]:
                if subject not in inverse or value not in inverse:continue
                yield c.uid,state.uid,dict(source=records[left].source,records=[left,right],candidates=[{
                    'operator':str(c.op),'relation':relation,
                    'subject_role':inverse[subject],'value_role':inverse[value],
                    'surface_record':c.uid,'ground_record':state.uid,
                    'binding':[str(view.display(x)).casefold() for x in (subject,value)],
                    'ground_sources':sorted({e.source for e in state.proof
                                             if e.channel in ('report','perception')})}])


def signed_contrast(participants,transitions):
    """Accept one world with both loss and gain on the same bound axis.

    Two mutually exclusive readings cannot each provide half the proof.
    """
    worlds={}
    for scope,axis,x,y,sign in transitions:
        if x in participants and y in participants:
            worlds.setdefault(scope,{}).setdefault((axis,x),{}).setdefault(sign,set()).add(y)
    if len(worlds)!=1:return False
    axes=next(iter(worlds.values()))
    return any(len(values.get(1,()))==len(values.get(-1,()))==1 and
               values[1].isdisjoint(values[-1]) for values in axes.values())


def licensed_effects(view,rows,admission):
    claims={c.uid:c for c in view.claims}
    changes={}
    for uid,axis,x,y,t,sign,_ in view.transitions:
        c=claims.get(uid)
        if c and c.phase in ('actual','completed','result') and c.tense!='future' and not c.context:
            changes.setdefault(uid.split('.')[0],[]).append((c.interpretation,axis,x,y,sign))
    for uid,observations in rows.items():
        source=uid.split('.')[0]
        if source not in admission or not admission[source].transferable:continue
        actors=set(dict(claims[uid].roles).values())
        for rid in {r for row in observations for r in row['records']}:
            record=admission[rid]
            if record.transferable:continue
            if (record.derived or record.referenced or not record.intact
                    or record.reflexive_collision or
                    not signed_contrast(actors,changes.get(rid,()))):break
        else:yield uid,observations
