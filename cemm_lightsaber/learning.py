"""Sole writer for exposures. Store frozen contrasts and replay live family factors."""
from collections import defaultdict
from dataclasses import dataclass
from math import fsum, inf, log

from .algebra import Edge, Force, Frame, Hole, Term
from .engine import align, read
from .memory import owner_of
from .solve import Factor, Solver
from .source import Address, name
from .situation import LANGUAGE, Site, expand


def family_log_factor(rows):
    if not rows:
        return {}
    keys = tuple(next(iter(rows.values())))
    informative = []
    for row in rows.values():
        if row.keys() != set(keys):
            raise ValueError("unaligned alternatives")
        if any(x != x or x == inf for x in row.values()):
            raise ValueError("invalid likelihood")
        if all(x == -inf for x in row.values()):
            raise ValueError("unexplained observation")
        if len(set(row.values())) > 1:
            informative.append(row)
    return {k: fsum(row[k] for row in informative) / len(informative)
            if informative else 0. for k in keys}


def _unpack(encoded):
    return {code: w if w is not None else -inf for code, w in encoded}


def program_factors(rows, codes, variable):
    groups = defaultdict(dict)
    for key, (family, weights, _) in rows.items():
        groups[family][key] = _unpack(weights)
    factors = []
    for family in sorted(groups):
        contrast = family_log_factor(groups[family])
        if set(contrast) != set(codes):
            raise ValueError("changed program environment")
        factors.append(Factor((variable,), {(c,): w for c, w in contrast.items()},
                              evidence=tuple(sorted(groups[family]))))
    return factors


def posterior(rows, codes):
    factors = program_factors(rows, codes, 'program')
    return Solver().solve({'program': codes}, factors, query=('program',))


def predictive(observations, domain, noise):
    """Dirichlet(1) predictive for an uncertain categorical observation.

    Each family contributes one fractional trial, split across distinct
    observations. Noise distributes a fraction uniformly. This estimates
    a future realization, rather than identifying one fixed program.
    """
    groups = defaultdict(dict)
    for identity,family,actual in observations:
        groups[family][identity] = actual
    counts = {v:1. for v in domain}
    for values in groups.values():
        for actual in values.values():
            counts[actual] += (1-noise)/len(values)
    weights = {(v,):log(n + noise*len(groups)/len(domain)) for v,n in counts.items()}
    factor = Factor(('program',),weights,evidence=tuple(sorted(groups)))
    return Solver().solve({'program':tuple(domain)},(factor,),query=('program',))


def project_values(solution, outputs):
    scores = defaultdict(list)
    if solution.state_for(('program',)) == 'exact':
        for (code,), p in solution.component_of('program').joint.items():
            scores[outputs[code]].append(p)
    return {value: fsum(ps) for value, ps in scores.items()}


def _winner(scores):
    if not scores:
        return None
    top = max(scores.values())
    best = [v for v, p in scores.items() if abs(top-p) <= 1e-12]
    return best[0] if len(best) == 1 else None


@dataclass(frozen=True, slots=True)
class LearningEvent:
    target_root: str
    target_family: str
    block: tuple
    training_roots: frozenset
    excluded_roots: frozenset
    prior_families: frozenset
    prediction_roots: frozenset
    target_descendants: frozenset
    credit_roots: frozenset
    synthetic_ids: frozenset
    prediction: object
    actual: object
    score: bool | None
    prior: tuple
    updated: tuple
    likelihood: tuple
    manifest: tuple
    digest: str
    revision: int
    committed_prediction: object
    original_sources: frozenset
    retrospective: bool
    indirect: tuple = ()
    observation_id: str = ''


def _distribution(solution):
    return tuple(solution.component_of('program').joint.items())


def _origin(row):
    return row[2].address.document


