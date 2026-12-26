from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cemm_sapiens import Sapiens
from cemm_sapiens.nucleus import BeliefKernel


class NativeVoiceTests(unittest.TestCase):
    def test_active_and_passive_preserve_different_role_structures(self):
        active=Sapiens().read('The lion caught the gazelle in a net.',source='active')
        event=next(c for c in active.current.claims if c.op=='catch')
        self.assertEqual({k:active.current.display(v) for k,v in event.roles},
                         {'actor':'lion','item':'gazelle','location':'net','relation':'in'})
        self.assertFalse(event.missing_roles)

        passive=Sapiens().read('The lion was caught in a net.',source='passive')
        event=next(c for c in passive.current.claims if c.op=='catch')
        self.assertEqual(event.phase,'completed')
        self.assertEqual(event.missing_roles,('actor',))
        self.assertEqual({k:passive.current.display(v) for k,v in event.roles},
                         {'item':'lion','location':'net','relation':'in'})
        answer=passive.decide('Who caught the lion?')
        self.assertEqual(answer.status,'unresolved')
        self.assertEqual(answer.missing,('unknown actor of catch',))

    def test_passive_is_event_plus_resulting_patient_state(self):
        child=Sapiens().read('The lion was caught in a net.',source='story')
        lion,=child.current.resolve('lion',False)
        condition=child.current.state('condition',lion)
        location=child.current.state('location',lion)
        self.assertEqual(child.current.display(condition[0].value),'caught')
        self.assertEqual(child.current.display(location[0].value),'net')
        self.assertEqual(child.decide('Where was the lion caught?').value,'net')
        self.assertEqual(child.decide('What was caught?').value,'lion')

    def test_agent_phrase_ends_before_later_location(self):
        child=Sapiens().read(
            'The lion was caught by a hunter in a net.',source='story')
        self.assertEqual(child.decide('Who caught the lion?').value,'hunter')
        event=next(c for c in child.current.claims if c.op=='catch')
        self.assertEqual(dict((k,child.current.display(v)) for k,v in event.roles),
                         {'actor':'hunter','item':'lion','location':'net','relation':'in'})

    def test_progressive_is_not_passive_or_completed(self):
        child=Sapiens().read(
            'The lion was catching the gazelle in a net.',source='story')
        event=next(c for c in child.current.claims if c.op=='catch')
        self.assertEqual(event.phase,'ongoing')
        self.assertFalse(event.missing_roles)
        lion,=child.current.resolve('lion',False)
        self.assertFalse(child.current.state('condition',lion))

    def test_irregular_form_role_and_gap_survive_checkpoint(self):
        child=Sapiens().read('The mouse was bitten by the dog.',source='story')
        self.assertTrue(child.language.lexicon.word('bitten').has('form:completed'))
        with TemporaryDirectory() as folder:
            path=Path(folder)/'voice.json'
            child.save(path)
            restored=Sapiens.load(path)
        self.assertEqual(restored.decide('Who bit the mouse?').value,'dog')

    def test_native_gap_survives_kernel_serialization(self):
        child=Sapiens().read('The lion was caught in a net.',source='story')
        restored=BeliefKernel.load(child.nucleus.export())
        event=next(x for x in restored.events if x.operator=='catch')
        self.assertEqual(event.missing_roles,('actor',))
        self.assertEqual(restored.frames['frame:'+event.identity].missing_roles,('actor',))


if __name__=='__main__':unittest.main()
