"""Purposive external sentence diagnostic; complete source admission vs partial model.
No seed edits, no phrase normalization, no live execution. Run against both profiles.
"""
import json,sys
from pathlib import Path
from cemm_grounded import Engine,Ref,atom,Gap
from cemm_grounded.external_learning import description_claim

PUBLISHED=[
 ('session','https://learn.microsoft.com/en-us/dynamics-gp/web-components/managing-web-client-sessions',
  'A web client session ends when the user signs out.'),
 ('message','https://support.google.com/mail/answer/6576?co=GENIE.Platform%3DAndroid&hl=en-G',
  'When you archive a message, it no longer appears in your inbox, but you can still find it under the “All mail” label.'),
 ('account','https://www.ibm.com/docs/en/content-manager/8.7.0?topic=users-resetting-user-passwords',
  'If a user account becomes locked, the system administrator might have to reset a user password.'),
]

def run():
    published=[]
    for topic,url,text in PUBLISHED:
        with Engine(chronological=True) as e:
            result=e.acquire_support([{'id':url,'text':text}],topics=[topic])
            try: direct={'meaning':str(description_claim(e.w,text))}
            except Gap as ex: direct={'reason':str(ex),'detail':ex.detail}
            published.append({'topic':topic,'source':url,'text':text,'complete_admission':len(result['descriptions']),
                'partial_action_models':len(result.get('action_models',[])),'direct':direct,'receipt':result,
                'no_situated_effect':not (e.w.entities or e.w.events or e.w.history)})
    authored=[]
    for state in (None,'online','offline'):
        with Engine(chronological=True) as e:
            for t in ('I have a computer.','My computer is offline.','I zorked it.')+(() if state is None else ('It is '+state+'.',)):
                e.read(t,speaker='customer',addressee='helper')
            result=e.acquire_support([{'id':'authored:manual','text':'If a person zorks a computer, the computer becomes online.'}],topics=['computer'])
            action=atom('unresolved_action',surface='zorks',subject=Ref('a'),object=Ref('b'))
            rehearsal=e.simulate_sequence([action],participants={'a':'person','b':'computer'},initial=[(Ref('b'),'online',False)])
            authored.append({'reported_state':state,'receipt':result,'rehearsal':rehearsal,'comparisons':e.assess_behavior('zorked') if hasattr(e,'assess_behavior') else [],'actual_events':len(e.w.events)})
    return {'profile':Engine.PROFILE,'published':published,'authored':authored}

if __name__=='__main__':
    r=run();Path(sys.argv[1]).write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n')
    print(r['profile'],[(x['complete_admission'],x['partial_action_models'],x['no_situated_effect']) for x in r['published']])
    print([(x['reported_state'],[c['status'] for c in x['comparisons']],x['rehearsal']['status']) for x in r['authored']])
