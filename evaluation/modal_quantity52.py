"""Matched development diagnostic for native modal context and relative quantities.
Run against either M51 or M52 with PYTHONPATH pointing to the selected runtime.
All positive obligations and foils are declared independently of decoded roots.
"""
import json,sys
from pathlib import Path
from cemm_grounded import Engine,Ref,Form,Number,atom
from cemm_grounded.model import encode

K=lambda n:Ref(n,'kind')
F=lambda op,*args:Form(op,args)
A=lambda p,s,o:atom(p,subject=s,object=o)

def group(k,d='additional'):
    return atom('described_group',kind=K(k),quantity=Ref(d,'quantity'),distinction=Ref('unspecified','distinction'))

def owned(k,s):return atom('property_of',property=K('amount'),subject=atom('possessed',subject=K(k),owner=s))
def comparison(k,s,h,order):return atom('ordered_comparison',left=owned(k,s),right=owned(k,h),order=Ref(order,'order'))

CASES=[
 ('modal_context_before','I am not able to send emails. I can receive emails but not send them.',lambda s,h:F('capable',A('receive',s,K('email'))),lambda s,h:F('permitted',A('receive',s,K('email')))),
 ('modal_context_after','I can receive emails but not send them. I am not able to send emails.',lambda s,h:F('capable',A('receive',s,K('email'))),lambda s,h:A('receive',s,K('email'))),
 ('permission_context','I am not allowed to send emails. I can receive emails but not send them.',lambda s,h:F('permitted',A('receive',s,K('email'))),lambda s,h:F('capable',A('receive',s,K('email')))),
 ('ordinary_plural_request','Please provide more messages.',lambda s,h:F('request',A('provide',h,group('message'))),lambda s,h:A('provide',h,group('message'))),
 ('mass_request','Please provide more water.',lambda s,h:F('request',A('provide',h,group('water'))),lambda s,h:A('provide',h,group('water'))),
 ('polite_information_request','Can you please provide more information?',lambda s,h:F('request',A('provide',h,group('information'))),lambda s,h:A('provide',h,group('information'))),
 ('exact_additional_count','Please provide two more messages.',lambda s,h:F('request',A('provide',h,atom('measured_group',group=group('message'),count=Number(2)))),lambda s,h:F('request',A('provide',h,atom('measured_group',group=group('message'),count=Number(3))))),
 ('reduced_count','Please provide fewer messages.',lambda s,h:F('request',A('provide',h,group('message','reduced'))),lambda s,h:F('request',A('provide',h,group('message')))),
 ('reduced_mass','Please provide less water.',lambda s,h:F('request',A('provide',h,group('water','reduced'))),lambda s,h:F('request',A('provide',h,group('water')))),
 ('time_goal','I need more time.',lambda s,h:atom('goal',owner=s,content=A('has',s,group('time'))),lambda s,h:A('has',s,group('time'))),
 ('help_goal','I need more help.',lambda s,h:atom('goal',owner=s,content=A('has',s,group('help'))),lambda s,h:A('has',s,group('help'))),
 ('relative_possession','I have more messages than you.',lambda s,h:comparison('message',s,h,'greater'),lambda s,h:comparison('message',s,h,'less')),
 ('relative_mass','I have less water than you.',lambda s,h:comparison('water',s,h,'less'),lambda s,h:comparison('water',s,h,'greater')),
 ('derived_count_comparison','I have three messages. You have two messages.',lambda s,h:comparison('message',s,h,'greater'),lambda s,h:comparison('message',s,h,'less')),
]

out=[]
for label,text,gold,foil in CASES:
    with Engine(chronological=True,diagnostics=False) as e:
        e.read(text,speaker='customer',addressee='helper');s,h=e.w.speaker,e.w.addressee
        if not isinstance(s,Ref) or not isinstance(h,Ref):
            a=b={'status':'unmapped_identity'};verified=incorrect=False
        else:
            a=e.ask_meaning(gold(s,h));b=e.ask_meaning(foil(s,h));verified=a['status']=='supported' and e.verify(a)
            incorrect=b['status'] in ('supported','conflict') and e.verify_support(b)
        out.append({'case':label,'text':text,'verified':verified,'incorrect_foil':incorrect,'answer':a,'foil':b,'questions':e.clarifications(),'events':len(e.w.events)})
        print(label,verified,incorrect)
result={'verified':sum(r['verified'] for r in out),'total':len(out),'incorrect_foils':sum(r['incorrect_foil'] for r in out),'events':sum(r['events'] for r in out),'cases':out}
Path(sys.argv[1]).write_text(json.dumps(result,indent=2,ensure_ascii=False));print({k:v for k,v in result.items() if k!='cases'})
