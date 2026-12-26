"""Reversible identity marginals over live, source-owned occurrences.

These are relative evidence weights for retrieval. They never rewrite a
participant, certify a fact or train the reader. Missing mass is unresolved.
"""
from collections import defaultdict
from itertools import product as combinations
from math import fsum, prod

from .constraints import categories, factual
from .discourse_joint import _descriptions, _request, _traits, unify
from .joint import selection


def _distribution(weights, unresolved=0.):
    total = fsum(weights.values()) + unresolved
    if not total:
        return ()
    return tuple(sorted(((i, w / total) for i, w in weights.items() if w > 0),
                        key=lambda row: (-row[1], row[0])))


def _guard(rows, port, weights):
    """Project alternative *complete* transition readings onto a port.
    Do not count repeated schema derivations as independent alternatives.
    An untested alternative cannot donate its weight to a tested one.
    """
    if not rows:
        return _distribution(weights)
    branches = defaultdict(set)
    for row in rows:
        branches[dict(row.assignments).get(port)].add(row.status)
    # Some guards were evaluated on an unresolved mention, not its referents.
    if not weights.keys() & branches.keys():
        return _distribution(weights) if all(r.status == 'viable' for r in rows) else ()
    live = {}
    pending = 0.
    for ident, weight in weights.items():
        status = branches.get(ident, set())
        if 'pending' in status or not status:
            pending += weight
        elif 'viable' in status:
            live[ident] = weight
    return _distribution(live, pending)


def _separate(weights, distinct):
    """Exact marginals for a subject and its non-reflexive dependents.
    Factorization avoids enumerating the Cartesian product of dependents.
    """
    if not distinct or 'actor' not in weights:
        return
    subject = weights['actor']
    outgoing = {p: defaultdict(float) for p in distinct}
    actors = {}
    for x, prior in subject.items():
        totals = {p: fsum(w for y, w in weights[p].items() if y != x)
                  for p in distinct}
        actors[x] = prior * prod(totals.values())
        if not actors[x]:
            continue
        for p in distinct:
            for y, w in weights[p].items():
                if y != x:
                    outgoing[p][y] += actors[x] * w / totals[p]
    weights['actor'] = actors
    weights.update(outgoing)


def _joint_worlds(weights, distinct, reflexive, links, allowed, limit=256):
    """Preserve correlated role assignments behind the public marginals.

    Marginals answer ordinary single-role retrieval.  A query that constrains
    one role and asks for another must instead condition on complete worlds;
    otherwise ``she fed it`` can combine the actor from one interpretation
    with the patient from another.
    """
    ports=tuple(p for p,w in weights.items() if w)
    if sum(len(weights[p])>1 for p in ports)<2:return ()
    if prod(len(weights[p]) for p in ports)>limit:return ()
    rows=[]
    for values in combinations(*(tuple(weights[p]) for p in ports)):
        assignment=dict(zip(ports,values))
        if any(assignment.get(p)==assignment.get('actor') for p in distinct):continue
        for p in reflexive:
            assignment[p]=assignment.get('actor')
        if any(allowed.get(p) and assignment.get(p) not in dict(allowed[p])
               for p in assignment):continue
        mass=prod(weights[p][assignment[p]] for p in ports)
        witnesses=set()
        for i,p in enumerate(ports):
            for q in ports[i+1:]:
                x,y=assignment[p],assignment[q]
                witnesses.update(links.get((p,x,q,y),()))
                witnesses.update(links.get((q,y,p,x),()))
                if p!='actor':witnesses.update(links.get(('*',x,q,y),()))
                if q!='actor':witnesses.update(links.get(('*',y,p,x),()))
        rows.append((tuple(sorted(assignment.items())),mass*(1+len(witnesses))))
    total=fsum(mass for _,mass in rows)
    return tuple((assignment,mass/total) for assignment,mass in rows) if total else ()


