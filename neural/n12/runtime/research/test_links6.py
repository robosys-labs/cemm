from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from neuro_features import encode_text
import torch
from connective6 import Connected
net=Connected(10).eval()
def data(s):return torch.tensor([encode_text(s)[1]])
p=data('Lena repaired the radio. Lena sold it.')
q=data('Who repaired the radio?')
shared,refer=net.edges(p)
assert shared[0,0,5] and shared[0,5,0] and not shared[0,0,0]
assert refer[0,7,0] and not refer[0,0,7]
with torch.inference_mode():
    v=net(p,q)
    assert len(v)==3 and v[0].shape==(1,9,3) and torch.isfinite(v[0]).all()
    assert not torch.equal(net(p,q,False)[0],v[0])
print('linked and disconnected forward checks passed')
