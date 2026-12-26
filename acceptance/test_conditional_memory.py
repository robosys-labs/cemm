import unittest

from cemm_sapiens import BeliefKernel, ConditionalRule, Epistemic, Evidence


class ConditionalMemoryAcceptance(unittest.TestCase):
    def test_rule_is_scoped_serialized_and_source_retractable(self):
        kernel=BeliefKernel()
        child=kernel.new_entity('child',('person',))
        food=kernel.new_entity('food',('food',))
        proof=(Evidence('lesson/conditional','language'),)
        hungry=kernel.add_frame('hungry',{'subject':child},phase='habitual',
                                modality=Epistemic.REPORTED,evidence=proof)
        eat=kernel.add_frame('eat',{'subject':child,'object':food},phase='habitual',
                            modality=Epistemic.REPORTED,evidence=proof)
        rule=kernel.add_conditional((hungry.identity,),(eat.identity,),
                                    mode='when',evidence=proof)
        self.assertIsInstance(rule,ConditionalRule)
        self.assertFalse(any(x.relation=='eat' for x in kernel.states))

        restored=BeliefKernel.load(kernel.export())
        self.assertEqual(restored.conditionals[rule.identity].antecedents,
                         (hungry.identity,))
        restored.retract('lesson')
        self.assertFalse(restored.conditionals)

    def test_condition_is_not_misrepresented_as_cause(self):
        kernel=BeliefKernel()
        actor=kernel.new_entity('actor',('person',))
        proof=(Evidence('habit','language'),)
        awake=kernel.add_frame('awake',{'subject':actor},phase='habitual',evidence=proof)
        read=kernel.add_frame('read',{'subject':actor},phase='habitual',evidence=proof)
        kernel.add_conditional((awake.identity,),(read.identity,),evidence=proof)
        self.assertFalse(kernel.causes)
        self.assertFalse(kernel.causal_paths(awake.identity,read.identity))


if __name__=='__main__':
    unittest.main()
