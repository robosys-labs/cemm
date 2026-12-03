"""General source composition with explicit semantic and scope controls."""
import unittest

from cemm_grounded import Engine, Ref, Form, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import Number, Var, decode


def reader(engine, text):
    source=ContinuousMeaning(engine,situated=True,incremental=True)
    source.append(text)
    return source


def supported(answer):
    return answer['status']=='supported' or answer['status']=='probable' and answer.get('answer_status')=='supported'


class BroadComposition(unittest.TestCase):
    def test_initials_are_local_name_punctuation_not_source_boundaries(self):
        from cemm_grounded.reading import split_units
        self.assertEqual(len(split_units('P. Q. Stone is warm. A box is blue.')),2)
        self.assertEqual(len(split_units('A child met P. Q. Stone. A box is blue.')),2)
        self.assertEqual(len(split_units('A child chose A. Then a box opened.')),2)

    def test_explicit_category_examples_survive_open_list_member(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'Examples of a device include an amber relay, a quartz vane, and a blork that daxes a nerm.')
            for label in ('amber relay','quartz vane'):
                self.assertTrue(supported(source.ask_meaning(atom('isa',subject=Ref(label,'kind'),kind=Ref('device','kind')))))
            self.assertFalse(supported(source.ask_meaning(atom('isa',subject=Ref('blork','kind'),kind=Ref('device','kind')))))
            self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)

    def test_inclusion_and_possible_examples_do_not_assert_taxonomy(self):
        with Engine(diagnostics=False) as engine:
            for text,member,target in (
                ('Containers include things like handles.','handle','container'),
                ('Examples of a device do not include a glinter.','glinter','device'),
                ('Examples of a device include a glinter or a blixer.','glinter','device'),
                ('Examples of a device include a glinter or a blixer, and a nerm.','glinter','device'),
                ('A device may be something like a glinter or a blixer.','glinter','device')):
                source=reader(engine,text)
                meaning=atom('isa',subject=Ref(member,'kind'),kind=Ref(target,'kind'))
                self.assertFalse(supported(source.ask_meaning(meaning)),text)
                self.assertFalse(supported(source.ask_meaning(Form('not',(meaning,)))),text)
            self.assertFalse(engine.w.claims)

    def test_opaque_marked_operands_do_not_erase_controller_or_invent_roles(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A nerm blorks from a box to a room.')
            reference=decode(source.describe('nerm')['reference'])
            answer=source.ask_meaning(atom('unresolved_action',surface='blorks',subject=Var('answer','any')))
            self.assertEqual(answer['status'],'partial_description')
            self.assertEqual(decode(answer['bindings'][0]['answer']),reference)
            self.assertEqual(source.ask_meaning(atom('go',subject=reference,destination=Var('answer','any')))['status'],'unknown')
            self.assertEqual(source.ask_meaning(atom('unresolved_action',surface='blorks',subject=reference,origin=Var('answer','any')))['status'],'unknown')
            self.assertFalse(engine.w.events);self.assertFalse(engine.w.claims)

    def test_opaque_measurement_retains_exact_value_and_reference(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A nerm is 7 blips in span. The nerm is blue.')
            reference=decode(source.describe('nerm')['reference'])
            query=atom('unresolved_property',subject=reference,surface='span',value=Var('answer','any'))
            answer=source.ask_meaning(query)
            self.assertEqual(answer['status'],'partial_description')
            self.assertEqual(decode(answer['bindings'][0]['answer']),Number(7,'blips'))
            self.assertEqual(source.ask_meaning(query,mode='strict')['status'],'unknown')
            self.assertTrue(supported(source.converse('Is the nerm blue?')))
            source.replace('A nerm is 8 blips in span. The nerm is blue.')
            self.assertEqual(decode(source.describe('nerm')['reference']),reference)
            self.assertEqual(decode(source.ask_meaning(query)['bindings'][0]['answer']),Number(8,'blips'))
            self.assertNotIn('span',engine.w.seed['dimensions'])
            self.assertFalse(engine.w.events);self.assertFalse(engine.w.claims)

    def test_measurement_scope_never_becomes_unqualified_value(self):
        with Engine(diagnostics=False) as engine:
            for text in ('A nerm was 7 blips in span.','A nerm is not 7 blips in span.',
                         'A nerm might be 7 blips in span.',
                         'If a nerm is 7 blips in span, water is warm.',
                         'Alice says, "A nerm is 7 blips in span."'):
                source=reader(engine,text)
                # Leave the subject open too: no naked measurement of any
                # participant is licensed by these owning scopes.
                query=atom('unresolved_property',subject=Var('owner','any'),surface='span',value=Var('answer','any'))
                self.assertEqual(source.ask_meaning(query)['status'],'unknown',text)
            self.assertFalse(engine.w.events)

    def test_parenthetical_quantity_is_not_an_asserted_conversion(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A chamber is 9 cubits (4 meters) in span.')
            reference=decode(source.describe('chamber')['reference'])
            query=atom('unresolved_property',subject=reference,surface='span',value=Var('answer','any'))
            answer=source.ask_meaning(query)
            self.assertEqual(answer['status'],'partial_description')
            self.assertEqual(decode(answer['bindings'][0]['answer']),Number(9,'cubits'))
            self.assertEqual(source.ask_meaning(atom('equal',left=Number(9,'cubits'),right=Number(4,'m')))['status'],'unknown')
            self.assertNotIn('cubits',engine.w.seed['quantity_surfaces'])

    def test_parenthetical_measurement_stays_with_passive_participant(self):
        from cemm_grounded.grounding import atoms
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A core is blue. It is frinted by a liquid shell 7 blips (2 meters) thick.')
            answer=source.converse('What frints the core?')
            self.assertEqual(answer['status'],'partial_description')
            description=decode(answer['bindings'][0]['answer'])
            values=[dict(n.roles) for n in atoms(description) if n.predicate=='unresolved_property']
            self.assertTrue(any(r.get('value')==Number(7,'blips') and r.get('alternate_value')==Number(2,'m') for r in values))
            self.assertFalse(engine.w.events);self.assertFalse(engine.w.claims)

    def test_known_measurement_uses_existing_unit_contract(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A box is 4000 grams in mass.')
            reference=decode(source.describe('box')['reference'])
            answer=source.ask_meaning(atom('state',subject=reference,dimension='mass',value=Var('answer','any')))
            self.assertTrue(supported(answer))
            self.assertEqual(decode(answer['native_answer']['bindings'][0]['answer']),Number(4,'kg'))
            self.assertFalse(engine.w.claims);self.assertFalse(engine.w.events)

    def test_negative_measurement_does_not_negate_nominal_adjectives(self):
        from cemm_grounded.language import Grounder
        from cemm_grounded.composition import measured_description
        with Engine(diagnostics=False) as engine:
            for tense in ('is','was'):
                text=f'The blue, metal container {tense} not 7 blips in span.'
                trial=engine.w.fork();trial.chronological=False
                grounder=Grounder(trial)
                node,_=measured_description(grounder,grounder.tokens(text.rstrip('.')),text)
                if tense=='was':
                    self.assertEqual(node.op,'past');node=node.args[0]
                self.assertEqual(node.op,'and')
                negative=node.args[0]
                self.assertEqual(negative.op,'not')
                self.assertEqual(negative.args[0].predicate,'unresolved_property')
                self.assertEqual(node.args[1].predicate,'state')
                self.assertEqual(dict(node.args[1].roles)['value'],Ref('blue','color'))
            source=reader(engine,'A blue, box is not 7 kilograms (7000 grams) in mass.')
            self.assertTrue(supported(source.converse('Is the box blue?')))
            self.assertFalse(supported(source.converse('Is the box 7 kilograms in mass?')))
            self.assertFalse(engine.w.events);self.assertFalse(engine.w.claims)

    def test_narrative_temporal_condition_retains_past_and_local_scope(self):
        with Engine(diagnostics=False) as engine:
            for connector in ('As','When','While'):
                source=reader(engine,f'{connector} water was warm, a machine frints food.')
                self.assertTrue(supported(source.converse('Was water warm?')),connector)
                self.assertFalse(supported(source.converse('Is water warm?')),connector)
            source=reader(engine,'As water might be warm, a machine frints food.')
            self.assertFalse(supported(source.converse('Is water warm?')))
            source=reader(engine,'As water was not warm, a machine frints food.')
            self.assertFalse(supported(source.converse('Was water warm?')))
            self.assertFalse(engine.w.events)

    def test_present_temporal_participle_does_not_assert_its_condition(self):
        with Engine(diagnostics=False) as engine:
            closed=Form('not',(atom('state',subject=Ref('box','kind'),dimension='open',value=True),))
            for connector in ('When','While','As'):
                source=reader(engine,f'{connector} a box is closed, water is warm.')
                self.assertEqual(source.ask_meaning(closed)['status'],'unknown',connector)
                self.assertFalse(supported(source.converse('Is water warm?')),connector)
            self.assertFalse(engine.w.events);self.assertFalse(engine.w.claims)


if __name__=='__main__':unittest.main()
