"""Frozen post-change control: short verbatim excerpts from public US agencies.
No teaching, vocabulary edits, parse repairs or source-text modifications.
Structural scores measure retention, not independently verified translation.
"""
import collections, json, sys, time, hashlib
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.grounding import atoms
from cemm_grounded.model import decode
from benchmark import claims

PASSAGES=[
 ('faults','https://www.usgs.gov/faqs/what-a-fault-and-what-are-different-types',
  'Faults allow the blocks to move relative to each other.'),
 ('fault-length','https://www.usgs.gov/faqs/what-a-fault-and-what-are-different-types',
  'Faults may range in length from a few millimeters to thousands of kilometers.'),
 ('tides','https://oceanservice.noaa.gov/education/tutorial_tides/tides01_intro.html',
  'As the tide rises, water moves toward the shore. This is called a flood current. As the tide recedes, the waters move away from the shore.'),
 ('earthquake','https://www.usgs.gov/programs/earthquake-hazards/science-earthquakes?qt-science_center_objects=0',
  'An earthquake is what happens when two blocks of the earth suddenly slip past one another.'),
 ('ocean-currents','https://oceanservice.noaa.gov/facts/tidescurrents.html',
  'Tides create a current in the oceans, near the shore, and in bays and estuaries along the coast.'),
 ('friction','https://www.usgs.gov/faqs/what-earthquake-and-what-causes-them-happen?items_per_page=6&page=1',
  'An earthquake is caused by a sudden slip on a fault.'),
]

def run():
    rows=[]; elapsed=0
    for label,url,text in PASSAGES:
        with Engine() as e:
            t=time.perf_counter();e.read(text);elapsed+=(time.perf_counter()-t)*1000
            report={r['input']:r for r in e.grounding_report()['sources']}
            for step,record in enumerate(e.records,1):
                cs=claims(e,step);gs=[g for g in e.w.gaps if g['step']==step]
                status='graph' if cs and not gs else 'partial' if cs or any(g['detail'].get('meaning') for g in gs) else 'unresolved'
                row=report.get(record['id'],{})
                fragments=[decode(g['detail']['meaning']) for g in gs if g['detail'].get('meaning')]
                predicates=lambda roots:sorted({a.predicate for n in roots for a in atoms(n)})
                rows.append({'source':label,'url':url,'text':record['text'],'structural':status,'source_status':row.get('status'),'claims':row.get('claims',[]),'claim_predicates':predicates(cs),'fragment_predicates':predicates(fragments),'gaps':[g['reason'] for g in gs],'actual_events':len(e.w.events)})
    return {'profile':Engine.PROFILE,'corpus_sha256':hashlib.sha256(json.dumps(PASSAGES).encode()).hexdigest(),'summary':{'sentences':len(rows),'structural':dict(collections.Counter(r['structural'] for r in rows)), 'source_status':dict(collections.Counter(r['source_status'] for r in rows)),'read_ms':round(elapsed,3)},'rows':rows}
if __name__=='__main__':
    r=run();Path(sys.argv[1]).write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n');print(json.dumps(r['summary'],indent=2))