def attribute(snapshot, target, block, excluded_sources=(), *, observation_id=None):
    """Mask whole origins for prediction but replace individual field factors."""
    e = snapshot.evidence[target]
    if e.channel != 'exposure' or e.parents or not snapshot.active(target):
        raise ValueError("ineligible target")
    rows = snapshot.views['effects'][block]
    if observation_id is None:
        matches = [k for k,row in rows.items() if _origin(row)==target]
        if len(matches)!=1:
            raise ValueError("select one observation in the requested block")
        observation_id, = matches
    _, encoded, edge = rows[observation_id]
    forecast_id, outcome_id = edge.value[2:]
    frozen = snapshot.evidence[forecast_id]
    if (frozen.channel != 'derived' or frozen.roots != {target}
            or outcome_id != observation_id or snapshot.roots(outcome_id) != {target}):
        raise ValueError("ungrounded forecast")
    outputs, manifest, digest, revision, committed, sources, *extra = frozen.payload
    late = bool(extra and extra[0])
    # Earlier journals have no explicit exclusions or observation manifest.
    excluded = set(extra[1] if len(extra)>1 else ())
    excluded.update(excluded_sources)
    excluded.update(r for k in tuple(excluded) for r in snapshot.evidence[k].roots)
    actual = snapshot.evidence[outcome_id].payload
    descendants = {k for k, item in snapshot.evidence.items() if item.parents and target in item.roots}
    denied = {k for k, item in snapshot.evidence.items() if item.sequence >= e.sequence
              or item.family == e.family or item.parents or not snapshot.active(k)}
    denied.update(excluded)
    # A late resumption can add a row under an old root. It cannot have
    # contributed to the historical pre-observation forecast.
    eligible = {k:v for k,v in rows.items() if _origin(v) not in denied
                and snapshot.evidence[k].sequence < frozen.sequence}
    prior = posterior(eligible, tuple(dict(outputs)))
    def order(item):
        a = item[2].address
        return snapshot.evidence[a.document].sequence, a.end, a.start
    updated = posterior({k:v for k,v in rows.items() if _origin(v) not in excluded
                         and order(v)<=order(rows[outcome_id])},tuple(dict(outputs)))
    prediction = _winner(project_values(prior, dict(outputs))) if eligible else None
    origins = frozenset(map(_origin,eligible.values()))
    same_trial = (not late and origins == set(sources) and committed is not None
                  and committed == prediction and target not in excluded
                  and (len(extra)<3 or set(eligible)==set(extra[2])))
    score = committed == actual if same_trial else None
    return LearningEvent(target, e.family, block, origins, frozenset(denied),
                         frozenset(v[0] for v in eligible.values()), origins,
                         frozenset(descendants), frozenset({target} - excluded), frozenset({forecast_id}),
                         prediction, actual, score, _distribution(prior), _distribution(updated),
                         encoded, manifest, digest, revision, committed, frozenset(sources), late,
                         tuple(snapshot.evidence[k].payload for k in snapshot.evidence[outcome_id].parents
                               if k != target), observation_id)


def events(snapshot):
    for block, rows in snapshot.views['effects'].items():
        for identity,row in rows.items():
            yield attribute(snapshot, _origin(row), block, observation_id=identity)


def contrast(outputs, actual, noise):
    domain = set(outputs.values())
    if actual not in domain:
        return ()
    weights = {}
    for code, value in outputs.items():
        prob = (1. - noise) * (value == actual) + noise / len(domain)
        weights[code] = log(prob) if prob else None
    return tuple(weights.items()) if len(set(weights.values())) > 1 else ()


def _id(root, kind, i):
    return repr((root, kind, i))


def _distinguished(episode, site, key, actual):
    """Never attribute one outcome to incompatible cuts of the same event."""
    for rival,page in episode.pages:
        if (rival == site or rival.address != site.address or rival.relation != site.relation
                or key not in rival.targets):
            continue
        col = rival.targets.index(key)
        if page.cursor or any(row[col] == actual for row in page.predictions):
            return False
    return True


