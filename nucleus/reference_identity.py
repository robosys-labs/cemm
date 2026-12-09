"""Evidence-based uncertainty about a shared reference, without invented senses.

Different descriptions can refer to one multiply classified thing. Actual
incompatible positive categories prevent their unconditional combination;
explicit signed disputes retain ordinary conflict semantics. Original source
meanings remain usable as candidates; deciding between a namesake and a mistaken
description needs more evidence. No article, spelling or role expectation
creates a new identity.
"""
from .model import Atom, Form, Ref, atom, encode


def references(value):
    if isinstance(value, Ref):
        yield value
    elif isinstance(value, Atom):
        for _, child in value.roles:
            yield from references(child)
    elif isinstance(value, Form):
        for child in value.args:
            yield from references(child)
        yield from references(value.domain)


def _dependencies(edge):
    return edge if isinstance(edge, tuple) else (edge,)


def identity_issues(world, at=None, *, graph=None):
    """Find supported incompatibilities, retaining the competing source paths.

    A conflict is intentionally neutral between a bad classification and two
    senses sharing a label. Unknown parent labels alone establish neither.
    """
    at = world.step if at is None else at
    graph = world.kind_edges(at) if graph is None else graph
    if not world.seed.get('disjoint') and not world.assertions:
        return {}
    negative = {}
    for step, node, trace in world.assertions:
        if (step > at or not isinstance(node, Form) or node.op != 'not'
                or not isinstance(node.args[0], Atom) or node.args[0].predicate != 'isa'):
            continue
        roles = dict(node.args[0].roles)
        subject, kind = roles.get('subject'), roles.get('kind')
        if isinstance(subject, Ref) and isinstance(kind, Ref) and kind.sort == 'kind':
            negative.setdefault(subject, []).append((kind, trace))
    result = {}
    paths = {}

    def ancestors(ref):
        if ref not in paths:
            paths[ref] = world.type_paths(ref, at, graph)
        return paths[ref]

    for ref in graph:
        # Actual individuals keep explicit identity even when their sources
        # disagree. This guard targets lexical kind handles where a merged
        # sense is an unresolved interpretation of the same surface.
        if ref.sort != 'kind':
            continue
        positive = ancestors(ref)
        known = {ref, *positive}
        by_name = {value.name: value for value in known}
        conflicts = []
        for left, right in world.seed.get('disjoint', ()):
            if left not in by_name or right not in by_name:
                continue
            a, b = by_name[left], by_name[right]
            dependencies = tuple(dict.fromkeys((*positive.get(a, ()), *positive.get(b, ()))))
            conflicts.append({'left': encode(a), 'right': encode(b),
                              'basis': 'disjoint_categories', 'evidence': list(dependencies)})
        for kind, trace in negative.get(ref, ()):
            if kind not in known:
                continue
            dependencies = tuple(dict.fromkeys((*positive.get(kind, ()), trace)))
            conflicts.append({'left': encode(kind), 'right': encode(kind),
                              'basis': 'signed_classification', 'evidence': list(dependencies)})
        if not conflicts:
            continue
        candidates = []
        branches = []
        for parent, dependencies in graph.get(ref, ()):
            deps = _dependencies(dependencies)
            branches.append({parent, *ancestors(parent)})
            candidates.append({'meaning': encode(atom('isa', subject=ref, kind=parent)),
                               'kind': encode(parent), 'polarity': 'positive', 'evidence': list(deps),
                               'source_text': [world.traces[tr].text for tr in deps
                                               if tr in world.traces]})
        for parent, trace in negative.get(ref, ()):
            candidates.append({'meaning': encode(Form('not', (atom('isa', subject=ref, kind=parent),))),
                               'kind': encode(parent), 'polarity': 'negative', 'evidence': [trace],
                               'source_text': [world.traces[trace].text]})
        common = set.intersection(*branches) if branches else set()
        disputed = {row['left']['name'] for row in conflicts} | {row['right']['name'] for row in conflicts}
        common = {kind for kind in common
                  if not ({kind.name, *(p.name for p in ancestors(kind))} & disputed)}
        evidence = tuple(dict.fromkeys(tr for row in conflicts for tr in row['evidence']))
        ambiguous = any(row['basis'] == 'disjoint_categories' for row in conflicts)
        result[ref] = {'reference': encode(ref), 'state': 'unresolved' if ambiguous else 'conflicted',
                       'reason': ('identity_or_classification_conflict' if ambiguous
                                  else 'signed_classification_dispute'),
                       'classification_candidates': candidates,
                       'incompatibilities': conflicts, 'evidence': list(evidence),
                       'common_types': [encode(kind) for kind in sorted(common, key=lambda r: r.name)],
                       'question': (('Does “' + ref.name + '” refer to different concepts here, '
                                     'or should one of these descriptions be corrected?') if ambiguous else
                                    ('Which of the conflicting descriptions of “' + ref.name + '” should be corrected?'))}
    return result


def issues_for(world, node, at=None):
    issues = identity_issues(world, at)
    return [issues[ref] for ref in sorted(set(references(node)), key=lambda r: (r.sort, r.name))
            if ref in issues]


def guard_projection(world, rows, at=None, *, graph=None):
    """Keep uncertain descriptions as reported candidates, preserving siblings.

    Shared ancestors remain available when every retained classification
    branch supplies them. Every other proposition involving the unresolved
    handle stays source-owned and cannot become a cross-sense rule premise.
    The independent unambiguous rows emitted by the projection stay untouched.
    """
    # An explicit P / not-P disagreement already has signed proof semantics.
    # Preserve that conflict. A possible merged sense concerns independently
    # positive descriptions from genuinely incompatible category branches.
    issues = {ref: issue for ref, issue in identity_issues(world, at, graph=graph).items()
              if issue['reason'] == 'identity_or_classification_conflict'}
    if not issues:
        yield from rows
        return
    for row in rows:
        node, dependencies, rule = row[:3]
        involved = set(references(node)) & issues.keys()
        if not involved:
            yield row
            continue
        if isinstance(node, Atom) and node.predicate == 'isa':
            roles = dict(node.roles)
            subject, parent = roles.get('subject'), roles.get('kind')
            if involved == {subject} and encode(parent) in issues[subject]['common_types']:
                yield row
                continue
        # Existing reported scopes already prevent extraction; do not produce
        # indefinitely nested reports during composition or replay.
        candidate = node if isinstance(node, Form) and node.op == 'reported' else Form('reported', (node,))
        dependencies = tuple(dict.fromkeys((*dependencies,
            *(tr for ref in sorted(involved, key=lambda r: r.name) for tr in issues[ref]['evidence']))))
        guarded = (candidate, dependencies, 'unresolved_identity_candidate')
        yield (*guarded, row[3]) if len(row) == 4 else guarded