def _direct(view, claim, raw):
    """Only explicit mentions in settled reports supply context.
    A proposed resolution cannot become its own corroboration.
    """
    if (not factual(claim) or claim.uid in getattr(view, 'unsettled', ())
            or any(r.status != 'viable' for r in view.readings.get(claim.uid, ()))):
        return {}
    result = {}
    for p, x in claim.roles:
        if p not in ('actor', 'item', 'to', 'companion') and not p.endswith('/owner'):
            continue
        if p == 'item' and view._has(claim.op, 'cop', 'naming'):
            continue
        form = raw.get(p)
        if (x in view.k.entities and form and not _request(view.language, form)
                and not view.language.has(str(form), 'reflexive', 'first_person')):
            result[p] = x
    return result


def _aspect_source(view, claim, port, candidates, form):
    """Find the scoped event continued by an aspectual occurrence.

    This is event continuity, not a lexical pronoun shortcut.  A phase frame
    such as ``begin`` can re-enter a previously represented event when its
    predicate, controller, and already reconstructed participant agree.  If
    more than one earlier event supplies a different value, the role remains
    open and no inheritance is asserted.
    """
    if not _request(view.language, form) or claim.uid not in view.frame_parents:
        return None
    parent_uid=view.frame_parents[claim.uid].removeprefix('frame:')
    parent=next((row for row in view.claims if row.uid==parent_uid),None)
    if not parent or not view._has(parent.op,'aspectual'):
        return None
    fields=dict(claim.roles);actor=fields.get('actor')
    allowed=set(candidates);matches=[]
    for prior in view.claims:
        if prior.uid==claim.uid:break
        roles=dict(prior.roles)
        if (prior.op!=claim.op or roles.get('actor')!=actor or
                roles.get(port) not in allowed or
                prior.uid not in view.frame_parents or
                prior.phase not in ('intended','attempted','hypothetical')):
            continue
        matches.append(prior)
    identities={dict(row.roles).get(port) for row in matches}
    if len(identities)!=1:return None
    return max(matches,key=lambda row:(row.time,row.confidence)).uid


