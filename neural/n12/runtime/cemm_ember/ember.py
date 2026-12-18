"""CEMM-Ember facade.

One durable JSON journal (episodes, classifications, teachings, traces,
withdrawals) is the only evidence store. Fitting recompiles hypotheses from
the active journal on demand through `compiler.Compiler`; the reused
`cemm.Nucleus` ledger mirrors episodes as auditable claims but is never a
second truth source. Simulated outcomes (experiment design, posterior
sampling, cross-validation folds) are computed views — they can never enter
the journal; only `teach_*`/`observe_surface` with a source can.
"""
import math
import random
from collections import defaultdict
from dataclasses import dataclass, field
from fractions import Fraction
from itertools import product

from cemm import Nucleus
from .compiler import Compiler, resolve_addr, resolve_value, eval_guard, eval_effect
from .surface import SurfaceLearner
from .values import (Qty, UNKNOWN, normalize, to_canonical, compare, same_value,
                     encode_value, decode_value, encode_snapshot, decode_snapshot)


@dataclass
class Prediction:
    distribution: dict = field(default_factory=dict)   # addr -> {value|UNKNOWN: Fraction}
    statuses: dict = field(default_factory=dict)       # addr -> supported|ambiguous|open
    assumptions: tuple = ()
    hypotheses: int = 0
    incomplete: bool = False
    issues: tuple = ()


@dataclass
class ExecuteResult:
    status: str = 'unresolved'          # 'executed' | 'unresolved'
    snapshot: dict = None
    issues: tuple = ()
    hypothesis: object = None
    iterations: int = 0


@dataclass
class ExperimentChoice:
    label: object = None
    expected_gain: float = 0.0
    outcome_table: dict = field(default_factory=dict)
    goal_distribution: Prediction = None


def _norm_addr(addr):
    if not isinstance(addr, (tuple, list)) or not addr or not isinstance(addr[0], str):
        raise ValueError(f'address must be (axis, *keys), got {addr!r}')
    return (addr[0],) + tuple(normalize(k) for k in addr[1:])


def _norm_snapshot(snap):
    return {_norm_addr(a): normalize(v) for a, v in dict(snap).items()}


def _norm_ports(ports):
    return {str(r): normalize(v) for r, v in dict(ports).items()}


def _sig(addr):
    return (addr[0], len(addr) - 1)


def _sub_params(obj, params):
    if isinstance(obj, str) and obj.startswith('$') and obj[1:] in params:
        return params[obj[1:]]
    if isinstance(obj, tuple):
        return tuple(_sub_params(x, params) for x in obj)
    if isinstance(obj, dict):
        return {k: _sub_params(v, params) for k, v in obj.items()}
    return obj


def _entropy(weights):
    return -sum(float(w) * math.log2(float(w)) for w in weights if w > 0)


