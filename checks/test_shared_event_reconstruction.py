"""Autonomous reconstruction of shared executable event structures.

An unfamiliar operator repeated across episodes with varied participants
and consistent later state changes must align to the known operator whose
own episodes share the same role-relative effect pattern, and the aligned
form must then execute in new episodes.  Promotion requires independent
bindings, is blocked when role filler signatures are indistinguishable
with abundant episodes, and is revoked when supporting sources retract.
Aligned rival trials never serve as prototype evidence for themselves.
"""
import unittest

from cemm_sapiens import Sapiens
from cemm_sapiens.schema_algebra import SchemaAtom, SchemaTrial, literal, port


def _transfer_episodes():
    return [
        'Mia glorped the coin to Leo. Leo owned the coin. Mia did not own the coin.',
        'Ana glorped the parcel to Ben. Ben owned the parcel. Ana did not own the parcel.',
        'Sue glorped the ring to Tom. Tom owned the ring. Sue did not own the ring.',
        'Kim glorped the book to Joe. Joe owned the book. Kim did not own the book.',
        'Mia gave the cup to Leo. Leo owned the cup. Mia did not own the cup.',
        'Ana gave the pen to Ben. Ben owned the pen. Ana did not own the pen.',
    ]


class SharedEventReconstructionTests(unittest.TestCase):
    def test_unknown_operator_aligns_and_executes_in_new_episode(self):
        model = Sapiens()
        for i, episode in enumerate(_transfer_episodes()):
            model.read(episode, source=f'ep{i}')
        posterior = model.language.operator_posteriors.get('glorpe')
        self.assertIsNotNone(posterior)
        self.assertEqual(posterior[0][0], 'give')
        learned = model.language.learned_effects.get('glorpe')
        self.assertIsNotNone(learned)
        patterns = learned[0]
        self.assertIn(('owner', 'item', 'to'), patterns)
        self.assertIn(('not:owner', 'item', 'actor'), patterns)

        model.read('Nia glorped the key to Omar.', source='new')
        gave = model.decide('Who gave the key to Omar?')
        self.assertEqual(gave.value, 'Nia')
        owned = model.decide('Who owned the key?')
        self.assertEqual(owned.value, 'Omar')

    def test_single_binding_never_promotes(self):
        model = Sapiens()
        model.read('Mia glorped the coin to Leo. Leo owned the coin. '
                   'Mia did not own the coin.', source='e0')
        model.read('Mia gave the cup to Leo. Leo owned the cup. '
                   'Mia did not own the cup.', source='e1')
        self.assertNotIn('glorpe', model.language.operator_posteriors)

    def test_prototype_and_episode_retraction_revoke_promotion(self):
        model = Sapiens()
        for i, episode in enumerate(_transfer_episodes()):
            model.read(episode, source=f'ep{i}')
        self.assertIn('glorpe', model.language.operator_posteriors)
        model.retract('ep4')
        model.retract('ep5')
        self.assertNotIn('glorpe', model.language.operator_posteriors)
        # The reconstructed effects themselves remain supported by the
        # glorped episodes; only the operator correspondence is revoked.
        self.assertIn('glorpe', model.language.learned_effects)
        for source in ('ep0', 'ep1', 'ep2', 'ep3'):
            model.retract(source)
        self.assertNotIn('glorpe', model.language.learned_effects)
        self.assertNotIn('glorpe', model.language.operator_posteriors)

    def test_indistinguishable_role_signatures_block_promotion(self):
        model = Sapiens()
        foil = [
            'Nia glorped basket to Leo. Leo owned basket. Nia did not own basket.',
            'Basket glorped Nia to Leo. Leo owned Nia. Basket did not own Nia.',
            'Nia glorped basket to Ben. Ben owned basket. Nia did not own basket.',
            'Basket glorped Nia to Ben. Ben owned Nia. Basket did not own Nia.',
            'Mia gave the cup to Leo. Leo owned the cup. Mia did not own the cup.',
            'Ana gave the pen to Ben. Ben owned the pen. Ana did not own the pen.',
        ]
        for i, episode in enumerate(foil):
            model.read(episode, source=f'f{i}')
        self.assertNotIn('glorpe', model.language.operator_posteriors)
        self.assertNotIn('glorpe', model.language.learned_effects)

    def test_reconstruction_from_injected_trials_is_language_general(self):
        model = Sapiens()
        memory = model.language.schema_memory

        def atom(predicate, subject, value, polarity=1):
            return SchemaAtom('result', literal(predicate),
                              (port(subject), port(value)), polarity)

        def trial(op, binding, source, occurrence, positive=(('owner', 'item', 'to'),),
                  negative=(('owner', 'item', 'actor'),)):
            atoms = tuple(atom(p, s, v) for p, s, v in positive)
            atoms += tuple(atom(p, s, v, -1) for p, s, v in negative)
            return SchemaTrial(op, tuple(k for k, _v in binding), atoms, source,
                               occurrence, tuple(binding), 1.0, 0.0,
                               (), '', (occurrence.split('.')[0],), (source,))

        memory.observe(trial('zorp', (('actor', 'uno'), ('item', 'kax'), ('to', 'dri')), 's1', 'a1.0'))
        memory.observe(trial('zorp', (('actor', 'vel'), ('item', 'mop'), ('to', 'san')), 's2', 'a2.0'))
        memory.observe(trial('give', (('actor', 'uno'), ('item', 'tuv'), ('to', 'san')), 's3', 'a3.0'))
        model.language._rebuild_operator_posteriors()
        posterior = model.language.operator_posteriors.get('zorp')
        self.assertIsNotNone(posterior)
        self.assertEqual(posterior[0][0], 'give')
        self.assertIn(('owner', 'item', 'to'),
                      model.language.learned_effects['zorp'][0])


if __name__ == '__main__':
    unittest.main()