def inline_contrast(episode, target, noise, snapshot):
    """Prequential transfer within one passage. Never update the journal.

    Only earlier, disjoint sites with an independently read outcome can
    inform this site. Every contrast belongs to the same passage family.
    """
    observations = {e.address:e for e in episode.attestations}
    previous = set()
    for _,_,edge in snapshot.views['effects'].get(target.block,{}).values():
        forecast,outcome = edge.value[2:]
        previous.add((snapshot.evidence[forecast].payload[0],snapshot.evidence[outcome].payload))
    for prior, page in episode.pages:
        if (prior.block != target.block or page.cursor or not episode.usable(prior)
                or prior.address.end > target.address.start
                or set(prior.targets).intersection(target.targets)):
            continue
        labels = [(a,k,v) for a,k,v in episode.labels(prior,target.address.start)
                  if a in observations]
        if len(labels) != 1:
            continue
        address, key, actual = labels[0]
        if not _distinguished(episode,prior,key,actual):
            continue
        col = prior.targets.index(key)
        outputs = tuple((p.code,out[col]) for p,out in zip(page.programs,page.predictions))
        # Anonymous text supplies no evidence of independence from a stored
        # observation with identical predictions, participants and outcome.
        if (outputs,actual) in previous:
            continue
        previous.add((outputs,actual))
        weights = contrast(dict(outputs),actual,noise)
        if weights:
            yield _id(address.document,'local',address.path), (
                address.document, weights, observations[address])


def _freeze_trials(snapshot, pages, family, excluded):
    """Executed at the input boundary before reading any outcome tokens."""
    for site, page in pages:
        if page.cursor:
            continue
        rows = snapshot.views['effects'].get(site.block, {})
        prior = {k: row for k, row in rows.items() if row[0] != family and _origin(row) not in excluded}
        codes = tuple(p.code for p in page.programs)
        inference = posterior(prior, codes) if prior else None
        for j, ref in enumerate(site.targets):
            outputs = dict(zip(codes, (row[j] for row in page.predictions)))
            winner = _winner(project_values(inference, outputs)) if prior else None
            yield (site, ref), (tuple(outputs.items()), page.manifest, page.digest,
                                snapshot.revision, winner, tuple(sorted(set(map(_origin,prior.values())))),
                                False, tuple(sorted(excluded)), tuple(sorted(prior)))


def _store_fragment(tx, root, context, force, fragment):
    address = fragment.address
    occurrence = _id(root, 'site', address.path)
    tx.add_term(Term(occurrence, 'occurrence', address, frame=Frame(occurrence, context, force)),
                requires=(root,))
    tx.assert_edge(owner=occurrence, path=('operator',), value=Hole('operator', (), 'predicate'),
                   address=address, context=context, force=force, requires=(root,))
    for i, (span, role, term) in enumerate(fragment.spans):
        tx.assert_edge(owner=occurrence, path=('operand', str(i)), value=(role, term),
                       address=span, context=context, force=force, requires=(root,))
    return occurrence


def _update(tx, root, index, site, actual, address, trial, noise, occurrence, sensor=()):
    owner = owner_of(site.block)
    outputs = dict(trial[0])
    frozen = tx.derive(_id(root, 'prediction', index), requires=(root,), payload=trial)
    basis = root
    if sensor:
        basis = tx.derive(_id(root,'alignment',index),requires=(root,),payload=sensor)
    measured = tx.derive(_id(root, 'field', address.path), requires=(basis,), payload=actual)
    weights = contrast(outputs, actual, noise)
    if weights:
        tx.assert_edge(owner=owner, path=(site.relation,), context='contrast', address=address,
                       value=(site.block, weights, frozen, measured), requires=(frozen, measured))
    elif actual not in outputs.values():
        tx.watch(('residual', owner), occurrence)


def _advance(tx, root, index, site, page, target, actual, address, revision,
             occurrence, noise, partial=(), excluded=()):
    outputs = partial + tuple((p.code, row[target]) for p, row in zip(page.programs, page.predictions))
    if page.cursor:
        marker = tx.derive(_id(root, 'cursor', (index, page.cursor[1])), requires=(root,))
        checkpoint = (marker, index, page.cursor, page.manifest, revision, site.arguments,
                      site.targets, site.before, target, actual, outputs, tuple(sorted(excluded)))
        tx.assert_edge(owner=occurrence, path=('search', str(index)), address=address,
                       value=checkpoint, context='continuation', requires=(marker,))
        return
    if len(outputs) != page.size:
        raise ValueError("lost search branch")
    # The outcome was visible during resumption. This is retrospective evidence only.
    trial = (outputs, page.manifest, page.digest, revision, None, (), True, tuple(sorted(excluded)))
    _update(tx, root, index, site, actual, address, trial, noise, occurrence)


def jobs(snapshot):
    return tuple(e for e in snapshot.supports if type(e) is Edge
                 and e.frame.context == 'continuation')


