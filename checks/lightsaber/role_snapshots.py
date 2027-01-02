"""Read frozen expected outputs without overwriting earlier milestones.

Only evaluation code reads these files. Each delta pins the original file
and the complete new result. Keys are dictionary names or list indices.
"""
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).parent


def previous(relative):
    data = (HERE/relative).read_bytes()
    delta = json.loads((HERE/'roles/deltas.json').read_text())[relative]
    assert sha256(data).hexdigest()==delta['base_sha256']
    result = json.loads(data)
    return _apply(result,delta)


def expected(relative):
    result = previous(relative)
    delta = json.loads((HERE/'revision/deltas.json').read_text())[relative]
    full = json.dumps(result,sort_keys=True,allow_nan=False).encode()
    assert sha256(full).hexdigest()==delta['base_sha256']
    return _apply(result,delta)


def _apply(result,delta):
    for path,new in delta['replace']:
        parent = result
        for key in path[:-1]:
            parent = parent[key]
        parent[path[-1]] = new
    full = json.dumps(result,sort_keys=True,allow_nan=False).encode()
    assert sha256(full).hexdigest()==delta['result_sha256']
    return result
