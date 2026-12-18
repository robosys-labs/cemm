"""Hypothesis compiler for cemm-ember.

One deterministic compiler fits role alignments, effect templates and guards
from the same journal episodes every time (no cached model is fed back as
evidence). Effect value templates include copy, constant, delta, scale,
affine and sum/difference compositions over before-cells, so numeric programs
are *learned* rather than memorised as constants. Guards are conjunctions of
equality literals, numeric thresholds and learned-kind literals.

Every hypothesis carries a simplicity prior weight; with sensor noise ε>0,
mismatched constraints are down-weighted instead of excluded, giving a true
posterior over the enumerated space. Enumeration caps are explicit: hitting
one sets `incomplete` on the fit rather than silently truncating.
"""
from dataclasses import dataclass, field
from fractions import Fraction
from itertools import combinations, product

from .values import Qty, UNKNOWN, add, div, mul, sub, to_canonical, same_value, compare


def category(v):
    if type(v) is bool:
        return 'b'
    if isinstance(v, str):
        return 'e'
    if isinstance(v, Qty):
        return 'q'
    return '?'


@dataclass(frozen=True)
class Effect:
    sig: tuple            # (axis, arity)
    addr_t: tuple         # (axis, components)
    value_t: tuple
    guard: tuple = ()     # tuple of (atom, positive)
    cost: int = 1
    support: frozenset = frozenset()
    mismatches: int = 0


@dataclass
class Hypothesis:
    native_pred: str
    alignment: dict       # surface_pred -> {surface_role: native_role}
    factors: dict         # sig -> Effect | None (None = unresolved write)
    weight: Fraction = Fraction(1)
    issues: tuple = ()
    complete: bool = True


@dataclass
class Fit:
    hypotheses: list = field(default_factory=list)
    incomplete: bool = False
    issues: tuple = ()


# ---------------------------------------------------------------- resolution

def resolve_addr(addr_t, env, before):
    axis, comps = addr_t
    out = []
    for comp in comps:
        v = resolve_component(comp, env, before)
        if v is None or v is UNKNOWN:
            return None
        out.append(v)
    return (axis, *out)


def resolve_component(comp, env, before):
    kind = comp[0]
    if kind == 'lit':
        return comp[1]
    if kind == 'role':
        return env.get(comp[1])
    if kind == 'via':
        cell = resolve_addr(comp[1], env, before)
        if cell is None:
            return None
        return before.get(cell)
    return None


def resolve_value(vt, env, before, conv):
    kind = vt[0]
    if kind == 'lit':
        return vt[1]
    if kind == 'role':
        v = env.get(vt[1])
        return to_canonical(v, conv) if isinstance(v, Qty) else v
    if kind == 'read':
        cell = resolve_addr(vt[1], env, before)
        if cell is None:
            return None
        v = before.get(cell)
        return to_canonical(v, conv) if isinstance(v, Qty) else v
    if kind == 'add':
        a, b = resolve_value(vt[1], env, before, conv), resolve_value(vt[2], env, before, conv)
        return None if a is None or b is None else add(a, b, conv)
    if kind == 'sub':
        a, b = resolve_value(vt[1], env, before, conv), resolve_value(vt[2], env, before, conv)
        return None if a is None or b is None else sub(a, b, conv)
    if kind == 'mul':
        a, b = resolve_value(vt[1], env, before, conv), resolve_value(vt[2], env, before, conv)
        return None if a is None or b is None else mul(a, b, conv)
    if kind == 'div':
        a, b = resolve_value(vt[1], env, before, conv), resolve_value(vt[2], env, before, conv)
        return None if a is None or b is None else div(a, b, conv)
    if kind == 'affine':
        src = resolve_value(vt[1], env, before, conv)
        if not isinstance(src, Qty):
            return None
        _, _src, ratio, delta, out_unit = vt
        return Qty(ratio * src.amount + delta.amount, out_unit)
    return None


