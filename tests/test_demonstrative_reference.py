import unittest

from cemm_grounded import Engine, Ref, atom
from cemm_grounded.model import encode


class DemonstrativeReference(unittest.TestCase):
    def test_the_head_identifies_the_earlier_interaction(self):
        for determiner, head in [('This','process'), ('That','motion')]:
            with self.subTest(head=head), Engine() as engine:
                engine.read(f'Heat travels through space. {determiner} {head} is called a vema.')
                answer = engine.ask('What is a vema?')
                self.assertTrue(engine.verify(answer), answer)
                motion = atom('motion', subject=Ref('heat','kind'), route=Ref('space','kind'))
                self.assertEqual([r['answer'] for r in answer['bindings']], [encode(motion)])
                self.assertEqual({row['step'] for row in answer['trace'].values()}, {1,2})
                engine.withdraw(1)
                self.assertFalse(engine.ask('What is a vema?')['complete'])

    def test_reference_markers_can_be_implicit(self):
        for wording in ('This process is called vema.', 'That process is called vema.',
                        'The process is called vema.', 'Process is called vema.'):
            with self.subTest(wording=wording), Engine() as e:
                e.read('Heat travels through space. ' + wording)
                a=e.ask('What is vema?')
                self.assertTrue(e.verify(a), a)
                self.assertEqual(dict(a['bindings'][0]['answer']['roles'])['subject']['name'], 'heat')
        with Engine() as e:
            e.read('Process is called vema.')
            a=e.ask('What is vema?')
            self.assertFalse(any(v.get('predicate')=='motion' for row in a.get('bindings',[])
                                 for v in row.values() if isinstance(v,dict)))
            self.assertFalse(any(dict(n.roles)['subject'].sort=='situation' for n,_ in e.w.claims.values()
                                 if getattr(n,'predicate',None)=='designation'))

    def test_ground_a_new_descriptor_in_its_original_context(self):
        with Engine() as engine:
            engine.read('Heat travels through space. This norp is called a vema.')
            self.assertFalse(engine.ask('What is a vema?')['complete'])
            question, = engine.clarifications()
            self.assertIn('norp', question['question'])
            self.assertIn('meaning', question['response'])
            engine.read('Water travels through air.')
            question, = engine.clarifications()
            engine.respond(question, {'meaning':'process'})
            answer = engine.ask('What is a vema?')
            self.assertTrue(engine.verify(answer), answer)
            self.assertEqual(dict(answer['bindings'][0]['answer']['roles'])['subject']['name'], 'heat')
            self.assertEqual({row['step'] for row in answer['trace'].values()}, {1,2,4})
            self.assertFalse(engine.ask('What is a vema?', at=2)['complete'])
            engine.withdraw(4)
            self.assertFalse(engine.ask('What is a vema?')['complete'])

    def test_competing_processes_and_scope(self):
        with Engine() as engine:
            engine.read('Water travels toward the shore and moves away from the river. This process is called a vema.')
            self.assertFalse(engine.ask('What is a vema?')['complete'])
            q, = engine.clarifications()
            self.assertEqual(len(q.get('choices', [])), 2)
            self.assertEqual(len({row['label'] for row in q['choices']}), 2)
            engine.respond(q, q['choices'][0]['reply'])
            self.assertTrue(engine.verify(engine.ask('What is a vema?')))
        for sentence in ['Heat may travel through space. This process is called a vema.',
                         'Heat travels through space. This process is not called a vema.']:
            with self.subTest(sentence=sentence), Engine() as engine:
                engine.read(sentence)
                self.assertFalse(engine.ask('What is a vema?')['complete'])

    def test_reference_cue_is_adapter_data_and_type_evidence_can_be_learned(self):
        from cemm_grounded.seed import load_seed
        seed = load_seed()
        seed['nominal_reference_markers']['zan'] = 'pointing'
        for prefix in ('Zan', ''):
            with self.subTest(prefix=prefix), Engine(seed=seed) as e:
                e.read('A glide is a process. Motion is a kind of glide.')
                e.read('Heat travels through space.')
                e.read((prefix+' glide is called vema.').strip())
                a = e.ask('What is vema?')
                self.assertTrue(e.verify(a), a)
                self.assertEqual(dict(a['bindings'][0]['answer']['roles'])['route']['name'],'space')
                self.assertIn(2,{row['step'] for row in a['trace'].values()})

    def test_pointed_object_can_take_part_in_a_later_statement(self):
        with Engine(chronological=True) as e:
            crate = e.introduce('crate','box')
            e.read('The crate is open. That box is closed.')
            a=e.ask('Is the crate closed?')
            self.assertTrue(e.verify(a),a)
            self.assertEqual(a['status'],'supported')
            self.assertEqual(list(e.w.entities),[crate])

    def test_a_negated_property_does_not_erase_its_known_participant(self):
        with Engine(chronological=True) as e:
            crate=e.introduce('crate','box')
            e.read('The crate is closed. This box is open.')
            a=e.ask('Is the crate open?')
            self.assertTrue(e.verify(a), a)
            self.assertEqual(a['status'],'supported')
            self.assertEqual(list(e.w.entities),[crate])

    def test_an_object_named_after_clarification_remains_the_same_object(self):
        with Engine(chronological=True) as e:
            crate=e.introduce('crate','box')
            e.read('The crate is open. This norp is called Milo.')
            q, = e.clarifications()
            e.respond(q,{'meaning':'box'})
            e.read('Milo is closed.')
            a=e.ask('Is the crate closed?')
            self.assertTrue(e.verify(a), a)
            self.assertEqual(a['status'],'supported')
            self.assertEqual(list(e.w.entities),[crate])

    def test_entity_can_be_pointed_to_by_category(self):
        with Engine(chronological=True) as engine:
            box = engine.introduce('crate','box')
            engine.read('The crate is open. That box is called Milo.')
            a = engine.ask_meaning(atom('designation',subject=box,label='Milo'))
            self.assertTrue(engine.verify(a), a)
