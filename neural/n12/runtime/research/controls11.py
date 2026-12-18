"""Independently replay historical cuts, candidate support and predictive history controls."""
from run11 import *
from collections import Counter
check()
sys.modules['run9']=sys.modules['run11']
import scenes9 as s
sys.path.insert(0,str(R.resolve()))
s.F=F;s.check=check
assert Path(sys.modules['episodes9'].__file__).resolve().parent==R.resolve()
assert digest(Path('patch9/scene-inputs.json'))=='34db5977bce34f71185fde948fdfb029850232897ea133fb4ceea93e978384f3'
(F/'scene-inputs.json').write_bytes(Path('patch9/scene-inputs.json').read_bytes())
s.capture()
assert sum(q['correct']for q in read(F/'scene-summary.json').values())==192
for row in read(F/'scene-results.json'):
 for c in row.get('cuts',[]):assert c['restored'] and c['response'].endswith('?')
for a,b in zip(load(F/'before.jsonl'),load(F/'after.jsonl'),strict=True):
 assert a['id']==b['id']and a['records']==b['records']and a['q']==b['q']
 assert all(x['prior_restored']for x in a['cuts']+b['cuts'])
 print(a['id'],a['selected']['answer'],b['selected']['answer'],b['selected']['metrics'].get('n10',{}).get('decision'))
