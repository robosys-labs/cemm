"""Continuous associative memory.

Storage follows how memory actually behaves, not how ledgers (or even
relational databases) do:

* **Content addressing.** A chunk's address is the hash of its own
  payload.  Retrieval is by address (a cue), through an index, never
  by scanning a predecessor chain.  Identical content deduplicates for
  free, and chunks reference each other by address, forming an
  associative graph rather than a sequence.  There is no schema: any
  JSON-shaped value is a legal trace.
* **Local integrity, graceful forgetting.** Each chunk carries only
  its own checksum.  A torn or corrupt chunk loses that trace alone;
  neighbours stay retrievable.  Deletion is tombstoning (decay), and
  resurrection by re-appending the same content is always possible.
* **Associative retrieval.** Every string in a chunk is auto-indexed
  into facets, so recall works by partial cues, not exact keys.
  Links between chunks are first-class traces; retrieval spreads
  activation along them.  ``retrieve`` assembles a reconstructive
  bundle: the chunk, its linked neighbours, and an explicit list of
  missing pieces — partial recall instead of failure.
* **Use strengthening.** Recalling a trace can strengthen it
  (``strengthen`` writes a use trace); cue ranking prefers stronger
  and more recently written traces.  Unused traces are not deleted by
  ranking alone — forgetting stays explicit and local.
* **Consolidation.** ``compact`` is the sleep-like pass: live traces
  are rewritten into fresh segments, tombstoned/corrupt space is
  reclaimed, superseded duplicates collapse by address.
* **Continuous append.** New traces append to the tail segment;
  opening repairs a torn tail by truncating to the last complete
  chunk and resumes.  Nothing already written is ever rewritten.

Payloads are length-prefixed bytes behind a codec byte (canonical
JSON today), so framing survives codec evolution.  ``normalize``
gives values a stable JSON form (tuples/sets become lists, keys
become strings) so digests match before and after a round trip.
"""
from __future__ import annotations

import json
import os
import re
import struct
from hashlib import sha256
from pathlib import Path

MAGIC = b'CEMMLOG1'
_HEADER = struct.Struct('>IBBH32s')  # length, codec, flags, reserved, payload sha256
CODEC_JSON = 1
CODEC_TYPED = 2  # a27 typed binary codec: tuples/sets/keys round-trip exactly
_TOMBSTONE = '__tombstone__'
_META = '__meta__'
_LINK = '__link__'
_USE = '__use__'
_TOKEN = re.compile(r'[^\W_]+', re.UNICODE)


