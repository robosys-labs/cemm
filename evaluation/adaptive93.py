"""Paired learning from explanatory prose, using authored development episodes.
The teacher supplies only source text, not a native effect, expected answer,
or synonym. The M92 fallback gives its existing Engine the same explanations.
Effect grading compares modeled state addresses and values, not decoder ranks.
"""
import json, tempfile, time, sys
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode

CASES=[
 dict(id='containment_access',surface='daxes',subject='person',object='container',old='open',new='closed',slot='open',old_value=True,new_value=False,transfer='A child daxes a box.',foil='A child daxes a computer.'),
 dict(id='availability',surface='trivs',subject='person',object='computer',old='offline',new='online',slot='online',old_value=False,new_value=True,transfer='An adult trivs a server.',foil='An adult trivs a printer.'),
 dict(id='color',surface='naves',subject='person',object='device',old='blue',new='green',slot='color',old_value={'name':'blue','sort':'color','type':'Ref'},new_value={'name':'green','sort':'color','type':'Ref'},transfer='A child naves a computer.',foil='A child naves food.'),
 dict(id='temperature',surface='krells',subject='machine',object='water',old='warm',new='cool',slot='thermal_level',old_value={'name':'warm','sort':'thermal_level','type':'Ref'},new_value={'name':'cool','sort':'thermal_level','type':'Ref'},transfer='A refrigerator krells water.',foil='A person krells water.')]

def reader(e,text):
    s=ContinuousMeaning(e,relational_composition=True,incremental=True);s.append(text);return s

def inspect(s):
    r=s.inspect();return {'dependencies':encode(r['consensus']['operation_dependencies']),'work':r['work']}

def outcomes(r):
    return [v[:3] for d in r['dependencies'] if d['status']=='partial_operation_reuse' for v in d['rehearsal']['evaluated_effects']+d['rehearsal']['conditional_conclusions']]

def correct(r,c,which):return any(v[0]['name']=='object' and v[1]==c['slot'] and v[2]==c[which+'_value'] for v in outcomes(r))

def document(c,which):
    return {'id':f'authored:{c["id"]}:{which}','text':f'If a {c["subject"]} {c["surface"]} '+('' if c['object']=='water' else 'a ')+f'{c["object"]}, the {c["object"]} becomes {c[which]}.'}

def run(c):
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'journal.db';row={'case':c,'lesson':document(c,'old'),'correction':document(c,'new')}
        with Engine(path,diagnostics=False) as e:
            s=reader(e,f'A {c["subject"]} {c["surface"]} '+('' if c['object']=='water' else 'a ')+f'{c["object"]}. A device is gray.')
            row['before']=inspect(s);t=time.perf_counter();row['acquisition']=encode(s.acquire([row['lesson']]))
            row['lesson_ms']=round((time.perf_counter()-t)*1000,2);row['after']=inspect(s)
            # M92 already has a source learner. Give it the identical lesson,
            # bypassing its reader, to isolate the missing integration.
            if not hasattr(s,'correct_explanation'):
                row['baseline_engine_acquisition']=encode(e.acquire_support([row['lesson']],topics=[c['subject'],c['object']]))
            row['after_engine']=inspect(s);row['durable_models_after']=len(e.action_models(c['surface']))
            steps=[i for i,r in enumerate(e.records,1) if r['active'] and r.get('kind')=='external_action_model']
            row['prior_transfer']=inspect(reader(e,c['transfer']));seq=e.seq;t=time.perf_counter()
            if hasattr(s,'correct_explanation'):
                row['correction_receipt']=encode(s.correct_explanation(steps[0],row['correction']))
            else:
                e.withdraw(steps[0]);row['correction_receipt']=encode(e.acquire_support([row['correction']],topics=[c['subject'],c['object']]))
            row['correction_ms']=round((time.perf_counter()-t)*1000,2);row['correction_ops']=[r[0] for r in e.db.execute('SELECT op FROM episode_log WHERE seq>?',(seq,)) if r[0]!='progress']
            row['corrected']=inspect(s);row['transfer']=inspect(reader(e,c['transfer']));row['foil']=inspect(reader(e,c['foil']))
            row['unconditional']=encode(s.converse(f'Is {c["object"]} {c["new"]}?'))
            row['remaining_needs']=encode(s.learning_needs());row['events']=len(e.w.events)
        with Engine(path,diagnostics=False) as e:
            s=reader(e,c['transfer']);row['retained']=inspect(s)
            for i,r in enumerate(e.records,1):
                if r['active'] and r.get('kind')=='external_action_model':e.withdraw(i)
            row['withdrawn']=inspect(s)
        return row

def main(out):
    rows=[]
    for c in CASES:
        r=run(c);rows.append(r);print(c['id'],*[correct(r[k],c,'old' if k in ('before','after','after_engine','prior_transfer') else 'new') for k in ('before','after','after_engine','prior_transfer','corrected','transfer','retained','withdrawn')],flush=True)
    stages=('before','after','after_engine','prior_transfer','corrected','transfer','retained','withdrawn')
    summary={k:sum(correct(r[k],r['case'],'old' if k in ('before','after','after_engine','prior_transfer') else 'new') for r in rows) for k in stages}
    summary.update(episodes=len(rows),incorrect_scope=sum(bool(outcomes(r['foil'])) for r in rows),stale_effect=sum(correct(r['corrected'],r['case'],'old') for r in rows),durable_models=sum(r['durable_models_after']>0 for r in rows),unconditional_positives=sum(r['unconditional']['status'] in {'supported','probable'} for r in rows),events=sum(r['events'] for r in rows))
    Path(out).write_text(json.dumps({'summary':summary,'cases':rows},indent=2)+'\n');print(summary,flush=True)
if __name__=='__main__':main(sys.argv[1])