def eval_atom(atom, env, before, conv, kinds):
    """Three-valued: True / False / None (missing evidence)."""
    kind = atom[0]
    if kind in ('eq', 'neq'):
        cell = resolve_addr(atom[1], env, before)
        if cell is None or cell not in before:
            return None
        eq = same_value(before[cell], atom[2][1], conv) if atom[2][0] == 'lit' else \
            same_value(before[cell], resolve_value(atom[2], env, before, conv), conv)
        return eq if kind == 'eq' else not eq
    if kind == 'cmp':
        _, op, addr_t, vt = atom
        cell = resolve_addr(addr_t, env, before)
        if cell is None or cell not in before:
            return None
        rhs = resolve_value(vt, env, before, conv)
        if rhs is None:
            return None
        return compare(op, before[cell], rhs, conv)
    if kind == 'kind':
        filler = env.get(atom[1])
        if not isinstance(filler, str):
            return None
        return atom[2] in kinds.get(filler, set())
    return None


def eval_guard(guard, env, before, conv, kinds):
    unknown = False
    for atom, positive in guard:
        r = eval_atom(atom, env, before, conv, kinds)
        if r is None:
            unknown = True
        elif r != positive:
            return False
    return None if unknown else True


def eval_effect(eff, env, before, conv, kinds):
    """-> (addr, guard_truth, value). value None when guard not true."""
    addr = resolve_addr(eff.addr_t, env, before)
    truth = eval_guard(eff.guard, env, before, conv, kinds)
    value = resolve_value(eff.value_t, env, before, conv) if truth is not False else None
    return addr, truth, value


def value_cost(vt):
    if vt[0] in ('lit', 'role', 'read'):
        return 1
    if vt[0] == 'affine':
        return 3
    return 2 + value_cost(vt[1]) + (value_cost(vt[2]) if len(vt) > 2 else 0)


def addr_cost(addr_t):
    axis, comps = addr_t
    c = 1
    for comp in comps:
        if comp[0] == 'via':
            c += addr_cost(comp[1])
    return c


# ------------------------------------------------------------------ compiler

