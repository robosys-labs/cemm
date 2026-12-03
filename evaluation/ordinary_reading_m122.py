"""Replay the exact M121 supplementary-reading materials with ordinary induction.

The fixture source is the archived M121 experiment (published excerpts and
separate authored narratives). No expected answer is sent to the learner.
"""
import json,sys,tempfile,time
from pathlib import Path
from collections import Counter
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode
from run_m119 import evidence_band,frozen_grade,runtime_hashes

SOURCE=Path(sys.argv[1]);OUT=Path(sys.argv[2]);OUT.mkdir(parents=True,exist_ok=True)
for name in ('dog_shadow','rabbit','spending'):
    previous=json.loads((SOURCE/(name+'.json')).read_text());case=previous['case'];phases={};t0=time.monotonic()
    with tempfile.TemporaryDirectory() as temp:
        with Engine(Path(temp)/'reading.db',diagnostics=False) as e:
            r=ContinuousMeaning(e,situated=True,incremental=True,source_id='target');r.append(' '.join(case['paragraphs']))
            for phase,docs in [('before',None),('published',previous['supplement_docs']),('narratives',previous['authored_narrative_docs'])]:
                learned=r.read_and_learn(docs,max_rounds=16,max_candidates=192) if docs is not None else None
                report=r.inspect();answers=[]
                for q in case['questions']:
                    strict=r.ask(q['text']);conv=r.converse(q['text']);lit=r._ask_probable(q['text'],report,strict) if strict['status']=='unknown' else strict
                    answers.append({'question':q,'grade':frozen_grade(q,encode(lit)),'evidence':evidence_band(conv),'answer':encode(conv)})
                phases[phase]={'answers':answers,'learning':encode(learned),'hypotheses_used':sum(len(x.get('observational_hypotheses',[])) for x in report['consensus']['operation_dependencies']),
                    'durable_counts':{'entities':len(e.w.entities),'events':len(e.w.events),'claims':len(e.w.claims)}}
                print(name,phase,Counter(x['grade'] for x in answers),[(m['surface'],m['status'],m['sample_count']) for m in (learned or {}).get('ordinary_reading',{}).get('models',[])],flush=True)
            assert r.text==' '.join(case['paragraphs'])
    (OUT/(name+'.json')).write_text(json.dumps(encode({'case':case,'phases':phases,'elapsed_seconds':time.monotonic()-t0,'runtime_hashes':runtime_hashes()}),indent=2)+'\n')
