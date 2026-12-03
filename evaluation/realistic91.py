"""Frozen natural-language benchmark, with source-only decoding and answerability.
Run against previous package with absolute PYTHONPATH, using this manifest.
Public-source passages, punctuation/whitespace normalization only. No source
words added to seed. Small manually sampled corpus, not a random holdout.
"""
import argparse, hashlib, json, re, time
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode
MANIFEST=Path(__file__).with_name('realistic91_manifest.json')
def ask(s,r,question):
    try:
        strict=s._ask_agreed(question,r)
        graded=s._ask_probable(question,r,strict) if strict['status']=='unknown' else strict
        return encode(strict),encode(graded)
    except Exception as exc:
        return {'status':'error','error':repr(exc)}, {'status':'error','error':repr(exc)}
def grade(q,a):
    status=a.get('status');outcome=a.get('answer_status') if status=='probable' else status
    if status=='error':return 'error'
    if q['expected']=='unknown':
        return 'appropriate_abstention' if status in ('unknown','conflict') else 'unsupported_answer'
    if status in ('unknown','conflict'):return 'missed'
    if q['expected']!='binding':
        return 'correct' if outcome==q['expected'] else 'incorrect' if outcome in ('supported','denied') else 'partial'
    if outcome=='denied':return 'incorrect'
    values=a.get('bindings') or a.get('native_answer',{}).get('bindings') or a.get('shared_subgraph') or a.get('shared_description')
    if not values:return 'missed'
    text=json.dumps(values,ensure_ascii=False).casefold().replace('-',' ')
    hits=[bool(re.search(r'(?<!\w)'+re.escape(x.casefold().replace('-',' '))+r'(?!\w)',text)) for x in q['accept']]
    return 'correct' if (all(hits) if q.get('all') else any(hits)) else 'incorrect'
def main(out,situated=False):
    raw=MANIFEST.read_bytes(); cases=json.loads(raw); rows=[]
    for c in cases:
        with Engine(diagnostics=False) as e:
            s=ContinuousMeaning(e.w,relational_composition=True,incremental=True,**({"situated":True} if situated else {}));prior=s.inspect(); prior_a=[ask(s,prior,q['text']) for q in c['questions']]
            prefixes=[];t=time.perf_counter();r=None;err=None
            for paragraph in c['paragraphs']:
                try:
                    r=s.append(paragraph)
                    prefixes.append({'units':len(r['units']),'generated':r['work']['units_generated'],'reused':r['work']['units_reused'],'graph_attempts':r['work']['new_graph_attempts'],'graph_status':r['graph']['status']})
                except Exception as exc:
                    err=repr(exc);break
            read_ms=round((time.perf_counter()-t)*1000,2)
            answers=[];t=time.perf_counter()
            for q,(ps,pg) in zip(c['questions'],prior_a):
                a,b=ask(s,r,q['text']) if r is not None and not err else ({'status':'error','error':err},{'status':'error','error':err})
                answers.append({**q,'prior_strict':ps,'prior_graded':pg,'strict':a,'graded':b,'prior_grade':grade(q,pg),'strict_grade':grade(q,a),'graded_grade':grade(q,b)})
            row={'id':c['id'],'domain':c['domain'],'source':c['source'],'words':sum(len(p.split()) for p in c['paragraphs']),'paragraphs':len(c['paragraphs']),'units':len(r['units']) if r else 0,'read_ms':read_ms,'question_ms':round((time.perf_counter()-t)*1000,2),'error':err,'prefixes':prefixes,'answers':answers,'units_with_graph_candidate':sum(any(a['provider']=='native_graph' and a.get('lexical') for a in u['alternatives']) for u in r['units']) if r else 0,'unit_gaps':[{'text':u['text'],'reasons':[g['reason'] for g in u['gaps']],'alternatives':[a['content'] for a in u['alternatives'] if a['provider']=='native_graph']} for u in r['units']] if r else []}
            rows.append(row)
            print(c['id'],row['units'],row['units_with_graph_candidate'],[(a['strict_grade'],a['graded_grade'],a['graded']['status']) for a in answers],read_ms,flush=True)
            Path(out).write_text(json.dumps({'manifest_sha256':hashlib.sha256(raw).hexdigest(),'rows':rows},indent=2,ensure_ascii=False)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out');p.add_argument('--situated',action='store_true');a=p.parse_args();main(a.out,a.situated)
