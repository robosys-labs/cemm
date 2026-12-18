"""Counterparty resolution skill over the Synthesis journal.

Application-layer adapter, not nucleus reasoning. NIP table rows (active-bank
directory, inward buffer, outward transfers) are recorded as evidence in the
one Synthesis journal; every query rebuilds its view from that journal, so a
journal `withdraw(...)` reopens dependent resolutions.

Matching model
--------------
A candidate outward row is eligible only when it agrees with the inward row
on at least one *strong* key (default: NIP session reference or sender
account). For every configured key the resolver learns a Laplace-smoothed
likelihood ratio from confirmed pairs (`confirm`) and rejected pairs
(`reject`):

    sensitivity = (agreements on confirmed pairs + 1) / (confirmed pairs + 2)
    false rate  = (agreements on rejected pairs + 1) / (rejected pairs + 2)
    LR(agree)    = sensitivity / false rate
    LR(disagree) = (1 - sensitivity) / (1 - false rate)

Candidate posterior = uniform prior * product of per-key LRs, normalised
over the eligible candidates. A key with no labelled evidence is neutral
(LR = 1), so an unlabelled resolver surfaces ties instead of inventing a key
priority. A result is `resolved` only when the best candidate clears
`min_posterior`, beats the runner-up by `min_margin`, and agrees on a strong
key; otherwise competing candidates are returned as `ambiguous`, or the
result is `unresolved` when nothing is eligible. The thresholds are decision
policy, not evidence. Simulated outcomes never enter the journal.

Schema assumptions (configurable via `columns`)
-----------------------------------------------
Rows are dicts with these canonical fields (default raw names in brackets):

  active banks : bank_code, bank_name, active
  inward       : row_id [row_id, else session_id], ref [session_id],
                 amount, currency, sender_bank [sender_bank_code],
                 sender_account, sender_name, date [timestamp]
  outward      : row_id [row_id, else session_id], ref [session_id],
                 amount, currency, sender_account, sender_name,
                 beneficiary_bank [beneficiary_bank_code],
                 beneficiary_account, date [timestamp]

`columns` maps `{table: {canonical: raw}}`; a canonical field is also read
directly when the raw name is absent. Amounts may be int/str/Fraction
(floats are converted through their decimal spelling); `currency` defaults
to NGN. Rows must be JSON-serialisable because the journal is JSON.

Integrity boundaries
--------------------
Bank activity comes only from `NIP_ACTIVEBANKS` rows; missing or conflicting
directory evidence rejects the record rather than assuming a live rail.
A tie is reported with every candidate and its score, never broken by row
order. Confirmed matches are evidence labels, not execution: this skill never
writes transfer state or admits a counterparty as a fact.
"""
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
import json
import re

from cemm_ember.values import Qty


DEFAULT_COLUMNS = {
    'active_banks': {
        'bank_code': 'bank_code',
        'bank_name': 'bank_name',
        'active': 'active',
    },
    'inward': {
        'row_id': 'row_id',
        'ref': 'session_id',
        'amount': 'amount',
        'currency': 'currency',
        'sender_bank': 'sender_bank_code',
        'sender_account': 'sender_account',
        'sender_name': 'sender_name',
        'date': 'timestamp',
    },
    'outward': {
        'row_id': 'row_id',
        'ref': 'session_id',
        'amount': 'amount',
        'currency': 'currency',
        'sender_account': 'sender_account',
        'sender_name': 'sender_name',
        'beneficiary_bank': 'beneficiary_bank_code',
        'beneficiary_account': 'beneficiary_account',
        'date': 'timestamp',
    },
}

DEFAULT_KEYS = ('session', 'sender_account', 'amount', 'sender_name', 'date')
DEFAULT_STRONG_KEYS = ('session', 'sender_account')
_KNOWN_KEYS = frozenset(DEFAULT_KEYS)

