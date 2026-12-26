"""Typed binary codec for CEMM memory values.

The codec is deliberately not JSON: it preserves tuples, sets, bytes and
non-string mapping keys exactly, which the continuous memory log relies on
for content addressing.  The former in-memory AssociativeMemory store that
shared this module was removed when the journal migrated to MemoryLog
(``memory_log.py``), which owns the segmented append-only storage.
"""
from __future__ import annotations

from struct import pack as struct_pack, unpack as struct_unpack


class CodecError(ValueError):
    pass


def _length(value):
    return struct_pack('>I', value)


def encode(value):
    """Encode one Python value in the small CEMM typed binary format."""
    def visit(item):
        if item is None:return b'\x00'
        if item is False:return b'\x01'
        if item is True:return b'\x02'
        if isinstance(item,int) and not isinstance(item,bool):
            raw=str(item).encode('ascii');return b'\x03'+_length(len(raw))+raw
        if isinstance(item,float):return b'\x04'+struct_pack('>d',item)
        if isinstance(item,str):
            raw=item.encode('utf-8');return b'\x05'+_length(len(raw))+raw
        if isinstance(item,(bytes,bytearray,memoryview)):
            raw=bytes(item);return b'\x06'+_length(len(raw))+raw
        if isinstance(item,list):
            return b'\x07'+_length(len(item))+b''.join(visit(x) for x in item)
        if isinstance(item,tuple):
            return b'\x08'+_length(len(item))+b''.join(visit(x) for x in item)
        if isinstance(item,dict):
            # Mapping order can itself be learned structure (and legacy
            # language reconstruction uses stable insertion order).  Memory
            # identity is not a content hash, so canonical key sorting is
            # neither required nor desirable here.
            rows=tuple((visit(k),visit(v)) for k,v in item.items())
            return b'\x09'+_length(len(rows))+b''.join(k+v for k,v in rows)
        if isinstance(item,set):
            rows=sorted((visit(x) for x in item))
            return b'\x0a'+_length(len(rows))+b''.join(rows)
        if isinstance(item,frozenset):
            rows=sorted((visit(x) for x in item))
            return b'\x0b'+_length(len(rows))+b''.join(rows)
        raise TypeError(f'unsupported memory value: {type(item).__name__}')
    return visit(value)


def decode(raw):
    """Decode exactly one typed value, rejecting trailing or truncated data."""
    data=memoryview(raw)
    def take(offset,size):
        if size<0 or offset+size>len(data):raise CodecError('truncated value')
        return data[offset:offset+size],offset+size
    def count(offset):
        buf,offset=take(offset,4)
        return struct_unpack('>I',buf)[0],offset
    def visit(offset,depth=0):
        if depth>256:raise CodecError('value nesting too deep')
        tagbuf,offset=take(offset,1);tag=tagbuf[0]
        if tag==0:return None,offset
        if tag==1:return False,offset
        if tag==2:return True,offset
        if tag in (3,5,6):
            size,offset=count(offset);buf,offset=take(offset,size);value=bytes(buf)
            if tag==3:
                try:return int(value.decode('ascii')),offset
                except ValueError as exc:raise CodecError('invalid integer') from exc
            if tag==5:
                try:return value.decode('utf-8'),offset
                except UnicodeDecodeError as exc:raise CodecError('invalid text') from exc
            return value,offset
        if tag==4:
            buf,offset=take(offset,8);return struct_unpack('>d',buf)[0],offset
        if tag in (7,8,10,11):
            size,offset=count(offset);items=[]
            for _ in range(size):
                value,offset=visit(offset,depth+1);items.append(value)
            if tag==7:return items,offset
            if tag==8:return tuple(items),offset
            try:return (set(items) if tag==10 else frozenset(items)),offset
            except TypeError as exc:raise CodecError('unhashable set member') from exc
        if tag==9:
            size,offset=count(offset);out={}
            for _ in range(size):
                key,offset=visit(offset,depth+1);value,offset=visit(offset,depth+1)
                try:out[key]=value
                except TypeError as exc:raise CodecError('unhashable mapping key') from exc
            return out,offset
        raise CodecError(f'unknown value tag: {tag}')
    value,end=visit(0)
    if end!=len(data):raise CodecError('trailing value bytes')
    return value
