"""Shared lexical/recursive operands under real source and query scope."""
import unittest

from cemm_grounded import Engine, Ref, Var, Form, Number, atom, Gap
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.grounding import atoms, constraints
from cemm_grounded.language import Grounder, lexical_frame
from cemm_grounded.meaning_search import activate_source
from cemm_grounded.model import decode
from cemm_grounded.reasoning import free_vars


K=lambda name:Ref(name,'kind')


class ProseOperandsM119(unittest.TestCase):
    def test_activation_keeps_lexical_direction_and_explicit_endpoint(self):
        with Engine(diagnostics=False) as e:
            for source,direction,endpoint in [
                ('A box fell to the floor.','down','floor'),
                ('A box rose to the roof.','up','roof'),
            ]:
                w=e.w.fork();activated=activate_source(w,source)
                nodes=[decode(row['meaning']) for row in activated['role_frontier']['terms']]
                motion=[n for n in nodes if n.predicate=='motion']
                self.assertTrue(motion,source)
                self.assertTrue(any(dict(n.roles).get('direction')==Ref(direction,'direction')
                    and dict(n.roles).get('location')==K(endpoint) for n in motion),motion)
            with self.assertRaises(Gap):
                lexical_frame(e.w,'fell','motion',{'subject':K('box'),'direction':Ref('up','direction')})

    def test_endpoint_question_retains_direction_and_source_time(self):
        for source,verb,other,endpoint in [
            ('A box fell to the floor.','fall','rise','floor'),
            ('A box rose to the roof.','rise','fall','roof'),
        ]:
            with Engine(diagnostics=False) as e:
                reader=ContinuousMeaning(e.w,situated=True,incremental=True);reader.append(source)
                answer=reader.converse(f'Where did the box {verb}?')
                self.assertEqual(answer['status'],'supported',answer)
                self.assertEqual(decode(answer['native_answer']['bindings'][0]['answer']),K(endpoint))
                self.assertEqual(reader.converse(f'Where did the box {other}?')['status'],'unknown')
                self.assertEqual(reader.converse(f'Where does the box {verb}?')['status'],'unknown')
                self.assertFalse(e.w.events)

    def test_bare_destination_is_the_same_native_operand(self):
        with Engine(diagnostics=False) as e:
            source='A child goes home.'
            native=Grounder(e.w.fork()).decode(source)[0]
            activated=activate_source(e.w.fork(),source)
            candidates=[decode(row['meaning']) for row in activated['role_frontier']['terms']]
            self.assertIn(native,candidates)
            self.assertEqual(dict(native.roles)['destination'],K('home'))
            self.assertFalse(e.w.entities);self.assertFalse(e.w.events)

    def test_recursive_activity_has_english_and_native_access(self):
        with Engine(diagnostics=False) as e:
            e.read('Reading a book helps a person understand a topic.')
            for question in ['Does reading a book help a person understand a topic?',
                             'What helps a person understand a topic?',
                             'What does reading a book help a person understand?']:
                answer=e.ask(question)
                self.assertEqual(answer['status'],'supported',answer)
                self.assertTrue(e.verify(answer))
            answer=e.ask_meaning(atom('facilitate',subject=Var('activity','any'),
                effect=atom('understand',subject=K('person'),object=K('topic'))))
            self.assertEqual(answer['status'],'supported')
            activity=decode(answer['bindings'][0]['activity'])
            self.assertEqual(activity.predicate,'activity_content')
            self.assertFalse(free_vars(activity));self.assertTrue(constraints(e.w,activity))
            self.assertTrue(any(a.predicate=='read' for a in atoms(activity)))
            for question in ['Does a person read a book?','Does a person understand a topic?',
                             'Does reading a book help a person open a door?']:
                self.assertEqual(e.ask(question)['status'],'unknown')
            self.assertFalse(e.w.entities);self.assertFalse(e.w.events)

    def test_modal_and_negative_facilitation_do_not_admit_effect(self):
        with Engine(diagnostics=False) as e:
            reader=ContinuousMeaning(e.w,situated=True,incremental=True)
            reader.append('Reading a book can help you understand a topic.')
            self.assertEqual(reader.converse('Can reading a book help you understand a topic?')['status'],'supported')
            self.assertEqual(reader.converse('Does reading a book help you understand a topic?')['status'],'unknown')
            self.assertEqual(e.ask_meaning(atom('understand',subject=K('person'),object=K('topic')))['status'],'unknown')
            self.assertFalse(e.w.events)
        with Engine(diagnostics=False) as e:
            e.read('Checking a box does not help a person open a door.')
            self.assertEqual(e.ask('Does checking a box help a person open a door?')['status'],'denied')
            self.assertEqual(e.ask('Did a person open a door?')['status'],'unknown')
            n,_=Grounder(e.w.fork()).decode('Checking a box cannot help a person open a door.')
            self.assertEqual(n.predicate,'modal_unspecified')
            self.assertTrue(dict(n.roles)['negated'])
            self.assertFalse(e.w.events)

    def test_implicit_controller_stays_inside_facilitation(self):
        with Engine(diagnostics=False) as e:
            e.read('Checking a box helps to open a door.')
            answer=e.ask('Does checking a box help to open a door?')
            self.assertEqual(answer['status'],'supported',answer)
            self.assertEqual(e.ask('Did a person open a door?')['status'],'unknown')
            n,_=Grounder(e.w.fork()).decode('Checking a box helps to open a door.')
            self.assertEqual(n.predicate,'facilitate')
            self.assertEqual(dict(n.roles)['effect'].op,'exists')
            self.assertFalse(free_vars(n));self.assertFalse(e.w.entities);self.assertFalse(e.w.events)

    def test_knowledge_subject_keeps_unknown_interaction_and_marked_role(self):
        with Engine(diagnostics=False) as e:
            w=e.w.fork();g=Grounder(w)
            n,_=g.decode('Knowing what you spend on a book can help you prioritize a task.')
            self.assertEqual(n.op,'possible')
            self.assertEqual(n.args[0].predicate,'facilitate')
            all_atoms=list(atoms(n));predicates={a.predicate for a in all_atoms}
            self.assertTrue({'activity_content','selected_content','know','unresolved_action'}<=predicates)
            opens={dict(a.roles)['surface']:a for a in all_atoms if a.predicate=='unresolved_action'}
            self.assertEqual(set(opens),{'spend','prioritize'})
            marked=dict(dict(opens['spend'].roles)['attachment'].roles)
            self.assertEqual(marked,{'marker':'on','value':K('book')})
            self.assertFalse(free_vars(n));self.assertTrue(constraints(w,n))
            self.assertNotIn('spend',e.w.forms);self.assertNotIn('prioritize',e.w.forms)
            self.assertFalse(w.entities);self.assertFalse(w.events)
            reader=ContinuousMeaning(e,situated=True,incremental=True)
            reader.append('Knowing what you spend on a book can help you prioritize a task.')
            answer=reader.converse('Can knowing what you spend on a book help you prioritize a task?')
            self.assertEqual(answer['status'],'partial_description',answer)
            self.assertTrue(answer['matches_description']);self.assertFalse(answer['support_verified'])

    def test_nominal_list_keeps_restrictor_on_its_member(self):
        with Engine(diagnostics=False) as e:
            g=Grounder(e.w)
            text='a tool and a box that contains water'
            n=g.np(g.tokens(text),text,as_kind=True,concept=True,allow_new=False)
            self.assertEqual(n.predicate,'collection')
            members=[dict(x.roles)['subject'] for x in dict(n.roles)['content'].args]
            self.assertEqual(members[0],K('tool'))
            self.assertEqual(members[1].predicate,'restricted')
            restrictor=dict(members[1].roles)
            self.assertEqual(restrictor['subject'],K('box'))
            self.assertEqual(dict(restrictor['content'].roles)['subject'],K('box'))
            text='a box that contains water, a tool, and a book'
            with self.assertRaisesRegex(Gap,'nominal_relative_attachment_ambiguous'):
                g.np(g.tokens(text),text,as_kind=True,concept=True,allow_new=False)
            with self.assertRaisesRegex(Gap,'nominal_relative_attachment_ambiguous'):
                text='a box that contains water, oil, and sand'
                g.np(g.tokens(text),text,as_kind=True,concept=True,allow_new=False)
            with self.assertRaises(Gap):
                text='a tool and a person opens a door'
                g.np(g.tokens(text),text,as_kind=True,concept=True,allow_new=False)

    def test_unknown_interaction_keeps_coordinated_operand(self):
        with Engine(diagnostics=False) as e:
            g=Grounder(e.w.fork());n,_=g.decode('A child takes a cup and a box.')
            self.assertEqual(n.predicate,'unresolved_action')
            self.assertEqual(dict(n.roles)['surface'],'takes')
            self.assertEqual(dict(n.roles)['object'].predicate,'collection')
            self.assertNotIn('takes',e.w.forms)
            self.assertFalse(g.w.entities);self.assertFalse(g.w.events)

    def test_agent_help_contract_is_distinct(self):
        with Engine(diagnostics=False) as e:
            e.read('A person helps a child.')
            self.assertEqual(e.ask('Does a person help a child?')['status'],'supported')
            self.assertEqual(e.ask_meaning(atom('facilitate',subject=K('person'),
                effect=atom('open',subject=K('child'),object=K('door'))))['status'],'unknown')
            self.assertEqual(e.ask('Does a person help a child open a door?')['status'],'unknown')

    def test_reviewed_paradigm_reuses_defaults_and_revises_activity(self):
        with Engine(diagnostics=False) as e:
            reader=ContinuousMeaning(e,situated=True,incremental=True)
            reader.append('A box drovens to the floor.')
            self.assertEqual(reader.converse('Where does the box fall?')['status'],'unknown')
            reader.teach('Droven means to fall.')
            self.assertEqual(reader.converse('Where does the box fall?')['status'],'supported')
            self.assertEqual(reader.converse('Where does the box rise?')['status'],'unknown')
            self.assertFalse(e.w.events)
        with Engine(diagnostics=False) as e:
            reader=ContinuousMeaning(e,situated=True,incremental=True)
            reader.append('Glaving a book helps a person understand a topic.')
            query='Does reading a book help a person understand a topic?'
            self.assertEqual(reader.converse(query)['status'],'unknown')
            reader.teach('Glave means to read.')
            self.assertEqual(reader.converse(query)['status'],'supported')
            self.assertNotIn('glaving',e.w.forms)
            reader.teach('Glave means to check.',correct=True)
            self.assertEqual(reader.converse(query)['status'],'unknown')
            self.assertEqual(reader.converse('Does checking a book help a person understand a topic?')['status'],'supported')
            self.assertFalse(e.w.events)

    def test_numeric_and_qualitative_operands_preserve_qualification(self):
        with Engine(diagnostics=False) as e:
            reader=ContinuousMeaning(e,situated=True,incremental=True)
            source='One family can build multiple lodges in a single territory.'
            reader.append(source)
            answer=reader.converse('Can one family build multiple lodges in a single territory?')
            self.assertEqual(answer['status'],'partial_description',answer)
            self.assertFalse(answer['support_verified'])
            node,_=Grounder(e.w.fork()).decode(source)
            self.assertEqual(node.predicate,'modal_unspecified')
            nodes=list(atoms(node))
            self.assertTrue(any(a.predicate=='measured_group' and dict(a.roles)=={'count':Number(1),'group':K('family')} for a in nodes))
            self.assertTrue(any(a.predicate=='measured_group' and dict(a.roles)=={'count':Number(1),'group':K('territory')} for a in nodes))
            self.assertTrue(any(a.predicate=='described_group' and dict(a.roles)['quantity']==Ref('plural','quantity') for a in nodes))
            self.assertTrue(any(a.predicate=='unresolved_fragment' and dict(a.roles).get('reason')=='spatial_attachment_ambiguous' for a in nodes))
            for question in ['Does a family build lodges?','Can two families build multiple lodges in a single territory?']:
                self.assertEqual(reader.converse(question)['status'],'unknown')
            self.assertFalse(e.w.events);self.assertFalse(e.w.entities)
        with Engine(diagnostics=False) as e:
            reader=ContinuousMeaning(e,situated=True,incremental=True)
            reader.append('Two workers can build three shelters in a single district.')
            answer=reader.converse('Can two workers build three shelters in a single district?')
            self.assertEqual(answer['status'],'partial_description',answer)
            self.assertFalse(answer['support_verified'])
            self.assertEqual(reader.converse('Can two workers build four shelters in a single district?')['status'],'unknown')

    def test_polar_omission_keeps_native_wh_and_scope(self):
        with Engine(diagnostics=False) as e:
            reader=ContinuousMeaning(e,situated=True,incremental=True)
            reader.append('A person carried a box to a garden.')
            for question in ['Did the person carry the box?','Where did a person carry the box?']:
                answer=reader.converse(question)
                self.assertEqual(answer['status'],'supported',answer)
                self.assertTrue(answer['native_answer']['proof_verified'])
            for question in ['Does the person carry the box?','Did the person carry the box to a room?']:
                self.assertEqual(reader.converse(question)['status'],'unknown')
            self.assertFalse(e.w.events)
        for source in ['Mira did not carry the parcel to the yard.','Mira may carry the parcel to the yard.']:
            with Engine(diagnostics=False) as e:
                e.introduce('Mira','person');e.introduce('parcel','box');e.introduce('yard','garden')
                reader=ContinuousMeaning(e,situated=True,incremental=True);reader.append(source)
                answer=reader.converse('Did Mira carry the parcel?')
                self.assertEqual(answer['status'],'unknown',answer)
                self.assertIsNotNone(answer.get('query_meaning'))

    def test_opaque_marker_keeps_operands_without_spatial_semantics(self):
        with Engine(diagnostics=False) as e:
            node,_=Grounder(e.w).decode('A worker zerns a crate beside a gate.')
            self.assertEqual(node.predicate,'unresolved_action')
            self.assertEqual(dict(node.roles)['surface'],'zerns')
            self.assertEqual(dict(node.roles)['object'],K('crate'))
            attachment=dict(node.roles)['attachment']
            self.assertEqual(attachment,atom('marked_argument',marker='beside',value=K('gate')))
            self.assertFalse(any(n.predicate in {'in','located','spatial_topology'} for n in atoms(node)))
            self.assertNotIn('zerns',e.w.forms);self.assertFalse(e.w.events);self.assertFalse(e.w.entities)

    def test_example_choices_are_scoped_nominals_not_asserted_disjunctions(self):
        with Engine(diagnostics=False) as e:
            g=Grounder(e.w);text='something like a book, a box, or reading a report'
            node=g.np(g.tokens(text),text,as_kind=True,concept=True,allow_new=False)
            self.assertEqual(node.predicate,'illustrated')
            body=dict(node.roles)['examples'];self.assertEqual(body.op,'and')
            self.assertEqual(len(body.args),3)
            activity=dict(body.args[-1].roles)['subject']
            self.assertEqual(activity.predicate,'activity_content')
            self.assertFalse(free_vars(node));self.assertFalse(e.w.claims);self.assertFalse(e.w.events)
            text='something like a book, a gym membership, or reading a report'
            node=g.np(g.tokens(text),text,as_kind=True,concept=True,allow_new=False)
            self.assertTrue(any(a.predicate=='unresolved_fragment' and dict(a.roles).get('surface')=='a gym membership' for a in atoms(node)))
            self.assertTrue(any(a.predicate=='activity_content' for a in atoms(node)))


if __name__=='__main__':unittest.main()
