"""Sole writer for exposures. Store frozen contrasts and replay live family factors."""
from collections import defaultdict
from dataclasses import dataclass
from math import fsum, inf, log

from .algebra import Force, Frame, Hole, Term
from .engine import read
from .memory import owner_of
from .solve import Factor, Solver
from .source import Address, name
from .situation import LANGUAGE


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


def posterior(rows, codes):
    groups = defaultdict(dict)
    for key, (family, weights, _) in rows.items():
        groups[family][key] = _unpack(weights)
    factors = []
    for family in sorted(groups):
        contrast = family_log_factor(groups[family])
        if set(contrast) != set(codes):
            raise ValueError("changed program environment")
        factors.append(Factor(('program',), {(c,): w for c, w in contrast.items()},
                              evidence=tuple(sorted(groups[family]))))
    return Solver().solve({'program': codes}, factors, query=('program',))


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


def _distribution(solution):
    return tuple(solution.component_of('program').joint.items())


def attribute(snapshot, target, block, excluded_sources=()):
    """Re-evaluate a prequential trial using only earlier, eligible families."""
    excluded_sources = frozenset(excluded_sources)
    e = snapshot.evidence[target]
    if e.channel != 'exposure' or e.parents or not snapshot.active(target):
        raise ValueError("ineligible target")
    rows = snapshot.views['effects'][block]
    _, encoded, edge = rows[target]
    forecast_id, outcome_id = edge.value[2:]
    frozen = snapshot.evidence[forecast_id]
    if frozen.channel != 'derived' or frozen.roots != {target}:
        raise ValueError("ungrounded forecast")
    outputs, manifest, digest, revision, committed, sources = frozen.payload
    actual = snapshot.evidence[outcome_id].payload
    descendants = {k for k, item in snapshot.evidence.items() if item.parents and target in item.roots}
    denied = {k for k, item in snapshot.evidence.items() if item.sequence >= e.sequence
              or item.family == e.family or item.parents or not snapshot.active(k)}
    for key in excluded_sources:
        denied.add(key)
        denied.update(snapshot.roots(key))
    eligible = {k: v for k, v in rows.items() if k not in denied}
    prior = posterior(eligible, tuple(dict(outputs)))
    earlier = {k: v for k, v in rows.items() if snapshot.evidence[k].sequence < e.sequence
               and k not in excluded_sources}
    if target not in excluded_sources:
        earlier[target] = rows[target]
    updated = posterior(earlier, tuple(dict(outputs)))
    prediction = _winner(project_values(prior, dict(outputs))) if eligible else None
    # A recomputation may invalidate a trial. It cannot earn retrospective credit.
    same_trial = (set(eligible) == set(sources) and committed is not None
                  and committed == prediction and target not in excluded_sources)
    score = committed == actual if same_trial else None
    return LearningEvent(target, e.family, block, frozenset(eligible), frozenset(denied),
                         frozenset(v[0] for v in eligible.values()), frozenset(eligible),
                         frozenset(descendants), frozenset({target} - excluded_sources), frozenset({forecast_id}),
                         prediction, actual, score, _distribution(prior), _distribution(updated),
                         encoded, manifest, digest, revision, committed, frozenset(sources))


def events(snapshot):
    for block, rows in snapshot.views['effects'].items():
        for root in rows:
            yield attribute(snapshot, root, block)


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


def _freeze_trials(snapshot, pages, family, excluded):
    """Executed at the input boundary before reading any outcome tokens."""
    for site, page in pages:
        if page.cursor:
            continue
        rows = snapshot.views['effects'].get(site.block, {})
        prior = {k: row for k, row in rows.items() if row[0] != family and k not in excluded}
        codes = tuple(p.code for p in page.programs)
        inference = posterior(prior, codes) if prior else None
        for j, ref in enumerate(site.targets):
            outputs = dict(zip(codes, (row[j] for row in page.predictions)))
            winner = _winner(project_values(inference, outputs)) if prior else None
            yield (site, ref), (tuple(outputs.items()), page.manifest, page.digest,
                                snapshot.revision, winner, tuple(sorted(prior)))


def _stage(tx, episode, root, force, noise, excluded, trials):
    context = _id(root, "context", 0)
    fragment = episode.fragment
    for a, r, k, value in episode.facts:
        tx.assert_edge(owner=k, path=(r,), address=a, value=value, force=force,
                       context=context, requires=(root,), occurrence=_id(root, 'fact', a.path))
    if not fragment:
        return
    address = fragment.address
    occurrence = _id(root, 'site', address.path)
    tx.add_term(Term(occurrence, 'occurrence', address, frame=Frame(occurrence, context, force)),
                requires=(root,))
    tx.assert_edge(owner=occurrence, path=('operator',), value=Hole('operator', (), 'predicate'),
                   address=address, context=context, force=force, requires=(root,))
    for i, (span, role, term) in enumerate(fragment.spans):
        tx.assert_edge(owner=occurrence, path=('operand', str(i)), value=(role, term),
                       address=span, context=context, force=force, requires=(root,))
    if force != Force() or episode.pending:
        return
    for i, (site, page) in enumerate(episode.pages):
        block = site.block
        owner = owner_of(block)
        signature = (owner, site.relation)
        if page.cursor or len([s for s, _ in episode.pages if s.relation == site.relation]) != 1:
            tx.watch(('search', owner), occurrence)
            continue
        tx.watch(signature, occurrence)
        labels = [(a, key, value) for a, r, key, value in episode.observed
                  if r == site.relation and key in site.targets]
        if len(labels) != 1:
            continue
        a, key, actual = labels[0]
        trial = trials[site, key]
        outputs = dict(trial[0])
        frozen = tx.derive(_id(root, 'prediction', i), requires=(root,), payload=trial)
        measured = tx.derive(_id(root, 'field', a.path), requires=(root,), payload=actual)
        weights = contrast(outputs, actual, noise)
        if not weights or root in excluded:
            if actual not in outputs.values():
                tx.watch(('residual', owner), occurrence)
            continue
        tx.assert_edge(owner=owner, path=(site.relation,), context='contrast', address=a,
                       value=(block, weights, frozen, measured), requires=(frozen, measured))


def observe(graph, patterns, text, root, family, time, force, noise, budget,
            *, correction=None, excluded_sources=()):
    base = graph.snapshot()
    address = Address(name(root), 1, 0, 0, len(name(text)))
    payload = (text, force.polarity, force.modality, force.attribution, force.quotation,
               force.phase, LANGUAGE.version, budget)
    if root in base.evidence:
        old = base.evidence[root]
        if (correction is not None or old.channel != 'exposure' or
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
                    channel='exposure', observed_at=time)
        if correction is not None:
            tx.correct(correction, **args)
        else:
            tx.observe(**args)
        _stage(tx, episode, root, force, noise, excluded, trials)
