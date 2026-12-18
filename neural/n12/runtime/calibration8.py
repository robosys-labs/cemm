"""Offline default estimates. Inputs contain no document identifiers, words or answer keys."""
from functools import lru_cache
from pathlib import Path
import json,math

def features(m):
    p=m['estimates'];r=m['review']
    return [p[0],p[5],p[0]-max(p[1:5]),r['confidence'],int(m['anchor']==m['sentence']),
        int(m['anchor']==m['end_site']),int(m['neural']==m['single']),int(bool(m['native_answer'])),
        int(m['validation']=='filtered'),int(m['validation']=='withheld'),int(m['role']==2),
        min(len(m['neural']),80)/80,min(len(m['native_answer']),80)/80]
@lru_cache(1)
def weights():return json.loads((Path(__file__).parent/'weights/calibration8.json').read_bytes())
def likelihood(m):
    f=features(m)+[1.]
    return [round(1/(1+math.exp(-sum(a*b for a,b in zip(w,f,strict=True)))),6) for w in weights()]
