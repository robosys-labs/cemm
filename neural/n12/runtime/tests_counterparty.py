"""Counterparty resolver skill tests (synthetic NIP table fixtures)."""
import json
import unittest
from fractions import Fraction

from cemm_next import Synthesis
from cemm_next.counterparty import CounterpartyResolver


BANKS = [
    {'bank_code': '058', 'bank_name': 'GTBank', 'active': 'Y'},
    {'bank_code': '057', 'bank_name': 'Zenith Bank', 'active': 'Y'},
    {'bank_code': '033', 'bank_name': 'United Bank for Africa', 'active': 'N'},
    {'bank_code': '011', 'bank_name': 'First Bank', 'active': 'Y'},
    {'bank_code': '011', 'bank_name': 'First Bank', 'active': 'N'},  # conflict
]

INWARD = [
    {'row_id': 'IN-1', 'session_id': 'S-1001', 'amount': '50000.00',
     'currency': 'NGN', 'sender_bank_code': '058',
     'sender_account': '0123456789', 'sender_name': 'Adebayo Johnson',
     'timestamp': '2026-01-05T10:15:00'},
    {'row_id': 'IN-2', 'session_id': 'S-1002', 'amount': '12000',
     'currency': 'NGN', 'sender_bank_code': '999',
     'sender_account': '0803000001', 'sender_name': 'Unknown Bank Sender',
     'timestamp': '2026-01-05T11:00:00'},
    {'row_id': 'IN-3', 'session_id': 'S-1003', 'amount': '7500',
     'currency': 'NGN', 'sender_bank_code': '033',
     'sender_account': '0803000002', 'sender_name': 'Inactive Bank Sender',
     'timestamp': '2026-01-05T12:00:00'},
    {'row_id': 'IN-4', 'session_id': 'S-1004', 'amount': '20000',
     'currency': 'NGN', 'sender_bank_code': '057',
     'sender_account': '0999000000', 'sender_name': 'Chioma Okafor',
     'timestamp': '2026-01-06T09:00:00'},
    {'row_id': 'IN-5', 'session_id': 'S-1005', 'amount': '3000',
     'currency': 'NGN', 'sender_bank_code': '011',
     'sender_account': '0803000003', 'sender_name': 'Conflicted Bank Sender',
     'timestamp': '2026-01-06T10:00:00'},
]

OUTWARD = [
    {'row_id': 'OUT-1', 'session_id': 'S-1001', 'amount': 50000,
     'currency': 'NGN', 'sender_account': '0123456789',
     'sender_name': 'ADEBAYO JOHNSON', 'beneficiary_bank_code': '058',
     'beneficiary_account': '1111222233',
     'timestamp': '2026-01-05T10:15:00'},
    {'row_id': 'OUT-2', 'session_id': 'S-1004', 'amount': 20000,
     'currency': 'NGN', 'sender_account': '0555666777',
     'sender_name': 'CHIOMA OKAFOR', 'beneficiary_bank_code': '057',
     'beneficiary_account': '2222333344',
     'timestamp': '2026-01-06T09:00:00'},
    {'row_id': 'OUT-3', 'session_id': 'S-1004', 'amount': 20000,
     'currency': 'NGN', 'sender_account': '0444555666',
     'sender_name': 'CHIOMA OKAFOR', 'beneficiary_bank_code': '057',
     'beneficiary_account': '3333444455',
     'timestamp': '2026-01-06T09:00:00'},
]


