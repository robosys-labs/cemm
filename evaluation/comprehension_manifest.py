"""Build and verify pre-registered frozen benchmark manifests (never edited for tuning)."""
import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MANIFEST_PATH = HERE / 'frontier_benchmarks_v1.json'
MC160_PATH = HERE / 'mc160_open_test.json'
SUMMARY_SOURCES_PATH = HERE / 'summary_sources_v1.json'
SQUAD_LOCAL_FALLBACK = Path(r'C:\dev\cemm-holistic\reports\action12\local\squad_dev.json')
MC160_DIR = Path(r'C:\dev\CEMM_Nucleus_1.12_Comprehension\evaluation17\mc160')

SALT = 'frontier-comprehension-v1'


def _sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def _sha_file(p):
    return _sha_bytes(Path(p).read_bytes())


def _h(text):
    return hashlib.sha256(str(text).encode('utf8')).hexdigest()


def _ensure_funnel_importable():
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))


def _squad_cache():
    _ensure_funnel_importable()
    import funnel
    if not funnel.CACHE.exists():
        if SQUAD_LOCAL_FALLBACK.exists():
            shutil.copyfile(SQUAD_LOCAL_FALLBACK, funnel.CACHE)
        else:
            # Trigger funnel's own download path.
            funnel.load_sample(1)
    return Path(funnel.CACHE)


def build():
    _ensure_funnel_importable()
    import funnel
    dev_data = json.loads(_squad_cache().read_text(encoding='utf8'))
    sample240 = funnel.load_sample(240)
    excluded_ctx = {_h(x['context']) for x in sample240}
    role_panel = json.loads((HERE / 'role_accuracy.json').read_text(encoding='utf8'))
    role_heads = {c['text'].strip()[:40] for c in role_panel}

    articles = sorted({a['title'] for a in dev_data['data']}, key=lambda t: _h(SALT + ':' + t))
    paragraphs = []
    for a in dev_data['data']:
        for p in a['paragraphs']:
            if _h(p['context']) in excluded_ctx:
                continue
            if any(h and h in p['context'] for h in role_heads):
                continue
            paragraphs.append((a['title'], p))
    by_article = {}
    for title, p in paragraphs:
        by_article.setdefault(title, []).append(p)
    for title in by_article:
        by_article[title].sort(key=lambda p: _h('para:' + p['context']))

    def pick_qas(article_list, limit):
        # Round-robin paragraphs across ALL articles so every listed article contributes.
        out = []
        cursors = {t: 0 for t in article_list}
        progress = True
        while len(out) < limit and progress:
            progress = False
            for title in article_list:
                paras = by_article.get(title, ())
                i = cursors[title]
                if i >= len(paras):
                    continue
                cursors[title] = i + 1
                progress = True
                p = paras[i]
                for qa in p['qas']:
                    out.append({
                        'qa_id': qa['id'],
                        'article': title,
                        'context_sha256': _h(p['context']),
                        'question_sha256': _h(qa['question']),
                        'answer_sha256': [_h(a) for a in qa['answers']],
                    })
                    if len(out) >= limit:
                        return out
        return out

    dev_arts = articles[:16]
    hold_arts = articles[16:32]
    sum_arts = articles[32:48]
    squad_dev = pick_qas(dev_arts, 300)
    squad_hold = pick_qas(hold_arts, 600)
    assert len(squad_dev) == 300, len(squad_dev)
    assert len(squad_hold) == 600, len(squad_hold)

    # MC160 open-answer self-contained fixture (MSR-LA applies; questions omit options)
    tsv_lines = (MC160_DIR / 'mc160.test.tsv').read_text(encoding='utf8').splitlines()
    ans_lines = (MC160_DIR / 'mc160.test.ans').read_text(encoding='utf8').splitlines()
    letters = 'abcd'
    mc_stories = []
    for line, arow in zip(tsv_lines, ans_lines):
        f = line.split('\t')
        sid = f[0]
        aletters = [x.lower() for x in arow.replace('\t', ' ').split()
                    if len(x) == 1 and x.lower() in letters][:4]
        assert len(aletters) == 4, (sid, arow)
        qs = []
        for qi in range(4):
            off = 3 + qi * 5
            qraw = f[off]
            question = qraw.split(': ', 1)[1] if ': ' in qraw else qraw
            opts = f[off + 1:off + 5]
            qs.append({'question': question, 'gold': opts[letters.index(aletters[qi])]})
        mc_stories.append({'id': sid, 'story': f[2], 'questions': qs})
    assert len(mc_stories) == 60, len(mc_stories)
    MC160_PATH.write_text(json.dumps({
        'notice': 'MCTest MC160 test, MSR-LA applies. Options omitted from items; open-answer only.',
        'source_tsv_sha256': _sha_file(MC160_DIR / 'mc160.test.tsv'),
        'stories': mc_stories,
    }, ensure_ascii=False, indent=1) + '\n', encoding='utf8')

    # Round-robin first paragraphs across all 16 summary articles -> exactly 40 passages.
    summary_paras = []
    _cursors = {t: 0 for t in sum_arts}
    while len(summary_paras) < 40:
        _progress = False
        for title in sum_arts:
            paras = by_article.get(title, ())
            i = _cursors[title]
            if i >= len(paras):
                continue
            _cursors[title] = i + 1
            _progress = True
            summary_paras.append({'article': title, 'context_sha256': _h(paras[i]['context'])})
            if len(summary_paras) >= 40:
                break
        if not _progress:
            break
    assert len(summary_paras) == 40, len(summary_paras)
    SUMMARY_SOURCES_PATH.write_text(json.dumps({
        'notice': 'Passages for content-unit summarization rubric; articles disjoint from QA dev/holdout.',
        'passages': summary_paras,
    }, ensure_ascii=False, indent=1) + '\n', encoding='utf8')
    sum_dev_src = summary_paras[:12]
    sum_hold_src = summary_paras[12:40]

    manifest = {
        'salt': SALT,
        'squad_cache_sha256': _sha_file(_squad_cache()),
        'excluded_funnel_context_hashes': sorted(excluded_ctx),
        'dev_articles': dev_arts,
        'holdout_articles': hold_arts,
        'summary_articles': sum_arts,
        'squad_dev': squad_dev,
        'squad_holdout': squad_hold,
        'mc160': [s['id'] for s in mc_stories],
        'mc160_file_sha256': _sha_file(MC160_PATH),
        'summary_dev_sources': [x['context_sha256'] for x in sum_dev_src],
        'summary_holdout_sources': [x['context_sha256'] for x in sum_hold_src],
        'summary_sources_file_sha256': _sha_file(SUMMARY_SOURCES_PATH),
        'prose_holdout_file_sha256': None,
        'prose_dev_file_sha256': None,
        'summary_units_file_sha256': None,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=1) + '\n', encoding='utf8')
    return manifest


