"""Transfer held-out measurements across report orientation and token changes."""
from itertools import product
from unittest.mock import patch
import json

from cemm_lightsaber import transitions
from checks.lightsaber.contract_identity import D, train, text


def variations():
    for old,action,new,swap,recode,miss in product((False,True),repeat=6):
        examples = [text('first','event','effect'),D['disjoint']]
        withheld = text('withheld','withheld_outcome')
        alphabet = set(''.join(examples)+withheld+D['prior'])
        mapping = {ord(c):0x5100+ord(c) for c in alphabet if c.isalnum()} if recode else {}

        def orient(source,flags):
            lines = source.rstrip('.').split('. ')
            assert len(lines)==len(flags)
            return '. '.join(' '.join(reversed(x.split())) if flip else x
                             for x,flip in zip(lines,flags)).translate(mapping)+'.'

        if swap:
            examples.reverse()
        a,b = (orient(x,(old,action,new)) for x in examples)
        prefix = orient(D['withheld'],(new,action))
        if miss:
            # Replace the held-out observation only. No change to the prefix.
            withheld = withheld[:-1].rsplit(' ',1)[0]+' '+D['prior']+'.'
        target = orient(withheld,(new,action,old))
        assert target.startswith(prefix)
        r = train()
        r.ingest(a,root='one',family='a')
        assert r.transition_forecasts(prefix)[0].prediction is None
        r.ingest(b,root='two',family='b')
        f, = r.transition_forecasts(prefix)
        with patch.object(transitions,'trajectories',return_value=()):
            off, = r.transition_forecasts(prefix)
        assert off.prediction is None
        assert f.prediction==D['next'].translate(mapping)
        r.ingest(target,root='test',family='c')
        t = r.transition_events()[-1]
        assert f.prior==t.forecast.prior and f.prediction==t.forecast.prediction
        assert t.actual==D['prior' if miss else 'next'].translate(mapping)
        assert {e.owner for e in f.inputs}=={'one','two'}
        assert t.updated!=t.forecast.prior
        r.retract('two')
        assert r.transition_events()[-1].forecast.prediction is None
        yield dict(flip=[old,action,new],swapped=swap,recoded=recode,counter=miss,
                   forecast=f.prediction,without_learning=off.prediction,actual=t.actual,
                   prior=t.forecast.prior,updated=t.updated)


def prose(story,transfer):
    r = train(story)
    f, = r.transition_forecasts(D[transfer])
    with patch.object(transitions,'trajectories',return_value=()):
        assert r.transition_forecasts(D[transfer])[0].prediction is None
    r.ingest(text(transfer,'prose_result'),root='test',family='new')
    t = r.transition_events()[-1]
    assert f.prediction==t.actual==D['prose_expected']
    assert f.prior==t.forecast.prior
    return dict(forecast=f.prediction,actual=t.actual,prior=f.prior,updated=t.updated,
                inputs=[(e.owner,e.address.start,e.address.end) for e in f.inputs])


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    print(json.dumps(dict(prose=prose('prose','prose_transfer'),
                          varied=prose('varied_prose','varied_transfer'),
                          variants=list(variations())),sort_keys=True,indent=2))