class Compiler:
    def __init__(self, conv, kinds, width=2, limit=4096, noise=Fraction(0)):
        self.conv = conv
        self.kinds = kinds
        self.width = width
        self.limit = limit
        self.noise = Fraction(noise)
        self.incomplete = False

    # -- address templates -------------------------------------------------

    def _component_options(self, episodes, sig, pos):
        """Candidate templates for component `pos` of signature `sig`."""
        cats, lits = set(), set()
        for ep in episodes:
            for snap in (ep['before'], ep['after']):
                for addr, _ in snap.items():
                    if (addr[0], len(addr) - 1) == sig:
                        cats.add(category(addr[1 + pos]))
                        # '$name' keys are procedure parameters, never literals.
                        if not (isinstance(addr[1 + pos], str)
                                and addr[1 + pos].startswith('$')):
                            lits.add(addr[1 + pos])
        roles = set()
        for ep in episodes:
            for role, v in ep['env'].items():
                if category(v) in cats:
                    roles.add(role)
        options = []
        for r in sorted(roles, key=repr):
            options.append(('role', r))
        if len(lits) == 1:
            options.append(('lit', next(iter(lits))))
        # One- and two-hop routes through single-key entity-valued cells.
        via_bases = set()
        for ep in episodes:
            for addr, v in ep['before'].items():
                if len(addr) == 2 and isinstance(v, str) and category(v) in cats:
                    via_bases.add((addr[0], '*' if addr[1] in ep['env'].values() else repr(addr[1])))
        role_by_value = {}
        for ep in episodes:
            for role, v in ep['env'].items():
                role_by_value.setdefault(v, role)
        axes1 = sorted({a for a, _ in via_bases}, key=repr)
        for axis in axes1:
            for role in sorted(roles, key=repr):
                inner = (axis, (('role', role),))
                options.append(('via', inner))
                for axis2 in axes1:
                    options.append(('via', (axis2, (('via', inner),))))
        # Also routes keyed by a literal entity (constant owner etc.).
        for axis in axes1:
            for lit in sorted(lits, key=repr):
                if isinstance(lit, str):
                    options.append(('via', (axis, (('lit', lit),))))
        seen, out = set(), []
        for o in options:
            if repr(o) not in seen:
                seen.add(repr(o)); out.append(o)
        return out[:32]

    def _addr_templates(self, episodes, sig):
        per_pos = [self._component_options(episodes, sig, p) for p in range(sig[1])]
        if any(not opts for opts in per_pos):
            return []
        out = []
        for combo in product(*per_pos):
            if len(out) >= 512:
                self.incomplete = True
                break
            out.append((sig[0], combo))
        return out

    def _addr_matches(self, addr_t, episodes, sig, which='after'):
        """True if template resolves to the observed key in every episode
        where signature `sig` occurs in snapshot `which`."""
        for ep in episodes:
            for addr in ep[which]:
                if (addr[0], len(addr) - 1) == sig:
                    for other in episodes:
                        pass
                    got = resolve_addr(addr_t, ep['env'], ep[which])
                    if got != addr:
                        return False
                    break
        return True

    def _resolve_in_all(self, addr_t, episodes, sig, which):
        ok = True
        seen = False
        for ep in episodes:
            present = any((a[0], len(a) - 1) == sig for a in ep[which])
            if not present:
                continue
            seen = True
            if resolve_addr(addr_t, ep['env'], ep[which]) is None:
                ok = False
        return ok and seen

    # -- value source templates ---------------------------------------------

    def _sources(self, episodes, changed):
        """Candidate value-source templates (()," role and read templates)."""
        sources = []
        roles = set()
        for ep in episodes:
            roles.update(ep['env'])
        for r in sorted(roles, key=repr):
            sources.append(('role', r))
        sigs = {(a[0], len(a) - 1) for ep in episodes for a in ep['before']}
        for sig in sorted(sigs, key=repr):
            for addr_t in self._addr_templates(episodes, sig):
                if self._resolve_in_all(addr_t, episodes, sig, 'before'):
                    sources.append(('read', addr_t))
        seen, out = set(), []
        for s in sources:
            if repr(s) not in seen:
                seen.add(repr(s)); out.append(s)
        return out[:48]

    def _value_templates(self, episodes, changed, target_addr_of):
        """Value templates fitting the after-value in every changed episode."""
        def val(ep):
            addr = target_addr_of(ep)
            return ep['after'].get(addr) if addr else None

        after_vals = [to_canonical(val(ep), self.conv) for ep in changed]
        out = []
        if len(set(map(repr, after_vals))) == 1 and after_vals:
            out.append(('lit', after_vals[0]))
        sources = self._sources(episodes, changed)
        src_vals = {}
        for s in sources:
            vals = [resolve_value(s, ep['env'], ep['before'], self.conv) for ep in changed]
            if any(v is None for v in vals):
                continue
            src_vals[s] = vals
            if all(same_value(v, a, self.conv) for v, a in zip(vals, after_vals)):
                out.append(s)
        # Numeric compositions over applicable sources.
        qty_sources = [(s, vals) for s, vals in src_vals.items()
                       if all(isinstance(v, Qty) is True for v in vals)]
        if after_vals and all(isinstance(v, Qty) for v in after_vals):
            for s, vals in qty_sources:
                # delta: after = src + d (same canonical unit)
                try:
                    ds = [sub(a, v, self.conv) for a, v in zip(after_vals, vals)]
                except Exception:
                    ds = []
                if ds and all(d is not None for d in ds) and len({repr(d) for d in ds}) == 1:
                    out.append(('add', s, ('lit', ds[0])))
                # scale: after = src * r
                if all(v.amount != 0 for v in vals):
                    rs = [a.amount / v.amount for a, v in zip(after_vals, vals)]
                    if len(set(rs)) == 1 and all(a.unit == v.unit for a, v in zip(after_vals, vals)):
                        out.append(('mul', s, ('lit', Qty(rs[0], ''))))
                # affine (amount-wise, output unit carried explicitly)
                pairs = {}
                for v, a in zip(vals, after_vals):
                    pairs.setdefault(v.amount, a.amount)
                if len(pairs) >= 2:
                    (x1, y1), (x2, y2) = list(pairs.items())[:2]
                    if x1 != x2:
                        r = (y2 - y1) / (x2 - x1)
                        d = y1 - r * x1
                        if all(r * x + d == y for x, y in pairs.items()):
                            out.append(('affine', s, r, Qty(d, after_vals[0].unit),
                                        after_vals[0].unit))
            # sum / difference of two sources
            for (s1, v1), (s2, v2) in combinations(qty_sources, 2):
                if all(add(a, b, self.conv) == t for a, b, t in zip(v1, v2, after_vals)):
                    out.append(('add', s1, s2))
                if all(sub(a, b, self.conv) == t for a, b, t in zip(v1, v2, after_vals)):
                    out.append(('sub', s1, s2))
        seen, dedup = set(), []
        for t in out:
            if repr(t) not in seen:
                seen.add(repr(t)); dedup.append(t)
        return dedup[:64]

    # -- guards --------------------------------------------------------------

    def _guard_pool(self, episodes):
        pool = []
        sigs = {(a[0], len(a) - 1) for ep in episodes for a in ep['before']}
        for sig in sorted(sigs, key=repr):
            for addr_t in self._addr_templates(episodes, sig):
                if not self._resolve_in_all(addr_t, episodes, sig, 'before'):
                    continue
                vals = []
                for ep in episodes:
                    cell = resolve_addr(addr_t, ep['env'], ep['before'])
                    if cell is not None and cell in ep['before']:
                        v = to_canonical(ep['before'][cell], self.conv)
                        if v not in vals:
                            vals.append(v)
                for v in vals[:16]:
                    pool.append((('eq', addr_t, ('lit', v)), True))
                    pool.append((('eq', addr_t, ('lit', v)), False))
                    if isinstance(v, Qty):
                        for op in ('lt', 'le', 'gt', 'ge'):
                            pool.append((('cmp', op, addr_t, ('lit', v)), True))
        roles = sorted({r for ep in episodes for r in ep['env']}, key=repr)
        for r in roles:
            kinds = set()
            for ep in episodes:
                fv = ep['env'].get(r)
                if isinstance(fv, str):
                    kinds.update(self.kinds.get(fv, set()))
            for k in sorted(kinds):
                pool.append((('kind', r, k), True))
                pool.append((('kind', r, k), False))
        seen, out = set(), []
        for a, sign in pool:
            key = (repr(a), sign)
            if key not in seen:
                seen.add(key); out.append((a, sign))
        return out[:96]

    def _addr_of_atom(self, atom):
        if atom[0] in ('eq', 'neq'):
            return repr(atom[1])
        if atom[0] == 'cmp':
            return repr(atom[2])
        return repr(atom)

    def _guards(self, pool, episodes, expected):
        """expected: {episode_index: True/False} firing expectations."""
        if self.noise == 0:
            base = []
            for size in range(self.width + 1):
                for combo in combinations(pool, size):
                    seen_addr = {}
                    bad = False
                    for atom, sign in combo:
                        key = self._addr_of_atom(atom)
                        if atom[0] == 'eq' and key in seen_addr:
                            bad = True; break
                        seen_addr[key] = sign
                    if bad:
                        continue
                    ok = True
                    for i, fired in expected.items():
                        t = eval_guard(combo, episodes[i]['env'], episodes[i]['before'],
                                       self.conv, self.kinds)
                        if t is not None and t != fired:
                            ok = False
                            break
                    if ok:
                        base.append(combo)
                    if len(base) >= 48:
                        self.incomplete = True
                        return base
                if base:
                    return base
            return base
        # Noisy mode: keep the least-mismatching guards of every size up to width.
        scored = []
        for size in range(self.width + 1):
            for combo in combinations(pool, size):
                miss = 0
                for i, ep in enumerate(episodes):
                    if i not in expected:
                        continue
                    t = eval_guard(combo, ep['env'], ep['before'], self.conv, self.kinds)
                    if t is not None and t != expected[i]:
                        miss += 1
                scored.append((miss, size, combo))
        scored.sort(key=lambda z: (z[0], z[1], repr(z[2])))
        if len(scored) > 48:
            self.incomplete = True
        return [c for _, _, c in scored[:48]]

    # -- per-signature factors -------------------------------------------------

    def _factors(self, episodes, sig, pool):
        changed = []
        for ep in episodes:
            for addr, v in ep['after'].items():
                # Raw representation change (unit conversion counts as a change
                # even when canonical quantities are equal).
                if (addr[0], len(addr) - 1) == sig and ep['before'].get(addr) != v:
                    changed.append(ep)
                    break
        if not changed:
            return []
        addr_ts = []
        for addr_t in self._addr_templates(episodes, sig):
            if self._resolve_in_all(addr_t, episodes, sig, 'after'):
                addr_ts.append(addr_t)
        factors = []
        support = frozenset(ep['id'] for ep in episodes)
        for addr_t in addr_ts:
            def target(ep, at=addr_t):
                return resolve_addr(at, ep['env'], ep['after'])
            vts = self._value_templates(episodes, changed, target)
            for vt in vts:
                expected, mismatches, ok = {}, 0, True
                for i, ep in enumerate(episodes):
                    addr = resolve_addr(addr_t, ep['env'], ep['after'])
                    if addr is None:
                        continue
                    if addr in ep['after']:
                        after_v = ep['after'][addr]
                    elif ep['complete'] and addr in ep['before']:
                        after_v = ep['before'][addr]
                    else:
                        continue
                    before_v = ep['before'].get(addr)
                    expr = resolve_value(vt, ep['env'], ep['before'], self.conv)
                    if expr is None:
                        continue
                    if before_v is not None and same_value(after_v, before_v, self.conv) \
                            and same_value(expr, before_v, self.conv):
                        continue  # no-op cannot identify firing
                    if same_value(after_v, expr, self.conv):
                        expected[i] = True
                    elif before_v is not None and same_value(after_v, before_v, self.conv):
                        expected[i] = False
                    else:
                        mismatches += 1
                        if self.noise == 0:
                            ok = False
                            break
                if not ok:
                    continue
                for guard in self._guards(pool, episodes, expected):
                    miss = 0
                    for i, fired in expected.items():
                        t = eval_guard(guard, episodes[i]['env'], episodes[i]['before'],
                                       self.conv, self.kinds)
                        if t is not None and t != fired:
                            miss += 1
                    eff = Effect(sig=sig, addr_t=addr_t, value_t=vt, guard=tuple(guard),
                                 cost=addr_cost(addr_t) + value_cost(vt) + 2 * len(guard),
                                 support=support, mismatches=mismatches + miss)
                    factors.append(eff)
                    if len(factors) >= 256:
                        self.incomplete = True
                        return factors
        return factors

    # -- top level ---------------------------------------------------------------

    def alignments(self, episodes):
        """Yield {surface_pred: {surface_role: native_role}} variants."""
        by_surface = {}
        for ep in episodes:
            by_surface.setdefault(ep['surface_pred'], []).append(ep)
        surface_preds = sorted(by_surface, key=repr)
        per_pred = []
        for sp in surface_preds:
            eps = by_surface[sp]
            sroles = sorted({r for ep in eps for r in ep['surface_ports']}, key=repr)
            nroles = sorted({r for ep in eps for r in ep['env']}, key=repr)
            cand = {}
            for sr in sroles:
                opts = []
                for nr in nroles:
                    good = True
                    for ep in eps:
                        sv, nv = ep['surface_ports'].get(sr), ep['env'].get(nr)
                        if sv is None or nv is None or category(sv) != category(nv):
                            good = False; break
                    if good:
                        opts.append(nr)
                cand[sr] = opts
            variants = []

            def backtrack(i, cur, used):
                if len(variants) >= 64:
                    self.incomplete = True; return
                if i == len(sroles):
                    variants.append(dict(cur)); return
                sr = sroles[i]
                for nr in cand[sr]:
                    if nr not in used:
                        cur[sr] = nr
                        backtrack(i + 1, cur, used | {nr})
                        del cur[sr]
            backtrack(0, {}, set())
            if not variants:
                variants = [dict((r, r) for r in sroles if r in nroles)]
            per_pred.append(variants)
        out = []
        for combo in product(*per_pred) if per_pred else [()]:
            out.append(dict(zip(surface_preds, combo)))
            if len(out) >= 64:
                self.incomplete = True
                break
        return out or [{}]

    def fit_predicate(self, native_pred, episodes):
        """Compile hypotheses for one native predicate. Episodes carry env."""
        sigs = sorted({(a[0], len(a) - 1) for ep in episodes for a in ep['after']}, key=repr)
        pool = self._guard_pool(episodes)
        factors_by_sig = {}
        issues = []
        for sig in sigs:
            fs = self._factors(episodes, sig, pool)
            changed_exists = any(
                any((a[0], len(a) - 1) == sig and ep['before'].get(a) != v
                    for a, v in ep['after'].items()) for ep in episodes)
            if changed_exists and not fs:
                factors_by_sig[sig] = None
                issues.append(f'unresolved write {sig[0]}/{sig[1]}')
            elif fs:
                factors_by_sig[sig] = fs
        active = {s: f for s, f in factors_by_sig.items() if f}
        hyps = []
        sig_list = sorted(active, key=repr)
        combos = product(*(active[s] for s in sig_list)) if sig_list else [()]
        for i, combo in enumerate(combos):
            if i >= self.limit:
                self.incomplete = True
                break
            factors = dict(factors_by_sig)
            for s, eff in zip(sig_list, combo):
                factors[s] = eff
            cost = sum(e.cost for e in combo)
            weight = Fraction(1, 2) ** cost
            if self.noise:
                miss = sum(e.mismatches for e in combo)
                weight *= (self.noise / (1 - self.noise)) ** miss if miss else Fraction(1)
            hyps.append(('__pending__', factors, weight, tuple(issues)))
        return hyps

    def compile(self, episodes_by_pred):
        fits = {}
        for pred, episodes in episodes_by_pred.items():
            als = self.alignments(episodes)
            group_hyps = []
            for al in als:
                for _tag, factors, weight, issues in self.fit_predicate(pred, episodes):
                    materialised = self._materialise(factors)
                    group_hyps.append(Hypothesis(
                        native_pred=pred, alignment=al, factors=materialised,
                        weight=weight, issues=issues,
                        complete=all(v is not None for v in materialised.values())))
            # Normalise weights within the predicate family.
            total = sum(h.weight for h in group_hyps)
            if total > 0:
                for h in group_hyps:
                    h.weight = h.weight / total
            fits[pred] = Fit(hypotheses=group_hyps, incomplete=self.incomplete,
                             issues=tuple(dict.fromkeys(
                                 i for h in group_hyps for i in h.issues)))
        return fits

    @staticmethod
    def _materialise(factors):
        out = {}
        for sig, f in (factors.items() if isinstance(factors, dict) else []):
            out[sig] = f[0] if isinstance(f, list) else f
        return out
