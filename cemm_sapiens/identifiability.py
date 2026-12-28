"""Role-signature identifiability for cross-situational correspondence.

Ultra identifiability argument: if every role's observed filler set is
distinct across independent episodes, a one-to-one role correspondence
is unique. When abundant episodes still leave two roles with identical
filler sets, no permutation inference can distinguish them from those
signatures alone, so promotion must wait for discriminating evidence.
"""


def role_signatures(episodes):
    eps = [dict(ep) for ep in episodes]
    if not eps:
        return {}
    roles = set(eps[0])
    for ep in eps[1:]:
        roles &= set(ep)
    return {r: frozenset(ep[r] for ep in eps) for r in sorted(roles)}


def role_signatures_identifiable(episodes, min_episodes=4):
    eps = list(episodes)
    if len(eps) < int(min_episodes):
        return False
    sigs = role_signatures(eps)
    if not sigs:
        return False
    values = list(sigs.values())
    return all(values) and len(set(values)) == len(values)
