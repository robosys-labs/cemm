"""Independent source siblings retain local scope and unresolved operands."""
import unittest

from cemm_grounded import Engine,atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.language import Grounder
from cemm_grounded.model import Atom,Form,Ref
from cemm_grounded.grounding import atoms


def bare(node):
    while isinstance(node,Atom) and node.predicate=='qualified':node=dict(node.roles)['content']
    return node


def reader(engine,source):
    session=ContinuousMeaning(engine,situated=True,incremental=True,relational_composition=True)
    session.append(source)
    return session


class CoordinationScopeM119(unittest.TestCase):
    def test_finite_sibling_ends_example_list_without_releasing_example_scope(self):
        source='A device may be something like a box or reading a report, and a machine is blue.'
        with Engine(diagnostics=False) as engine:
            world=engine.w.fork();world.continuous_partial=True;world.situated_reading=True
            node,occurrence=Grounder(world).decode(source);root=bare(node)
            self.assertFalse(occurrence);self.assertEqual(root.op,'and')
            left,right=map(bare,root.args)
            self.assertEqual(left.predicate,'modal_unspecified')
            self.assertEqual(dict(left.roles)['form'],'may')
            illustration=dict(left.roles)['content']
            self.assertEqual(illustration.predicate,'illustrated')
            self.assertTrue(any(a.predicate=='activity_content' for a in atoms(illustration)))
            self.assertEqual(right.predicate,'state')
            self.assertFalse(world.entities);self.assertFalse(world.events)
            session=reader(engine,source)
            self.assertEqual(session.converse('Is the machine blue?')['status'],'supported')
            self.assertEqual(session.ask_meaning(illustration)['status'],'unknown')
            self.assertEqual(session.ask_meaning(atom('isa',subject=Ref('box','kind'),kind=Ref('device','kind')))['status'],'unknown')
            self.assertEqual(session.converse('Does a person read a report?')['status'],'unknown')
            # A valid activity or relative nominal after the same delimiter
            # remains an example; its internal predicate is not a sibling.
            for member,predicate in (('reading a report','activity_content'),
                                     ('a machine that is blue','restricted')):
                text='A device may be something like a box or a cup, and '+member+'.'
                world=engine.w.fork();world.continuous_partial=True;world.situated_reading=True
                node,_=Grounder(world).decode(text)
                self.assertEqual(node.predicate,'modal_unspecified')
                examples=dict(dict(node.roles)['content'].roles)['examples']
                self.assertEqual(examples.op,'and');self.assertEqual(len(examples.args),3)
                self.assertTrue(any(a.predicate==predicate for a in atoms(examples)))
                session.replace(text)
                self.assertEqual(session.converse('Is the machine blue?')['status'],'unknown')
                self.assertFalse(world.entities);self.assertFalse(world.events)
            self.assertFalse(engine.w.entities);self.assertFalse(engine.w.claims);self.assertFalse(engine.w.events)

    def test_scoped_activity_survives_unresolved_definite_in_delimited_sibling(self):
        source=('Reading a report can help a technician check a sensor, '
                'and checking the sensor can help the technician repair a machine.')
        with Engine(diagnostics=False) as engine:
            world=engine.w.fork();world.continuous_partial=True;world.situated_reading=True
            node,occurrence=Grounder(world).decode(source);root=bare(node)
            self.assertFalse(occurrence);self.assertIsInstance(root,Form);self.assertEqual(root.op,'and')
            left,right=map(bare,root.args)
            self.assertEqual(left.op,'possible');self.assertEqual(left.args[0].predicate,'facilitate')
            self.assertEqual(right.predicate,'unresolved_fragment')
            fields=dict(right.roles)
            self.assertEqual(fields['reason'],'coordinated_clause:missing_reference:sensor')
            self.assertEqual(source[int(fields['start'].value):int(fields['end'].value)],fields['surface'])
            self.assertFalse(world.entities);self.assertEqual(world.claims,engine.w.claims);self.assertFalse(world.events)
            session=reader(engine,source)
            self.assertEqual(session.converse('Can reading a report help a technician check a sensor?')['status'],'supported')
            self.assertEqual(session.converse('Does reading a report help a technician check a sensor?')['status'],'unknown')
            self.assertEqual(session.converse('Does a technician check a sensor?')['status'],'unknown')

    def test_scoped_sibling_cannot_supply_a_definite_witness(self):
        source='A child might open a box, and the box is blue.'
        with Engine(diagnostics=False) as engine:
            world=engine.w.fork();world.continuous_partial=True;world.situated_reading=True
            node,_=Grounder(world).decode(source)
            left,right=map(bare,bare(node).args)
            self.assertEqual(left.op,'possible')
            self.assertEqual(dict(right.roles)['reason'],'coordinated_clause:scoped_witness_unresolved')
            self.assertFalse(world.entities);self.assertFalse(world.events)
            session=reader(engine,source)
            self.assertEqual(session.converse('Is the box blue?')['status'],'unknown')
            self.assertEqual(session.converse('Does a child open a box?')['status'],'unknown')

    def test_explicit_sibling_keeps_its_scope_inside_outer_condition(self):
        with Engine(diagnostics=False) as engine:
            session=reader(engine,'A child might open a box, and a machine is cold.')
            self.assertEqual(session.converse('Is the machine cold?')['status'],'supported')
            self.assertEqual(session.converse('Does the child open a box?')['status'],'unknown')
            session=reader(engine,'A child does not open a box, and a machine is cold.')
            self.assertEqual(session.converse('Is the machine cold?')['status'],'supported')
            self.assertEqual(session.converse('Does the child open a box?')['status'],'denied')
            source='If a child is warm, a dog might open a box, and a machine is cold.'
            world=engine.w.fork();world.continuous_partial=True;world.situated_reading=True
            node,_=Grounder(world).decode(source)
            self.assertEqual(node.op,'if');self.assertEqual(bare(node.args[1]).op,'and')
            session=reader(engine,source)
            self.assertEqual(session.converse('Is the machine cold?')['status'],'unknown')
            self.assertEqual(session.converse('Does a dog open a box?')['status'],'unknown')
            self.assertFalse(engine.w.events)

    def test_marked_unknown_first_clause_reuses_its_owned_controller(self):
        source='A worker zerns a crate beside a gate and then carries a bag to a room.'
        with Engine(diagnostics=False) as engine:
            world=engine.w.fork();world.continuous_partial=True;world.situated_reading=True
            node,_=Grounder(world).decode(source);root=bare(node)
            self.assertEqual(root.op,'and')
            left,right=map(bare,root.args);left_roles=dict(left.roles)
            self.assertEqual(left.predicate,'unresolved_action');self.assertEqual(left_roles['object'],Ref('crate','kind'))
            self.assertEqual(dict(left_roles['attachment'].roles),{'marker':'beside','value':Ref('gate','kind')})
            motions=[a for a in atoms(right) if a.predicate=='move']
            self.assertEqual(len(motions),1)
            self.assertEqual(dict(motions[0].roles)['subject'],left_roles['subject'])
            self.assertFalse(any(a.predicate in {'in','located'} for a in atoms(left)))
            self.assertFalse(world.events);self.assertFalse(world.entities)
            session=reader(engine,source+' The bag is blue.')
            self.assertEqual(session.converse('What does the worker zern?')['status'],'partial_description')
            self.assertEqual(session.converse('Is the bag blue?')['status'],'supported')


if __name__=='__main__':unittest.main()
