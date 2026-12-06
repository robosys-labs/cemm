"""A modal with an open attachment retains a scoped candidate and its source."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cemm_grounded import Engine, Form, Number, Ref, atom
from cemm_grounded.inspection import report
from cemm_grounded.model import decode


def read(engine, text, speaker='Dana', addressee='Ravi'):
    engine.read(text, speaker=speaker, addressee=addressee)
    return report(engine, lexical=False)['sources'][-1]


def action(frame, subject, kind):
    return atom(frame, subject=subject, object=Ref(kind, 'kind'))


def scope(op, content):
    return Form(op, (content,))


class QualifiedModalFragments(unittest.TestCase):
    def fragment(self, row):
        self.assertEqual(row['status'], 'partial', row)
        gaps = [gap for gap in row['gaps'] if gap['reason'] == 'unresolved_fragment:modal_attachment_scope']
        self.assertEqual(len(gaps), 1, row)
        return decode(gaps[0]['detail']['meaning']), decode(gaps[0]['detail']['attachment'])

    def test_exact_source_retains_bearer_theme_and_independent_attachment_span(self):
        text = 'I can receive emails with no problem.'
        with Engine(chronological=True) as engine:
            row = read(engine, text)
            root, fragment = self.fragment(row)
            self.assertEqual(root, fragment)
            self.assertFalse(row['claims'])
            receive = action('receive', engine.w.speaker, 'email')
            candidate = atom('modal_unspecified', form='can', content=receive)
            roles = dict(fragment.roles)
            self.assertEqual(roles['content'], candidate)
            self.assertEqual(roles['surface'], 'with no problem')
            start, end = text.index('with'), text.index('.')
            self.assertEqual((roles['start'], roles['end']), (Number(start), Number(end)))
            trace = engine.decoding_trace(row['input'])
            self.assertEqual(trace['outcome'], 'incomplete')
            self.assertTrue(any(e['stage'] == 'modal_attachment' and e['span'] == [start, end]
                                and e['disposition'] == 'selected' for e in trace['events']))
            for probe in [candidate, receive, scope('capable', receive), scope('permitted', receive),
                          scope('not', receive), action('receive', engine.w.addressee, 'email')]:
                self.assertEqual(engine.ask_meaning(probe)['status'], 'unknown', probe)
            self.assertEqual(engine.ask('Can I receive emails with no problem?')['status'], 'unknown')
            self.assertFalse(engine.w.events)

    def test_signed_modal_and_attachment_keep_separate_scopes_for_new_actor_and_action(self):
        examples = [
            ('You are not able to send files with a computer.', 'with a computer',
             lambda a: scope('not', scope('capable', a))),
            ('You are able to not send files without a printer.', 'without a printer',
             lambda a: scope('capable', scope('not', a))),
            ('You are allowed to send files with a computer.', 'with a computer',
             lambda a: scope('permitted', a)),
            ('You are allowed to send files without printers.', 'without printers',
             lambda a: scope('permitted', a)),
            ('You cannot send files without a printer.', 'without a printer',
             lambda a: atom('modal_unspecified', form='can', content=a, negated=True)),
        ]
        for text, qualifier, modal in examples:
            with self.subTest(text=text), Engine(chronological=True, diagnostics=False) as engine:
                row = read(engine, text, speaker='Ada', addressee='Nico')
                _, fragment = self.fragment(row)
                send = action('send', engine.w.addressee, 'file')
                self.assertEqual(dict(fragment.roles)['content'], modal(send))
                self.assertEqual(dict(fragment.roles)['surface'], qualifier)
                self.assertEqual(engine.ask_meaning(modal(send))['status'], 'unknown')
                self.assertEqual(engine.ask_meaning(send)['status'], 'unknown')
                self.assertFalse(engine.w.events)

    def test_condition_question_and_independent_contrast_keep_ownership(self):
        with Engine(chronological=True, diagnostics=False) as engine:
            row = read(engine, 'If I am able to send files with a computer, I am allowed to receive emails.')
            root, fragment = self.fragment(row)
            receive = scope('permitted', action('receive', engine.w.speaker, 'email'))
            self.assertEqual(root, Form('if', (fragment, receive)))
            self.assertEqual(engine.ask_meaning(receive)['status'], 'unknown')
            self.assertFalse(row['claims'])
        with Engine(chronological=True, diagnostics=False) as engine:
            row = read(engine, 'Can you send files without a printer?')
            root, fragment = self.fragment(row)
            self.assertEqual(root, scope('question', fragment))
            self.assertEqual(dict(fragment.roles)['content'],
                             atom('modal_unspecified', form='can', content=action('send', engine.w.addressee, 'file')))
            self.assertFalse(row['claims'])
        with Engine(chronological=True, diagnostics=False) as engine:
            row = read(engine, 'I am able to send files with a computer but I am not allowed to receive emails.')
            root, fragment = self.fragment(row)
            self.assertEqual(root.op, 'contrast')
            self.assertEqual(dict(root.args[0].roles)['content'], fragment)
            receive = scope('not', scope('permitted', action('receive', engine.w.speaker, 'email')))
            answer = engine.ask_meaning(receive)
            self.assertEqual(answer['status'], 'supported')
            self.assertTrue(engine.verify_support(answer))
            self.assertEqual(engine.ask_meaning(dict(fragment.roles)['content'])['status'], 'unknown')
            self.assertFalse(engine.w.events)

    def test_only_structurally_bounded_suffix_recovers_and_required_roles_stay_required(self):
        for text in ['I can receive emails gibberish.', 'I can receive with a printer.',
                     'I can receive emails with.', 'I can receive emails with if you send files.']:
            with self.subTest(text=text), Engine(chronological=True, diagnostics=False) as engine:
                row = read(engine, text)
                self.assertFalse(any(g['reason'] == 'unresolved_fragment:modal_attachment_scope' for g in row['gaps']))
                self.assertFalse(row['claims'])
        with Engine(chronological=True, diagnostics=False) as engine:
            row = read(engine, 'I am able to send files.')
            self.assertEqual(row['status'], 'grounded')
            send = action('send', engine.w.speaker, 'file')
            answer = engine.ask_meaning(scope('capable', send))
            self.assertEqual(answer['status'], 'supported')
            self.assertTrue(engine.verify(answer))
            self.assertEqual(engine.ask_meaning(send)['status'], 'unknown')

    def test_declared_instrument_on_complete_reading_has_priority(self):
        with Engine(chronological=True, diagnostics=False) as engine:
            owner = read(engine, 'I have a computer.')
            instrument = dict(decode(owner['claims'][0]['meaning']).roles)['object']
            row = read(engine, 'I am able to see you with my computer.')
            see = atom('see', subject=engine.w.speaker, object=engine.w.addressee, instrument=instrument)
            self.assertEqual(row['status'], 'grounded')
            self.assertTrue(engine.verify(engine.ask_meaning(scope('capable', see))))
            self.assertEqual(engine.ask_meaning(see)['status'], 'unknown')

    def test_reopen_withdraw_and_later_explicit_source(self):
        with TemporaryDirectory() as folder:
            db = Path(folder) / 'episode.db'
            with Engine(db, chronological=True, diagnostics=False) as engine:
                row = read(engine, 'I am able to send files with my computer.')
                _, fragment = self.fragment(row)
                candidate = dict(fragment.roles)['content']
                self.assertEqual(engine.ask_meaning(candidate)['status'], 'unknown')
            with Engine(db, diagnostics=False) as engine:
                row = report(engine, lexical=False)['sources'][0]
                self.assertEqual(self.fragment(row)[1], fragment)
                read(engine, 'I am able to send files.')
                answer = engine.ask_meaning(candidate)
                self.assertEqual(answer['status'], 'supported')
                self.assertTrue(engine.verify_support(answer))
                self.assertEqual(engine.ask_meaning(candidate, at=1)['status'], 'unknown')
                engine.withdraw(2)
                self.assertEqual(engine.ask_meaning(candidate)['status'], 'unknown')
                engine.withdraw(1)
                self.assertFalse(engine.w.gaps)
