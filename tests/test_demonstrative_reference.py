import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from cemm_grounded import Engine, Ref, atom
from cemm_grounded.model import encode


class DemonstrativeReference(unittest.TestCase):
    def test_naming_follows_the_last_situated_sentence_across_manuals(self):
        heat = encode(atom('motion', subject=Ref('heat','kind'), route=Ref('space','kind')))
        water = encode(atom('motion', subject=Ref('water','kind'), route=Ref('air','kind')))
        manual = {'id':'printer-manual', 'text':'Restart your printer.'}
        for naming, tentative in [('This process is called vema.', False),
                                  ('Process is called vema.', False),
                                  ('This norp is called vema.', True)]:
            with self.subTest(naming=naming), Engine() as e:
                e.read('Heat travels through space.')
                receipt = e.acquire_support([manual], topics=['printer'])
                self.assertEqual(len(receipt['descriptions']), 1)
                e.read(naming)
                answer = e.ask('What is vema?')
                if tentative:
                    self.assertFalse(answer.get('bindings'))
                    candidates = answer.get('candidate_definitions', [])
                    self.assertIn(heat, [row['meaning'] for row in candidates])
                    self.assertEqual({e.w.traces[t].step for row in candidates for t in row['evidence']}, {1,3})
                else:
                    self.assertEqual([row.get('answer') for row in answer.get('bindings', [])], [heat])
                    self.assertTrue(e.verify(answer))
                e.read('Water travels through air. This process is called lora.')
                later = e.ask('What is lora?')
                self.assertEqual([row['answer'] for row in later.get('bindings', [])], [water])
                self.assertTrue(e.verify_support(later))

    def test_name_tracks_the_source_when_later_evidence_identifies_the_actor(self):
        opening = 'Alex is an entity. Sam is an entity. Target is a door. The entity opens the Target.'
        evidence = 'Alex is a door. Sam is a person.'
        for name_first in (True, False):
            with self.subTest(name_first=name_first), Engine(diagnostics=False) as e:
                e.read(opening)
                name = 'This process is called vema.'
                if name_first:
                    e.read(name)
                    self.assertFalse(e.ask('What is vema?').get('bindings'))
                    e.read(evidence)
                else:
                    e.read(evidence)
                    e.read(name)
                refs = {v.label:r for r,v in e.w.entities.items()}
                expected = encode(atom('open', subject=refs['sam'], object=refs['target']))
                answer = e.ask('What is vema?')
                self.assertEqual([row['answer'] for row in answer.get('bindings', [])], [expected])
                self.assertTrue(e.verify(answer), answer)
                self.assertTrue({4,5,6,7} <= {t['step'] for t in answer['trace'].values()})
                e.read('Sam is not a person.')
                self.assertFalse(e.ask('What is vema?').get('bindings'))
                self.assertTrue(e.verify(e.ask('What is vema?', at=7)))
                self.assertFalse(e.w.events)

    def test_unknown_descriptor_can_name_a_recovered_interaction_after_clarification(self):
        with Engine(diagnostics=False) as e:
            e.read('Alex is an entity. Sam is an entity. Target is a door. The entity opens the Target.')
            e.read('Alex is a door. Sam is a person. This norp is called vema.')
            a = e.ask('What is vema?')
            self.assertFalse(a.get('bindings'))
            candidate, = a.get('candidate_definitions', [])
            self.assertEqual(candidate['meaning']['predicate'], 'open')
            self.assertTrue({4,5,6,7} <= {e.w.traces[t].step for t in candidate['evidence']})
            q = next(q for q in e.clarifications() if q['kind']=='pointed_reference')
            e.respond(q, {'meaning':'process'})
            confirmed = e.ask('What is vema?')
            self.assertTrue(e.verify(confirmed), confirmed)
            self.assertEqual(confirmed['bindings'][0]['answer'], candidate['meaning'])
            e.withdraw(6)
            self.assertFalse(e.ask('What is vema?').get('bindings'))

    def test_candidate_evidence_preserves_existing_journal_trace_ids(self):
        with Engine() as e:
            original = e.w.fork()
            augmented = original.fork()
            candidate = augmented.trace('An incomplete sentence.', 'candidate_frame')
            self.assertEqual(original.trace('A later source.', 'source_meaning'),
                             augmented.trace('A later source.', 'source_meaning'))
            self.assertEqual(augmented.traces[candidate].rule, 'candidate_frame')

    def test_partial_candidate_survives_reopen_and_later_clarification(self):
        short = encode(atom('motion', subject=Ref('heat', 'kind')))
        full = encode(atom('motion', subject=Ref('heat', 'kind'), route=Ref('space', 'kind')))
        with TemporaryDirectory() as directory:
            db = Path(directory) / 'session.sqlite'
            with Engine(db) as e:
                e.read('Heat travels through space. This norp is called a vema.')
                before = e.ask('What is a vema?')
                self.assertEqual(before['status'], 'unknown')
                self.assertFalse(before.get('bindings'))
                readings = before['candidate_definitions']
                self.assertCountEqual([r['meaning'] for r in readings], [full, short])
                self.assertEqual({r['status'] for r in readings}, {'candidate'})
                for r in readings:
                    self.assertEqual({e.w.traces[t].step for t in r['evidence']}, {1, 2})
                self.assertIn('heat', e.render(before).lower())
                self.assertEqual(e.assess('What is vema?')['state'], 'tentative')
                self.assertEqual(e.concept_grounding('vema')['candidate_definitions'], readings)
            with Engine(db) as e:
                e.read('Water travels through air.')
                self.assertEqual(e.ask('What is vema?')['candidate_definitions'], readings)
                question, = e.clarifications()
                e.respond(question, {'meaning':'process'})
                after = e.ask('What is vema?')
                self.assertTrue(e.verify(after), after)
                self.assertEqual([r['answer'] for r in after['bindings']], [full])
                partial, = after['candidate_definitions']
                self.assertEqual(partial['meaning'], short)
                self.assertEqual({e.w.traces[t].step for t in partial['evidence']}, {1, 2, 4})
                self.assertEqual(e.ask('What is vema?', at=2)['candidate_definitions'], readings)
                e.withdraw(4)
                self.assertEqual(e.ask('What is vema?')['candidate_definitions'], readings)
                e.withdraw(1)
                self.assertFalse(e.ask('What is vema?').get('candidate_definitions'))

    def test_candidate_never_fills_a_missing_route(self):
        with Engine() as e:
            e.read('Heat travels. This norp is called a vema.')
            answer = e.ask('What is vema?')
            candidate, = answer['candidate_definitions']
            self.assertEqual(candidate['meaning'], encode(atom('motion', subject=Ref('heat','kind'))))
            question, = e.clarifications()
            e.respond(question, question['choices'][0]['reply'])
            answer = e.ask('What is vema?')
            self.assertTrue(e.verify(answer), answer)
            self.assertEqual([r['answer'] for r in answer['bindings']], [candidate['meaning']])

    def test_candidate_follows_the_selected_motion(self):
        with Engine() as e:
            e.read('Water travels toward the shore and moves away from the river. This process is called a vema.')
            meanings = e.ask('What is a vema?')['candidate_definitions']
            self.assertEqual(len({r['referent']['name'] for r in meanings}), 2)
            question, = e.clarifications()
            selection = question['choices'][1]['reply']
            e.respond(question, selection)
            answer = e.ask('What is a vema?')
            self.assertTrue(e.verify(answer), answer)
            self.assertEqual({r['referent']['name'] for r in answer['candidate_definitions']},
                             {selection['referent']['name']})

    def test_a_later_use_can_confirm_the_shorter_candidate(self):
        with Engine() as e:
            e.read('Heat travels through space. Process is called vema.')
            first = e.ask('What is vema?')
            possible, = first['candidate_definitions']
            e.read('Heat travels. This motion is called vema.')
            both = e.ask('What is vema?')
            self.assertTrue(e.verify(both), both)
            self.assertCountEqual([r['answer'] for r in both['bindings']],
                                  [first['bindings'][0]['answer'], possible['meaning']])
            self.assertEqual({t['step'] for t in both['trace'].values()}, {1, 2, 3, 4})
            self.assertFalse(both.get('candidate_definitions'))
            e.withdraw(4)
            self.assertEqual(e.ask('What is vema?')['candidate_definitions'], [possible])

    def test_candidate_keeps_an_unattached_modifier_with_the_source(self):
        for source, head, action, remainder in [
                ('Air travels zurnwise.', 'air', 'motion', ['zurnwise']),
                ('The wheel also rotates on its spindle.', 'wheel', 'rotate', ['also', 'on its spindle'])]:
            with self.subTest(source=source), Engine(diagnostics=False) as e:
                e.read(source + ' Process is called navi.')
                a = e.ask('What is navi?')
                self.assertFalse(a.get('bindings'))
                candidate, = a['candidate_definitions']
                self.assertEqual(candidate['meaning'], encode(atom(action,subject=Ref(head,'kind'))))
                self.assertEqual(candidate['unintegrated'], remainder)
                self.assertFalse(e.verify(a))
                self.assertFalse(e.ask_meaning(atom(action,subject=Ref(head,'kind')))['bindings'])
                self.assertNotEqual(e.ask_meaning(atom(action,subject=Ref(head,'kind')))['status'],'supported')
                self.assertEqual({e.w.traces[t].step for t in candidate['evidence']}, {1, 2})
                e.replace(1, 'Water travels through air.')
                resolved=e.ask('What is navi?')
                self.assertTrue(e.verify(resolved), resolved)
                self.assertEqual(dict(resolved['bindings'][0]['answer']['roles'])['subject']['name'],'water')

    def test_no_positive_candidate_is_cut_from_a_scoped_partial_clause(self):
        for source in ('Water may travel zurnwise.', 'Water does not travel zurnwise.',
                       'If water travels zurnwise, air moves.', 'No water travels zurnwise.'):
            with self.subTest(source=source), Engine() as e:
                e.read(source + ' This process is called piri.')
                self.assertFalse(e.ask('What is piri?').get('candidate_definitions'))

    def test_partial_frame_survives_a_long_unresolved_attachment(self):
        with Engine() as e:
            source = 'The wheel rotates around an imaginary line connecting its top and bottom.'
            e.read(source + ' This norp is called zelu.')
            rows = e.ask('What is zelu?')['candidate_definitions']
            self.assertEqual(rows[0]['meaning'], encode(atom('rotate',subject=Ref('wheel','kind'))))
            self.assertEqual(rows[0]['unintegrated'], ['around an imaginary line connecting its top and bottom'])

    def test_partial_reading_uses_frame_valency_and_preserves_numeric_tail(self):
        for source, head, predicate in [
                ('Water moves tivward.', 'water', 'motion'),
                ('A wheel rotates so slowly that a mark passes only 3 times.', 'wheel', 'rotate')]:
            with self.subTest(source=source), Engine() as e:
                e.read(source + ' This process is called sanu.')
                a=e.ask('What is sanu?')
                self.assertFalse(a.get('bindings'))
                self.assertIn(encode(atom(predicate,subject=Ref(head,'kind'))),
                              [row['meaning'] for row in a.get('candidate_definitions',[])])

    def test_failed_complement_does_not_hide_the_bound_frame(self):
        with Engine() as e:
            e.read('Air travels in all directions from the source of the wind. This process is called lenu.')
            a = e.ask('What is lenu?')
            self.assertFalse(a.get('bindings'))
            self.assertIn(encode(atom('motion',subject=Ref('air','kind'))),
                          [row['meaning'] for row in a.get('candidate_definitions',[])])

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
