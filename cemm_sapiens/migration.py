"""Offline import into a new version directory. The original writer must be stopped.

migrate(path) previews, migrate(path, new_dir) publishes, rollback(new_dir, copy)
restores the exact original. For practice snapshots with retained in-memory turns,
serialize capture_turns(path, old_reader._turns) as a sidecar at export time.
Hashes detect accidental corruption, not the provenance of an untrusted exporter.
"""
import json
import os
import tempfile
from hashlib import sha256
from pathlib import Path

from .facade import Sapiens, segment
from .journal import canonical, digest


def _sha(blob):
    return sha256(blob).hexdigest()


def capture_turns(path, turns):
    turns = list(turns)
    return dict(checkpoint_sha256=_sha(Path(path).read_bytes()), turns=turns,
                turns_sha256=digest(turns))


def _practice(old, extra, reader, quarantine, links):
    if old.get('revision') not in (1, 2, 3, 4) or not {'focus', 'changes', 'parents',
            'serial', 'corrections'} <= old.keys():
        raise ValueError('unsupported practice snapshot')
    for key in sorted(old.keys() - {'revision', 'classroom'}):
        # This includes score adjustments named "corrections", not source edits.
        quarantine[key] = 'derived or ungrounded legacy data'
    if old['revision'] == 4:
        classroom = old['classroom']
        if classroom['revision'] != 1:
            raise ValueError('unknown classroom version')
        for source, lesson in classroom['sources'].items():
            reader.teach_comprehension(lesson, source=source)
            links['lesson/' + source] = dict(classroom=source, digest=digest(lesson))
    elif 'classroom' in old:
        quarantine['classroom'] = 'unversioned lessons'
    batch = []
    for i, row in enumerate(extra, 1):
        if not isinstance(row, list) or len(row) != 3 or not all(
                isinstance(x, str) and x.strip() for x in row):
            raise ValueError('invalid legacy turn')
        context, text, source = row
        doc = 'practice:' + context
        start = len(batch) + 1
        for j, (sentence, offset) in enumerate(segment(text)):
            batch.append((source, doc, 'text', dict(text=sentence, offset=offset),
                          None, f'turn/{i}/{j}', ''))
        if start > len(batch):
            raise ValueError('empty observation')
        links[f'turn/{i}'] = dict(source=source, revisions=list(range(start, len(batch)+1)))
    return batch


def _u5(old, quarantine, links):
    """Preserve raw units, exact unbounded observations and applicable withdrawals."""
    version, policies, rows = old
    if version != 2 or not isinstance(policies, dict) or not isinstance(rows, list):
        raise ValueError('unsupported U5 export')
    quarantine['policies'] = 'legacy inference policies are not observations'
    batch, revoked, labels = [], set(), {}
    entities = [r for r in rows if r['kind'] == 'entity']
    names = [r['label'].casefold() for r in entities]
    for i, r in enumerate(rows, 1):
        key, source, kind = f'u5/{i}', r['source'], r['kind']
        if type(r['id']) != int or r['id'] != i or not isinstance(source, str) or not source:
            raise ValueError('invalid legacy coordinates')
        doc, at, body = 'u5:events', None, None
        if kind == 'entity':
            if r['key'] in labels:
                raise ValueError('duplicate identity')
            labels[r['key']] = None
            if (r['scope'] == 'local' and not r['aliases'] and r['label'].strip()
                    and names.count(r['label'].casefold()) == 1):
                labels[r['key']] = r['label']
                kind, body = 'marker', dict(identity=r)
        elif kind == 'withdraw':
            n = r['target']
            if (type(n) != int or not 0 < n < i or n in revoked or
                    rows[n-1]['source'] != source or rows[n-1]['kind'] in ('withdraw', 'entity')):
                raise ValueError('invalid legacy withdrawal')
            revoked.add(n)
            if f'u5/{n}' in links:
                body = links[f'u5/{n}']['revisions']
                doc = batch[body[0]-1][1]
        elif kind == 'event' and (r['until'] is None and r['guard'] is None and
                not r['options'] and not r['branch'] and r['positive'] is True and
                type(r['at']) == int and 0 <= r['at'] < 10**15 and r['origin'] == source):
            at, meta, roles = r['at'], r['meta'], r['roles']
            if (r['op'] == 'unit' and r['mode'] == 'reading' and meta['scope'] == 'local'
                    and isinstance(r['raw'], str) and r['raw'].strip()
                    and type(meta['start']) == int and meta['start'] >= 0
                    and type(meta['doc']) == int and 0 < meta['doc'] <= i):
                doc = f"u5:{meta['doc']}"
                kind, body = 'text', dict(text=r['raw'], offset=meta['start'])
            elif (r['op'] == 'observe' and r['mode'] == 'assert' and r['verified'] is True
                  and set(roles) == {'subject', 'axis', 'value'} and
                  roles['axis'] in ('owner', 'custodian', 'inside', 'driver', 'resident')
                  and policies.get(roles['axis']) is None and labels.get(roles['subject'])
                  and labels.get(roles['value'])):
                kind = 'structured'
                body = dict(claim=dict(op='state', actor=labels[roles['subject']],
                                       relation=roles['axis'], value=labels[roles['value']]))
        if body is None:
            quarantine[key] = 'unsupported operation, scope, identity, interval or evidence'
        else:
            batch.append((source, doc, kind, body, at, key, ''))
            links[key] = dict(source=source, revisions=[len(batch)])
    if len(links) + len(quarantine) - 1 != len(rows):
        raise ValueError('unreconciled journal')
    return batch


