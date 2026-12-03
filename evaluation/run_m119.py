"""Source-preserving M118/M119 comparison with separate evidence categories.

Use an absolute PYTHONPATH for the runtime under evaluation. This script and
its manifests are identical for both runs. No runtime receives expected
answers, labels or probes as learning evidence.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import time

import cemm_grounded
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import Atom, Form, Ref, decode, encode
from realistic91 import grade as frozen_grade


HERE = Path(__file__).parent
MANIFEST = HERE / 'prose119_manifest.json'


def digest(value):
    return hashlib.sha256(json.dumps(encode(value),sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def runtime_hashes():
    root=Path(cemm_grounded.__file__).parent
    return {p.name:hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.iterdir()) if p.suffix in {'.py','.json'}}


def evidence_band(answer):
    status=answer.get('status')
    if status in {'supported','denied'}:
        verified=answer.get('proof_verified') or answer.get('native_answer',{}).get('proof_verified')
        return ('verified_' if verified else 'unverified_')+status
    if status=='probable':return 'probable_'+str(answer.get('answer_status','unknown'))
    if status=='partial_description':
        return 'partial_ambiguous' if answer.get('ambiguous') or answer.get('matches_description') is None else 'partial_matching' if answer.get('matches_description') else 'partial_opposing'
    return status or 'missing_status'


def answer_values(answer):
    rows=answer.get('bindings') or answer.get('native_answer',{}).get('bindings') or []
    for row in rows:
        for key,value in row.items():
            if not key.startswith('@'):yield decode(value)


def bound_labels(answer,world):
    """Inspect selected answer values only; never scan the whole response text.

    Registry labels describe a retained reference. They do not replace it or
    prove an additional classification. Return the actual native values too.
    """
    labels=set();values=list(answer_values(answer));stack=list(values)
    while stack:
        value=stack.pop()
        if isinstance(value,Ref):
            if value in world.entities:
                entity=world.entities[value]
                labels.update((entity.label,entity.kind))
                if entity.display:labels.add(entity.display)
            elif value.sort=='kind':labels.add(value.name)
        elif isinstance(value,Atom):stack.extend(v for _,v in value.roles)
        elif isinstance(value,Form):
            stack.extend(value.args)
            if value.domain is not None:stack.append(value.domain)
    return sorted(x.casefold() for x in labels),encode(values)


def grade_authored(probe,answer,world):
    status=answer.get('status');effect=answer.get('answer_status') if status=='probable' else status
    expected=probe['expected'];band=evidence_band(answer)
    if status=='error':return {'grade':'error','band':band}
    if expected=='not_supported':
        positive=(effect=='supported' or status=='partial_description' and answer.get('matches_description') is True)
        return {'grade':'unsupported_positive_readout' if positive else 'appropriate_uncertainty','band':band,
                'query_decoded':answer.get('reason')!='query_meaning_open'}
    if expected=='binding':
        observed,values=bound_labels(answer,world)
        hits=[label.casefold() in observed for label in probe['labels']]
        match=all(hits) if probe.get('all') else any(hits)
        available=effect=='supported' or status=='partial_description' and answer.get('matches_description') is True
        if match and available:
            grade='correct_binding' if status=='supported' else 'probable_binding' if status=='probable' else 'partial_binding'
        else:grade='wrong_binding' if values else 'missed_binding'
        return {'grade':grade,'band':band,'observed_labels':observed,'native_values':values}
    if effect==expected:
        return {'grade':'correct_'+expected if status!='probable' else 'probable_'+expected,'band':band}
    if status=='partial_description':
        matches=answer.get('matches_description')
        return {'grade':'partial_'+expected if matches is (expected=='supported') else 'partial_ambiguous' if matches is None else 'wrong_partial','band':band}
    return {'grade':'missed' if status in {'unknown','conflict'} else 'wrong_answer','band':band}


def snapshot(report):
    return {'work':encode(report['work']),'graph_status':report['graph']['status'],
            'graph_exhausted':report['graph']['exhausted'],
            'units':[{key:encode(unit[key]) for key in ('index','text','gaps','alternatives','source_activation','graph_exhausted') if key in unit}
                     for unit in report['units']],
            'entities':[{'reference':encode(ref),'label':entity.label,'kind':entity.kind,'provisional':entity.provisional}
                        for ref,entity in report['scene_base'].entities.items()]}


def query(reader,report,probe,*,external=False):
    started=time.perf_counter();question=probe['text']
    try:
        strict=reader._ask_agreed(question,report)
        conversational=reader.converse(question)
        literal=reader._ask_probable(question,report,strict) if strict['status']=='unknown' else strict
        target=strict.get('query_meaning') or strict.get('native_answer',{}).get('query')
        row={**probe,'strict':encode(strict),'conversational':encode(conversational),
             'native_target_route':'actual_english_decoder' if target else 'no_validated_native_target',
             'native_target':encode(target),'evidence_band':evidence_band(conversational)}
        if target:
            native=reader.ask_meaning(decode(target))
            row['same_native_query']=encode(native);row['native_evidence_band']=evidence_band(native)
        if external:
            row['frozen_route']=encode(literal);row['frozen_grade']=frozen_grade(probe,encode(literal))
        else:row['assessment']=grade_authored(probe,conversational,report['scene_base'])
    except Exception as exc:
        row={**probe,'conversational':{'status':'error','error':repr(exc)},'evidence_band':'error'}
        if external:row['frozen_grade']='error'
        else:row['assessment']={'grade':'error','band':'error'}
    row['question_seconds']=round(time.perf_counter()-started,6)
    return row


def read(reader,paragraphs):
    prefixes=[];started=time.perf_counter()
    for text in paragraphs:
        report=reader.append(text)
        prefixes.append({'work':encode(report['work']),'graph_status':report['graph']['status']})
    return report,prefixes,round(time.perf_counter()-started,6)


def run_case(case,*,external=False):
    with Engine(diagnostics=False) as engine:
        # External route is exactly the frozen evaluator's World profile.
        reader=ContinuousMeaning(engine.w if external else engine,situated=True,relational_composition=True,incremental=True)
        durable=(len(engine.w.entities),len(engine.w.claims),len(engine.w.events))
        probes=case['questions'] if external else case['probes']
        if external:
            prior=reader.inspect()
            # Preserve the benchmark's before-reading query schedule.
            for probe in probes:
                a=reader._ask_agreed(probe['text'],prior)
                if a['status']=='unknown':reader._ask_probable(probe['text'],prior,a)
        report,prefixes,read_seconds=read(reader,case['paragraphs'])
        row={'id':case['id'],'group':'external' if external else 'authored','source_case':case,
             'read_seconds':read_seconds,'prefixes':prefixes,'before_lessons':[],'lessons':[]}
        for probe in probes:
            if 'expected_before' in probe:
                row['before_lessons'].append(query(reader,report,{**probe,'expected':probe['expected_before']}))
        for lesson in case.get('lessons',[]):
            receipt=reader.teach(lesson['definition'],**{k:v for k,v in lesson.items() if k!='definition'})
            row['lessons'].append({'lesson':lesson,'receipt':encode(receipt)})
        report=reader.inspect()
        before=digest([u['alternatives'] for u in report['units']])
        row['questions']=[query(reader,report,probe,external=external) for probe in probes]
        row['source_snapshot']=snapshot(report)
        row['source_preserved']=reader.text==' '.join(case['paragraphs'])
        row['query_graph_unchanged']=before==digest([u['alternatives'] for u in reader.inspect()['units']])
        if case.get('transfer'):
            transfer=case['transfer'];other=ContinuousMeaning(engine,situated=True,incremental=True)
            next_report,_,_=read(other,transfer['paragraphs'])
            row['transfer']={'source':transfer['paragraphs'],
                             'questions':[query(other,next_report,probe) for probe in transfer['probes']],
                             'source_snapshot':snapshot(next_report)}
        row['durable_world_unchanged']=durable==(len(engine.w.entities),len(engine.w.claims),len(engine.w.events))
        return row


def summarize(rows):
    external=[q for row in rows if row.get('group')=='external' for q in row.get('questions',[])]
    authored=[q for row in rows if row.get('group')=='authored' for q in row.get('questions',[])]
    transfer=[q for row in rows for q in row.get('transfer',{}).get('questions',[])]
    def summary(qs):
        return {'questions':len(qs),'grades':dict(Counter(q.get('assessment',{}).get('grade','ungraded') for q in qs)),
                'evidence_bands':dict(Counter(q['evidence_band'] for q in qs)),
                'decoded_native_targets':sum(q.get('native_target_route')=='actual_english_decoder' for q in qs)}
    return {'external':{'questions':len(external),'literal_grades':dict(Counter(q['frozen_grade'] for q in external)),
                        'conversational_evidence_bands':dict(Counter(q['evidence_band'] for q in external))},
            'authored':summary(authored),'learned_transfer':summary(transfer),
            'case_errors':[r['id'] for r in rows if 'error' in r],
            'source_preserved':all(r.get('source_preserved') for r in rows if 'error' not in r),
            'query_graph_unchanged':all(r.get('query_graph_unchanged') for r in rows if 'error' not in r),
            'durable_world_unchanged':all(r.get('durable_world_unchanged') for r in rows if 'error' not in r)}


def main(output,only,group):
    raw=MANIFEST.read_bytes();manifest=json.loads(raw)
    external_path=HERE/manifest['external_manifest'];external_raw=external_path.read_bytes()
    assert hashlib.sha256(external_raw).hexdigest()==manifest['external_manifest_sha256'],'external_manifest_changed'
    cases=[]
    if group!='authored':cases.extend((c,True) for c in json.loads(external_raw))
    if group!='external':cases.extend((c,False) for c in manifest['cases'])
    if only:cases=[(c,e) for c,e in cases if c['id'] in only]
    result={'scope':manifest['scope'],'manifest_sha256':hashlib.sha256(raw).hexdigest(),
            'external_manifest_sha256':manifest['external_manifest_sha256'],
            'runtime':str(Path(cemm_grounded.__file__).parent),'runtime_before':runtime_hashes(),'cases':[]}
    path=Path(output);path.parent.mkdir(parents=True,exist_ok=True)
    def save():path.write_text(json.dumps(encode(result),indent=2,ensure_ascii=False)+'\n')
    for case,external in cases:
        try:row=run_case(case,external=external)
        except Exception as exc:row={'id':case['id'],'group':'external' if external else 'authored','error':repr(exc)}
        result['cases'].append(row);result['summary']=summarize(result['cases']);save()
        print(case['id'],row.get('error') or [(q.get('id',q['text']),q.get('frozen_grade',q.get('assessment',{}).get('grade')),q['evidence_band']) for q in row['questions']],flush=True)
    result['runtime_after']=runtime_hashes();result['runtime_unchanged_during_run']=result['runtime_before']==result['runtime_after']
    save();print(json.dumps(result['summary'],sort_keys=True),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('output');parser.add_argument('--only',nargs='*');parser.add_argument('--group',choices=['all','external','authored'],default='all');args=parser.parse_args()
    main(args.output,args.only,args.group)
