from unittest import TestCase

from cemm_sapiens import Epistemic, RelationalCognition, Sapiens


class FigurativeReasoningAcceptance(TestCase):
    def test_functional_metaphor_maps_relation_not_vehicle_properties(self):
        mind=Sapiens()
        mind.teach_concept('roof',types=('building_part',),
                           functions=(('protect','house'),),
                           properties=(('color','red'),),source='grounding')
        mind.teach_concept('hat',types=('clothing',),
                           functions=(('protect','head'),),
                           properties=(('material','cloth'),),source='grounding')
        result=mind.interpret_metaphor('A roof is a hat for a house.')
        self.assertEqual(result.status,'figurative')
        self.assertIn('protect',result.projected)
        self.assertIn('material',result.blocked)
        self.assertNotIn('material',result.projected)

    def test_nonsense_category_statement_remains_unresolved(self):
        mind=Sapiens()
        mind.teach_concept('roof',types=('building_part',),
                           functions=(('protect','house'),),source='g')
        mind.teach_concept('scissors',types=('tool',),
                           functions=(('cut','paper'),),source='g')
        self.assertEqual(mind.interpret_metaphor('A roof is scissors.').status,
                         'unresolved')

    def test_abstract_metaphor_uses_shared_flow_without_projecting_wetness(self):
        mind=Sapiens()
        mind.teach_concept('time',types=('abstract',),functions=('flow',),source='g')
        mind.teach_concept('river',types=('water',),functions=('flow',),
                           properties=(('wet','true'),),source='g')
        result=mind.interpret_metaphor('Time is a river.')
        self.assertEqual(result.status,'figurative')
        self.assertEqual(result.projected,('flow',))
        self.assertIn('wet',result.blocked)


class RiddleAcceptance(TestCase):
    def test_part_and_explicit_negative_capability_solve_basic_riddle(self):
        mind=Sapiens()
        mind.teach_concept('piano',types=('instrument',),parts=('key',),
                           capabilities=(('not','open lock'),'play music'),source='g')
        mind.teach_concept('door key',types=('tool',),
                           capabilities=('open lock',),source='g')
        result=mind.solve_riddle('What has keys but cannot open locks?')
        self.assertEqual((result.status,result.value),('solved','piano'))

    def test_clock_hands_are_not_person_hands(self):
        mind=Sapiens()
        mind.teach_concept('clock',types=('device',),parts=('hand',),
                           capabilities=(('not','clap'),),source='g')
        result=mind.solve_riddle('What has hands but cannot clap?')
        self.assertEqual(result.value,'clock')

    def test_missing_negative_evidence_does_not_become_closed_world_false(self):
        mind=Sapiens()
        mind.teach_concept('piano',parts=('key',),source='g')
        result=mind.solve_riddle('What has keys but cannot open locks?')
        self.assertEqual(result.status,'unknown')

    def test_two_complete_candidates_are_ambiguous(self):
        mind=Sapiens()
        for label in ('piano','keyboard'):
            mind.teach_concept(label,parts=('key',),
                               capabilities=(('not','open lock'),),source='g:'+label)
        result=mind.solve_riddle('What has keys but cannot open locks?')
        self.assertEqual(result.status,'ambiguous')
        self.assertIsNone(result.value)


class SimulationAcceptance(TestCase):
    def test_counterfactual_branch_does_not_overwrite_fact(self):
        mind=Sapiens(); ball=mind.nucleus.new_entity('ball')
        mind.nucleus.add_state('color',ball,'red')
        branch=mind.simulate(substitute=((('state','color',ball,'red'),
                                          ('state','color',ball,'blue')),),source='what-if')
        self.assertEqual(mind.nucleus.classify('color',ball,'red'),'supported')
        self.assertEqual(mind.nucleus.classify('color',ball,'blue'),'unknown')
        self.assertEqual(branch.kernel.classify('color',ball,'red'),'contradicted')
        counter=branch.kernel.state('color',ball,epistemic=(Epistemic.COUNTERFACTUAL,))
        self.assertEqual(counter[0][0],'blue')

