"""Paired source-owned perspective diagnostics against M110 and M111."""
import json,sys
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import atom,Ref,Form,decode,encode
PREFIX='There are two children, and their names are Alice and Bob. A box is gray. '
CASES=[('named_address','Alice says to Bob, "You are warm."','Alice','bob','warm'),('self_introduction','Alice says, "I am warm."','Alice','alice','warm'),('new_address',PREFIX+'Alice says to Carol, "You are warm."','Alice','carol','warm'),('resumed_name','Alice says to Bob, "You are warm." Bob says to Alice, "I am cold."','Bob','bob','cold'),('independent_suffix',PREFIX+'Alice says to Bob, "You dax the box. You are warm."','Alice','bob','warm')]
def positive(a):return a.get('status')=='supported' or a.get('status')=='probable' and a.get('answer_status')=='supported'
def answer(a):
    b=a.get('native_answer',{}).get('bindings',[])
    return decode(b[0]['answer']) if b and 'answer' in b[0] else None
rows=[]
for label,text,speaker,owner,temp in CASES:
    with Engine(diagnostics=False) as e:
        r=ContinuousMeaning(e,situated=True,incremental=True);s=r.append(text);ids={v.label:k for k,v in s['scene_base'].entities.items()}
        target=atom('state',subject=ids[owner],dimension='thermal_level',value=Ref('warm','thermal_level')) if owner in ids and temp=='warm' else atom('state',subject=ids[owner],dimension='cold',value=True) if owner in ids else None
        a=r.converse(f'What does {speaker} say?')
        controls=[r.converse(f'Is {n} {temp}?') for n in ('Alice','Bob','Carol')]
        if owner in ids and label!='independent_suffix': controls.append(r.ask_meaning(atom('isa',subject=ids[owner],kind=Ref('person','kind'))))
        rows.append(dict(id=label,source=text,expected=encode(target),answer=a,correct=target is not None and positive(a) and answer(a)==target,controls=controls,unsupported_positive=sum(positive(x) for x in controls),identities=encode(ids),durable_entities=len(e.w.entities),durable_events=len(e.w.events)))
controls=[]
for label,text in [('dependent_suffix',PREFIX+'Alice says to Bob, "You dax the box. It is warm."'),('implicit_recipient','Alice says to Bob, "You are warm." Bob says, "You are cold."'),('unrelated','Alice says to Bob, "You are warm." Carol says, "You are cold."'),('separated','Alice says to Bob, "You are warm." A box is gray. Bob says, "You are cold."'),('conditional','If Alice says to Bob, "You are warm."')]:
    with Engine(diagnostics=False) as e:
        r=ContinuousMeaning(e,situated=True,incremental=True);s=r.append(text)
        qs=['What does Bob say?','Is Alice cold?','Is Bob warm?'] if label in ('implicit_recipient','separated') else ['What does Carol say?','Is Alice cold?','Is Bob warm?'] if label=='unrelated' else ['What does Alice say?','Is Bob warm?']
        a=[r.converse(q) for q in qs]
        controls.append(dict(id=label,source=text,questions=qs,answers=a,abstained=not any(positive(x) for x in a),hypotheses=s['units'][-1].get('source_activation',{}).get('situated_identity',{}).get('perspective_hypotheses',[])))
Path(sys.argv[1]).write_text(json.dumps(encode({'cases':rows,'controls':controls}),indent=2,ensure_ascii=False)+'\n')
print('correct',sum(x['correct'] for x in rows),'/',len(rows),'unsupported positives',sum(x['unsupported_positive'] for x in rows),'controls',sum(x['abstained'] for x in controls),'/',len(controls),'hypotheses',[len(x['hypotheses']) for x in controls])