def normalize(value):
    """Stable JSON-shaped form: tuples/sets become lists, keys become strings."""
    if isinstance(value, dict):
        return {str(k): normalize(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [normalize(v) for v in value]
    if isinstance(value, (set, frozenset)):
        return sorted((normalize(v) for v in value), key=repr)
    return value


def canonical_bytes(value):
    return json.dumps(normalize(value), sort_keys=True,
                      separators=(',', ':'), ensure_ascii=False,
                      allow_nan=False).encode('utf-8')


def _sorted_normalize(value):
    if isinstance(value, dict):
        return {str(k): _sorted_normalize(value[k]) for k in sorted(value, key=lambda x: str(x))}
    if isinstance(value, (list, tuple)):
        return [_sorted_normalize(v) for v in value]
    if isinstance(value, (set, frozenset)):
        return sorted((_sorted_normalize(v) for v in value), key=repr)
    return value


def content_address(value):
    """The address of a chunk: the hash of its canonical payload.

    Computed over the sorted-normalized form encoded with the typed
    codec, so identical values constructed in different key orders
    share one address while payloads still round-trip exactly.
    """
    from .associative_memory import encode as _typed_encode
    return sha256(_typed_encode(_sorted_normalize(value))).hexdigest()


def _encode(value):
    from .associative_memory import encode as _typed_encode
    return CODEC_TYPED, _typed_encode(value)


def _decode(codec, payload):
    if codec == CODEC_JSON:
        return json.loads(payload.decode('utf-8'))
    if codec == CODEC_TYPED:
        from .associative_memory import decode as _typed_decode
        return _typed_decode(payload)
    raise ValueError(f'unknown memory codec: {codec}')


def _tokens(value, out):
    if isinstance(value, dict):
        for k, v in value.items():
            out.update(t.casefold() for t in _TOKEN.findall(str(k)))
            _tokens(v, out)
    elif isinstance(value, (list, tuple)):
        for v in value:
            _tokens(v, out)
    elif isinstance(value, str):
        out.update(t.casefold() for t in _TOKEN.findall(value))
    return out


def _segments(path):
    """Existing segment files for ``path`` in storage order."""
    path = Path(path)
    out = []
    if path.exists():
        out.append(path)
    index = 1
    while True:
        candidate = path.with_name(f'{path.name}.{index:06d}')
        if not candidate.exists():
            break
        out.append(candidate)
        index += 1
    return out


def _segment_frames(path):
    """Yield (offset, codec, payload_hash, payload) for complete frames."""
    size = os.path.getsize(path)
    with open(path, 'rb') as f:
        if f.read(len(MAGIC)) != MAGIC:
            if size == 0:
                return
            raise ValueError('memory: bad segment magic')
        while f.tell() < size:
            offset = f.tell()
            raw = f.read(_HEADER.size)
            if len(raw) < _HEADER.size:
                return
            length, codec, _flags, _reserved, payload_hash = _HEADER.unpack(raw)
            if length > size - f.tell():
                return
            payload = f.read(length)
            if len(payload) < length:
                return
            yield offset, codec, payload_hash, payload


def _complete_end(path):
    end = len(MAGIC)
    for offset, _codec, _digest, payload in _segment_frames(path):
        end = offset + _HEADER.size + len(payload)
    return end


def _special(value):
    if isinstance(value, dict) and len(value) == 1:
        if _TOMBSTONE in value:
            return 'tombstone'
        if _META in value:
            return 'meta'
        if _LINK in value:
            return 'link'
        if _USE in value:
            return 'use'
    return None


class MemoryLog:
    """A continuous, content-addressed associative memory.

    One instance owns writing for a path.  Reads are by address, by
    cue, or by spreading activation from seed addresses — never by
    whole-history scans in normal operation.
    """

    def __init__(self, path, max_segment_bytes=None, sync=False, strict=False):
        self.path = Path(path)
        self.max_segment_bytes = max_segment_bytes
        self.sync = sync
        # Strict mode (checkpoint/journal loads): a complete but corrupt
        # frame is an integrity failure, not forgetting.  Torn tails
        # (incomplete final frames) are tolerated in both modes.
        self.strict = strict
        self._index = {}        # address -> (segment_path, offset, length)
        self._facets = {}       # token -> set(address)
        self._links = {}        # src -> set((rel, dst))
        self._reverse = {}      # dst -> set((rel, src))
        self._strength = {}     # address -> use count
        self._order = {}        # address -> append sequence number
        self._seq = 0
        self._tombstones = set()
        self._file = None
        self._segment = 0
        self._size = 0
        self._open()

    # -- index maintenance ---------------------------------------------------
    def _index_value(self, address, value):
        self._tombstones.discard(address)
        self._order[address] = self._seq
        self._seq += 1
        for token in _tokens(value, set()):
            self._facets.setdefault(token, set()).add(address)
        links = []
        if isinstance(value, dict):
            raw = value.get('links')
            if isinstance(raw, dict):
                for rel, targets in raw.items():
                    if isinstance(targets, (list, tuple)):
                        links.extend((str(rel), str(t)) for t in targets)
                    elif targets is not None:
                        links.append((str(rel), str(targets)))
        for rel, dst in links:
            self._links.setdefault(address, set()).add((rel, dst))
            self._reverse.setdefault(dst, set()).add((rel, address))

    def _forget_index(self, address):
        self._index.pop(address, None)
        for token in list(self._facets):
            bucket = self._facets[token]
            bucket.discard(address)
            if not bucket:
                del self._facets[token]
        for rel, dst in self._links.pop(address, ()):
            self._reverse.get(dst, set()).discard((rel, address))
        for rel, src in self._reverse.pop(address, ()):
            self._links.get(src, set()).discard((rel, address))

    def _apply(self, value, payload_hash, segment, offset, length):
        address = payload_hash.hex()
        kind = _special(value)
        if kind == 'tombstone':
            target = value[_TOMBSTONE]
            self._tombstones.add(target)
            self._forget_index(target)
            return
        if kind == 'meta':
            return
        if kind == 'link':
            try:
                src, rel, dst = value[_LINK]
            except Exception:
                return
            self._links.setdefault(str(src), set()).add((str(rel), str(dst)))
            self._reverse.setdefault(str(dst), set()).add((str(rel), str(src)))
            return
        if kind == 'use':
            target = str(value[_USE])
            self._strength[target] = self._strength.get(target, 0) + 1
            return
        self._tombstones.discard(address)
        self._index[address] = (segment, offset, length)
        self._index_value(address, value)

    def _replay(self):
        """Rebuild all indexes from storage, in storage order."""
        self._index.clear()
        self._facets.clear()
        self._links.clear()
        self._reverse.clear()
        self._strength.clear()
        self._order.clear()
        self._tombstones.clear()
        self._seq = 0
        for segment in _segments(self.path):
            for offset, codec, payload_hash, payload in _segment_frames(segment):
                if sha256(payload).digest() != payload_hash:
                    if self.strict:
                        raise ValueError('memory: integrity failure')
                    continue  # corrupt chunk: forgotten, neighbours intact
                try:
                    value = _decode(codec, payload)
                except Exception:
                    if self.strict:
                        raise ValueError('memory: integrity failure')
                    continue
                self._apply(value, payload_hash, segment, offset,
                            _HEADER.size + len(payload))

    # -- opening / recovery ---------------------------------------------------
    def _open(self):
        segments = _segments(self.path)
        if not segments:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._file = open(self.path, 'wb', buffering=0)
            self._file.write(MAGIC)
            self._size = len(MAGIC)
            return
        self._replay()
        # Repair a torn tail: truncate to the last complete chunk, resume.
        tail = segments[-1]
        self._segment = len(segments) - 1
        self._size = _complete_end(tail)
        if self._size < os.path.getsize(tail):
            with open(tail, 'r+b') as f:
                f.truncate(self._size)
        self._file = open(tail, 'ab', buffering=0)

    def _current_segment(self):
        if self._segment == 0:
            return self.path
        return self.path.with_name(f'{self.path.name}.{self._segment:06d}')

    def _rotate(self):
        self._file.close()
        self._segment += 1
        nxt = self._current_segment()
        self._file = open(nxt, 'wb', buffering=0)
        self._file.write(MAGIC)
        self._size = len(MAGIC)

    # -- writing --------------------------------------------------------------
    def append(self, value):
        """Store a trace; returns its content address.  Content already
        live is returned as-is (deduplication by address)."""
        codec, payload = _encode(value)
        address = sha256(payload).hexdigest()
        if address in self._index:
            return address
        frame = _HEADER.pack(len(payload), codec, 0, 0, sha256(payload).digest()) + payload
        if (self.max_segment_bytes and self._size > len(MAGIC)
                and self._size + len(frame) > self.max_segment_bytes):
            self._rotate()
        offset = self._size
        self._file.write(frame)
        if self.sync:
            os.fsync(self._file.fileno())
        self._size += len(frame)
        self._apply(value, sha256(payload).digest(),
                    self._current_segment(), offset, len(frame))
        return address

    def remember(self, value, links=None):
        """Store a trace, optionally with associative links to addresses."""
        if links:
            value = {**(value if isinstance(value, dict) else {'value': value}),
                     'links': {str(k): [str(t) for t in v] if isinstance(v, (list, tuple))
                               else [str(v)] for k, v in links.items()}}
        return self.append(value)

    def link(self, src, rel, dst):
        """Record an association between two traces (itself a trace)."""
        return self.append({_LINK: (str(src), str(rel), str(dst))})

    def strengthen(self, address):
        """Mark a trace as used: cue ranking will prefer it later."""
        address = str(address)
        self._strength[address] = self._strength.get(address, 0) + 1
        return self.append({_USE: address})

    def tombstone(self, address):
        """Forget a trace locally; space is reclaimed by ``compact``."""
        address = str(address)
        if address not in self._index:
            return False
        self.append({_TOMBSTONE: address})
        return True

    # -- reading ---------------------------------------------------------------
    def get(self, address):
        """Retrieve one trace by content address; None if absent/corrupt."""
        address = str(address)
        if address in self._tombstones:
            return None
        location = self._index.get(address)
        if location is None:
            return None
        segment, offset, length = location
        with open(segment, 'rb') as f:
            f.seek(offset)
            raw = f.read(_HEADER.size)
            if len(raw) < _HEADER.size:
                return None
            plen, codec, _flags, _res, payload_hash = _HEADER.unpack(raw)
            if plen != length - _HEADER.size:
                return None
            payload = f.read(plen)
        if len(payload) < plen or sha256(payload).digest() != payload_hash:
            return None  # local corruption: this trace only
        try:
            return _decode(codec, payload)
        except Exception:
            return None

    def __contains__(self, address):
        return str(address) in self._index and str(address) not in self._tombstones

    def __len__(self):
        return len(self._index)

    def addresses(self):
        return tuple(self._index)

    def strength(self, address):
        return self._strength.get(str(address), 0)

    def cue(self, *terms, limit=10):
        """Recall traces matching any cue token, best first.

        Ranking: facet matches, then use-strength, then recency.
        Missing/corrupt traces simply do not appear.
        """
        wanted = set()
        for term in terms:
            wanted.update(t.casefold() for t in _TOKEN.findall(str(term)))
        if not wanted:
            return ()
        scored = {}
        for token in wanted:
            for address in self._facets.get(token, ()):
                if address in self._index:
                    scored[address] = scored.get(address, 0) + 1
        ranked = sorted(scored, key=lambda a: (-scored[a],
                                               -self._strength.get(a, 0),
                                               -self._order.get(a, 0)))
        out = []
        for address in ranked[:limit]:
            value = self.get(address)
            if value is not None:
                out.append(value)
        return tuple(out)

    def spread(self, seeds, depth=1):
        """Spreading activation: collect traces reachable from seeds.

        Returns {address: value} for every live trace reached within
        ``depth`` link hops (forward and reverse).  Missing targets
        are skipped, never fatal.
        """
        frontier = {str(s) for s in seeds}
        reached = {}
        for _ in range(max(0, depth)):
            nxt = set()
            for address in frontier:
                for _rel, dst in self._links.get(address, ()):
                    nxt.add(dst)
                for _rel, src in self._reverse.get(address, ()):
                    nxt.add(src)
            nxt -= set(reached)
            if not nxt:
                break
            for address in nxt:
                value = self.get(address)
                if value is not None:
                    reached[address] = value
            frontier = nxt
        return reached

    def retrieve(self, address):
        """Reconstructive recall: the trace, its linked neighbours, and
        an explicit list of what could not be recovered."""
        value = self.get(address)
        linked = {}
        missing = []
        for rel, dst in self._links.get(str(address), ()):
            got = self.get(dst)
            if got is None:
                missing.append(dst)
            else:
                linked.setdefault(rel, []).append(got)
        return {'address': str(address), 'value': value,
                'links': linked, 'missing': missing}

    def iter_values(self):
        """Stream every live chunk value in storage order (for rebuilds).

        Final-state semantics: a chunk whose last state is tombstoned
        is not yielded even though its frame precedes the tombstone;
        a chunk re-appended after its tombstone is live again.
        """
        order = []
        live = {}
        metas = []
        for segment in _segments(self.path):
            for _offset, codec, payload_hash, payload in _segment_frames(segment):
                if sha256(payload).digest() != payload_hash:
                    if self.strict:
                        raise ValueError('memory: integrity failure')
                    continue
                try:
                    value = _decode(codec, payload)
                except Exception:
                    if self.strict:
                        raise ValueError('memory: integrity failure')
                    continue
                kind = _special(value)
                if kind == 'tombstone':
                    live.pop(value[_TOMBSTONE], None)
                    continue
                if kind == 'meta':
                    metas.append(value)
                    continue
                if kind in ('link', 'use'):
                    continue
                address = payload_hash.hex()
                if address not in live:
                    order.append(address)
                live[address] = value
        for address in order:
            if address in live:
                yield live[address]
        yield from metas

    # -- rollback / consolidation ----------------------------------------------
    def mark(self):
        return (self._segment, self._size)

    def rollback(self, mark):
        segment, size = mark
        if segment < self._segment:
            self._file.close()
            for index in range(segment + 1, self._segment + 1):
                extra = self.path.with_name(f'{self.path.name}.{index:06d}')
                if extra.exists():
                    extra.unlink()
            self._segment = segment
            tail = self._current_segment()
            with open(tail, 'r+b') as f:
                f.truncate(size)
            self._file = open(tail, 'ab', buffering=0)
        else:
            self._file.truncate(size)
            self._file.flush()
            if self.sync:
                os.fsync(self._file.fileno())
        self._size = size
        self._replay()

    def compact(self):
        """Consolidation: rewrite live traces into a fresh segment,
        dropping tombstoned/corrupt space; atomically replace."""
        live = []
        seen = set()
        for value in self.iter_values():
            if isinstance(value, dict) and set(value) == {_META}:
                live.append(value)
                continue
            address = content_address(value)
            if address in seen:
                continue
            seen.add(address)
            live.append(value)
        # Preserve associations and use-strengthening across consolidation.
        for src, edges in self._links.items():
            for rel, dst in sorted(edges):
                live.append({_LINK: (src, rel, dst)})
        for address, count in sorted(self._strength.items()):
            for _ in range(count):
                live.append({_USE: address})
        self.close()
        tmp = self.path.with_name(self.path.name + '.compact-tmp')
        if tmp.exists():
            tmp.unlink()
        fresh = MemoryLog(tmp)
        try:
            for value in live:
                fresh.append(value)
        finally:
            fresh.close()
        for old in _segments(self.path):
            old.unlink()
        os.replace(tmp, self.path)
        self._segment = 0
        self._index.clear()
        self._facets.clear()
        self._links.clear()
        self._reverse.clear()
        self._strength.clear()
        self._order.clear()
        self._tombstones.clear()
        self._seq = 0
        self._open()

    def close(self):
        if self._file is not None:
            self._file.flush()
            if self.sync:
                os.fsync(self._file.fileno())
            self._file.close()
            self._file = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def read_all(path):
    """Stream all live values from a log at ``path`` (rebuild helper)."""
    log = MemoryLog(path)
    try:
        return list(log.iter_values())
    finally:
        log.close()


def is_memory_log(path):
    try:
        with open(path, 'rb') as f:
            return f.read(len(MAGIC)) == MAGIC
    except OSError:
        return False
