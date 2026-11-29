"""Run the separately selected, post-freeze vocabulary-mask control."""
import json
import sys
from pathlib import Path
from benchmark import masked_cases, run_masked, summary

scenarios=[('device','makes','account','available'),('person','keeps','door','locked'),('machine','makes','water','hot'),('person','keeps','cup','empty')]
rows=run_masked(masked_cases(seed=728497,scenarios=scenarios,compound='digital object'))
result={'seed':728497,'scenarios':scenarios,'compound':'digital object','summary':summary(rows,[])['masked'],'masked_cases':rows}
if len(sys.argv)>1:Path(sys.argv[1]).write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
print(json.dumps(result['summary'],indent=2))