class CounterpartyFixture(unittest.TestCase):
    def _built(self):
        s = Synthesis()
        r = CounterpartyResolver(s)
        banks = r.load_active_banks(BANKS, source='nip_activebanks')
        inward = r.load_inward(INWARD, source='nip_inwardbuffer')
        outward = r.load_outward(OUTWARD, source='nip_outward')
        return s, r, banks, inward, outward

    def test_resolved_unique_candidate(self):
        s, r, _banks, _inward, _outward = self._built()
        before = len(s.events)
        res = r.resolve('IN-1')
        self.assertEqual(res.status, 'resolved', res.reason)
        self.assertEqual(res.bank_code, '058')
        self.assertEqual(res.bank_status, 'active')
        self.assertEqual(res.best.outward_ref, 'OUT-1')
        self.assertEqual(res.best.posterior, Fraction(1))
        for key in ('session', 'sender_account', 'amount', 'sender_name', 'date'):
            self.assertIs(res.best.agreements[key], True, key)
        self.assertEqual(len(s.events), before)  # resolution is not evidence
        self.assertEqual(r.summary()['resolved'], 1)

    def test_inactive_unknown_and_conflict_banks_rejected(self):
        _s, r, _banks, _inward, _outward = self._built()
        inactive = r.resolve('IN-3')
        self.assertEqual(inactive.status, 'rejected')
        self.assertEqual(inactive.bank_status, 'inactive')
        self.assertIn('inactive', inactive.reason)
        self.assertEqual(inactive.candidates, ())
        unknown = r.resolve('IN-2')
        self.assertEqual(unknown.status, 'rejected')
        self.assertEqual(unknown.bank_status, 'unknown')
        self.assertIn('not in the active-bank directory', unknown.reason)
        conflict = r.resolve('IN-5')
        self.assertEqual(conflict.status, 'rejected')
        self.assertEqual(conflict.bank_status, 'conflict')
        self.assertIn('disagrees', conflict.reason)

    def test_ambiguous_candidates_surfaced(self):
        _s, r, _banks, _inward, _outward = self._built()
        res = r.resolve('IN-4')
        self.assertEqual(res.status, 'ambiguous', res.reason)
        self.assertEqual(len(res.candidates), 2)
        self.assertEqual({c.outward_ref for c in res.candidates}, {'OUT-2', 'OUT-3'})
        self.assertEqual(res.candidates[0].posterior, res.candidates[1].posterior)
        self.assertIsNone(res.best)
        self.assertIn('tie', res.reason)
        counts = r.summary(r.resolve_all())
        self.assertEqual(counts['total'], 5)
        self.assertEqual((counts['resolved'], counts['ambiguous'],
                          counts['rejected']), (1, 1, 3))

    def test_missing_record_is_unresolved(self):
        _s, r, _banks, _inward, _outward = self._built()
        res = r.resolve('IN-404')
        self.assertEqual(res.status, 'unresolved')
        self.assertIn('not found', res.reason)


class LearnedScoring(unittest.TestCase):
    """Session reference is unreliable here; sender account is reliable.

    Confirmed pairs disagree on session but agree on account; rejected pairs
    agree on session but disagree on account. Only label-derived likelihood
    ratios can pick the right candidate, so this is not a key-priority rule.
    """

    def _built(self):
        s = Synthesis()
        r = CounterpartyResolver(s)
        r.load_active_banks([{'bank_code': '058', 'active': 'Y'}], source='dir')
        r.load_inward([
            {'row_id': 'I-A', 'session_id': 'S-A', 'sender_bank_code': '058',
             'sender_account': 'ACC-1'},
            {'row_id': 'I-B', 'session_id': 'S-B', 'sender_bank_code': '058',
             'sender_account': 'ACC-2'},
            {'row_id': 'I-Q', 'session_id': 'S-A', 'sender_bank_code': '058',
             'sender_account': 'ACC-2'},
        ], source='in')
        r.load_outward([
            {'row_id': 'O-A', 'session_id': 'S-X', 'sender_account': 'ACC-1'},
            {'row_id': 'O-B', 'session_id': 'S-Y', 'sender_account': 'ACC-2'},
            {'row_id': 'O-C', 'session_id': 'S-A', 'sender_account': 'ACC-9'},
            {'row_id': 'O-D', 'session_id': 'S-B', 'sender_account': 'ACC-8'},
        ], source='out')
        return s, r

    def test_labels_learn_key_reliability(self):
        _s, r = self._built()
        # No labels yet: session and account both look equally plausible.
        blind = r.resolve('I-Q')
        self.assertEqual(blind.status, 'ambiguous')
        self.assertEqual({c.outward_ref for c in blind.candidates}, {'O-B', 'O-C'})
        r.confirm('I-A', 'O-A', source='bank_ops')
        r.confirm('I-B', 'O-B', source='bank_ops')
        r.reject('I-A', 'O-C', source='bank_ops')
        r.reject('I-B', 'O-D', source='bank_ops')
        learned = r.resolve('I-Q')
        self.assertEqual(learned.status, 'resolved', learned.reason)
        self.assertEqual(learned.best.outward_ref, 'O-B')
        self.assertEqual(learned.best.posterior, Fraction(81, 82))
        evidence = r.key_evidence()
        self.assertEqual(evidence['labels_used'], 4)
        self.assertTrue(evidence['keys']['session']['learned'])
        self.assertTrue(evidence['keys']['sender_account']['learned'])
        self.assertEqual(evidence['keys']['session']['lr_agree'], Fraction(1, 3))
        self.assertEqual(evidence['keys']['sender_account']['lr_agree'], 3)

    def test_leave_one_out_evaluation(self):
        _s, r = self._built()
        r.confirm('I-A', 'O-A', source='bank_ops')
        r.confirm('I-B', 'O-B', source='bank_ops')
        r.reject('I-A', 'O-C', source='bank_ops')
        r.reject('I-B', 'O-D', source='bank_ops')
        report = r.evaluate()
        self.assertEqual(report['n'], 2)
        self.assertEqual(report['correct'], 2)
        self.assertEqual(report['wrong'], 0)
        self.assertEqual(report['abstained'], 0)
        self.assertEqual(report['accuracy'], Fraction(1))
        self.assertEqual({d['best'] for d in report['details']}, {'O-A', 'O-B'})


