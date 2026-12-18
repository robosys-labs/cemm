"""Learned trust for competing readings. No proposition is asserted by this head."""
from functools import lru_cache
import numpy as np
from pathlib import Path
@lru_cache(1)
def head():
 with np.load(Path(__file__).parent/'weights/pair12.npz')as f:return dict(f)
def confidence(a,b):
 h=head();x=((np.asarray([*a,*b])-h['mu'])/h['sd']).clip(-4,4)
 prob=1/(1+np.exp(-(h['v']@np.tanh(h['w']@x+h['b'])+h['c'])))
 for i,v in enumerate([a,b]):
  k=int(v[1]+2*v[2]+4*(v[4]>0)+8*v[8]+16*(v[6]>.65))
  ok,n=h['cells'][i,k]
  prob[i]=.7*prob[i]+.3*((ok+2)/(n+4))
 return tuple(map(float,prob))