def build(view, *, trace=None, relations=None):
    """Map occurrence -> role -> ((entity id, probability), ...).

    An antecedent has one base unit from its own introduction, distributed
    according to the native mention prior if one is available. Each distinct
    explicit co-participant report or compatible type description supplies a
    further unit. Recompute from the ledger on revision. Future reports may
    corroborate an existing link, but cannot introduce a new antecedent.
    Optional trace[(occurrence, role, candidate)] lists the live records
    supplying extra contextual support, independently of the final guard.
    Optional relations[(occurrence, role)] preserves the equality constraints
    that cannot be recovered from individual role marginals alone.
    """
    if not view.language:
        return {c.uid: {p: view.k.bindings.get(x, ((x, 1.),)) for p, x in c.roles}
                for c in view.claims}
    raw = {c.uid: forms for items in view.inputs.values() for c, forms in items}
    direct = {c.uid: _direct(view, c, raw.get(c.uid, {})) for c in view.claims}
    links = defaultdict(set)
    for uid, fields in direct.items():
        for p, x in fields.items():
            for q, y in fields.items():
                if p != q and x != y:
                    links[p, x, q, y].add(uid.partition('.')[0])
                    # A referent can change grammatical role between clauses
                    # while its relation to the continuing participant stays
                    # informative (destination -> later patient, for example).
                    links['*', x, q, y].add(uid.partition('.')[0])
    facts = _descriptions(view)
    participants = getattr(view, 'participant_domains', {})
    inherited = getattr(view, 'inherited_subjects', {})
    history = {}
    result = {}
    joint_worlds={}
    for c in view.claims:
        forms = raw.get(c.uid, {})
        _, pools, selectors = participants.get(c.uid, ({}, {}, {}))
        weights = {}
        reflexive, distinct = [], []
        role_parents={}
        for p, x in c.roles:
            form = str(forms.get(p) or '').casefold()
            if p != 'actor' and view.language.has(form, 'reflexive'):
                reflexive.append(p)
                continue
            prior = dict(view.k.bindings.get(x, ((x, 1.),)))
            selector = selectors.get(p)
            if ((p in ('actor', 'item', 'to', 'descriptor_possessor', 'possessor')
                    or p.endswith('/owner')) and not c.context
                    and not view.knowledge.local and not view.knowledge.pronouns
                    and form not in view.knowledge.references):
                selector = selector or _request(view.language, form)
            if selector:
                options = {o.ident: o for o in unify(
                    pools.get(p, history.values()), *selector, facts)}
                # A referent introduced under non-factual scope can still be
                # accessible without importing that proposition as a fact
                # ("might wash her gloves. Ben found them").  When the normal
                # factual history has no candidate, retain the already
                # source-bound role if its native traits satisfy agreement.
                # The occurrence-level resolver's source-bound referent is
                # itself a live candidate, even when the generic discourse
                # pool also contains compatible objects. Dropping it whenever
                # that pool was nonempty could make a frame's marginal exclude
                # the very identity stored in its role (notably an aspectual
                # ``it`` already linked to an intended object).
                if x in view.k.entities:
                    current=_traits(view,x)
                    compatible=unify((current,) if current else (),*selector,facts)
                    options.update((o.ident,o) for o in compatible)
                if (p != 'actor' and not
                        (p.endswith('/owner') and view.language.has(form,'poss_ref'))):
                    distinct.append(p)
                ids = options.keys()
                collective = (selector[1] and len(prior)==1 and
                              next(iter(prior), None) in view.k.collections)
                # A single heuristic choice is not a probability distribution
                # over the complete candidate domain.  A plural mention that
                # has already been reconstructed as a native collection is a
                # different case: replacing that collection with its members
                # would destroy the group identity required by the event.
                if not collective and (x not in view.k.bindings or set(prior) != ids):
                    prior = dict.fromkeys(ids, 1.)
                # Admissibility is not evidence.  Keep every compatible
                # candidate open, then account independently for the native
                # reconstruction and for each discriminating constraint that
                # actually selected it.  No constraint certifies identity.
                if len(prior)>1:
                    if x not in view.k.bindings and x in prior:
                        prior[x] += 1.
                        prior[x] += len(getattr(view,'reference_constraints',{}).get(
                            (c.uid,p),()))
                    ranked={i:options[i].rank for i in prior if i in options}
                    if ranked and len(set(ranked.values()))>1:
                        best=min(ranked.values())
                        for i,rank in ranked.items():
                            if rank==best:prior[i] += 1.
                    if selector[0]:
                        people={i:bool(options[i].human) for i in prior if i in options}
                        if people and len(set(people.values()))>1:
                            for i,human in people.items():
                                if human:prior[i] += 1.
                    if selector[2]:
                        agreed={i:bool(options[i].gender & selector[2])
                                for i in prior if i in options}
                        if agreed and len(set(agreed.values()))>1:
                            for i,match in agreed.items():
                                if match:prior[i] += 1.
            if len(prior) > 1 or selector:
                schema = view.k.role_constraints.get((c.op, p))
                for i in list(prior):
                    if schema and selection(categories(view, i), dict(schema.types)) is False:
                        del prior[i]
                        continue
                    witnesses = set()
                    for q, y in direct[c.uid].items():
                        witnesses.update(links.get((p, i, q, y), ()))
                        if p!='actor':
                            witnesses.update(links.get(('*', i, q, y), ()))
                    candidate = options.get(i) if selector else None
                    if selector and selector[2] and candidate and candidate.gender:
                        for kinds, proof in facts.get(i, ()):
                            if kinds & selector[2]:
                                witnesses.update(e.detail[0] for e in proof
                                                 if e.channel == 'report' and e.detail)
                    witnesses.discard(c.uid.partition('.')[0])
                    if trace is not None:
                        trace[c.uid, p, i] = tuple(sorted(witnesses))
                    prior[i] += len(witnesses)
            weights[p] = prior
            parent=_aspect_source(view,c,p,prior,form)
            if parent:role_parents[p]=parent
        # English Principle B is symmetric: an overt non-reflexive dependent
        # cannot denote a pronominal clause subject merely because the subject
        # is the open port (``she gave it to Finn``).  The earlier code only
        # enforced the reverse direction when the dependent was pronominal.
        actor_form=str(forms.get('actor') or '').casefold()
        actor_selector=_request(view.language,actor_form)
        if actor_selector and 'actor' in weights and not c.context:
            for p in ('item','to','companion'):
                if (p in weights and p not in reflexive and p not in distinct
                        and not view._has(c.op,'cop','naming')):
                    distinct.append(p)
        # Resolve roles jointly once singleton co-participants are known.  A
        # pronoun's candidate may have occupied another role previously, but
        # its co-occurrence with the same actor/recipient is still grounded
        # evidence.  Add each source record once and retain every alternative.
        for p, prior in weights.items():
            if p not in ('actor','item','to') or len(prior)<2:continue
            for q, other in weights.items():
                if q==p or q not in ('actor','item','to','companion') or len(other)!=1:continue
                y=next(iter(other))
                for i in tuple(prior):
                    hits=set(links.get((p,i,q,y),()))
                    if p!='actor':hits.update(links.get(('*',i,q,y),()))
                    hits.discard(c.uid.partition('.')[0])
                    if not hits:continue
                    known=set(trace.get((c.uid,p,i),())) if trace is not None else set()
                    added=hits-known
                    if not added:continue
                    prior[i]+=len(added)
                    if trace is not None:
                        trace[c.uid,p,i]=tuple(sorted(known|added))
        # A continued aspectual event shares the corresponding role decision
        # with its earlier scoped frame.  Copy the complete marginal, not only
        # its leader, so uncertainty remains correlated and retractable.
        for p,parent in role_parents.items():
            if parent in result and p in result[parent]:
                weights[p]=dict(result[parent][p])
        joint_weights={p:dict(w) for p,w in weights.items()}
        parent = inherited.get(c.uid)
        if parent in result:
            weights['actor'] = dict(result[parent].get('actor', ()))
        if relations is not None and 'actor' in weights:
            for p in reflexive:
                relations[c.uid, p] = ('same', 'actor')
            for p in distinct:
                relations[c.uid, p] = ('distinct', 'actor')
            if parent in result and 'actor' in result[parent]:
                relations[c.uid, 'actor'] = ('inherits', parent)
            for p,source in role_parents.items():
                relations[c.uid,p]=('inherits_role',source,p)
        _separate(weights, distinct)
        rows = view.readings.get(c.uid, ())
        domains = {p: _guard(rows, p, w) for p, w in weights.items()}
        if parent in result and not distinct and not rows:
            domains['actor'] = result[parent].get('actor', ())
        for p in reflexive:
            domains[p] = domains.get('actor', ())
        result[c.uid] = domains
        worlds=_joint_worlds(joint_weights,distinct,reflexive,links,domains)
        if worlds:joint_worlds[c.uid]=worlds
        # A uniquely grounded gendered reference is itself retractable
        # agreement evidence for later discourse.  Ambiguous references never
        # teach a feature, preventing a guess from becoming self-corroborating.
        for p,form in forms.items():
            selector=_request(view.language,str(form).casefold())
            domain=domains.get(p,())
            traits=_traits(view,domain[0][0]) if len(domain)==1 else None
            if (selector and selector[2] and len(domain)==1 and domain[0][1]==1.
                    and domain[0][0] in view.k.entities and traits and
                    (traits.human or traits.animate or traits.gender)):
                ident=domain[0][0];gender=frozenset(selector[2])
                if (not traits.gender & gender and
                        not any(old==gender for old,_ in facts.get(ident,()))):
                    facts.setdefault(ident,[]).append((gender,c.proof))
        for x in direct[c.uid].values():
            if x not in history and (traits := _traits(view, x)):
                history[x] = traits
    view.k.identity_worlds=joint_worlds
    return result
