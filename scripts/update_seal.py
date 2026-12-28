"""Regenerate CONTENTS.sha256 and a22_langgen_source.seal.json deterministically."""
import argparse
import hashlib
import json
from pathlib import Path


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def update(root, note):
    root = Path(root)
    pkg = root / 'cemm_sapiens'
    files = {}
    for path in sorted(pkg.glob('*.py')):
        files[path.name] = _sha(path)
    proposals_dir = pkg / 'proposals'
    if proposals_dir.is_dir():
        for path in sorted(proposals_dir.glob('*.py')):
            files['proposals\\' + path.name] = _sha(path)
    aggregate = hashlib.sha256(
        json.dumps(files, sort_keys=True).encode('utf8')).hexdigest()
    seal_path = root / 'a22_langgen_source.seal.json'
    seal = {}
    if seal_path.exists():
        seal = json.loads(seal_path.read_text(encoding='utf8'))
    seal.update({
        'aggregate_sha256': aggregate,
        'file_count': len(files),
        'files': files,
        'note': str(note).replace('﻿', '').strip(),
    })
    seal_path.write_text(json.dumps(seal, indent=1) + '\n', encoding='utf8')

    manifest_path = root / 'CONTENTS.sha256'
    rels = []
    if manifest_path.exists():
        for line in manifest_path.read_text(encoding='utf8').splitlines():
            if line.strip():
                rels.append(line.split(None, 1)[1].strip())
    for key in files:
        rel = ('cemm_sapiens/proposals/' + key.split('\\', 1)[1]
               if key.startswith('proposals\\') else 'cemm_sapiens/' + key)
        rels.append(rel)
    for folder in ('evaluation', 'checks', 'tests', 'scripts'):
        pkg_dir = root / folder
        if pkg_dir.is_dir():
            for py in sorted(pkg_dir.glob('*.py')):
                rels.append(py.relative_to(root).as_posix())
    rels.append('scripts/update_seal.py')
    rels = sorted(dict.fromkeys(rels))
    lines = [f'{_sha(root / rel)}  {rel}' for rel in rels if (root / rel).is_file()]
    manifest_path.write_text('\n'.join(lines) + ('\n' if lines else ''), encoding='utf8')
    return seal


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument('--note-file', required=True)
    args = parser.parse_args(argv)
    note = Path(args.note_file).read_text(encoding='utf8')
    seal = update(args.root, note)
    print('aggregate', seal['aggregate_sha256'], 'files', seal['file_count'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