def resume(graph, noise, root=None):
    base = graph.snapshot()
    pending = (e for e in jobs(base) if root is None or root == e.address.document)
    edge = min(pending, key=lambda e: base.evidence[e.value[0]].sequence, default=None)
    if edge is None:
        return False
    marker, index, cursor, manifest, revision, args, targets, prior, j, actual, outputs, *saved = edge.value
    block, budget = manifest[-2:]
    site = Site(block[0], block[1], args, targets, prior, base.terms[edge.owner].address, block[2])
    page = expand(revision, site, budget, cursor)
    if page.manifest != manifest or len(outputs) != cursor[1]:
        raise ValueError("incompatible continuation")
    with graph.transaction(revision=base.revision) as tx:
        tx.retract(marker)
        _advance(tx, edge.address.document, index, site, page, j, actual, edge.address,
                 revision, edge.owner, noise, outputs, *saved)
    return True


def _alignment(surface, fact):
    _, relation, key, value = fact
    if key != value:
        rows = align(((surface, (relation, key, value)),))
        if len(rows) == 1 and any(type(x) is str for x in rows[0][0]):
            return rows[0]


def _parallel(tx, episode, root, text):
    """Induce slot mappings from adjacent descriptions in this source.

    Only literal input alignments are premises. No projected value or inferred
    antecedent is fed back as a training label.
    """
    facts = {int(f[0].path[-1]): f for f in episode.facts}

    def record(context, address, anchor, rule, head=None):
        pattern, relation = rule
        a, r, k, v = anchor
        identity = _id(root, context, (address.path, a.path, rule))
        premise = tx.derive(identity, requires=(root,), payload=(a.path, a.start, a.end, r, k, v))
        signature = (pattern,) if head is None else (pattern, head)
        tx.assert_edge(owner=owner_of(pattern), path=(relation,), value=signature,
                       address=address, context=context, requires=(premise,))

    for fragment, pages in episode.groups:
        a = fragment.address
        i = int(a.path[-1])
        # A following outcome cannot serve as a paraphrase of its own event.
        if any(site.relation == r and k in site.targets and addr.start >= a.end
               for site, _ in pages for addr, r, k, _ in episode.observed):
            continue
        pairs = [(f, rule) for j in (i-1, i+1) if (f := facts.get(j))
                 and all(term == f[role+2] for _, role, term in fragment.spans)
                 and (rule := _alignment(text[a.start:a.end], f))]
        if len(pairs) == 1:
            record('description', a, *pairs[0])

    for i, fact in facts.items():
        if i-1 not in facts:
            continue
        previous = facts[i-1]
        a, r, *terms = fact
        if r == previous[1]:
            changed = [j for j,t in enumerate(terms) if t != previous[2+j]]
            if len(changed) == 1:
                j, = changed
                form = terms[j].casefold()
                prior = previous[0]
                premise = tx.derive(_id(root, 'substitution', a.path), requires=(root,),
                                    payload=(prior.path, prior.start, prior.end, *previous[1:]))
                tx.assert_edge(owner=owner_of((j, form)), path=(r,), address=a,
                               context='substitution', requires=(premise,),
                               value=(j, form, previous[2+j], terms[1-j]))
        # An operand may itself express a grounded relation. Abstract only
        # the embedded operand, independent of its enclosing construction.
        for outer, inner in ((previous, fact), (fact, previous)):
            rules = [(rule, role) for role, term in enumerate(outer[2:])
                     if (rule := _alignment(term, inner))]
            if len(rules) == 1:
                record('embedding', outer[0], inner, *rules[0])