class ResolverLifecycle(unittest.TestCase):
    def _built(self):
        s = Synthesis()
        r = CounterpartyResolver(s)
        banks = r.load_active_banks(BANKS, source='nip_activebanks')
        r.load_inward(INWARD, source='nip_inwardbuffer')
        outward = r.load_outward(OUTWARD, source='nip_outward')
        return s, r, banks, outward

    def test_withdrawal_reopens_resolutions(self):
        s, r, banks, outward = self._built()
        self.assertEqual(r.resolve('IN-1').status, 'resolved')
        s.withdraw(banks, 'nip_activebanks')
        rejected = r.resolve('IN-1')
        self.assertEqual(rejected.status, 'rejected')
        self.assertEqual(rejected.bank_status, 'unknown')
        self.assertIn('not in the active-bank directory', rejected.reason)
        r.load_active_banks(BANKS, source='nip_activebanks')   # correction
        self.assertEqual(r.resolve('IN-1').status, 'resolved')
        s.withdraw(outward, 'nip_outward')
        self.assertEqual(r.resolve('IN-1').status, 'unresolved')

    def test_directory_refresh_supersedes_previous_snapshot(self):
        s, r, _banks, _outward = self._built()
        self.assertEqual(r.resolve('IN-3').bank_status, 'inactive')
        refreshed = [
            {'bank_code': '058', 'bank_name': 'GTBank', 'active': 'Y'},
            {'bank_code': '057', 'bank_name': 'Zenith Bank', 'active': 'Y'},
            {'bank_code': '033', 'bank_name': 'UBA', 'active': 'Y'},
        ]
        refresh = r.load_active_banks(refreshed, source='nip_activebanks:refresh')
        res = r.resolve('IN-3')
        self.assertEqual(res.bank_status, 'active')
        self.assertEqual(res.status, 'unresolved')   # no outward candidate
        s.withdraw(refresh, 'nip_activebanks:refresh')
        self.assertEqual(r.resolve('IN-3').bank_status, 'inactive')

    def test_journal_round_trip(self):
        s, r, _banks, _outward = self._built()
        r.confirm('IN-1', 'OUT-1', source='bank_ops')
        before = r.resolve('IN-1')
        data = json.loads(json.dumps(s.events))
        rebuilt = CounterpartyResolver(Synthesis(data))
        after = rebuilt.resolve('IN-1')
        self.assertEqual(after.status, before.status)
        self.assertEqual(after.candidates[0].outward_ref, before.candidates[0].outward_ref)
        self.assertEqual(after.candidates[0].posterior, before.candidates[0].posterior)
        self.assertEqual(json.loads(json.dumps(rebuilt.synthesis.events)), data)

    def test_custom_column_mapping(self):
        s = Synthesis()
        r = CounterpartyResolver(s, columns={
            'active_banks': {'bank_code': 'CODE', 'active': 'STATE'},
            'inward': {'row_id': 'ID', 'ref': 'SESS', 'sender_bank': 'SND_BANK',
                       'sender_account': 'SND_ACCT', 'sender_name': 'SND_NAME',
                       'amount': 'AMT', 'currency': 'CCY', 'date': 'TS'},
            'outward': {'row_id': 'ID', 'ref': 'SESS', 'sender_account': 'SND_ACCT',
                        'sender_name': 'SND_NAME', 'amount': 'AMT',
                        'currency': 'CCY', 'date': 'TS'},
        })
        r.load_active_banks([{'CODE': '058', 'STATE': 'ACTIVE'}], source='dir')
        r.load_inward([{'ID': 'IN-1', 'SESS': 'S-1', 'AMT': '100', 'CCY': 'NGN',
                        'SND_BANK': '058', 'SND_ACCT': 'A1', 'SND_NAME': 'A B',
                        'TS': '2026-02-01T10:00:00'}], source='in')
        r.load_outward([{'ID': 'OUT-1', 'SESS': 'S-1', 'AMT': '100', 'CCY': 'NGN',
                         'SND_ACCT': 'A1', 'SND_NAME': 'A B',
                         'TS': '2026-02-01T10:00:00'}], source='out')
        res = r.resolve('IN-1')
        self.assertEqual(res.status, 'resolved', res.reason)
        self.assertEqual(res.best.outward_ref, 'OUT-1')


if __name__ == '__main__':
    unittest.main()
