"""Compress the training-only word prior. Unit lengths are restored during lookup."""
import sys,numpy as np
from pathlib import Path
src,out=map(Path,sys.argv[1:])
x=np.load(src/'prior.npy')
np.savez(out/'lexicon5.npz',table=np.rint(x*20).clip(-127,127).astype(np.int8))