def _stage(tx, episode, root, force, noise, excluded, trials, revision, learn, text):
    context = _id(root, 'context', 0)
    for a, r, k, value in episode.facts:
        tx.assert_edge(owner=k, path=(r,), address=a, value=value, force=force,
                       context=context, requires=(root,), occurrence=_id(root, 'fact', a.path))
    owners = {f.address: _store_fragment(tx, root, context, force, f) for f, _ in episode.groups}
    if force != Force() or not learn or root in excluded:
        return
    for edge in (*episode.attestations,*episode.fragments):
        tx.assert_edge(owner=edge.owner,path=edge.path,address=edge.address,
                       context=edge.frame.context,value=edge.value,requires=(root,))
    _parallel(tx, episode, root, text)
    pages = episode.pages
    for i, (site, page) in enumerate(pages):
        owner = owner_of(site.block)
        occurrence = owners[site.address]
        # Competing touches are tracked per field by the exposure. Reusing
        # a parameter block on a different object is not an attachment conflict.
        if not episode.usable(site) or any(
                s != site and s.block==site.block and set(s.targets).intersection(site.targets)
                for s,_ in pages):
            tx.watch(('attachment', owner), occurrence)
            continue
        tx.watch((owner, site.relation), occurrence)
        labels = episode.labels(site)
        if len(labels) != 1:
            continue
        a, key, actual = labels[0]
        sensor = tuple((e.address.path,e.address.start,e.address.end)
                       for m in episode.indirect if m.site == site.address
                       and m.fact == (a,site.relation,key,actual) for e in m.witnesses)
        if sensor and page.cursor:
            tx.watch(('attachment',owner),occurrence)
            continue
        if any(e.address == a for e in episode.attestations):
            if not _distinguished(episode,site,key,actual):
                continue
            # One untyped occurrence may measure multiple candidate fields.
            # Preserve the existing address contract for named observations.
            a = a.child(str(i))
        if page.cursor:
            _advance(tx, root, i, site, page, site.targets.index(key), actual,
                     a, revision, occurrence, noise, excluded=excluded)
        else:
            _update(tx, root, i, site, actual, a, trials[site, key], noise, occurrence,sensor)


def observe(graph, patterns, text, root, family, time, force, noise, budget,
            *, correction=None, excluded_sources=(), learn=True):
    if type(learn) is not bool:
        raise ValueError("learning switch must be boolean")
    channel = 'exposure' if learn else 'frozen'
    base = graph.snapshot()
    address = Address(name(root), 1, 0, 0, len(name(text)))
    payload = (text, force.polarity, force.modality, force.attribution, force.quotation,
               force.phase, LANGUAGE.version, budget)
    if root in base.evidence:
        old = base.evidence[root]
        if (correction is not None or old.channel != channel or
                (old.payload, old.family, old.observed_at) != (payload, family, time)):
            raise ValueError("different delivery for known observation")
        return
    trials = {}
    excluded = set(excluded_sources)
    for k in excluded_sources:
        excluded.update(base.roots(k))

    def freeze(pages):
        trials.update(_freeze_trials(base, pages, family, excluded))

    episode = read(base, patterns, text, address, budget, on_frontier=freeze)
    with graph.transaction(revision=base.revision) as tx:
        args = dict(path=(root,), family=family, root=root, address=address, payload=payload,
                    channel=channel, observed_at=time)
        if correction is not None:
            tx.correct(correction, **args)
        else:
            tx.observe(**args)
        _stage(tx, episode, root, force, noise, excluded, trials, base.revision, learn, text)


def role_distribution(examples, family, noise):
    """One observation per clause pair, marginalizing ambiguous partitions.

    A mapping copies one of the two input ports or predicts an independent
    operand. This is a reversible structural estimate, never a world write or
    an externally assessed competence trial.
    """
    domain = (0,1,2)
    groups = defaultdict(set)
    proof = {}
    for _,left,right,choices in examples:
        groups[left,right].update(choices)
        proof[left] = proof[right] = None
    observations = []
    for (left,right),choices in groups.items():
        origin = family(left) if family else left.address.document
        uid = left.address.document,left.address.path,right.address.path
        observations.append((uid,origin,choices))
    return assignment_weights(observations,domain,noise),tuple(proof)


def assignment_weights(observations,domain,noise):
    """One likelihood per measured pair, marginalizing possible readings."""
    rows = {}
    for identity,family,choices in observations:
        vector = []
        for order in domain:
            likelihood = (1-noise)*(order in choices)/len(choices)+noise/len(domain)
            vector.append((order,log(likelihood) if likelihood else None))
        rows[repr((family,identity))] = family,tuple(vector),None
    model = posterior(rows,domain)
    if model.state_for(('program',))!='exact':
        return ()
    return tuple(model.mass(('program',),(o,)) for o in domain)
