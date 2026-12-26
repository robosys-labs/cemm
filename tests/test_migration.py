import json
import tempfile
import unittest
from pathlib import Path

from cemm_sapiens.facade import Sapiens
from cemm_sapiens.migration import capture_turns, migrate, rollback


class MigrationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.src = self.base/'v4'
        self.out = self.base/'new'
        self.sidecar = self.base/'turns'
        self.src.write_text(json.dumps(dict(revision=4, focus={}, changes={}, parents={},
            serial=13, corrections={'answer': [['a', 'b', 0.5]]}, journal={},
            nucleus={'frames': ['unsupported'], 'states': ['missing time']},
            classroom=dict(revision=1, sources={'lesson': {'revision': 1, 'forms': {'ran':'run'}}}))))

    def test_preview_and_rollback(self):
        original = self.src.read_bytes()
        preview = migrate(self.src)
        self.assertEqual(list(self.base.iterdir()), [self.src])
        self.assertIn('nucleus', preview['quarantine'])
        self.assertIn('corrections', preview['quarantine'])
        self.assertEqual(preview, migrate(self.src, self.out))
        restored = Sapiens.load(self.out/'reader.json')
        self.assertIn('lesson', restored.classroom.sources)
        self.assertEqual(restored.revision, 0)
        self.assertEqual(self.src.read_bytes(), original)
        self.assertEqual((self.out/'legacy.json').stat().st_mode & 0o222, 0)
        copy = self.base/'old'
        rollback(self.out, copy)
        self.assertEqual(copy.read_bytes(), original)
        with self.assertRaises(FileExistsError):
            rollback(self.out, self.src)
        with self.assertRaises(FileExistsError):
            migrate(self.src, self.out)
        (self.out/'legacy.json').chmod(0o600)
        (self.out/'legacy.json').write_bytes(b'corrupt')
        with self.assertRaises(ValueError):
            rollback(self.out, self.base/'again')

    def test_turn_binding_and_repetition(self):
        data = capture_turns(self.src, [('0', 'Ada ran. Jo slept.', 'day/5'),
                                        ('1', 'Ada ran.', 'day/5')])
        self.sidecar.write_text(json.dumps(data))
        manifest = migrate(self.src, self.out, sidecar=self.sidecar)
        self.assertEqual(manifest['mapping']['turn/1']['revisions'], [1, 2])
        reader = Sapiens.load(self.out/'reader.json')
        self.assertEqual([x.source for x in reader.journal.records], ['day/5']*3)
        self.assertEqual(len(manifest['snapshot']['worlds']), 2)
        data['turns'].clear()
        self.sidecar.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            migrate(self.src, self.base/'bad', sidecar=self.sidecar)
        self.assertFalse((self.base/'bad').exists())

    def test_u5_issuers_withdrawals_and_expiry(self):
        def entity(i, name):
            return dict(id=i, kind='entity', key=name.lower(), label=name, source='self',
                        category='object', scope='local', aliases=[])
        event = dict(id=3, kind='event', op='observe', roles=dict(subject='ring',
                     axis='owner', value='dee'), at=7, until=None, origin='self', source='self',
                     positive=True, verified=True, mode='assert', guard=None,
                     branch={}, options=[], raw='', meta={})
        rows = [entity(1,'Ring'), entity(2,'Dee'), event, dict(event,id=4,until=9),
                dict(id=5, source='self', kind='withdraw', target=3),
                dict(event,id=6, mode='reading', op='unit', roles={}, raw='Tim ran.',
                     verified=False, meta=dict(start=3,doc=6,scope='local'))]
        self.src.write_text(json.dumps([2, {'location':1}, rows]))
        manifest = migrate(self.src, self.out)
        self.assertIn('u5/4', manifest['quarantine'])
        reader = Sapiens.load(self.out/'reader.json')
        self.assertEqual(reader.journal.records[-1].data['offset'], 3)
        self.assertEqual(reader.journal.records[-2].data, [3])
        self.assertEqual(len(reader.view(document='u5:events', as_of=3).claims), 1)
        self.assertFalse(reader.view(document='u5:events').claims)
        rows[4]['source'] = 'other'
        self.src.write_text(json.dumps([2, {}, rows]))
        with self.assertRaises(ValueError):
            migrate(self.src)