class Ember:
    def __init__(self, events=(), *, width=2, limit=4096, noise=0):
        self.width = width
        self.limit = limit
        self.noise = Fraction(noise) if not isinstance(noise, Fraction) else noise
        self._events = []
        self._withdrawn = set()
        self._version = 0
        self._fit_cache = {}
        self.kernel = Nucleus()
        self._kernel_entities = {}
        self._audit = {}
        self.audit_issues = []
        self.surface = SurfaceLearner()
        self._entity_labels = set()
        for ev in events:
            self._events.append(dict(ev))
            self._apply(self._events[-1], record=False)
        self._version += 1

    # ------------------------------------------------------------ journal

    @property
    def events(self):
        return list(self._events)

    @property
    def unknown_surfaces(self):
        return list(self.surface.unknown)

    def _append(self, ev):
        self._events.append(ev)
        self._apply(ev, record=True)
        self._version += 1
        self._fit_cache.clear()
        return len(self._events)

    def _apply(self, ev, record):
        kind = ev.get('kind')
        if kind == 'withdraw':
            self._withdrawn.add(int(ev['target']))
            if record:
                self._mirror_withdraw(int(ev['target']), ev.get('source', ''))
            return
        if kind == 'surface':
            if not record:  # live teach_surface() already registered it
                try:
                    self.surface.teach(ev['utterance'], ev['pred'], dict(ev['roles']), ev['source'])
                except Exception as exc:  # replay of a merged template
                    self.audit_issues.append(f'surface replay: {exc}')
            self._entity_labels.update(ev['roles'].values())
            self.surface.entity_labels.update(ev['roles'].values())
            return
        if kind == 'episode':
            ports = {r: decode_value(v) for r, v in ev['surface_ports'].items()}
            for v in ports.values():
                if isinstance(v, str):
                    self._entity_labels.add(v); self.surface.entity_labels.add(v)
            snap = decode_snapshot(ev['before']) | decode_snapshot(ev['after'])
            for a in snap:
                for k in a[1:]:
                    if isinstance(k, str):
                        self._entity_labels.add(k); self.surface.entity_labels.add(k)
            if record or True:
                idx = len(self._events) + (0 if record else 0)
                self._mirror_episode(ev, idx)
            return
        if kind == 'classify':
            self._entity_labels.add(ev['entity']); self.surface.entity_labels.add(ev['entity'])

    def _active(self):
        return [(i + 1, ev) for i, ev in enumerate(self._events)
                if (i + 1) not in self._withdrawn and ev.get('kind') != 'withdraw']

    def withdraw(self, event_id, source):
        if not (1 <= event_id <= len(self._events)):
            raise ValueError('unknown event')
        ev = self._events[event_id - 1]
        if ev.get('source') != source:
            raise ValueError('wrong source for withdrawal')
        if event_id in self._withdrawn:
            raise ValueError('already withdrawn')
        return self._append({'kind': 'withdraw', 'target': event_id, 'source': source})

    # ------------------------------------------------------- kernel mirror

    def _k_entity(self, label):
        if label not in self._kernel_entities:
            self._kernel_entities[label] = self.kernel.entity(label)
        return self._kernel_entities[label]

    def _k_value(self, v):
        k = self.kernel
        if type(v) is bool:
            return k.v(v)
        if isinstance(v, str):
            return self._k_entity(v)
        if isinstance(v, Qty):
            return k.v(('qty', str(v.amount), v.unit))
        return k.v(normalize(v).amount) if isinstance(normalize(v), Qty) else k.v(v)

    def _mirror_episode(self, ev, recorded):
        try:
            k = self.kernel
            sport = {r: decode_value(v) for r, v in ev['surface_ports'].items()}
            nport = {r: decode_value(v) for r, v in (ev.get('native_ports') or ev['surface_ports']).items()}
            form = k.shape(ev.get('surface_pred', ev['pred']),
                           {r: self._k_value(v) for r, v in sport.items()})
            meaning = k.shape(ev['pred'], {r: self._k_value(v) for r, v in nport.items()})

            def snap(rows):
                out = {}
                for a, v in decode_snapshot(rows).items():
                    out[k.address(a[0], *[self._k_value(x) for x in a[1:]])] = self._k_value(v)
                return out

            claim = k.teach(form, meaning, snap(ev['before']), snap(ev['after']),
                            complete=bool(ev.get('complete')), recorded=int(recorded),
                            issuer=self._k_entity(ev['source']))
            self._audit[int(recorded)] = claim
        except Exception as exc:
            self.audit_issues.append(f'audit mirror: {exc}')

    def _mirror_withdraw(self, target, source):
        claim = self._audit.get(target)
        if claim is not None:
            try:
                self.kernel.withdraw(claim, len(self._events) + 1000,
                                     issuer=self._k_entity(source))
            except Exception as exc:
                self.audit_issues.append(f'audit withdraw: {exc}')

    # ----------------------------------------------------------- teachings

    def teach_episode(self, pred, ports, before, after, source, *, complete=False,
                      native_pred=None, native_ports=None, scope='actual', sign=1):
        if not isinstance(source, str) or not source.strip():
            raise ValueError('a source is required')
        sport = _norm_ports(ports)
        nport = _norm_ports(native_ports) if native_ports is not None else dict(sport)
        ev = {
            'kind': 'episode', 'pred': native_pred or pred,
            'surface_pred': pred,
            'surface_ports': {r: encode_value(v) for r, v in sport.items()},
            'native_ports': {r: encode_value(v) for r, v in nport.items()},
            'before': encode_snapshot(_norm_snapshot(before)),
            'after': encode_snapshot(_norm_snapshot(after)),
            'complete': bool(complete), 'scope': scope, 'sign': int(sign),
            'source': source,
        }
        return self._append(ev)

    def classify(self, entity, kind, source):
        return self._append({'kind': 'classify', 'entity': str(entity),
                             'kind_label': str(kind), 'source': source})

    def kind_is_a(self, child, parent, source):
        return self._append({'kind': 'kind_is_a', 'child': str(child),
                             'parent': str(parent), 'source': source})

    def teach_unit(self, alias, canonical, scale, source):
        return self._append({'kind': 'unit', 'alias': str(alias), 'canonical': str(canonical),
                             'scale': str(Fraction(scale)), 'source': source})

    def teach_surface(self, utterance, pred, roles, source):
        self.surface.teach(utterance, pred, dict(roles), source)
        return self._append({'kind': 'surface', 'utterance': utterance, 'pred': pred,
                             'roles': dict(roles), 'source': source})

    def parse_surface(self, text):
        result = self.surface.parse(text)
        result.mentions = sorted(set(result.mentions) | (set(self.surface.mentions_in(text)) & self._entity_labels))
        return result

    def observe_surface(self, text, before, after, source):
        r = self.parse_surface(text)
        if r.status != 'parsed':
            raise ValueError(f'cannot observe unparsed surface ({r.status}): {text!r}')
        pred, ports = r.forms[0]
        return self.teach_episode(pred, ports, before, after, source)

    # ------------------------------------------------------------- context

    def _conversions(self):
        return {ev['alias']: (ev['canonical'], Fraction(ev['scale']))
                for _, ev in self._active() if ev['kind'] == 'unit'}

    def _kind_map(self):
        parents = defaultdict(set)
        direct = defaultdict(set)
        for _, ev in self._active():
            if ev['kind'] == 'kind_is_a':
                parents[ev['child']].add(ev['parent'])
            elif ev['kind'] == 'classify':
                direct[ev['entity']].add(ev['kind_label'])

        def closure(kinds):
            out, stack = set(kinds), list(kinds)
            while stack:
                x = stack.pop()
                for p in parents.get(x, ()):
                    if p not in out:
                        out.add(p); stack.append(p)
            return out

        return {ent: closure(ks) for ent, ks in direct.items()}

    def _episodes(self, scope):
        eps = []
        for idx, ev in self._active():
            if ev['kind'] != 'episode' or ev.get('scope', 'actual') != scope:
                continue
            if int(ev.get('sign', 1)) <= 0:
                continue
            eps.append({
                'id': idx, 'pred': ev['pred'], 'surface_pred': ev.get('surface_pred', ev['pred']),
                'surface_ports': {r: decode_value(v) for r, v in ev['surface_ports'].items()},
                'env': {r: decode_value(v) for r, v in ev['native_ports'].items()},
                'before': decode_snapshot(ev['before']),
                'after': decode_snapshot(ev['after']),
                'complete': bool(ev.get('complete')),
            })
        return eps

    def _fit(self, scope='actual'):
        key = (self._version, scope)
        if key in self._fit_cache:
            return self._fit_cache[key]
        by_pred = defaultdict(list)
        for ep in self._episodes(scope):
            by_pred[ep['pred']].append(ep)
        conv, kinds = self._conversions(), self._kind_map()
        compiler = Compiler(conv, kinds, width=self.width, limit=self.limit, noise=self.noise)
        fits = compiler.compile(dict(by_pred))
        retained = {}
        for pred, eps in by_pred.items():
            rs = set()
            for ep in eps:
                if ep['complete']:
                    for a, v in ep['after'].items():
                        if a in ep['before'] and same_value(v, ep['before'][a], conv):
                            rs.add(_sig(a))
            retained[pred] = rs
        out = (fits, retained, conv, kinds)
        self._fit_cache[key] = out
        return out

    def _hypotheses_for(self, pred, ports, scope):
        fits, retained, conv, kinds = self._fit(scope)
        found = []
        for native_pred, fit in fits.items():
            for hyp in fit.hypotheses:
                env = None
                if pred == native_pred:
                    al = hyp.alignment.get(pred, {})
                    env = {al.get(r, r): v for r, v in ports.items()}
                elif pred in hyp.alignment:
                    env = {nr: ports[sr] for sr, nr in hyp.alignment[pred].items()
                           if sr in ports}
                if env is not None:
                    found.append((hyp, env, native_pred))
        return found, fits, retained, conv, kinds

    def _hyp_outcome(self, hyp, env, before, addr, conv, kinds):
        """One hypothesis' prediction for one address.

        Returns (value | UNKNOWN, evidenced_bool)."""
        sig = _sig(addr)
        if sig not in hyp.factors:
            return (before[addr], False) if addr in before else (UNKNOWN, False)
        eff = hyp.factors[sig]
        if eff is None:
            return UNKNOWN, True
        got, truth, value = eval_effect(eff, env, before, conv, kinds)
        if got != addr:
            return (before[addr], False) if addr in before else (UNKNOWN, False)
        if truth is True:
            return (value, True) if value is not None else (UNKNOWN, True)
        if truth is False:
            return (before[addr], True) if addr in before else (UNKNOWN, True)
        return UNKNOWN, True

    # ------------------------------------------------------------ predict

    def predict(self, pred, ports, before, addrs=None, *, scope='actual'):
        ports, before = _norm_ports(ports), _norm_snapshot(before)
        conv = self._conversions()
        hyps, fits, retained, conv, kinds = self._hypotheses_for(pred, ports, scope)
        if addrs is None:
            addrs_set = set(before)
            for hyp, env, _np in hyps:
                for sig, eff in hyp.factors.items():
                    if eff is not None:
                        a = resolve_addr(eff.addr_t, env, before)
                        if a is not None:
                            addrs_set.add(a)
                        else:
                            for b in before:
                                if _sig(b) == sig:
                                    addrs_set.add(b)
            addrs = sorted(addrs_set, key=repr)
        else:
            addrs = [_norm_addr(a) for a in addrs]
        dist, statuses, issues = {}, {}, []
        total = sum((h.weight for h, _, _ in hyps), Fraction(0))
        for addr in addrs:
            d = defaultdict(Fraction)
            unknown_mass = Fraction(0)
            evidenced = Fraction(0)
            for hyp, env, npred in hyps:
                w = hyp.weight / total if total else Fraction(0)
                v, ev_ = self._hyp_outcome(hyp, env, before, addr, conv, kinds)
                if ev_:
                    evidenced += w
                if v is UNKNOWN or v is None:
                    unknown_mass += w
                else:
                    d[to_canonical(v, conv) if isinstance(v, Qty) else v] += w
            if not hyps:
                if addr in before:
                    d[before[addr]] = Fraction(1)
                else:
                    unknown_mass = Fraction(1)
            dist[addr] = dict(d)
            sig = _sig(addr)
            retained_ok = any(sig in retained.get(npred, set()) for _, _, npred in hyps)
            if len(d) >= 2:
                # Concrete disagreement dominates: undefined-source mass is
                # reported in the distribution but does not hide ambiguity.
                statuses[addr] = 'ambiguous'
            elif unknown_mass > 0:
                statuses[addr] = 'open'
            elif len(d) == 1 and next(iter(d.values())) == 1 and (evidenced == 1 or retained_ok):
                statuses[addr] = 'supported'
            elif len(d) == 1 and next(iter(d.values())) == 1:
                statuses[addr] = 'open'
            elif d:
                statuses[addr] = 'ambiguous'
            else:
                statuses[addr] = 'open'
            if UNKNOWN is not None and unknown_mass:
                dist[addr][UNKNOWN] = unknown_mass
        incomplete = any(f.incomplete for f in fits.values())
        return Prediction(distribution=dist, statuses=statuses,
                          assumptions=(f'scope={scope}',),
                          hypotheses=len(hyps), incomplete=incomplete,
                          issues=tuple(dict.fromkeys(
                              i for h, _, _ in hyps for i in h.issues)))

    def execute(self, pred, ports, before, *, scope='actual'):
        ports, before = _norm_ports(ports), _norm_snapshot(before)
        p = self.predict(pred, ports, before, scope=scope)
        hyps, _fits, _ret, conv, _kinds = self._hypotheses_for(pred, ports, scope)
        factor_sigs = {s for h, _, _ in hyps for s in h.factors}
        if not factor_sigs:
            return ExecuteResult('unresolved', None,
                                 ('no learned effect covers this action',), None)
        targets = [a for a in p.distribution
                   if _sig(a) in factor_sigs and p.statuses[a] != 'open']
        bad = [a for a in p.distribution
               if _sig(a) in factor_sigs and p.statuses[a] != 'supported']
        if bad:
            return ExecuteResult('unresolved', None,
                                 tuple(f'{a}: {p.statuses[a]}' for a in bad), None)
        snap = dict(before)
        for a in targets:
            vals = [v for v in p.distribution[a] if v is not UNKNOWN]
            if len(vals) == 1:
                snap[a] = vals[0]
        return ExecuteResult('executed', snap, p.issues,
                             hyps[0][0] if len(hyps) == 1 else None)

    # ---------------------------------------------------------- procedures

    def teach_trace(self, name, params, steps, source):
        norm_steps = []
        for st in steps:
            norm_steps.append({'pred': st['pred'], 'ports': _norm_ports(st['ports']),
                               'before': _norm_snapshot(st['before']),
                               'after': _norm_snapshot(st['after'])})
        for a, b in zip(norm_steps, norm_steps[1:]):
            for addr in set(a['after']) & set(b['before']):
                if not same_value(a['after'][addr], b['before'][addr], self._conversions()):
                    raise ValueError(f'trace snapshots disagree at {addr}')
        ev = {'kind': 'trace', 'name': str(name), 'params': list(params),
              'steps': [{'pred': s['pred'],
                         'ports': {r: encode_value(v) for r, v in s['ports'].items()},
                         'before': encode_snapshot(s['before']),
                         'after': encode_snapshot(s['after'])} for s in norm_steps],
              'source': source}
        tid = self._append(ev)
        for s in norm_steps:
            self.teach_episode(s['pred'], s['ports'], s['before'], s['after'], source)
        return tid

    def _trace(self, name):
        for _, ev in reversed(self._active()):
            if ev['kind'] == 'trace' and ev['name'] == name:
                return ev
        raise ValueError(f'unknown procedure {name}')

    def execute_procedure(self, name, params, before, *, scope='actual'):
        tr = self._trace(name)
        state = _norm_snapshot(before)
        for i, st in enumerate(tr['steps']):
            ports = _sub_params({r: decode_value(v) for r, v in st['ports'].items()}, params)
            r = self.execute(st['pred'], ports, state, scope=scope)
            if r.status != 'executed':
                return ExecuteResult('unresolved', None,
                                     (f'step {i} ({st["pred"]}): {r.issues}',), None, i)
            state = r.snapshot
        return ExecuteResult('executed', state, (), None, len(tr['steps']))

    def _cond_true(self, condition, state):
        addr, op, val = condition
        if addr not in state:
            return None
        if op == 'eq':
            return same_value(state[addr], val, self._conversions())
        return compare(op, state[addr], val, self._conversions())

    def execute_repeat(self, pred, ports, before, condition, *, max_iter=100, scope='actual'):
        ports, state = _norm_ports(ports), _norm_snapshot(before)
        addr, op, val = condition
        condition = (_norm_addr(addr), op, normalize(val))
        n = 0
        while True:
            t = self._cond_true(condition, state)
            if t is True:
                return ExecuteResult('executed', state, (), None, n)
            if t is None or n >= max_iter:
                return ExecuteResult('unresolved', None,
                                     (f'repeat stopped: condition={t} after {n} iterations',),
                                     None, n)
            r = self.execute(pred, ports, state, scope=scope)
            if r.status != 'executed':
                return ExecuteResult('unresolved', None,
                                     (f'repeat step {n}: {r.issues}',), None, n)
            state, n = r.snapshot, n + 1

    def teach_repeat(self, name, pred, ports, condition, max_iter, source):
        addr, op, val = condition
        return self._append({'kind': 'repeat', 'name': str(name), 'pred': pred,
                             'ports': {r: encode_value(v) for r, v in _norm_ports(ports).items()},
                             'condition': [encode_snapshot({}) and _encode_addr(addr),
                                           op, encode_value(normalize(val))],
                             'max_iter': int(max_iter), 'source': source})

    def execute_repeat_named(self, name, params, before, *, scope='actual'):
        for _, ev in self._active():
            if ev['kind'] == 'repeat' and ev['name'] == name:
                ports = _sub_params({r: decode_value(v) for r, v in ev['ports'].items()}, params)
                addr = _sub_params(decode_addr(ev['condition'][0]), params)
                cond = (addr, ev['condition'][1],
                        _sub_params(decode_value(ev['condition'][2]), params))
                return self.execute_repeat(ev['pred'], ports, before, cond,
                                           max_iter=ev['max_iter'], scope=scope)
        raise ValueError(f'unknown repeat {name}')

    def learn_repeat(self, trace_name):
        tr = self._trace(trace_name)
        steps = tr['steps']
        conv = self._conversions()
        out = []
        i = 0
        while i < len(steps):
            j = i
            while j + 1 < len(steps) and steps[j + 1]['pred'] == steps[i]['pred']:
                j += 1
            if j > i:
                last_b = decode_snapshot(steps[j]['before'])
                last_a = decode_snapshot(steps[j]['after'])
                for addr in sorted(set(last_a) & set(last_b), key=repr):
                    if not same_value(last_a[addr], last_b[addr], conv):
                        addr_n = _norm_addr(addr)
                        out.append((addr_n, 'eq', last_a[addr]))
                        if isinstance(last_a[addr], Qty):
                            out.append((addr_n, 'ge', last_a[addr]))
            i = j + 1
        seen, dedup = set(), []
        for c in out:
            if repr(c) not in seen:
                seen.add(repr(c)); dedup.append(c)
        return dedup

    # ---------------------------------------------- probability & autonomy

    def simulate_outcomes(self, pred, ports, before, addrs, *, samples=None, seed=0,
                          scope='actual'):
        ports, before = _norm_ports(ports), _norm_snapshot(before)
        addrs = [_norm_addr(a) for a in addrs]
        conv = self._conversions()
        hyps, _f, _r, conv, kinds = self._hypotheses_for(pred, ports, scope)
        if not hyps:
            p = self.predict(pred, ports, before, addrs, scope=scope)
            return p.distribution
        total = sum((h.weight for h, _, _ in hyps), Fraction(0))
        weights = [float(h.weight / total) if total else 0.0 for h, _, _ in hyps]
        if samples is None:
            out = {}
            for addr in addrs:
                d = defaultdict(Fraction)
                for (hyp, env, _), in [(x,) for x in hyps]:
                    w = hyp.weight / total if total else Fraction(0)
                    v, _e = self._hyp_outcome(hyp, env, before, addr, conv, kinds)
                    d[UNKNOWN if (v is UNKNOWN or v is None)
                      else (to_canonical(v, conv) if isinstance(v, Qty) else v)] += w
                out[addr] = dict(d)
            return out
        rng = random.Random(seed)
        counts = {a: defaultdict(int) for a in addrs}
        for _ in range(int(samples)):
            hyp, env, _np = rng.choices(hyps, weights=weights, k=1)[0]
            for addr in addrs:
                v, _e = self._hyp_outcome(hyp, env, before, addr, conv, kinds)
                key = UNKNOWN if (v is UNKNOWN or v is None) \
                    else (to_canonical(v, conv) if isinstance(v, Qty) else v)
                counts[addr][key] += 1
        return {a: {v: Fraction(c, int(samples)) for v, c in d.items()}
                for a, d in counts.items()}

    def design_experiment(self, goal_pred, goal_ports, goal_before, goal_addrs,
                          candidates, *, scope='actual'):
        """Expected information gain about the goal, computed by simulating
        every posterior hypothesis on every candidate scenario. Identifying
        information only: no candidate outcome is admitted as evidence."""
        goal_ports, goal_before = _norm_ports(goal_ports), _norm_snapshot(goal_before)
        goal_addrs = [_norm_addr(a) for a in goal_addrs]
        conv = self._conversions()
        goal_pred_obj = self.predict(goal_pred, goal_ports, goal_before, goal_addrs, scope=scope)
        hyps, _f, _r, conv, kinds = self._hypotheses_for(goal_pred, goal_ports, scope)
        if not hyps or not candidates:
            return ExperimentChoice(None, 0.0, {}, goal_pred_obj)
        total = sum((h.weight for h, _, _ in hyps), Fraction(0))

        def outcome_tuple(pred_, ports_, before_, addrs_):
            # Rebind hypothesis environments for the scenario's own ports.
            hs, _a, _b, _c, _d = self._hypotheses_for(pred_, ports_, scope)
            if not hs:
                hs = hyps
                base_env = ports_
            else:
                base_env = None
            out = []
            for hyp, env, _np in hs:
                e = env if base_env is None else {r: ports_.get(r, v) for r, v in env.items()}
                row = []
                for addr in addrs_:
                    v, _ev = self._hyp_outcome(hyp, e, _norm_snapshot(before_), addr, conv, kinds)
                    row.append(UNKNOWN if (v is UNKNOWN or v is None) else v)
                out.append((hyp.weight, tuple(row)))
            return out

        goal_outcomes = outcome_tuple(goal_pred, goal_ports, goal_before, goal_addrs)
        # Align goal outcomes with hypothesis identities via predict weights:
        goal_by_weight = {}
        base = _entropy([w / total for w, _ in goal_outcomes]) if goal_outcomes else 0.0
        table, best_label, best_gain = {}, None, 0.0
        for cand in candidates:
            label, cpred, cports, cbefore = cand[0], cand[1], cand[2], cand[3]
            scen = outcome_tuple(cpred, _norm_ports(cports), _norm_snapshot(cbefore), goal_addrs)
            dist = defaultdict(Fraction)
            joint = defaultdict(Fraction)
            for (gw, g), (sw, s) in zip(goal_outcomes, scen):
                w = sw / total if total else Fraction(0)
                dist[s] += w
                joint[(s, g)] += w
            cond = 0.0
            for s, ps in dist.items():
                if ps:
                    cond += float(ps) * _entropy([joint[(s, g)] / ps for g in {gg for _, gg in goal_outcomes}])
            gain = base - cond
            table[label] = {o: p for o, p in dist.items()}
            if gain > best_gain:
                best_label, best_gain = label, gain
        if best_label is None and candidates:
            best_label, best_gain = candidates[0][0], 0.0
        return ExperimentChoice(best_label, float(best_gain), table, goal_pred_obj)

    def generate_scenarios(self, pred, ports, *, limit=64, scope='actual'):
        ports = _norm_ports(ports)
        eps = [ep for ep in self._episodes(scope)
               if ep['pred'] == pred or ep['surface_pred'] == pred]
        if not eps:
            return []
        rewritten = []
        for ep in eps:
            mapping = {}
            for r, sv in ep['surface_ports'].items():
                if r in ports and isinstance(sv, str) and isinstance(ports[r], str):
                    mapping[sv] = ports[r]
            snap = {}
            for addr, v in ep['before'].items():
                na = tuple(mapping.get(x, x) if isinstance(x, str) else x for x in addr)
                nv = mapping.get(v, v) if isinstance(v, str) else v
                snap[_norm_addr(na)] = nv
            rewritten.append(snap)
        # Recombined domains per ground address (after rewriting).
        domains = {}
        for snap in rewritten:
            for a, v in snap.items():
                domains.setdefault(a, [])
                if v not in domains[a]:
                    domains[a].append(v)
        addrs = sorted(domains, key=repr)
        out, seen = [], set()
        for combo in product(*(domains[a] for a in addrs)):
            snap = dict(zip(addrs, combo))
            key = repr(sorted(snap.items(), key=repr))
            if key in seen:
                continue
            seen.add(key)
            out.append((f'scen{len(out)}', pred, dict(ports), snap))
            if len(out) >= limit:
                break
        return out

    def cross_validate(self, folds=None, *, scope='actual'):
        eps = [i for i, ev in self._active()
               if ev['kind'] == 'episode' and ev.get('scope', 'actual') == scope
               and int(ev.get('sign', 1)) > 0]
        if folds is None:
            folds = [[i] for i in eps]
        results = {'n': 0, 'correct': 0, 'log_prob': 0.0, 'brier': 0.0, 'obs': 0}
        for fold in folds:
            fold = list(fold)
            train = [ev for j, ev in enumerate(self._events) if (j + 1) not in fold]
            sub = Ember(train, width=self.width, limit=self.limit, noise=self.noise)
            for idx in fold:
                ev = self._events[idx - 1]
                before = decode_snapshot(ev['before'])
                after = decode_snapshot(ev['after'])
                ports = {r: decode_value(v) for r, v in ev['native_ports'].items()}
                pred = sub.predict(ev['pred'], ports, before, list(after), scope=scope)
                results['n'] += 1
                ep_correct = True
                for addr, true_v in after.items():
                    dist = pred.distribution.get(addr, {})
                    p_true = dist.get(to_canonical(true_v, sub._conversions())
                                      if isinstance(true_v, Qty) else true_v, Fraction(0))
                    results['obs'] += 1
                    results['log_prob'] += math.log(max(float(p_true), 1e-12))
                    brier = 0.0
                    keys = set(dist) | {true_v if not isinstance(true_v, Qty) else
                                         to_canonical(true_v, sub._conversions())}
                    for k in keys:
                        onehot = 1.0 if k == (to_canonical(true_v, sub._conversions())
                                              if isinstance(true_v, Qty) else true_v) else 0.0
                        brier += (float(dist.get(k, Fraction(0))) - onehot) ** 2
                    results['brier'] += brier
                    concrete = {v: p for v, p in dist.items() if v is not UNKNOWN}
                    tv = to_canonical(true_v, sub._conversions()) if isinstance(true_v, Qty) else true_v
                    if not concrete or max(concrete, key=lambda v: concrete[v]) != tv:
                        ep_correct = False
                if ep_correct:
                    results['correct'] += 1
        n, obs = results['n'], max(results['obs'], 1)
        return {'n': n, 'accuracy': Fraction(results['correct'], n) if n else Fraction(0),
                'mean_log_prob': results['log_prob'] / obs if n else 0.0,
                'mean_brier': results['brier'] / obs if n else 0.0,
                'folds': len(folds)}

    def frequency(self, pred, addr, value=None, *, scope='actual'):
        addr = _norm_addr(addr)
        wild = any(k == '*' for k in addr[1:])
        seen = {}
        for idx, ep in enumerate(self._episodes(scope)):
            if ep['pred'] != pred and ep['surface_pred'] != pred:
                continue
            for a, v in ep['after'].items():
                if a[0] != addr[0] or len(a) != len(addr):
                    continue
                if wild:
                    ok = all(w == '*' or w == x for w, x in zip(addr[1:], a[1:]))
                else:
                    ok = a == addr
                if not ok:
                    continue
                if value is None:
                    success = a not in ep['before'] or not same_value(v, ep['before'][a], self._conversions())
                else:
                    success = same_value(v, normalize(value), self._conversions())
                if idx in seen and seen[idx] != success:
                    raise ValueError('conflicting duplicated trial')
                seen[idx] = success
        yes = sum(seen.values()); no = len(seen) - yes
        return {'mean': Fraction(1 + yes, 2 + len(seen)), 'successes': yes,
                'failures': no, 'trial_ids': tuple(sorted(seen)),
                'assumption': 'comparable independent episodes; Beta(1,1) prior'}


def _encode_addr(addr):
    from .values import encode_addr
    return encode_addr(_norm_addr(addr))


def decode_addr(x):
    from .values import decode_addr as _d
    return _d(x)
