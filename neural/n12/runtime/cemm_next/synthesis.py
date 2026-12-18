"""CEMM-Synthesis: one journal, two compiled views.

Unification (v2): a single Synthesis journal is the only evidence store.
Bit measurements and Ember teachings are both recorded there; the 1.6 core
and the Ember engine are *views* rebuilt from that journal, so one
`withdraw(event_id, source)` reopens dependent conclusions in both.
Plan discovery still crosses views by design: Ember episodes (including
derived threshold fields from quantity cells) are translated into core
teach/contrast claims for search, and discovered plans can be executed
numerically through Ember (`execute_plan`).
"""
from itertools import product

from cemm_ember import Ember, Q
from ember_reading import EmberReader
from . import nucleus16
from .nucleus16 import Atom, C
from .nucleus16.procedure import execute as _execute_program


class Synthesis:
    def __init__(self, events=(), *, stability=True):
        self.stability = stability
        self._journal = []
        self._withdrawn = set()
        self.core = nucleus16.Nucleus(stability=stability)
        self.ember = Ember()
        self._next_atom = 9000
        self._ops = {}
        self._ember_events = []   # sub-events extracted for Ember rebuild
        for ev in events:
            self._journal.append(dict(ev))
            self._apply(self._journal[-1])
        self._rebuild_ember()

    # ------------------------------------------------------------- journal

    @property
    def events(self):
        return list(self._journal)

    @property
    def active_events(self):
        """(id, event) pairs that are neither withdrawn nor withdrawals."""
        return [(sid, ev) for sid, ev in enumerate(self._journal, 1)
                if sid not in self._withdrawn and ev.get('kind') != 'withdraw']

    def record(self, event):
        """Append an application-layer evidence event to the one journal.

        Unknown kinds are preserved verbatim (and survive JSON round-trips
        and withdrawal) without changing either compiled view; skills such
        as `CounterpartyResolver` rebuild their own views from them. The
        event must carry a source.
        """
        if not isinstance(event, dict):
            raise TypeError('event must be a dict')
        if event.get('kind') in (None, '', 'withdraw'):
            raise ValueError('record() needs a non-withdraw kind')
        source = event.get('source')
        if not isinstance(source, str) or not source.strip():
            raise ValueError('a source is required')
        return self._append(dict(event))

    def counterparties(self, **kw):
        from .counterparty import CounterpartyResolver
        return CounterpartyResolver(self, **kw)

    def _append(self, ev):
        self._journal.append(ev)
        self._apply(ev)
        return len(self._journal)

    def _apply(self, ev):
        kind = ev.get('kind')
        if kind == 'withdraw':
            self._withdrawn.add(int(ev['target']))
            return
        if kind == 'measures':
            op = self._atom(ev['op'])
            for inputs, result, width in ev['rows']:
                self.core.measure(op, tuple(inputs), result, width=width)
        elif kind == 'ember':
            self._ember_events.append(ev['sub'])

    def _rebuild_ember(self):
        active_subs = []
        withdrawn_customers = self._withdrawn
        # Map synthesis ids -> ember sub-events in order; skip withdrawn.
        idx = 0
        for sid, ev in enumerate(self._journal, 1):
            if ev.get('kind') == 'ember':
                if sid not in withdrawn_customers:
                    active_subs.append(ev['sub'])
                idx += 1
        self.ember = Ember(active_subs)

    def _rebuild_core(self):
        self.core = nucleus16.Nucleus(stability=self.stability)
        self._next_atom = 9000
        self._ops = {}
        for sid, ev in enumerate(self._journal, 1):
            if sid in self._withdrawn:
                continue
            if ev.get('kind') == 'measures':
                op = self._atom(ev['op'])
                for inputs, result, width in ev['rows']:
                    self.core.measure(op, tuple(inputs), result, width=width)

    def withdraw(self, event_id, source):
        if not (1 <= event_id <= len(self._journal)):
            raise ValueError('unknown synthesis event')
        ev = self._journal[event_id - 1]
        if ev.get('source') != source:
            raise ValueError('wrong source for withdrawal')
        if event_id in self._withdrawn:
            raise ValueError('already withdrawn')
        self._append({'kind': 'withdraw', 'target': event_id, 'source': source})
        self._withdrawn.add(event_id)
        self._rebuild_core()
        self._rebuild_ember()
        return len(self._journal)

    # ------------------------------------------------------ bit programs

    def _atom(self, name):
        if name not in self._ops:
            self._ops[name] = Atom(self._next_atom)
            self._next_atom += 1
        return self._ops[name]

    def learn_bit_operator(self, name, fn, *, source='synthesis'):
        rows = [[list(x), int(fn(*x)), 0] for x in product((0, 1), repeat=2)]
        return self._append({'kind': 'measures', 'op': name, 'rows': rows, 'source': source})

    def learn_stream_task(self, name, fn, *, width=2, maxv=4, source='synthesis'):
        rows = []
        for a in range(maxv):
            for b in range(maxv):
                rows.append([[a, b], fn(a, b, width), width])
        return self._append({'kind': 'measures', 'op': name, 'rows': rows, 'source': source})

    def compose_program(self, name):
        return self.core.compose(self._atom(name))

    def compute_program(self, name, inputs, width=0):
        status, value, support = self.core.compute(
            self._atom(name), tuple(inputs), width=width)
        return status, value, support

    def execute_program(self, program, inputs, width=0):
        return _execute_program(program, tuple(inputs), width)

    def withdraw_bit_measurement(self, name, inputs, result, width=0, recorded=0):
        """Withdraw the whole teaching event containing this measurement
        (journal granularity is per teaching call, by design)."""
        for sid, ev in enumerate(self._journal, 1):
            if ev.get('kind') != 'measures' or ev.get('op') != name:
                continue
            if [list(inputs), result, width] in ev['rows']:
                self.withdraw(sid, ev.get('source', 'synthesis'))
                return True
        return False

    # ------------------------------------------------------- quantities

    def _delegate_ember(self, fn, *args, **kw):
        before = len(self.ember.events)
        fn(*args, **kw)
        last_id = None
        for sub in self.ember.events[before:]:
            last_id = self._append({'kind': 'ember', 'sub': sub,
                                    'source': sub.get('source', 'synthesis')})
        return last_id

    def teach_episode(self, *args, **kw):
        return self._delegate_ember(self.ember.teach_episode, *args, **kw)

    def teach_trace(self, *args, **kw):
        return self._delegate_ember(self.ember.teach_trace, *args, **kw)

    def teach_surface(self, *args, **kw):
        return self._delegate_ember(self.ember.teach_surface, *args, **kw)

    def classify(self, *args, **kw):
        return self._delegate_ember(self.ember.classify, *args, **kw)

    def teach_unit(self, *args, **kw):
        return self._delegate_ember(self.ember.teach_unit, *args, **kw)

    def execute_quantity(self, *args, **kw):
        return self.ember.execute(*args, **kw)

    def predict_posterior(self, *args, **kw):
        return self.ember.predict(*args, **kw)

    def cross_validate(self, **kw):
        return self.ember.cross_validate(**kw)

    # ------------------------------------------------------ plan search

    def plan_from_episodes(self, initial, goals, *, scope='actual'):
        """Translate Ember episodes (Bool cells + derived threshold fields
        from quantity cells) into core claims, then search with the 1.6
        planner. initial: {axis: bool | Qty}; goals: {axis: bool}."""
        from cemm_ember.values import Qty, compare
        core = nucleus16.Nucleus(stability=True)
        SLOT = Atom(8000)
        obj = core.entity(Atom(7000))
        eps = self.ember._episodes(scope)
        if not eps:
            return 'OPEN', [], True
        conv = self.ember._conversions()
        # Derived threshold fields: included only when the comparison
        # actually varies across episodes (constant derived fields would
        # poison core retention invariants, and carry no guard evidence).
        thresholds = {}
        for ep in eps:
            for snapd in (ep['before'], ep['after']):
                for a, v in snapd.items():
                    if isinstance(v, Qty):
                        thresholds.setdefault(a[0], set()).add(v)
        derived = {}   # axis -> [(derived_name, threshold_qty)]
        for axis, vals in thresholds.items():
            keep = []
            for tval in sorted(vals, key=repr):
                seen = set()
                for ep in eps:
                    for snapd in (ep['before'], ep['after']):
                        for a, v in snapd.items():
                            if a[0] == axis and isinstance(v, Qty):
                                ge = compare('ge', v, tval, conv)
                                if ge is not None:
                                    seen.add(bool(ge))
                if len(seen) == 2:
                    keep.append((f'{axis}@{tval.amount}@{tval.unit}', tval))
            if keep:
                derived[axis] = keep
        fields = sorted({a[0] for ep in eps for a in ep['before']
                         if type(ep['before'][a]) is bool} |
                        {d for ds in derived.values() for d, _ in ds}, key=repr)
        axis_atom = {axis: Atom(5000 + i) for i, axis in enumerate(fields)}
        by_pred = {}
        for ep in eps:
            by_pred.setdefault(ep['pred'], []).append(ep)
        pred_atom = {pred: Atom(6000 + i) for i, pred in enumerate(sorted(by_pred))}
        forms = {pred: core.shape(pred_atom[pred], {SLOT: obj}) for pred in by_pred}
        counter = 0

        def snap(d, slot_ent):
            out = {}
            for a, v in d.items():
                if type(v) is bool:
                    out[core.address(axis_atom[a[0]], slot_ent)] = core.v(bool(v))
                elif isinstance(v, Qty):
                    for tname, tval in derived.get(a[0], []):
                        ge = compare('ge', v, tval, conv)
                        if ge is not None:
                            out[core.address(axis_atom[tname], slot_ent)] = core.v(bool(ge))
            return out

        for pred, group in by_pred.items():
            for i, ep in enumerate(group):
                slot_ent = core.entity(Atom(7100 + counter)); counter += 1
                form = core.shape(pred_atom[pred], {SLOT: slot_ent})
                meaning = core.shape(Atom(6500 + sorted(by_pred).index(pred)), {SLOT: slot_ent})
                before, after = snap(ep['before'], slot_ent), snap(ep['after'], slot_ent)
                if i == 0:
                    core.teach(form, meaning, before, after, total=True, complete=False)
                else:
                    core.contrast(form, before, after)

        def init_cells(init):
            out = {}
            for axis, v in init.items():
                if type(v) is bool and axis in cells:
                    out[cells[axis]] = core.v(bool(v))
                elif isinstance(v, Qty):
                    for tname, tval in derived.get(axis, []):
                        ge = compare('ge', v, tval, conv)
                        if ge is not None and tname in cells:
                            out[cells[tname]] = core.v(bool(ge))
            return out

        cells = {axis: core.address(axis_atom[axis], obj) for axis in fields}
        goal_refs = tuple(core.state(cells[a], core.v(bool(v)))
                          for a, v in goals.items() if a in cells)
        plan = core.plan(tuple(forms.values()), init_cells(initial), goal_refs)
        rev = {ref: pred for pred, ref in forms.items()}
        return plan.status.name, [rev.get(s, str(s)) for s in plan.steps], plan.provisional

    def execute_plan(self, steps, ports, before, *, scope='actual'):
        """Execute a discovered plan numerically through Ember."""
        from cemm_ember.ember import ExecuteResult
        state = dict(before)
        for i, pred in enumerate(steps):
            r = self.ember.execute(pred, ports, state, scope=scope)
            if r.status != 'executed':
                return ExecuteResult('unresolved', None,
                                     (f'step {i} ({pred}): {r.issues}',), None, i)
            state = r.snapshot
        return ExecuteResult('executed', state, (), None, len(steps))

    # ------------------------------------------------------- probability

    def rate(self, data, query, **kw):
        return self.core.rate(data, query, **kw)

    def probe(self, data, offers):
        return self.core.probe(data, offers)

    # ------------------------------------------------------------ reading

    def read_passage(self, passage, boundary_model=None):
        return EmberReader(passage, boundary_model=boundary_model)

    # ----------------------------------------------------------- patterns

    def infer_patterns(self, observations):
        return self.core.infer(observations)

    def apply_patterns(self, rules, row):
        return self.core.apply(rules, row)