_TRUE = frozenset({'y', 'yes', 'true', '1', 'active', 'a'})
_FALSE = frozenset({'n', 'no', 'false', '0', 'inactive', 'i'})
_DATE_PREFIX = re.compile(r'^(\d{4}-\d{2}-\d{2})')


@dataclass(frozen=True)
class Candidate:
    """One eligible outward record and its evidence."""

    outward_ref: str
    posterior: Fraction
    agreements: dict
    event: int

    @property
    def agreed_keys(self):
        return tuple(k for k, v in self.agreements.items() if v is True)

    @property
    def disagreed_keys(self):
        return tuple(k for k, v in self.agreements.items() if v is False)


@dataclass(frozen=True)
class Resolution:
    """Outcome of resolving one inward record's counterparty."""

    inward_ref: str
    status: str                     # resolved | ambiguous | unresolved | rejected
    reason: str
    bank_code: object = None
    bank_status: str = 'unknown'    # active | inactive | unknown | conflict
    candidates: tuple = ()
    evidence: tuple = ()

    @property
    def best(self):
        return self.candidates[0] if self.status == 'resolved' and self.candidates else None


@dataclass
class _Row:
    event: int
    row: dict


@dataclass
class _Snapshot:
    banks: dict
    inward: dict
    outward: dict
    positives: tuple
    negatives: tuple
    labels_total: int
    labels_used: int


def _text(value):
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _flag(value):
    if type(value) is bool:
        return value
    if type(value) is int:
        return bool(value) if value in (0, 1) else None
    text = _text(value)
    if text is None:
        return None
    text = text.casefold()
    if text in _TRUE:
        return True
    if text in _FALSE:
        return False
    return None


def _session(value):
    text = _text(value)
    return text.casefold() if text else None


def _account(value):
    text = _text(value)
    return text.casefold() if text else None


def _name(value):
    text = _text(value)
    return ' '.join(text.casefold().split()) if text else None


def _day(value):
    text = _text(value)
    if text is None:
        return None
    match = _DATE_PREFIX.match(text)
    return match.group(1) if match else text


def _fraction(value):
    if isinstance(value, Fraction):
        return value
    if type(value) is int:
        return Fraction(value)
    if isinstance(value, float):
        return Fraction(str(value))
    text = str(value).strip().replace(',', '')
    return Fraction(text)