def lock_authoring_hashes():
    manifest = json.loads(MANIFEST_PATH.read_text(encoding='utf8'))
    mapping = {
        'prose_holdout_file_sha256': 'prose_holdout_v1.json',
        'prose_dev_file_sha256': 'prose_dev_v1.json',
        'summary_units_file_sha256': 'summary_units_v1.json',
    }
    for key, name in mapping.items():
        p = HERE / name
        if p.exists():
            manifest[key] = _sha_file(p)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=1) + '\n', encoding='utf8')


def _squad_index():
    data = json.loads(_squad_cache().read_text(encoding='utf8'))
    out = {}
    for a in data['data']:
        for p in a['paragraphs']:
            for qa in p['qas']:
                out[qa['id']] = (a['title'], p['context'], qa)
    return out


def load_and_verify(root=ROOT):
    manifest = json.loads(Path(MANIFEST_PATH).read_text(encoding='utf8'))
    assert _sha_file(_squad_cache()) == manifest['squad_cache_sha256'], 'SQuAD cache hash mismatch'
    assert _sha_file(MC160_PATH) == manifest['mc160_file_sha256'], 'MC160 fixture hash mismatch'
    assert _sha_file(SUMMARY_SOURCES_PATH) == manifest['summary_sources_file_sha256'], 'summary sources hash mismatch'
    optional = {
        'prose_holdout_file_sha256': 'prose_holdout_v1.json',
        'prose_dev_file_sha256': 'prose_dev_v1.json',
        'summary_units_file_sha256': 'summary_units_v1.json',
    }
    for key, name in optional.items():
        if manifest.get(key) is not None:
            assert _sha_file(HERE / name) == manifest[key], f'frozen fixture edited: {name}'
    index = _squad_index()
    for group in ('squad_dev', 'squad_holdout'):
        for row in manifest[group]:
            title, context, qa = index[row['qa_id']]
            assert title == row['article']
            assert _h(context) == row['context_sha256']
            assert _h(qa['question']) == row['question_sha256']
            assert [_h(a) for a in qa['answers']] == row['answer_sha256']
    return manifest


def materialize_squad(group):
    manifest = load_and_verify()
    index = _squad_index()
    return [index[row['qa_id']] for row in manifest[group]]


def materialize_mc160():
    load_and_verify()
    return json.loads(MC160_PATH.read_text(encoding='utf8'))['stories']


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--lock-authoring', action='store_true')
    args = parser.parse_args()
    if args.lock_authoring:
        lock_authoring_hashes()
        print('locked authoring hashes in', MANIFEST_PATH)
    else:
        m = build()
        load_and_verify()
        print('built and verified manifest:', len(m['squad_dev']), len(m['squad_holdout']), len(m['mc160']),
              'summary sources:', len(m['summary_dev_sources']) + len(m['summary_holdout_sources']))
