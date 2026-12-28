import json
from pathlib import Path
from unittest import TestCase
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'evaluation'))
import comprehension_manifest as cm


def _validate_prose(path, expected_stories):
    data = json.loads(Path(path).read_text(encoding='utf8'))
    assert isinstance(data.get('stories'), list)
    assert len(data['stories']) == expected_stories
    ids = set()
    n_ans = n_foil = 0
    for s in data['stories']:
        assert s['id'] not in ids
        ids.add(s['id'])
        words = s['story'].split()
        assert len(words) >= 45, (s['id'], len(words))
        assert len(s['questions']) == 5
        for q in s['questions']:
            assert q['question'].strip()
            assert isinstance(q['answers'], list)
            assert isinstance(q['expected_statuses'], list) and q['expected_statuses']
            assert q['skill']
            if q['answers']:
                n_ans += 1
                assert all(str(a).strip() for a in q['answers'])
                assert q['expected_statuses'] == ['supported', 'hypothesis']
            else:
                n_foil += 1
                assert q['expected_statuses'] == ['unknown', 'unresolved']
    assert n_ans == expected_stories * 4, n_ans
    assert n_foil == expected_stories, n_foil
    return True


def _validate_units(path):
    data = json.loads(Path(path).read_text(encoding='utf8'))
    assert len(data['passages']) == 40
    seen = set()
    for p in data['passages']:
        assert p['context_sha256'] not in seen
        seen.add(p['context_sha256'])
        sal = [u for u in p['units'] if u['salient']]
        non = [u for u in p['units'] if not u['salient']]
        assert len(sal) >= 4 and len(non) >= 3, (p['context_sha256'], len(sal), len(non))
        uids = [u['id'] for u in p['units']]
        assert len(uids) == len(set(uids))
        for u in p['units']:
            assert u['anchors'] and all(isinstance(a, str) and len(a.split()) >= 2 for a in u['anchors'])
            assert 0.5 <= u['threshold'] <= 0.8
    return True


class AuthoredFixtureTests(TestCase):
    def test_prose_fixtures(self):
        _validate_prose(ROOT / 'evaluation' / 'prose_holdout_v1.json', 40)
        _validate_prose(ROOT / 'evaluation' / 'prose_dev_v1.json', 12)

    def test_summary_units(self):
        _validate_units(ROOT / 'evaluation' / 'summary_units_v1.json')

    def test_locked_in_manifest(self):
        m = cm.load_and_verify(ROOT)
        for key in ('prose_holdout_file_sha256', 'prose_dev_file_sha256', 'summary_units_file_sha256'):
            self.assertIsNotNone(m[key], f'{key} was not locked via --lock-authoring')


if __name__ == '__main__':
    import unittest
    unittest.main()
