"""Optional. Launch against an extracted trusted 1.47 candidate in a fresh process."""
import sys
sys.path.insert(0,sys.argv[1])
from nucleus.kernel import Nucleus
from nucleus.codes import C,Atom
def sample(simultaneous):
    k=Nucleus()
    ids=[k.entity(Atom(n)) for n in (1,2,3)]
    addresses=[k.address(Atom(i),v) for i,v in enumerate(ids,1)]
    terms=[k.state(a,k.v(v)) for a,v in zip(addresses,(11,2,3))]
    k.claim(terms[0],t=1)
    for n in (1,2):
        action=k.x(Atom(100+n))
        k.contract(action,k.x(C.AND),k.x(C.SET,addresses[n],k.v(n+1)),t=1)
        k.occurrence(action,2 if simultaneous else n+1)
    print('simultaneous' if simultaneous else 'sequential',
          [k.ask([p],t=3,asof=3).status.name for p in terms],str(k.projection(3,asof=3).issues)[:180])
sample(False)
sample(True)
k=Nucleus()
obi=k.entity(Atom(1))
src=k.entity(Atom(2))
p=k.state(k.address(Atom(1),obi),k.v(123))
c=k.claim(p,t=1,recorded=9,issuer=src)
for t,cut in [(1,1),(1,9),(15,15),(100000,100000)]:
    print('location',t,cut,k.ask([p],t=t,asof=cut).status.name)
