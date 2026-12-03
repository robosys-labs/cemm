"""Paired diagnostics on exact native identities, reported force and learning."""
import json,sys,time
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode,decode,atom,Form,Ref
PREFIX='There are two children, and their names are Alice and Bob. A box is gray.'
CASES=[
 ('first_person','Alice says "I open the box."','What does Alice say?', 'alice','open',None),
 ('address','Alice says to Bob, "You are warm."','What does Alice say?', 'bob','state',None),
 ('request','Alice says to Bob, "Open the box."','What does Alice say?', 'bob','open','request'),
 ('negative_request','Alice says to Bob, "Don\'t open the box."','What does Alice say?', 'bob','open','negative_request'),
 ('reported_permission','Alice says that Bob is allowed to open the box.','What does Alice say?', 'bob','open','permitted'),
 ('direct_permission','Bob is allowed to open the box.','Is Bob allowed to open the box?', 'bob','open','permitted'),
 ('quoted_permission','Alice says to Bob, "You are allowed to open the box."','What does Alice say?', 'bob','open','permitted'),
 ('past_question','Alice said to Bob, "Are you warm?"','What did Alice say?', 'bob','state','question'),
 ('missing_recipient','Alice says "You are warm."','What does Alice say?',None,None,None),
 ('ambiguous_recipient','Alice says to the child, "You are warm."','What does Alice say?',None,None,None),
 ('hypothetical_report','If Alice says to Bob, "You are warm."','What does Alice say?',None,None,None),
]

def positive(a):return a['status']=='supported' or a['status']=='probable' and a.get('answer_status')=='supported'
def answer_node(a):
    b=a.get('native_answer',{}).get('bindings',[])
    return decode(b[0]['answer']) if b and 'answer' in b[0] else None

def case(c):
    label,source,question,actor,pred,scope=c
    with Engine(diagnostics=False) as e:
        r=ContinuousMeaning(e,situated=True,incremental=True);s=r.append(PREFIX+' '+source)
        ids={v.label:k for k,v in s['scene_base'].entities.items()}
        a=r.converse(question);q=answer_node(a)
        if actor:
            expected=atom('state',subject=ids[actor],dimension='thermal_level',value=Ref('warm','thermal_level')) if pred=='state' else atom(pred,subject=ids[actor],object=ids['box'])
            if scope=='negative_request':expected=Form('request',(Form('not',(expected,)),))
            elif scope:expected=Form(scope,(expected,))
            correct=positive(a) and (label=='direct_permission' or q==expected)
        else:correct=not positive(a)
        controls={k:r.converse(k) for k in ('Does Bob open the box?','Is Bob warm?','Does Alice open the box?')}
        if label in ('quoted_permission','reported_permission'):
            controls['Is Bob allowed to open the box?']=r.converse('Is Bob allowed to open the box?')
        return {'id':label,'source':source,'question':question,'correct':correct,'positive':positive(a),'answer':a,
                'source_owned_graph':s['consensus']['units'][-1],'identity':s['units'][-1].get('source_activation',{}).get('situated_identity',{}),
                'controls':controls,'false_positive_controls':sum(positive(v) for v in controls.values()),
                'durable_entities':len(e.w.entities),'durable_events':len(e.w.events)}

def learning():
    with Engine(diagnostics=False) as e:
        r=ContinuousMeaning(e,situated=True,incremental=True);r.append(PREFIX+' Alice says to Bob, "You dax the box."')
        stages=[]
        def snapshot(name):
            stages.append({'stage':name,'needs':r.learning_needs(),'answer':r.converse('What does Alice say?'),
                           'naked_close':r.converse('Does Bob close the box?'),'naked_open':r.converse('Does Bob open the box?')})
        snapshot('before');r.teach('Dax means close.');snapshot('after_lesson');r.teach('Dax means opens.',correct=True);snapshot('after_correction');e.withdraw_lesson('dax');snapshot('after_withdrawal')
        return stages

if __name__=='__main__':
    rows=[]
    for c in CASES:
        t=time.perf_counter();row=case(c);row['ms']=round(1000*(time.perf_counter()-t),2);rows.append(row)
        print(row['id'],row['correct'],row['false_positive_controls'],flush=True)
    result={'cases':rows,'learning':learning()}
    Path(sys.argv[1]).write_text(json.dumps(encode(result),ensure_ascii=False,indent=2)+'\n')
