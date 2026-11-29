"""Seven sequential runs of unchanged development corpora; no parsing cache."""
import json,statistics,sys
from pathlib import Path
from external_holdout import run
from benchmark import run_external
from cemm_grounded import Engine
x=[run()['summary']['read_ms'] for _ in range(7)]
y=[sum(p['read_ms'] for p in run_external()) for _ in range(7)]
r={'profile':Engine.PROFILE,'eight_sentence_ms':x,'eleven_sentence_ms':y,'median_eight_ms':statistics.median(x),'median_eleven_ms':statistics.median(y)}
Path(sys.argv[1]).write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
