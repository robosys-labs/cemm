"""Paired native utterance ownership, perspective and localized learning diagnostics."""
import json, sys
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import atom,Ref,Form,decode,encode
PREFIX='There are two children, and their names are Alice and Bob. A box is gray.'
CASES=[
 ('mixed_force','Alice says to Bob, "Are you warm? Open the box."','alice','bob','mixed'),
 ('interrupted','"You are," says Alice to Bob, "warm."','alice','bob','warm'),
 ('postposed','"You are warm," says Alice to Bob.','alice','bob','warm'),
 ('vocative','Alice says "Bob, you are warm."','alice','bob','warm'),
 ('turn_one','Alice says to Bob, "You are warm." Bob says to Alice, "You are cold."','alice','bob','warm'),
 ('turn_two','Alice says to Bob, "You are warm." Bob says to Alice, "You are cold."','bob','alice','cold'),
 ('partial_prefix','Alice says to Bob, "You are warm. You dax the box."','alice','bob','warm'),
]
CONTROLS=[('no_recipient','Alice says "You are warm. Open the box."'),('conflict','Alice says to Bob, "Alice, you are warm."'),('conditional','If Alice says to Bob, "You are warm. Open the box."'),('unbalanced','Alice says to Bob, "You are warm. A child opens a box.')]
def positive(a):return a['status']=='supported' or a['status']=='probable' and a.get('answer_status')=='supported'
def answer(a):
    b=a.get('native_answer',{}).get('bindings',[])
    return decode(b[0]['answer']) if b and 'answer' in b[0] else None
def run(c):
    label,source,actor,recipient,kind=c
    with Engine(diagnostics=False) as e:
        r=ContinuousMeaning(e,situated=True,incremental=True);s=r.append(PREFIX+' '+source)
        ids={x.label:k for k,x in s['scene_base'].entities.items()}
        q=f'What does {actor.title()} say?';a=r.converse(q)
        if kind=='cold':expected=atom('state',subject=ids[recipient],dimension='cold',value=True)
        else:
            expected=atom('state',subject=ids[recipient],dimension='thermal_level',value=Ref('warm','thermal_level'))
            if kind=='mixed':expected=Form('and',(Form('question',(expected,)),Form('request',(atom('open',subject=ids[recipient],object=ids['box']),))))
        controls={q:r.converse(q) for q in ('Is Bob warm?','Is Alice cold?','Does Bob open the box?','Does a child open a box?')}
        return {'id':label,'source':source,'question':q,'correct':positive(a) and answer(a)==expected,'expected':expected,'answer':a,
                'units':[u['text'] for u in s['units']],'situated_identity':[u.get('source_activation',{}).get('situated_identity',{}) for u in s['units'][2:]],'controls':controls,'false_positive_controls':sum(positive(a) for a in controls.values()),'durable_entities':len(e.w.entities),'durable_events':len(e.w.events)}
def controls():
    out=[]
    for label,source in CONTROLS:
        with Engine(diagnostics=False) as e:
            r=ContinuousMeaning(e,situated=True,incremental=True);r.append(PREFIX+' '+source)
            results={q:r.converse(q) for q in ('What does Alice say?','Is Bob warm?','Does a child open a box?')}
            out.append({'id':label,'source':source,'answers':results,'correct':not any(positive(v) for v in results.values())})
    return out

def learning():
    with Engine(diagnostics=False) as e:
        r=ContinuousMeaning(e,situated=True,incremental=True);r.append(PREFIX+' Alice says to Bob, "You are warm. You dax the box."')
        out=[]
        def snap(stage):out.append({'stage':stage,'answer':r.converse('What does Alice say?'),'needs':r.learning_needs(),'naked_warm':r.converse('Is Bob warm?'),'naked_close':r.converse('Does Bob close the box?'),'naked_open':r.converse('Does Bob open the box?')})
        snap('before');r.teach('Dax means close.');snap('after_lesson');r.teach('Dax means opens.',correct=True);snap('after_correction');e.withdraw_lesson('dax');snap('after_withdrawal')
        return out
if __name__=='__main__':
    rows=[run(c) for c in CASES];ctl=controls();learn=learning()
    print([(r['id'],r['correct'],r['false_positive_controls']) for r in rows],flush=True)
    print([(r['id'],r['correct']) for r in ctl],flush=True)
    Path(sys.argv[1]).write_text(json.dumps(encode({'cases':rows,'controls':ctl,'learning':learn}),indent=2,ensure_ascii=False)+'\n')
