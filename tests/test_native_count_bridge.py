import unittest

from cemm_grounded import Engine, Ref, Var, atom
from cemm_grounded.measurements import measured, constraint


def amount(owner, kind):
    return atom('property_of', property=Ref('amount','kind'),
                subject=atom('possessed', subject=kind, owner=owner))


class NativeCountBridge(unittest.TestCase):
    def test_both_entries_describe_the_same_comparison_without_creating_a_number(self):
        with Engine(chronological=True) as e:
            e.read('Esi has more messages than Jo.')
            people = {v.label:r for r,v in e.w.entities.items()}
            first, second = people['esi'], people['jo']
            kind = Ref('message','kind')
            query = atom('ordered_comparison', left=amount(first,kind), right=amount(second,kind),
                         order=Ref('greater','order'))
            self.assertTrue(e.verify(e.ask_meaning(query)))
            measures = constraint(measured(first,kind,counted=True),'gt',measured(second,kind,counted=True))
            self.assertTrue(e.verify(e.ask_meaning(measures)))
            self.assertFalse(e.verify_support(e.ask('How many messages does Esi have?')))
            e.withdraw(1)
            self.assertFalse(e.verify_support(e.ask_meaning(query)))

    def test_a_mass_noun_and_a_measured_offset_keep_their_native_distinctions(self):
        with Engine(chronological=True) as e:
            e.read('I have more water than you.', speaker='Marin', addressee='Lia')
            kind = Ref('water','kind')
            ordered = atom('ordered_comparison', left=amount(e.w.speaker,kind), right=amount(e.w.addressee,kind),
                           order=Ref('greater','order'))
            self.assertTrue(e.verify(e.ask_meaning(ordered)))
            discrete = constraint(measured(e.w.speaker,kind,counted=True),'gt',
                                  measured(e.w.addressee,kind,counted=True))
            self.assertFalse(e.verify_support(e.ask_meaning(discrete)))
            self.assertFalse(e.verify_support(e.ask_meaning(atom('count',subject=e.w.speaker,object=kind,count=Var('n','number')))))
        with Engine(chronological=True) as e:
            e.read('Jo has six more bags than Eva.')
            self.assertTrue(e.verify(e.ask('Does Jo have more bags than Eva?')))
            self.assertFalse(e.verify_support(e.ask('How many bags does Jo have?')))
