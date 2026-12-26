"""Reproducible stage-level evidence for autonomous language learning."""
from __future__ import annotations
import json

from cemm_sapiens import Sapiens


def run():
    checks=[]
    def check(stage,name,condition,observed):
        checks.append(dict(stage=stage,name=name,passed=bool(condition),observed=observed))

    construction=Sapiens()
    construction.read('Nia carried the basket to Leo.',source='construction-1')
    first=len(construction.language.active_construction_keys)
    construction.read('Mia carried the parcel to Ben.',source='construction-2')
    second=len(construction.language.active_construction_keys)
    transferred=construction.language._learned_statements('Ada carried the toy to Sol.')
    claim=transferred[0][0][0] if transferred else None
    check('construction','single exposure remains provisional',first==0,first)
    check('construction','independent fillers consolidate a schema',second>0,second)
    check('construction','schema transfers roles to unseen fillers',claim==dict(
        op='carry',actor='ada',item='toy',relation='to',to='sol'),claim)

    roles=Sapiens()
    roles.read('Mia glorped the coin to Leo. Leo owned the coin.',source='role-1')
    roles.read('Nora glorped the book to Ivo. Ivo owned the book.',source='role-2')
    effects,confidence,sources=roles.language.effects('glorped')
    roles.read('Ada glorped the toy to Ben.',source='role-transfer')
    question='Who owns the toy?';decision=roles.decide(question)
    check('role','unfamiliar operator induces participant-relative effect',
          ('owner','item','to') in effects,
          dict(effects=effects,confidence=confidence,sources=sources))
    check('role','induced effect executes on an unseen occurrence',
          (decision.status,decision.value)==('supported','Ben'),
          dict(status=decision.status,value=decision.value))
    check('role','induced evidence replays from its sources',roles.verify(question,decision),
          decision.evidence)

    unresolved=Sapiens().read(
        'Mia carried a basket. Leo carried a box. She gave it to him.',source='reference-open')
    open_claim=next(c for c in unresolved.current.claims if c.op=='give')
    open_actor=unresolved.current.display(dict(open_claim.roles)['actor'])
    check('reference','names alone do not manufacture gender grounding',open_actor=='she',open_actor)

    reference=Sapiens().read(
        'Mia was a girl. Leo was a boy. Mia carried a basket. '
        'Leo carried a box. She gave it to him.',source='reference-grounded')
    answers=(reference.decide('Who gave the basket to Leo?').value,
             reference.decide('What did Mia give to Leo?').value)
    check('reference','explicit type plus event state resolves the chain',
          answers==('Mia','basket'),answers)

    descriptive=Sapiens().read(
        'Mia put a red ball in a box. Leo put a blue ball on a shelf. '
        'The red ball was heavy. Mia moved it.',source='reference-description')
    answer=descriptive.decide('Who moved the red ball?').value
    check('reference','description joins property memory to an event port',answer=='Mia',answer)

    return dict(checks=checks,summary=dict(
        passed=sum(row['passed'] for row in checks),total=len(checks)))


if __name__=='__main__':print(json.dumps(run(),indent=2,ensure_ascii=False))
