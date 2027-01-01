"""Exhaustive orientation and outcome interventions on opaque controls."""
from itertools import product
import json
from unittest.mock import patch

from cemm_lightsaber import transitions
from checks.lightsaber.contract_change import D, learn


def orient(line,reverse):
    body = line.rstrip('?.')
    return ' '.join(reversed(body.split())) if reverse else body


def trials():
    for pre,act,post,target,report in product((False,True),repeat=5):
        observed = 'effect' if report else 'stay'
        expected = D['next' if report else 'prior']
        source = '. '.join((orient(D['before'],pre),orient(D['act'],act),
                            orient(D[observed],post)))+'.'
        a,b = D['second'].split('. ')
        event = '. '.join((orient(a,pre),orient(b,act)))+'.'
        query = orient(D['sensor'],post) if target else orient(D['question'],pre)
        probe = event+' '+query+'?'
        r = learn()
        local = r.ask(source+' '+probe)
        r.ingest(source,root='r',family='f')
        learned = r.ask(probe)
        f, = r.transition_forecasts(event)
        trial, = r.transition_events()
        with patch.object(transitions,'align',return_value=()), patch.object(
                transitions,'project',return_value=None):
            off = r.ask(probe)
        r.retract('r')
        withdrawn = r.ask(probe)
        assert learned.best is local.best is None
        assert local.estimate==learned.estimate==f.prediction==expected
        assert learned.score(expected)>off.score(expected) or learned.estimate==off.estimate
        assert withdrawn.estimate==off.estimate
        yield dict(reversed=[pre,act,post],query_sensor=target,observation=observed,
                   expected=expected,forecast=f.prediction,inline=local.estimate,
                   persistent=learned.estimate,disabled=off.estimate,withdrawn=withdrawn.estimate,
                   updated=trial.updated,prior=trial.forecast.prior,weight=learned.score(expected),
                   answer=learned.best)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    records = list(trials())
    assert len(records)==32
    print(json.dumps(records,sort_keys=True,indent=2))
