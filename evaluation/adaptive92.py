"""Learning/repair/transfer measurement, not a frozen parser-output gate.

Authored nonce-word episodes and archived public definition excerpts. Baseline
uses M91's existing teaching API on the same reader without replacing it.
Every question is ordinary language. One reviewed lesson and one correction
per interactive episode. The runtime receives no expected answer or question
when teaching. Source receipts and full raw answers are included.
"""
import argparse, json, tempfile, time
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode

# For each case, the new passage uses different participants and the same
# learned lexical form. The wrong initial lesson is deliberately reviewed
# for the synthetic environment, then explicitly corrected.
CASES=[
 dict(id='thermal',kind='property',surface='velty',old='warm',new='cold',
      text='A device is gray and velty. It is empty.',old_q='Is the device warm?',new_q='Is the device cold?',
      transfer='A container is velty.',transfer_q='Is a container cold?',foil='Is a container warm?'),
 dict(id='color',kind='property',surface='nuvish',old='blue',new='green',
      text='A box is nuvish. It contains water.',old_q='Is the box blue?',new_q='Is the box green?',
      transfer='A device is nuvish.',transfer_q='Is a device green?',foil='Is a device blue?'),
 dict(id='availability',kind='property',surface='zentish',old='online',new='offline',
      text='A computer is zentish. It is gray.',old_q='Is the computer online?',new_q='Is the computer offline?',
      transfer='A device is zentish.',transfer_q='Is a device offline?',foil='Is a device online?'),
 dict(id='containment',kind='action',surface='frints',old='contains',new='uses',
      text='A container frints water. It is gray.',old_q='Does a container contain water?',new_q='Does a container use water?',
      transfer='A box frints food.',transfer_q='Does a box use food?',foil='Does a box contain food?'),
 dict(id='thermal_action',kind='action',surface='vasks',old='heats',new='cools',
      text='A machine vasks food. It is gray.',old_q='Does a machine heat food?',new_q='Does a machine cool food?',
      transfer='A device vasks water.',transfer_q='Does a device cool water?',foil='Does a device heat water?'),
 dict(id='access',kind='action',surface='tremps',old='opens',new='closes',
      text='A person tremps a box. The box is blue.',old_q='Does a person open a box?',new_q='Does a person close a box?',
      transfer='A person tremps a door.',transfer_q='Does a person close a door?',foil='Does a person open a door?')]
DOCS=[{'id':'https://www.rit.edu/ntid/sea/node/259','text':'A scanner is a device that allows you to convert an image to a digital format.'},
      {'id':'https://www.linfo.org/boot.html','text':'To reboot means to restart a computer.'},
      {'id':'authored:unrelated','text':'A person sends a message.'}]

def reader(e):
    return ContinuousMeaning(e if hasattr(ContinuousMeaning,'teach') else e.w,relational_composition=True,incremental=True)
def ask(s,q):
    try:return encode(s.converse(q))
    except Exception as exc:return {'status':'error','error':repr(exc)}
def positive(a):return a.get('status')=='supported' or a.get('status')=='probable' and a.get('answer_status')=='supported'
def teach(e,s,c,known,correct=False):
    text=f"{c['surface']} means {known}.";t=time.perf_counter();start=e.seq
    if hasattr(s,'teach'):receipt=s.teach(text,correct=correct,kind=c['kind'])
    else:
        if correct:e.withdraw_lesson(c['surface'])
        receipt=e.learn_property(c['surface'],known) if c['kind']=='property' else e.learn_definition(text)
        receipt={'lesson':receipt,'work':s.inspect()['work']}
    return {'receipt':encode(receipt),'ms':round((time.perf_counter()-t)*1000,3),'journal_entries':e.seq-start,'feedback':text}
