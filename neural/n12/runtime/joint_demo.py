from cemm import Nucleus
def probe(split=False):
    k=Nucleus()
    def trial(power):
        e=k.entity('device')
        log,gate,power_addr=(k.address(a,e) for a in ('logged','open','power'))
        b={gate:k.v(False),log:k.v(False)}
        if power is not None:b[power_addr]=k.v(power)
        return k.shape('act',{'object':e}),b,log,gate
    yes,no=k.v(True),k.v(False)
    f,b,l,g=trial(True)
    k.teach(f,k.shape('try',{}),b,{l:yes,g:yes},total=True,complete=True)
    f,b,l,g=trial(None)
    _,_,observed=k.contrast(f,b,{l:yes} if split else {l:yes,g:no},recorded=2)
    if split:
        f,b,l,g=trial(None)
        _,_,observed=k.contrast(f,b,{g:no},recorded=2)
    f,b,l,g=trial(False)
    for p,v in b.items():k.claim(k.state(p,v))
    k.record_form(f,1)
    k.withdraw(observed[-1],3)
    def inspect(t):
        a=k.ask([k.state(l,yes)],t=1,asof=t)
        return dict(time=t,log=a.status,branches=a.branches,gate=k.ask([k.state(g,yes)],t=1,asof=t).status,
                    cited=all(observed[-1] in why for why in a.bindings.get((),())) and bool(a.bindings),issues=a.issues)
    return [inspect(i) for i in [1,2,3,2]]
if __name__=='__main__':print(probe(),probe(True))
