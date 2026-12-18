"""Text -> opaque tokens. Compatible with the 1.12 document adapter."""
from unicodedata import normalize
from hashlib import sha256
from nucleus.competition import Candidate

def code(text):
    return int.from_bytes(sha256(text.encode()).digest()[:12],'big')

def units(text):
    words=[]
    token=[]
    for c in normalize('NFKC',text).casefold()+' ':
        if c.isalnum():token.append(c)
        else:
            if token:words.append(code(''.join(token)));token.clear()
            if c in '.!?\n' and words:
                yield tuple(words)
                words=[]
    if words:yield tuple(words)

def encode(s):return tuple(w for u in units(s) for w in u)
