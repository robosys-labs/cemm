"""Shared mixed published-excerpt diagnostic; purposive, not blind holdout.
Run from root: PYTHONPATH=. python evaluation/external_learning37.py output.json
"""
import json,sys
from pathlib import Path
from cemm_grounded import Engine, Ref, atom

# Unedited short published excerpts. Documents are fixed for every episode;
# the runtime is not told which excerpt answers a particular question.
ROWS=[
 ('mailbox','folder','I opened a mailbox.','It is closed.','open',False,'https://support.apple.com/en-sg/104971','A mailbox is a folder that you can use to organise your email messages.'),
 ('workstation','computer','My workstation is offline.','It is online.','online',True,'https://www.collinsdictionary.com/dictionary/english/workstation','A workstation is a computer.'),
 ('scanner','device','My scanner is offline.','It is online.','online',True,'https://www.rit.edu/ntid/sea/node/259','A scanner is a device that allows you to convert an image to a digital format.'),
 ('modem','device','My modem is offline.','It is online.','online',True,'https://rosap.ntl.bts.gov/view/dot/86782/dot_86782_DS1.pdf','A modem is a device that transmits and receives information over a communications line.'),
 ('chromebook','computer','My Chromebook is offline.','It is online.','online',True,'https://cbsupport.wcpss.net/faq/','A Chromebook is a laptop, but with a different operating system.'),
 ('laptop','computer','My laptop is offline.','It is online.','online',True,'https://www.wgu.edu/blog/it-glossary-tech-tools-kids2001.html','A laptop is a portable computer with a built-in screen, keyboard, touchpad, and battery.'),
 ('passphrase','password','I received a passphrase.','It is invalid.','valid',False,'https://handbook.login.gov/articles/glossary.html','A passphrase is a password with spaces in it.'),
 ('receipt','document','I received a receipt.','It is invalid.','valid',False,'https://stripe.com/resources/more/is-an-invoice-a-receipt','A receipt is a document issued after payment is made.')]
# Extra distractor is an authored test sentence, not attributed to a public source.
DOCS=[{'id':r[6],'text':r[7]} for r in ROWS]+[{'id':'authored:distractor','text':'A user sends a message. A computer is a device. A password is required to access an account.'}]
K=lambda s:Ref(s,'kind')
def checked(e,node):
    a=e.ask_meaning(node);return {'verified':a['status']=='supported' and e.verify(a),'answer':a}

def run():
    results=[]
    for term,parent,utterance,followup,dim,value,url,text in ROWS:
        with Engine(chronological=True,diagnostics=False) as e:
            q=atom('isa',subject=K(term),kind=K(parent))
            e.read(utterance,speaker='customer',addressee='helper')
            refs=[r for r,ent in e.w.entities.items() if ent.kind==term]
            if not refs:refs=[r for r,ent in e.w.entities.items() if ent.label==term]
            before=checked(e,q);initial=e.assess_turn()
            learned=e.acquire_from(DOCS);after=checked(e,q);final=e.assess_turn()
            e.read(followup,speaker='customer',addressee='helper')
            reuse=checked(e,atom('state',subject=refs[0],dimension=dim,value=value)) if len(refs)==1 else {'verified':False,'reason':'no_unique_original_entity'}
            results.append({'term':term,'source':url,'before':before,'initial_turn':initial,'acquisition':learned,'after':after,'resolved_turn':final,'same_entity_followup':reuse,'followup_turn':e.assess_turn()})
    return {'corpus':DOCS,'cases':results,'summary':{'total':len(results),'before_verified':sum(r['before']['verified'] for r in results),'after_verified':sum(r['after']['verified'] for r in results),'resolved_original_turn':sum(r['resolved_turn']['status']=='no_detected_gap' for r in results),'verified_reuse_among_learned':sum(r['after']['verified'] and r['same_entity_followup']['verified'] for r in results),'unresolved_with_questions':sum(not r['after']['verified'] and bool(r['acquisition']['open_questions']) for r in results)}}
if __name__=='__main__':
    r=run();Path(sys.argv[1]).write_text(json.dumps(r,indent=2,ensure_ascii=False));print(json.dumps(r['summary'],indent=2))
    for row in r['cases']:print(row['term'],row['before']['verified'],row['after']['verified'],row['same_entity_followup']['verified'],row['resolved_turn']['status'])
