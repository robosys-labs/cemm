"""Compare repeated reading, without a correction or a supplied answer."""
from pathlib import Path
import sys,json,time,statistics
sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
from cemm_sapiens import Sapiens,__version__
book=Path(__file__).with_name('final_a4.txt').read_text().splitlines()
c=Sapiens()
result={'version':__version__,'repeated':[],'bench':[]}
for n in range(3):
    c.read(book[0].split('|')[1],source='same')
    d=c.decide(book[4].split('|')[0])
    result['repeated'].append(dict(round=n+1,answer=d.value,verified=c.verify(book[4].split('|')[0],d),
                                 active=len(c.language.active_construction_keys)))
if '--time' in sys.argv:
    doc=['Mia placed the basket in the room.', 'Tom put the ball on the table.', 'Mary took the toy to the garden.', 'Ava held the cup.']
    for n in [8,16,32]:
        seq=[doc[j%4] for j in range(n)]
        for mode in ('batch','append'):
            times=[]
            for trial in range(3):
                c=Sapiens()
                start=time.perf_counter()
                if mode=='batch':c.read(' '.join(seq),source='report')
                else:
                    for s in seq:c.read(s,source='report')
                times.append(round(time.perf_counter()-start,4))
                assert len(c.current.records)==n
            result['bench'].append(dict(n=n,mode=mode,seconds=times,median=statistics.median(times),
                                       claims=len(c.current.claims)))
print(json.dumps(result,indent=2))
