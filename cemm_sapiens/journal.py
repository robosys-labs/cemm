"""Append-only records over a continuous associative memory.

Recording sequence, source offsets, document and valid time are
distinct.  Storage is the content-addressed memory log: commits
append record chunks continuously (no whole-file rewrite, no
whole-history scan on the write path), checkpoints are either a meta
chunk appended to the live log or a fresh log streamed record by
record, and legacy monolithic JSON checkpoints still load.
"""
from dataclasses import dataclass, asdict
import json, os, tempfile
from hashlib import sha256
from pathlib import Path

from .memory_log import MemoryLog, is_memory_log, normalize


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def digest(value):
    return sha256(canonical(value).encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class Record:
    rev: int
    source: str
    document: str
    kind: str
    payload: str
    valid: int
    delivery: str = ''
    branch: str = ''
    @property
    def data(self):
        return json.loads(self.payload)
    @property
    def key(self):
        return f'r{self.rev}'


class Journal:
    version = 1

    def __init__(self, records=(), log=None):
        self._records = tuple(records)
        self._log = log
        self._ids = {}
        self._by_rev = {}
        for i, r in enumerate(self._records, 1):
            if r.rev != i or not r.source or r.valid < 0:
                raise ValueError('bad journal coordinates')
            if r.delivery:
                if r.delivery in self._ids:
                    raise ValueError('duplicate delivery')
                self._ids[r.delivery] = r
            if r.kind == 'withdraw' and any(n >= i or n < 1 for n in r.data):
                raise ValueError('invalid withdrawal')
            self._by_rev[r.rev] = r

    @property
    def records(self):
        return self._records

    @property
    def revision(self):
        return len(self.records)

    @property
    def log(self):
        return self._log

    def get(self, rev):
        return self._by_rev.get(rev)

    def commit(self, items):
        """Validate a batch before publishing its immutable records.

        On a log-backed journal the validated records are appended to
        the continuous memory first; a failed append rolls the log
        back to its pre-commit mark so storage and memory agree.
        """
        ids = self._ids.copy()
        pending = []
        for item in items:
            source, doc, kind, body, t, delivery, branch = item
            body = canonical(body)
            if not source or not doc or not isinstance(source, str):
                raise ValueError('source/document needed')
            if delivery and delivery in ids:
                r = ids[delivery]
                if (source, doc, kind, body, branch) != (r.source, r.document, r.kind, r.payload, r.branch) or (t is not None and t != r.valid):
                    raise ValueError('delivery ID reused with different content')
                continue
            rev = self.revision + len(pending) + 1
            if t is None:
                t = rev
            if not isinstance(t, int) or t < 0:
                raise ValueError('invalid event time')
            r = Record(rev, source, doc, kind, body, t, delivery, branch)
            if kind == 'withdraw' and any(n >= rev or n < 1 for n in r.data):
                raise ValueError('invalid withdrawal')
            if delivery:
                ids[delivery] = r
            pending.append(r)
        if pending and self._log is not None:
            mark = self._log.mark()
            try:
                for r in pending:
                    self._log.append(asdict(r))
            except Exception:
                self._log.rollback(mark)
                raise
        self._records += tuple(pending)
        self._ids = ids
        for r in pending:
            self._by_rev[r.rev] = r
        return tuple(pending)

    def active(self, document, as_of=None, branch='', source=None, at=None):
        cut = self.revision if as_of is None else as_of
        if not isinstance(cut, int) or not 0 <= cut <= self.revision:
            raise ValueError('unknown revision')
        hidden = set()
        live = []
        for r in reversed(self.records[:cut]):
            if r.rev in hidden or (r.branch and r.branch != branch):
                continue
            if r.kind == 'withdraw':
                hidden.update(r.data)
                continue
            if r.document not in (document, '*'):
                continue
            if source is not None and r.source != source and r.document != '*':
                continue
            if at is not None and r.valid > at and r.document != '*':
                continue
            live.append(r)
        return tuple(sorted(live, key=lambda r: (r.valid, r.rev)))

    def dump(self):
        return [asdict(r) for r in self.records]

    def checkpoint(self, path, **meta):
        """Persist a snapshot.  On the live log's own path this is one
        appended meta chunk (continuous); elsewhere a fresh log is
        streamed to a temp file and atomically replaced into place."""
        path = Path(path)
        meta = normalize(meta)
        if self._log is not None and path.resolve() == self._log.path.resolve():
            self._log.append({'__meta__': meta})
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mktemp(dir=path.parent, prefix=path.name + '.', suffix='.tmp'))
        log = MemoryLog(tmp)
        try:
            for r in self.records:
                log.append(asdict(r))
            log.append({'__meta__': meta})
            log.close()
            # Remove stale rotated segments of any previous checkpoint.
            for stale in path.parent.glob(path.name + '.*'):
                if stale.is_file() and stale.suffix not in ('.tmp',):
                    try:
                        stale.unlink()
                    except OSError:
                        pass
            os.replace(tmp, path)
            if hasattr(os, 'O_DIRECTORY'):
                try:
                    fd = os.open(path.parent, os.O_DIRECTORY)
                    try:
                        os.fsync(fd)
                    finally:
                        os.close(fd)
                except OSError:
                    pass
        finally:
            log.close()
            if tmp.exists():
                tmp.unlink()

    def compact(self):
        """Sleep-like consolidation of the backing memory (if any)."""
        if self._log is not None:
            self._log.compact()

    def close(self):
        if self._log is not None:
            self._log.close()

    @classmethod
    def open_log(cls, path, max_segment_bytes=None, sync=False):
        """Open (creating if needed) a continuously writable journal."""
        log = MemoryLog(path, max_segment_bytes=max_segment_bytes, sync=sync, strict=True)
        journal, _meta = cls._from_log(log)
        journal._log = log
        return journal

    @classmethod
    def _from_log(cls, log):
        records = []
        meta = {}
        for value in log.iter_values():
            if isinstance(value, dict) and set(value) == {'__meta__'}:
                meta = value['__meta__']
            elif isinstance(value, dict) and 'rev' in value and 'payload' in value:
                records.append(Record(**value))
        records.sort(key=lambda r: r.rev)
        return cls(records), meta

    @classmethod
    def load(cls, path, attach=False):
        """Load a checkpoint: continuous memory log (preferred) or the
        legacy monolithic JSON format.  With ``attach=True`` a log-backed
        journal stays writable at ``path`` for continuous appends."""
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(str(path))
        if is_memory_log(path):
            log = MemoryLog(path, strict=True)
            try:
                journal, meta = cls._from_log(log)
            except Exception:
                log.close()
                raise
            if attach:
                journal._log = log
            else:
                log.close()
            return journal, meta
        obj = json.loads(path.read_text(encoding='utf-8'))
        p = obj['payload']
        if p['version'] != cls.version or digest(p) != obj['checksum']:
            raise ValueError('unknown or corrupt checkpoint')
        return cls(Record(**r) for r in p['records']), p['metadata']
