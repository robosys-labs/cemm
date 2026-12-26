# Adapted from user-supplied CEMM Unified Nucleus U5, nucleus/decoder.py.
"""Numerical traversal only. Columns are structural and contextual observations on the same endpoints."""
from functools import lru_cache
from pathlib import Path
import numpy as np

@lru_cache(3)
def model(name):
    if name!='joint':raise ValueError(name)
    with np.load(Path(__file__).with_name(name+'.npz'),allow_pickle=False) as d:
        a=d['nodes']
        n,width=a.shape[:2]
        rows=a.reshape(-1,4)
        return (np.arange(n)*width,rows[:,0].astype('i'),rows[:,1],
                rows[:,2].astype('i'),rows[:,3].astype('i'),int(d['depth']),float(d['base']))

def logits(x,name='joint'):
    base,col,threshold,left,right,depth,intercept=model(name)
    i=base[None,:]
    rows=np.arange(len(x))[:,None]
    for _ in range(depth):
        i=base+np.where(x[rows,col[i]]<=threshold[i],left[i],right[i])
    return threshold[i].sum(axis=1)+intercept
