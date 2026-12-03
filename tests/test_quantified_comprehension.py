"""Native quantifier domains retain typed states without creating witnesses."""
import unittest

from cemm_grounded import Engine, Ref, Form, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import Var


class QuantifiedComprehension(unittest.TestCase):
    def test_typed_property_quantifiers_reuse_native_binders(self):
        with Engine(diagnostics=False) as engine:
            source=ContinuousMeaning(engine,situated=True,incremental=True)
            source.append('Every router is blue.')
            v=Var('r','entity')
            blue=atom('state',subject=v,dimension='color',value=Ref('blue','color'))
            universal=Form('forall',(blue,),v,Ref('router','kind'))
            self.assertEqual(source.ask_meaning(universal)['status'],'supported')
            self.assertEqual(source.converse('Is every router blue?')['status'],'supported')
            self.assertEqual(source.converse('Is every router red?')['status'],'unknown')
            self.assertFalse(source.inspect()['consensus']['semantic_dependencies']['identities'])
            self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)

    def test_existential_does_not_become_universal_or_pick_an_individual(self):
        with Engine(diagnostics=False) as engine:
            source=ContinuousMeaning(engine,situated=True,incremental=True)
            source.append('Some routers are blue.')
            self.assertEqual(source.converse('Are some routers blue?')['status'],'supported')
            self.assertEqual(source.converse('Is every router blue?')['status'],'unknown')
            source.append('A router is warm.')
            self.assertEqual(source.converse('Is the router blue?')['status'],'unknown')
            self.assertFalse(engine.w.entities)

    def test_negative_enum_is_an_exclusion_not_another_color(self):
        with Engine(diagnostics=False) as engine:
            source=ContinuousMeaning(engine,situated=True,incremental=True)
            source.append('Every router is not blue.')
            self.assertEqual(source.converse('Is every router not blue?')['status'],'supported')
            self.assertEqual(source.converse('Is every router red?')['status'],'unknown')
            self.assertFalse(engine.w.events)


if __name__=='__main__':unittest.main()