def _snapshot(reader):
    docs = {reader.document} | {r.document for r in reader.journal.records}
    return dict(worlds={d: reader.view(document=d).world_hash for d in sorted(docs)},
                journal=digest(reader.journal.dump()), classroom=digest(reader.classroom.sources))


def _write(path, blob):
    with path.open('xb') as f:
        f.write(blob)
        os.fchmod(f.fileno(), 0o400)
        f.flush()
        os.fsync(f.fileno())


def migrate(path, destination=None, *, sidecar=None):
    """Return identical reconciliation reports in preview and publish modes."""
    raw = Path(path).read_bytes()
    old = json.loads(raw)
    backups, extra = {'legacy.json': raw}, []
    if sidecar is not None:
        backups['turns.json'] = Path(sidecar).read_bytes()
        data = json.loads(backups['turns.json'])
        extra = data['turns']
        if (not isinstance(old, dict) or not isinstance(extra, list) or
                data['checkpoint_sha256'] != _sha(raw) or data['turns_sha256'] != digest(extra)):
            raise ValueError('turn archive mismatch')
    reader, quarantine, links = Sapiens(), {}, {}
    if isinstance(old, dict):
        batch = _practice(old, extra, reader, quarantine, links)
        origin = f"practice-{old['revision']}"
    elif isinstance(old, list) and len(old) == 3:
        origin, batch = 'u5-2', _u5(old, quarantine, links)
    else:
        raise ValueError('unknown checkpoint format')
    if batch:
        reader.document = batch[-1][1]
        reader._commit(batch)
    manifest = dict(origin=origin, version=reader.journal.version, mapping=links,
                    quarantine=quarantine, snapshot=_snapshot(reader),
                    backups={k: _sha(v) for k, v in backups.items()})
    if destination is None:
        return manifest
    dest = Path(destination)
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp)
        for name, blob in backups.items():
            _write(stage/name, blob)
        reader.save(stage/'reader.json')
        if _snapshot(Sapiens.load(stage/'reader.json')) != manifest['snapshot']:
            raise ValueError('semantic checkpoint mismatch')
        _write(stage/'manifest.json', canonical(manifest).encode())
        stage.rename(dest)
    return manifest


def rollback(directory, copy):
    """Recover a separate copy without modifying the live or archived version."""
    base = Path(directory)
    manifest = json.loads((base/'manifest.json').read_bytes())
    blob = (base/'legacy.json').read_bytes()
    if _sha(blob) != manifest['backups']['legacy.json']:
        raise ValueError('corrupt archive')
    _write(Path(copy), blob)