class CounterpartyResolver:
    """NIP counterparty resolution over a `Synthesis` journal.

    Load rows with `load_active_banks` / `load_inward` / `load_outward`
    (each returns the journal event id), label historical outcomes with
    `confirm` / `reject`, then call `resolve` or `resolve_all`. The resolver
    is stateless between calls: it re-reads the journal so withdrawals and
    corrections are reflected immediately.
    """

    def __init__(self, synthesis, *, columns=None, keys=None,
                 strong_keys=None, currency='NGN',
                 min_posterior=Fraction(4, 5), min_margin=Fraction(1, 5)):
        self.synthesis = synthesis
        self.columns = {table: dict(fields) for table, fields in DEFAULT_COLUMNS.items()}
        for table, mapping in (columns or {}).items():
            if table not in self.columns:
                raise ValueError(f'unknown table {table!r}')
            self.columns[table].update({str(k): str(v) for k, v in dict(mapping).items()})
        self.keys = tuple(keys or DEFAULT_KEYS)
        unknown = set(self.keys) - _KNOWN_KEYS
        if unknown:
            raise ValueError(f'unknown match keys: {sorted(unknown)}')
        self.strong_keys = frozenset(strong_keys or DEFAULT_STRONG_KEYS)
        if not self.strong_keys <= set(self.keys):
            raise ValueError('strong_keys must be a subset of keys')
        self.currency = str(currency)
        self.min_posterior = Fraction(min_posterior)
        self.min_margin = Fraction(min_margin)

    # ------------------------------------------------------------- loading

    def load_active_banks(self, rows, *, source):
        """Record NIP_ACTIVEBANKS rows as directory evidence."""
        return self._load('active_banks', rows, source)

    def load_inward(self, rows, *, source):
        """Record NIP inward-buffer rows (sender details)."""
        return self._load('inward', rows, source)

    def load_outward(self, rows, *, source):
        """Record NIP outward rows (Taj customer sender details)."""
        return self._load('outward', rows, source)

    def _load(self, table, rows, source):
        if not isinstance(source, str) or not source.strip():
            raise ValueError('a source is required')
        rows = [dict(row) for row in rows]
        if table == 'active_banks':
            for row in rows:
                if _text(self._get(row, table, 'bank_code')) is None:
                    raise ValueError('active-bank row without bank_code')
        else:
            for row in rows:
                if self._row_id(row, table) is None:
                    raise ValueError(f'{table} row without row_id/ref')
        payload = json.loads(json.dumps(rows))   # the journal is JSON
        return self.synthesis.record({'kind': 'counterparty', 'table': table,
                                      'rows': payload, 'source': source})

    def confirm(self, inward_ref, outward_ref, *, source):
        """Record a confirmed inward/outward counterparty match."""
        return self._label(inward_ref, outward_ref, True, source)

    def reject(self, inward_ref, outward_ref, *, source):
        """Record a confirmed non-match (a labelled negative pair)."""
        return self._label(inward_ref, outward_ref, False, source)

    def _label(self, inward_ref, outward_ref, match, source):
        if not isinstance(source, str) or not source.strip():
            raise ValueError('a source is required')
        return self.synthesis.record({
            'kind': 'counterparty_label',
            'inward': str(inward_ref),
            'outward': str(outward_ref),
            'match': bool(match),
            'source': source,
        })

    # -------------------------------------------------------------- views

    def _get(self, row, table, name):
        raw = self.columns.get(table, {}).get(name, name)
        if raw in row:
            return row[raw]
        return row.get(name)

    def _row_id(self, row, table):
        rid = _text(self._get(row, table, 'row_id'))
        if rid is None:
            rid = _text(self._get(row, table, 'ref'))
        return rid

    def _amount(self, row, table):
        raw = self._get(row, table, 'amount')
        if raw is None:
            return None
        try:
            amount = _fraction(raw)
        except (ValueError, ZeroDivisionError):
            return None
        unit = _text(self._get(row, table, 'currency')) or self.currency
        return Qty(amount, unit)

    def _agree(self, key, inward, outward):
        if key == 'session':
            left = _session(self._get(inward, 'inward', 'ref'))
            right = _session(self._get(outward, 'outward', 'ref'))
        elif key == 'sender_account':
            left = _account(self._get(inward, 'inward', 'sender_account'))
            right = _account(self._get(outward, 'outward', 'sender_account'))
        elif key == 'sender_name':
            left = _name(self._get(inward, 'inward', 'sender_name'))
            right = _name(self._get(outward, 'outward', 'sender_name'))
        elif key == 'amount':
            left = self._amount(inward, 'inward')
            right = self._amount(outward, 'outward')
        elif key == 'date':
            left = _day(self._get(inward, 'inward', 'date'))
            right = _day(self._get(outward, 'outward', 'date'))
        else:  # pragma: no cover - constructor validates keys
            raise ValueError(f'unknown match key {key!r}')
        if left is None or right is None:
            return None
        return left == right

    def _snapshot(self):
        banks = defaultdict(list)
        inward, outward = {}, {}
        labels = []
        for sid, event in self.synthesis.active_events:
            kind = event.get('kind')
            if kind == 'counterparty':
                table = event.get('table')
                if table == 'active_banks':
                    # Each active-bank load is a complete directory snapshot:
                    # the newest active snapshot supersedes earlier ones, and
                    # withdrawing it restores the previous snapshot.
                    banks = defaultdict(list)
                    for row in event.get('rows', ()):
                        code = _text(self._get(row, table, 'bank_code'))
                        banks[code].append((sid, _flag(self._get(row, table, 'active'))))
                elif table in ('inward', 'outward'):
                    target = inward if table == 'inward' else outward
                    for row in event.get('rows', ()):
                        target[self._row_id(row, table)] = _Row(sid, row)
            elif kind == 'counterparty_label':
                labels.append((str(event.get('inward')),
                               str(event.get('outward')),
                               bool(event.get('match'))))
        positives, negatives = [], []
        labels_total = labels_used = 0
        for inward_ref, outward_ref, match in labels:
            labels_total += 1
            if inward_ref in inward and outward_ref in outward:
                labels_used += 1
                (positives if match else negatives).append((inward_ref, outward_ref))
        return _Snapshot(dict(banks), inward, outward, tuple(positives),
                         tuple(negatives), labels_total, labels_used)

    def _bank_status(self, banks, code):
        rows = banks.get(code)
        if not rows:
            return 'unknown'
        flags = {flag for _sid, flag in rows}
        if len(flags) > 1:
            return 'conflict'
        flag = next(iter(flags))
        if flag is True:
            return 'active'
        if flag is False:
            return 'inactive'
        return 'unknown'

    def _lrs(self, snapshot, exclude_inward=None):
        stats = {key: [0, 0, 0, 0] for key in self.keys}
        for pairs, offset in ((snapshot.positives, 0), (snapshot.negatives, 2)):
            for inward_ref, outward_ref in pairs:
                if exclude_inward is not None and inward_ref == exclude_inward:
                    continue
                inward = snapshot.inward[inward_ref].row
                outward = snapshot.outward[outward_ref].row
                for key in self.keys:
                    agreed = self._agree(key, inward, outward)
                    if agreed is None:
                        continue
                    stats[key][offset] += 1
                    stats[key][offset + 1] += int(agreed)
        lrs = {}
        for key, (pos_total, pos_agree, neg_total, neg_agree) in stats.items():
            if pos_total and neg_total:
                sensitivity = Fraction(pos_agree + 1, pos_total + 2)
                false_rate = Fraction(neg_agree + 1, neg_total + 2)
                lrs[key] = (sensitivity / false_rate,
                            (1 - sensitivity) / (1 - false_rate))
            else:
                lrs[key] = (Fraction(1), Fraction(1))
        evidence = {
            key: {
                'positives': values[0],
                'positive_agreements': values[1],
                'negatives': values[2],
                'negative_agreements': values[3],
            } for key, values in stats.items()
        }
        return lrs, evidence

    def key_evidence(self):
        """Learned per-key reliability (Laplace-smoothed, label-derived)."""
        snapshot = self._snapshot()
        lrs, counts = self._lrs(snapshot)
        keys = {}
        for key in self.keys:
            row = dict(counts[key])
            row['learned'] = bool(row['positives'] and row['negatives'])
            row['lr_agree'] = lrs[key][0]
            row['lr_disagree'] = lrs[key][1]
            keys[key] = row
        return {'labels_total': snapshot.labels_total,
                'labels_used': snapshot.labels_used,
                'keys': keys}

    # ---------------------------------------------------------- resolution

    def resolve(self, inward_ref):
        """Resolve one inward record against the current journal evidence."""
        snapshot = self._snapshot()
        return self._resolve(snapshot, str(inward_ref))

    def resolve_all(self):
        """Resolve every currently recorded inward record."""
        snapshot = self._snapshot()
        return tuple(self._resolve(snapshot, ref) for ref in snapshot.inward)

    def _resolve(self, snapshot, inward_ref, lrs=None):
        row = snapshot.inward.get(inward_ref)
        if row is None:
            return Resolution(inward_ref, 'unresolved', 'inward record not found')
        code = _text(self._get(row.row, 'inward', 'sender_bank'))
        bank_status = self._bank_status(snapshot.banks, code)
        bank_events = tuple(sorted({sid for sid, _flag_ in snapshot.banks.get(code, ())}))
        if bank_status != 'active':
            if code is None:
                reason = 'inward record has no sender bank'
            elif bank_status == 'inactive':
                reason = f'sender bank {code} is inactive in the active-bank directory'
            elif bank_status == 'conflict':
                reason = f'active-bank directory disagrees about sender bank {code}'
            else:
                reason = f'sender bank {code} is not in the active-bank directory'
            return Resolution(inward_ref, 'rejected', reason, code, bank_status,
                              (), (row.event,) + bank_events)
        if lrs is None:
            lrs, _counts = self._lrs(snapshot)
        eligible = []
        for outward_ref, outward in snapshot.outward.items():
            agreements = {key: self._agree(key, row.row, outward.row)
                          for key in self.keys}
            if not any(agreed is True and key in self.strong_keys
                       for key, agreed in agreements.items()):
                continue
            weight = Fraction(1)
            for key, agreed in agreements.items():
                if agreed is None:
                    continue
                weight *= lrs[key][0] if agreed else lrs[key][1]
            eligible.append((outward_ref, weight, agreements, outward.event))
        if not eligible:
            return Resolution(inward_ref, 'unresolved',
                              'no outward record agrees on a strong key',
                              code, bank_status, (),
                              (row.event,) + bank_events)
        total = sum(weight for _ref, weight, _agree_, _ev in eligible)
        ranked = sorted(eligible, key=lambda item: (-item[1], item[0]))
        candidates = tuple(Candidate(ref, weight / total, dict(agreements), event)
                           for ref, weight, agreements, event in ranked)
        top = candidates[0]
        runner_up = candidates[1].posterior if len(candidates) > 1 else Fraction(0)
        margin = top.posterior - runner_up
        if top.posterior >= self.min_posterior and margin >= self.min_margin:
            status = 'resolved'
            reason = 'best candidate clears the policy threshold'
        elif margin == 0:
            status = 'ambiguous'
            reason = 'top candidates tie on current evidence'
        else:
            status = 'ambiguous'
            reason = 'top candidates are too close on current evidence'
        evidence = tuple(sorted({row.event} | set(bank_events) |
                                {candidate.event for candidate in candidates}))
        return Resolution(inward_ref, status, reason, code, bank_status,
                          candidates, evidence)

    # ------------------------------------------------------------ reporting

    def summary(self, resolutions=None):
        """Status counts over a resolution list (default: all inward rows)."""
        if resolutions is None:
            resolutions = self.resolve_all()
        counts = {key: 0 for key in ('resolved', 'ambiguous', 'unresolved', 'rejected')}
        for resolution in resolutions:
            counts[resolution.status] = counts.get(resolution.status, 0) + 1
        return {'total': len(resolutions), **counts}

    def evaluate(self):
        """Leave-one-inward-out check over confirmed positive labels.

        For each inward record with a confirmed match, all labels mentioning
        that record are excluded before resolving it, so the score never
        benefits from its own label. Abstentions are reported separately
        from wrong resolutions: surfacing ambiguity is not a guess.
        """
        snapshot = self._snapshot()
        refs = sorted({inward_ref for inward_ref, _outward in snapshot.positives})
        details = []
        correct = wrong = abstained = 0
        for inward_ref in refs:
            expected = {outward for inward, outward in snapshot.positives
                        if inward == inward_ref}
            lrs, _counts = self._lrs(snapshot, exclude_inward=inward_ref)
            resolution = self._resolve(snapshot, inward_ref, lrs)
            best = resolution.candidates[0].outward_ref if resolution.status == 'resolved' else None
            if best is None:
                abstained += 1
                outcome = 'abstained'
            elif best in expected:
                correct += 1
                outcome = 'correct'
            else:
                wrong += 1
                outcome = 'wrong'
            details.append({'inward': inward_ref, 'expected': tuple(sorted(expected)),
                            'status': resolution.status, 'best': best,
                            'outcome': outcome})
        n = len(refs)
        return {
            'n': n,
            'correct': correct,
            'wrong': wrong,
            'abstained': abstained,
            'accuracy': Fraction(correct, n) if n else Fraction(0),
            'coverage': Fraction(correct + wrong, n) if n else Fraction(0),
            'details': details,
        }
