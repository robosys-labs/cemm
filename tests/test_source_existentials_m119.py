"""Source noun addresses bind positive operands without query witnesses."""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest

from cemm_grounded import Engine,Ref,Var,Form,atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.grounding import atoms
from cemm_grounded.language import Grounder
from cemm_grounded.meaning_graph import Choice,bind_source_existentials
from cemm_grounded.model import decode


SOURCE='A worker zerns a crate beside a gate and then carries a bag to a room.'


def native(world,source=SOURCE):
    world.situated_reading=True;world.continuous_partial=True;world.reading_source_id='source-binder-test'
    grounder=Grounder(world);node,occurrence=grounder.decode(source)
    return Choice(node,occurrence,1.,True,source,tuple((t.start,t.end) for t in grounder.tokens(source)))


def at_path(node,path):
    i=0
    while i<len(path):
        field,key=path[i:i+2];node=node.args[key] if field=='args' else dict(node.roles)[key];i+=2
    return node


def session(engine,source_id):
    return ContinuousMeaning(engine,situated=True,incremental=True,source_id=source_id)


class SourceExistentialsM119(unittest.TestCase):
    def test_positive_operands_keep_exact_addresses_and_rewritten_native_paths(self):
        with Engine(diagnostics=False) as engine:
            world=engine.w.fork();choice=native(world)
            group,receipt=bind_source_existentials(world,SOURCE,0,(choice,))
            self.assertEqual({row['kind']['name'] for row in receipt['introduced']},{'bag','room'})
            self.assertEqual({tuple(row['span']) for row in receipt['introduced']},{(56,59),(65,69)})
            for row in receipt['role_addresses']:
                original=at_path(choice.node,row['source_native_path'])
                rewritten=at_path(group[0].node,row['native_path'])
                self.assertIsInstance(dict(original.roles)[row['role']],Var)
                self.assertEqual(dict(rewritten.roles)[row['role']],decode(row['reference']))
                self.assertEqual(rewritten.predicate,row['frame'])
            self.assertTrue(any(a.predicate=='unresolved_action' for a in atoms(group[0].node)))
            self.assertFalse(world.events);self.assertFalse(world.history)
            same,reused=bind_source_existentials(world,SOURCE,0,(choice,))
            self.assertEqual(same[0].node,group[0].node);self.assertEqual(len(world.entities),2)
            self.assertFalse(reused['introduced']);self.assertEqual(len(reused['resumed']),2)
            _,later=bind_source_existentials(world,SOURCE,1,(choice,))
            self.assertEqual(len(world.entities),4)
            self.assertTrue({r['reference']['name'] for r in receipt['introduced']}.isdisjoint(
                {r['reference']['name'] for r in later['introduced']}))

    def test_nonfactive_and_opaque_branches_cannot_introduce_witnesses(self):
        with Engine(diagnostics=False) as engine:
            for wrap in (
                lambda n:Form('possible',(n,)),lambda n:Form('not',(n,)),
                lambda n:Form('if',(atom('state',subject=Ref('worker','kind'),dimension='warm',value=True),n)),
                lambda n:Form('reported',(n,)),
                lambda n:atom('say',subject=Ref('person','kind'),content=n),
                lambda n:atom('unresolved_fragment',surface=SOURCE,reason='unowned_scope',content=n),
            ):
                world=engine.w.fork();choice=native(world);choice=replace(choice,node=wrap(choice.node))
                group,receipt=bind_source_existentials(world,SOURCE,0,(choice,))
                self.assertEqual(group,(choice,));self.assertFalse(receipt['introduced']);self.assertFalse(world.entities)
            world=engine.w.fork();choice=native(world)
            _,receipt=bind_source_existentials(world,SOURCE,0,(replace(choice,node=Form('past',(choice.node,))),))
            self.assertEqual(len(receipt['introduced']),2);self.assertFalse(world.events)

    def test_ambiguous_source_spans_and_choice_paths_stay_open(self):
        source='A worker carries a bag to a room and carries a bag to a room.'
        with Engine(diagnostics=False) as engine:
            world=engine.w.fork();choice=native(world,source)
            group,receipt=bind_source_existentials(world,source,0,(choice,))
            self.assertEqual(group,(choice,));self.assertFalse(receipt['introduced']);self.assertFalse(world.entities)
            world=engine.w.fork();choice=native(world)
            competing=replace(choice,node=Form('possible',(choice.node,)))
            group,receipt=bind_source_existentials(world,SOURCE,0,(choice,competing))
            self.assertEqual(group,(choice,competing));self.assertFalse(world.entities)
            for modified in (replace(choice,scope_open=True),replace(choice,occurrence=True),
                             replace(choice,context_paths=('prior-path',)),replace(choice,selected=())):
                _,receipt=bind_source_existentials(world,SOURCE,0,(modified,))
                self.assertFalse(receipt['introduced']);self.assertFalse(world.entities)

    def test_budget_and_native_queries_leave_registry_unchanged(self):
        with Engine(diagnostics=False) as engine:
            world=engine.w.fork();choice=native(world);world.max_entities=1
            before=(world.step,len(world.traces),len(world.assertions))
            group,receipt=bind_source_existentials(world,SOURCE,0,(choice,))
            self.assertEqual(receipt['reason'],'entity_budget');self.assertEqual(group,(choice,))
            self.assertEqual(before,(world.step,len(world.traces),len(world.assertions)))
            self.assertFalse(world.entities)
            item=Var('item','entity')
            node=Form('exists',(atom('move',subject=Ref('worker','kind'),object=item,destination=Ref('room','kind')),),item,Ref('bag','kind'))
            engine.ask_meaning(node)
            self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)

    def test_continuity_survives_reopen_revision_and_source_withdrawal(self):
        with tempfile.TemporaryDirectory() as directory:
            database=Path(directory)/'source.db'
            with Engine(database,diagnostics=False) as engine:
                reading=session(engine,'carry-source');reading.append(SOURCE+' The bag is blue.')
                identities={e.label:r for r,e in reading.inspect()['scene_base'].entities.items()}
                self.assertEqual(reading.converse('What does the worker zern?')['status'],'partial_description')
                self.assertEqual(reading.converse('Does the worker carry the bag?')['status'],'supported')
                self.assertEqual(reading.converse('Where does the worker carry the bag?')['status'],'supported')
                self.assertEqual(reading.converse('Is the bag blue?')['status'],'supported')
                reading.append('The bag is cold.')
                self.assertIn(identities['bag'],reading.inspect()['scene_base'].entities)
                self.assertEqual(reading.converse('Is the bag cold?')['status'],'supported')
                self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)
            with Engine(database,diagnostics=False) as engine:
                reading=session(engine,'carry-source')
                self.assertEqual(identities,{e.label:r for r,e in reading.inspect()['scene_base'].entities.items()})
                self.assertEqual(reading.converse('Does the worker carry the bag?')['status'],'supported')
                reading.replace(SOURCE.replace('a room','a river')+' The bag is blue.')
                current={e.label:r for r,e in reading.inspect()['scene_base'].entities.items()}
                self.assertEqual(identities['bag'],current['bag']);self.assertNotIn(identities['room'],current.values())
                self.assertIn('river',current)
                self.assertEqual(reading.converse('Does the worker carry the bag to the river?')['status'],'supported')
                self.assertEqual(reading.converse('Does the worker carry the bag to a room?')['status'],'unknown')
                reading.withdraw();self.assertFalse(reading.inspect()['scene_base'].entities)
                self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)
            with Engine(database,diagnostics=False) as engine:
                reading=session(engine,'carry-source');self.assertEqual(reading.text,'')
                self.assertFalse(reading.inspect()['scene_base'].entities)


if __name__=='__main__':unittest.main()
