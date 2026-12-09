"""Load the language adapter at the native-contract boundary.
The current English reader uses the merged view; collisions are rejected.
"""
import json
from pathlib import Path

def merge_seed(native, adapter):
    from copy import deepcopy
    def merge(left, right):
        for k, v in right.items():
            if k not in left: left[k] = deepcopy(v)
            elif isinstance(left[k], dict) and isinstance(v, dict): merge(left[k], v)
            else: raise ValueError('language_adapter_contract_collision:'+k)
    out = deepcopy(native)
    merge(out, adapter)
    return out

def load_seed():
    root = Path(__file__).parent
    from .native_extensions import install_seed
    from .narrative import install_seed as install_narrative
    return install_narrative(install_seed(merge_seed(json.loads((root/'core_seed.json').read_text()),
                                   json.loads((root/'language_en.json').read_text()))))
