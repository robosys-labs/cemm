import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from paths6 import relations
import numpy as np
opts=['a whistle','a dog','the radio','an apple']
q='What did the pilot repair?'
s='Mia was a pilot. Mia repaired the radio.'
a,links=relations(s,q,opts)
assert any(len(z)==2 for z in links[2]) and np.isfinite(a).all()
b,_=relations(s,q,opts[::-1])
np.testing.assert_allclose(a,b[::-1],atol=1e-6)
_,other=relations('Mia was a pilot. Jo repaired the radio.',q,opts)
assert not any(len(z)==2 for z in other[2])
print('role connection and permutation checks passed')
