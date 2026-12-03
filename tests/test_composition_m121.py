"""Observed prose boundaries retain native scope, references and query senses."""
import unittest

from cemm_grounded import Engine, Ref, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.grounding import Domain, atoms
from cemm_grounded.language import Grounder, possessive_parts
from cemm_grounded.model import Form, Var, decode
from cemm_grounded.reasoning import free_vars
from cemm_grounded.world import Gap


def reader(engine, text):
    source=ContinuousMeaning(engine,situated=True,incremental=True,relational_composition=True)
    source.append(text)
    return source


def descriptive(engine):
    world=engine.w.fork()
    world.chronological=False
    world.situated_reading=True
    world.continuous_partial=True
    return world


class CompositionM121(unittest.TestCase):
    def test_query_motion_sense_accepts_unknown_type_but_rejects_nonspatial(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A piece fell to a room.')
            answer=source.converse('Where did the piece fall?')
            self.assertEqual(answer['status'],'supported',answer)
            self.assertTrue(answer['native_answer']['proof_verified'])
            target=decode(answer['native_answer']['query'])
            self.assertEqual(target.op,'past')
            self.assertEqual(target.args[0].predicate,'motion')
            piece=decode(source.describe('piece')['reference'])
            world=source.inspect()['scene_base']
            self.assertIsNone(world.compatibility(piece,'spatial participant'))
            self.assertEqual(source.converse('Where did the box fall?')['status'],'unknown')
            self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)

            world=descriptive(engine);g=Grounder(world)
            self.assertIs(world.compatibility(Ref('time','kind'),'spatial participant'),False)
            self.assertEqual(g.pred(Ref('time','kind'),['fall'],'fall',query=True).predicate,'property_change')
            with self.assertRaises(Gap):
                g.pred(Ref('time','kind'),['fall','to','a','room'],'fall to a room',query=True)
            property_source=reader(engine,'The water level falls.')
            property_answer=property_source.converse('Does the water level fall?')
            self.assertEqual(property_answer['status'],'supported')
            self.assertEqual(decode(property_answer['native_answer']['query']).predicate,'property_change')

    def test_exact_mention_binding_preserves_distinct_pronoun_spans(self):
        with Engine(diagnostics=False) as engine:
            world=descriptive(engine);g=Grounder(world)
            first=world.introduce('first','child',text='a child')
            second=world.introduce('second','child',text='another child')
            text='He sees him';tokens=g.tokens(text)
            world.source_reference_bindings={(0,2):first,(8,11):second}
            before=(set(world.entities),dict(world.claims),list(world.events))
            self.assertEqual(g.np(tokens[:1],text),first)
            self.assertEqual(g.np(tokens[2:],text),second)
            self.assertIn('source_reference_binding:8:11:entity:'+second.name,world.interpretation_refs)
            self.assertEqual((set(world.entities),dict(world.claims),list(world.events)),before)
            # The same string at another address does not inherit a binding.
            unresolved=g.np(g.tokens(' He'), ' He')
            self.assertIsInstance(unresolved,Var)
            self.assertEqual({r for r,_,_ in world.holes[unresolved].candidates},{first,second})
            box=world.introduce('box','box',text='a box')
            world.source_reference_bindings={(0,2):box}
            with self.assertRaisesRegex(Gap,'source_reference_role_mismatch'):
                g.np(tokens[:1],text)

    def test_possessive_owner_keeps_source_span_and_own_is_not_a_category(self):
        with Engine(diagnostics=False) as engine:
            world=descriptive(engine);g=Grounder(world)
            owner=world.introduce('child','child',text='a child')
            other=world.introduce('adult','adult',text='an adult')
            text='his own box';tokens=g.tokens(text)
            world.source_reference_bindings={(0,3):owner}
            owner_words,tail,emphasis=possessive_parts(tokens)
            self.assertEqual(str(owner_words[0]),'he')
            self.assertEqual((owner_words[0].start,owner_words[0].end),(0,3))
            self.assertEqual([str(w) for w in tail],['box'])
            self.assertEqual([str(w) for w in emphasis],['own'])
            before=(set(world.entities),dict(world.claims),list(world.events))
            value=g.np(tokens,text,as_kind=True,concept=True,allow_new=False)
            self.assertEqual(value,atom('possessed',subject=Ref('box','kind'),owner=owner))
            self.assertIn('source_possessive_emphasis:4:7',world.interpretation_refs)
            self.assertEqual((set(world.entities),dict(world.claims),list(world.events)),before)
            self.assertNotEqual(owner,other)

    def test_exact_reference_domain_stays_factored_and_does_not_assert_ownership(self):
        with Engine(diagnostics=False) as engine:
            world=descriptive(engine);g=Grounder(world)
            first=world.introduce('first','child',text='a child')
            second=world.introduce('second','child',text='another child')
            box=world.introduce('box','box',text='a box')
            variable=Var('@source:0:3','entity')
            world.holes[variable]=Domain(variable,'his','entity',tuple((r,0,True) for r in (first,second,box)))
            world.source_reference_bindings={(0,3):variable}
            world._decode_open_mode=True;world._decode_factor_domains=True
            before=(set(world.entities),dict(world.claims),list(world.events))
            text='his own piece';node=g.np(g.tokens(text),text)
            self.assertEqual(node,atom('possessed',subject=Ref('piece','kind'),owner=variable))
            self.assertEqual({r for r,_,_ in world.holes[variable].candidates},{first,second})
            self.assertIn('source_reference_domain:0:3:'+variable.name,world.interpretation_refs)
            self.assertEqual((set(world.entities),dict(world.claims),list(world.events)),before)
            world.holes.clear();world.__dict__.pop('_decode_open_domains',None)
            with self.assertRaisesRegex(Gap,'source_reference_domain_missing'):
                g.np(g.tokens('his'), 'his')

    def test_modal_reason_question_preserves_modal_target_and_reader_scope(self):
        with Engine(diagnostics=False) as engine:
            world=descriptive(engine);g=Grounder(world)
            query,_=g.decode('Why should a person pay bills?',query=True)
            target=dict(next(a for a in atoms(query) if a.predicate=='situation').roles)['content']
            self.assertEqual(target.predicate,'modal_unspecified')
            self.assertEqual(dict(target.roles)['form'],'should')
            self.assertEqual(dict(target.roles)['content'].predicate,'pay')
            with self.assertRaises(Gap):g.decode('Why should you pay bills?',query=True)
            world.generic_addressee=True
            generic,_=g.decode('Why should you pay bills?',query=True)
            self.assertEqual(generic,query)
            self.assertFalse(world.entities)

    def test_controlled_generic_reader_continues_only_within_its_result(self):
        with Engine(diagnostics=False) as engine:
            world=descriptive(engine);g=Grounder(world)
            text='A guide can help you open a door so you can close a window.'
            node,occ=g.decode(text)
            self.assertFalse(occ);self.assertEqual(node.op,'because')
            actions=[a for a in atoms(node) if a.predicate in {'open','close'}]
            self.assertEqual({a.predicate for a in actions},{'open','close'})
            self.assertTrue(all(dict(a.roles)['subject']==Ref('person','kind') for a in actions))
            self.assertNotIn('generic_addressee',world.__dict__)
            self.assertFalse(world.entities)
            with self.assertRaises(Gap):g.decode('You close a window.')
            source=reader(engine,text)
            self.assertEqual(source.converse('Does a person close a window?')['status'],'unknown')
            self.assertFalse(engine.w.events)

    def test_scoped_predicate_series_is_separate_from_nominal_lists(self):
        with Engine(diagnostics=False) as engine:
            world=descriptive(engine);g=Grounder(world)
            text='A child might open a box, close a door, and lock a window.'
            node,occ=g.decode(text)
            self.assertFalse(occ);self.assertEqual(node.op,'possible')
            self.assertEqual(node.args[0].op,'and')
            self.assertEqual({a.predicate for a in atoms(node) if a.predicate in {'open','close','lock'}}, {'open','close','lock'})
            self.assertFalse(world.entities)
            source=reader(engine,text)
            for verb,noun in [('open','box'),('close','door'),('lock','window')]:
                self.assertEqual(source.converse(f'Does a child {verb} a {noun}?')['status'],'unknown')
            list_world=descriptive(engine)
            listed,_=Grounder(list_world).decode('A child might open a box, a door, and a window.')
            self.assertEqual(sum(a.predicate=='open' for a in atoms(listed)),1)

    def test_interrupted_quote_retains_separate_source_islands_and_matrix_modifier(self):
        text="'Now my dears,' said old Mrs. Rabbit one morning, 'you may go into the fields.'"
        with Engine(diagnostics=False) as engine:
            world=descriptive(engine);node,occ=Grounder(world).decode(text)
            self.assertFalse(occ)
            say=next(a for a in atoms(node) if a.predicate=='say')
            actor=dict(dict(say.roles)['subject'].roles)['subject']
            self.assertEqual(world.entities[actor].display,'Mrs. Rabbit')
            self.assertIsNone(world.compatibility(actor,'person'))
            gaps=[dict(a.roles) for a in atoms(node) if a.predicate=='unresolved_fragment']
            self.assertTrue(any(r.get('reason')=='attribution_modifier_scope' and r['surface']=='one morning' for r in gaps))
            self.assertTrue(any(r.get('surface')=='Now my dears,' for r in gaps))
            self.assertTrue(any(r.get('surface')=='you may go into the fields.' for r in gaps))
            self.assertFalse(any('said old' in r.get('surface','') for r in gaps))
            self.assertFalse(engine.w.events)
            # Speaker perspective uses the descriptor's native bearer, while
            # the attribution itself retains the complete qualified actor.
            world=descriptive(engine);g=Grounder(world)
            personal="'I am warm,' said old Dr. Kemi one morning."
            statement,_=g.decode(personal)
            saying=next(a for a in atoms(statement) if a.predicate=='say')
            bearer=dict(dict(saying.roles)['subject'].roles)['subject']
            state=next(a for a in atoms(dict(saying.roles)['content']) if a.predicate=='state')
            self.assertEqual(dict(state.roles)['subject'],bearer)
            self.assertEqual(world.focus,bearer)
            self.assertIsNone(world.speaker)
            g.np(g.tokens('the room'),'the room')

    def test_fronted_equative_modifier_does_not_become_a_temporal_clause(self):
        with Engine(diagnostics=False) as engine:
            text='As quiet as snow, a child opens a box.'
            world=descriptive(engine);node,occ=Grounder(world).decode(text)
            roles=dict(node.roles)
            self.assertFalse(occ)
            self.assertEqual(roles['reason'],'comparison_adjunct_unresolved')
            self.assertEqual(roles['surface'],'As quiet as snow')
            self.assertTrue(any(a.predicate=='open' for a in atoms(roles['content'])))
            source=reader(engine,text)
            self.assertEqual(source.converse('Does a child open a box?')['status'],'unknown')

    def test_infinitival_have_preserves_modal_sense_and_tense(self):
        with Engine(diagnostics=False) as engine:
            world=descriptive(engine);g=Grounder(world)
            node,occ=g.decode('A child had to open a box.')
            self.assertFalse(occ);self.assertEqual(node.op,'past')
            modal=node.args[0]
            self.assertEqual(modal.predicate,'modal_unspecified')
            self.assertEqual(dict(modal.roles)['form'],'have to')
            self.assertTrue(any(a.predicate=='open' for a in atoms(modal)))
            self.assertFalse(any(a.predicate=='has' for a in atoms(node)))
            self.assertFalse(world.entities);self.assertFalse(world.events)
            source=reader(engine,'A child had to open a box.')
            self.assertEqual(source.converse('Did a child open a box?')['status'],'unknown')
            self.assertEqual(source.converse('Does a child have a box?')['status'],'unknown')
            another,_=Grounder(descriptive(engine)).decode('A person has to close a window.')
            self.assertEqual(another.predicate,'modal_unspecified')
            self.assertTrue(any(a.predicate=='close' for a in atoms(another)))
            negative,_=Grounder(descriptive(engine)).decode('A person has not to close a window.')
            self.assertEqual(negative.op,'not')
            self.assertEqual(negative.args[0].predicate,'modal_unspecified')
            self.assertEqual(dict(negative.args[0].roles)['form'],'have to')

    def test_original_nested_dog_clause_keeps_local_predicates_under_open_governors(self):
        text=('As quick as thought he snapped at the meat, but in doing so he had to '
              'open his mouth, and his own piece fell to the bottom of the stream.')
        with Engine(diagnostics=False) as engine:
            world=descriptive(engine);g=Grounder(world)
            dog=world.introduce('dog','dog',text='a dog')
            piece=world.introduce('piece','piece',text='a piece')
            tokens=g.tokens(text)
            world.source_reference_bindings={(t.start,t.end):dog for t in tokens if t.lower() in {'he','his'}}
            start=next(i for i in range(len(tokens)-2) if [w.lower() for w in tokens[i:i+3]]==['his','own','piece'])
            world.source_reference_bindings[tokens[start].start,tokens[start+2].end]=piece
            before=(set(world.entities),dict(world.claims),list(world.events))
            node,occ=g.decode(text)
            self.assertFalse(occ)
            self.assertEqual((set(world.entities),dict(world.claims),list(world.events)),before)
            forms=[]
            def walk(value):
                if isinstance(value,Form):
                    forms.append(value.op)
                    for child in value.args:walk(child)
                elif hasattr(value,'roles'):
                    for _,child in value.roles:walk(child)
            walk(node)
            self.assertIn('contrast',forms);self.assertNotIn('because',forms)
            gaps=[dict(a.roles) for a in atoms(node) if a.predicate=='unresolved_fragment']
            self.assertTrue(any(r.get('surface')=='As quick as thought' for r in gaps))
            self.assertTrue(any(r.get('surface')=='in doing so' for r in gaps))
            modal=next(a for a in atoms(node) if a.predicate=='modal_unspecified')
            self.assertEqual(dict(modal.roles)['form'],'have to')
            self.assertTrue(any(a.predicate=='open' for a in atoms(modal)))
            motion=next(a for a in atoms(node) if a.predicate=='motion')
            self.assertEqual(dict(motion.roles)['subject'],piece)
            destination=dict(motion.roles)['location']
            self.assertEqual(destination.predicate,'restricted')
            self.assertEqual(dict(destination.roles)['subject'],Ref('bottom','kind'))
            # Transfer: a different preposed marked phrase owns its matrix;
            # preserving the verb does not invent the prefix's meaning.
            transfer='With care he has to close a window.'
            trial=world.fork();gg=Grounder(trial)
            pronoun=next(t for t in gg.tokens(transfer) if t.lower()=='he')
            trial.source_reference_bindings={(pronoun.start,pronoun.end):dog}
            transferred,_=gg.decode(transfer)
            self.assertEqual(dict(transferred.roles)['surface'],'With care')
            self.assertTrue(any(a.predicate=='close' for a in atoms(transferred)))

    def test_marked_modal_question_keeps_answer_in_matrix_and_unknown_condition(self):
        text='What can you cut back on when spending too much?'
        with Engine(diagnostics=False) as engine:
            unbound=descriptive(engine)
            with self.assertRaises(Gap):Grounder(unbound).decode(text,query=True)
            world=descriptive(engine);world.generic_addressee=True
            node,occ=Grounder(world).decode(text,query=True)
            self.assertFalse(occ);self.assertEqual(node.op,'while')
            matrix=dict(node.args[0].roles)['content']
            condition=dict(node.args[1].roles)['content']
            self.assertEqual(matrix.predicate,'modal_unspecified')
            action=dict(matrix.roles)['content'];roles=dict(action.roles)
            self.assertEqual(action.predicate,'unresolved_action')
            self.assertEqual(roles['surface'],'cut')
            self.assertEqual(roles['subject'],Ref('person','kind'))
            marked=dict(roles['attachment'].roles)
            self.assertEqual(marked['marker'],'on')
            self.assertEqual(marked['value'],Var('answer','any'))
            self.assertEqual(dict(roles['fragment'].roles)['surface'],'back')
            self.assertNotIn('object',roles)
            self.assertEqual(dict(condition.roles)['surface'],'spending too much')
            self.assertFalse(any(v.name=='answer' for v in free_vars(condition)))
            self.assertFalse(world.entities);self.assertFalse(world.claims);self.assertFalse(world.events)
            source_world=descriptive(engine)
            source,_=Grounder(source_world).decode('A person can cut back on a budget.')
            source_action=dict(dict(source.roles)['content'].roles)
            self.assertEqual(source_action['surface'],roles['surface'])
            self.assertEqual(dict(source_action['attachment'].roles)['marker'],marked['marker'])
            self.assertEqual(dict(source_action['fragment'].roles)['reason'],dict(roles['fragment'].roles)['reason'])
            question,_=Grounder(descriptive(engine)).decode('What can a person close when opening a box?',query=True)
            self.assertEqual(question.op,'while')
            self.assertTrue(any(a.predicate=='open' for a in atoms(question.args[1])))
            self.assertFalse(any(v.name=='answer' for v in free_vars(question.args[1])))
            source_reader=reader(engine,'A person might close a window when opening a box.')
            self.assertEqual(source_reader.converse('Does a person close a window?')['status'],'unknown')

    def test_unknown_marked_reason_question_does_not_acquire_lexical_meaning(self):
        with Engine(diagnostics=False) as engine:
            world=descriptive(engine);world.generic_addressee=True
            before=dict(world.forms)
            query,occ=Grounder(world).decode('Why should you distinguish wants from obligations?',query=True)
            self.assertFalse(occ)
            target=next(a for a in atoms(query) if a.predicate=='modal_unspecified')
            self.assertEqual(dict(target.roles)['form'],'should')
            action=next(a for a in atoms(target) if a.predicate=='unresolved_action')
            self.assertEqual(dict(action.roles)['surface'],'distinguish')
            self.assertEqual(dict(dict(action.roles)['attachment'].roles)['marker'],'from')
            self.assertEqual(world.forms,before)
            self.assertFalse(world.entities);self.assertFalse(world.claims)

    def test_unknown_subject_nominal_keeps_shared_facilitation_roles_without_a_type(self):
        with Engine(diagnostics=False) as engine:
            for phrase in ('tracking monthly spending','unusual local glazing'):
                readings=[]
                for text,query in ((f'Can {phrase} help you pay bills on time?',True),
                                   (f'{phrase.capitalize()} can help you pay bills on time.',False)):
                    world=descriptive(engine);world.generic_addressee=True
                    node,occ=Grounder(world).decode(text,query=query)
                    self.assertFalse(occ);self.assertEqual(node.op,'possible')
                    facilitate=node.args[0];self.assertEqual(facilitate.predicate,'facilitate')
                    subject=dict(facilitate.roles)['subject']
                    self.assertEqual(subject.predicate,'unresolved_nominal')
                    self.assertEqual(dict(subject.roles)['identity'],Ref(phrase,'kind'))
                    self.assertIsNone(world.compatibility(subject,'process'))
                    effect=dict(facilitate.roles)['effect']
                    self.assertEqual(effect.predicate,'pay')
                    self.assertEqual(dict(effect.roles)['subject'],Ref('person','kind'))
                    self.assertTrue(any(a.predicate=='unresolved_fragment' and dict(a.roles).get('surface')=='on time' for a in atoms(effect)))
                    self.assertFalse(world.entities);self.assertFalse(world.claims);self.assertFalse(world.events)
                    readings.append(dict(subject.roles)['identity'])
                self.assertEqual(readings[0],readings[1])
            source=reader(engine,'Tracking monthly spending can help you pay bills on time.')
            self.assertEqual(source.converse('Does a person pay bills?')['status'],'unknown')
            self.assertEqual(source.converse('Is tracking monthly spending a process?')['status'],'unknown')


if __name__=='__main__':unittest.main()