def case(c):
    row={'case':c}
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'knowledge.sqlite'
        with Engine(path,diagnostics=False) as e:
            s=reader(e);s.append(c['text']);row['before']=ask(s,c['old_q']);row['before_new']=ask(s,c['new_q'])
            row['needs']=s.learning_needs() if hasattr(s,'learning_needs') else []
            row['teach']=teach(e,s,c,c['old']);row['after']=ask(s,c['old_q'])
            fresh=reader(e);fresh.append(c['text']);row['after_fresh']=ask(fresh,c['old_q'])
            row['correction']=teach(e,s,c,c['new'],True);row['corrected']=ask(s,c['new_q']);row['old_after_correction']=ask(s,c['old_q'])
            row['unchanged_work']=s.inspect()['work']
            # Fresh reader sees new entities, not the original source.
            other=reader(e);other.append(c['transfer']);row['transfer']=ask(other,c['transfer_q']);row['foil']=ask(other,c['foil'])
        with Engine(path,diagnostics=False) as e:
            other=reader(e);other.append(c['transfer']);row['retained']=ask(other,c['transfer_q']);row['retained_foil']=ask(other,c['foil'])
            e.withdraw_lesson(c['surface']);row['withdrawn']=ask(other,c['transfer_q'])
            fresh=reader(e);fresh.append(c['transfer']);row['withdrawn_fresh']=ask(fresh,c['transfer_q'])
    return row

def published():
    with tempfile.TemporaryDirectory() as d:
        db=Path(d)/'source.sqlite'
        qs=['Is a scanner a device?','Does a person restart a computer?']
        with Engine(db,diagnostics=False) as e:
            s=reader(e);s.append('A scanner is offline.');s.append('A person reboots a computer.')
            row={'documents':DOCS,'questions':qs,'before':[ask(s,q) for q in qs]}
            t=time.perf_counter()
            if hasattr(s,'acquire'):
                row['needs']=s.learning_needs();row['acquisition']=encode(s.acquire(DOCS))
            else:
                # Existing Engine learning requires its own source journal.
                # Feed the identical text to that journal as the M91 workaround.
                e.read(s.text);row['acquisition']=encode(e.acquire_support(DOCS,topics=['scanner','computer','reboot']))
            row['acquisition_ms']=round((time.perf_counter()-t)*1000,3)
            row['after']=[ask(s,q) for q in qs]
            transfer=reader(e);transfer.append('A scanner is gray. A person reboots a computer.');row['transfer']=[ask(transfer,q) for q in qs]
            bad=reader(e);bad.append('A person reboots a printer.');row['scope_control']=ask(bad,'Does a person restart a printer?')
        with Engine(db,diagnostics=False) as e:
            transfer=reader(e);transfer.append('A scanner is gray. A person reboots a computer.');row['retained']=[ask(transfer,q) for q in qs]
    return row

def main(out):
    rows=[]
    for c in CASES:
        r=case(c);rows.append(r);print(c['id'],*[r[k]['status'] for k in ('before','after','after_fresh','corrected','old_after_correction','transfer','retained','withdrawn','withdrawn_fresh')],flush=True)
    pub=published();print('published',*[list(a['status'] for a in pub[k]) for k in ('before','after','transfer','retained')],pub['scope_control']['status'],flush=True)
    summary={k:sum(positive(r[k]) for r in rows) for k in ('before','before_new','after','after_fresh','corrected','old_after_correction','transfer','foil','retained','retained_foil','withdrawn','withdrawn_fresh')}
    summary.update(episodes=len(rows),identified_needs=sum(any(n['surface']==r['case']['surface'] for n in r['needs']) for r in rows),published_before=sum(map(positive,pub['before'])),published_after=sum(map(positive,pub['after'])),published_transfer=sum(map(positive,pub['transfer'])),published_retained=sum(map(positive,pub['retained'])),scope_false_positive=positive(pub['scope_control']))
    Path(out).write_text(json.dumps({'cases':rows,'published':pub,'summary':summary},indent=2,ensure_ascii=False)+'\n');print(summary)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out');main(p.parse_args().out)
