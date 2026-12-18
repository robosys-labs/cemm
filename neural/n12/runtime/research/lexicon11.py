"""Extract the installed WordNet part-of-speech morphology data. No NLP service at inference."""
import json,hashlib,srsly
from pathlib import Path
from importlib.util import find_spec
data=next(Path(find_spec('en_core_web_sm').origin).parent.rglob('lemmatizer/lookups/lookups.bin'))
raw=srsly.msgpack_loads(data.read_bytes())
root=Path(__file__).resolve().parents[1]
v={'verb':6360137228241296794,'noun':16833663260455505849}
out={k:{t:raw['lemma_'+t][i]for t in ('rules','exc','index')}for k,i in v.items()}
for x in out.values():x['index'].sort()
(root/'weights/morph11.json').write_text(json.dumps(out,sort_keys=True,separators=(',',':')))
notice=(data.parents[2]/'LICENSES_SOURCES').read_text(encoding='utf8')
(root/'WORDNET-LICENSE.txt').write_text('English morphology data from en_core_web_sm 3.8.0\n'+notice[notice.index('# WordNet'):],encoding='utf8')
print(hashlib.sha256(data.read_bytes()).hexdigest())
