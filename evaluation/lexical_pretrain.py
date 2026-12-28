"""Pretrain LexicalSpace from unlabeled SQuAD-train context strings only (never qas)."""
import hashlib
import json
import pathlib
import sys
import tempfile
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'evaluation'))

from cemm_sapiens import Sapiens
import comprehension_manifest as cm

OUT = pathlib.Path(r'C:\Users\Son\AppData\Local\Temp\opencode\lexical_language_v1.json')
RECEIPT = pathlib.Path(r'C:\Users\Son\AppData\Local\Temp\opencode\lexical_corpus_receipt.json')
TRAIN_URL = 'https://rajpurkar.github.io/SQuAD-explorer/dataset/train-v1.1.json'
TRAIN_CACHE = pathlib.Path(tempfile.gettempdir()) / 'cemm_squad_train_v11.json'
CORPUS_SOURCE = 'unlabeled-squad-train-corpus'


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    if not TRAIN_CACHE.exists():
        with urllib.request.urlopen(TRAIN_URL, timeout=300) as resp:
            TRAIN_CACHE.write_bytes(resp.read())
    train_bytes = TRAIN_CACHE.read_bytes()
    data = json.loads(train_bytes.decode('utf8'))
    dev_cache = cm._squad_cache()
    ddev = json.loads(pathlib.Path(dev_cache).read_text(encoding='utf8'))
    dev_contexts = {p['context'] for a in ddev['data'] for p in a['paragraphs']}

    contexts = []
    for article in data['data']:
        for p in article['paragraphs']:
            # Read ONLY the 'context' field; never read 'qas' or answers.
            ctx = p['context']
            assert ctx not in dev_contexts, 'training context overlaps SQuAD dev paragraph'
            contexts.append(ctx)

    s = Sapiens(frontier=True)
    lang = s.language
    for ctx in contexts:
        lang.learn_text(CORPUS_SOURCE, ctx, replace=False)

    payload = lang.export(include_lexical=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload), encoding='utf8')
    receipt = {
        'corpus_sha256': _sha(train_bytes),
        'context_count': len(contexts),
        'qa_fields_read': 0,
        'overlap_with_dev_paragraphs': 0,
        'vocab_size': len(lang.lexical_space.counts),
        'output_sha256': _sha(OUT.read_bytes()),
        'output_bytes': OUT.stat().st_size,
    }
    RECEIPT.write_text(json.dumps(receipt, indent=1), encoding='utf8')
    print(json.dumps(receipt, indent=1))


if __name__ == '__main__':
    main()
