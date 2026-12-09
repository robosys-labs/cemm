"""Local JSON-lines interface. Text changes a model, never an external system.

python -m nucleus --db episode.sqlite --chronological
{"op":"read","text":"My account is locked.","speaker":"Mia"}
{"op":"ask","text":"Is the account locked?"}
{"op":"clarifications"}
"""
import argparse
import json
import sys
from . import Engine, Gap
from .model import encode, decode


def main():
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--db',help='SQLite episode journal; omit for memory only')
    parser.add_argument('--source',default='session')
    parser.add_argument('--chronological',action='store_true',help='ordered support/dialogue episode')
    parser.add_argument("--language-adapter",choices=["en","native"])
    parser.add_argument('--no-diagnostics',action='store_true',help='disable meaning-construction traces')
    parser.add_argument('--trace-limit',type=int,default=1024,help='maximum diagnostic events per input')
    args=parser.parse_args()
    operations={'read','read_transcript','read_chat','revise_chat','correct','ask','clarifications','grounding_report','decoding_trace','respond','resume','retained_answers','withdraw','replace','learn_definition','withdraw_clarification','hypotheses','assume','review_assumption','bind_word','unbind_word'}
    operations.update({'ask_meaning','cognitive','cognitive_text','learning_goals','cancel_learning_goal','verify_cognition',
                       'knowledge_change','compare_knowledge','verify_knowledge_change',
                       'introduce','observe','learn_composition','execute_native','withdraw_lesson'})
    with Engine(args.db,source=args.source,chronological=args.chronological,language_adapter=args.language_adapter,
                diagnostics=not args.no_diagnostics,trace_limit=args.trace_limit) as engine:
        for line in sys.stdin:
            if not line.strip():continue
            try:
                if len(line)>1048576:raise Gap('request_size')
                request=json.loads(line)
                if not isinstance(request,dict):raise Gap('request_object_required')
                op=request.pop('op',None)
                if op not in operations:raise Gap('unknown_operation',{'operations':sorted(operations)})
                if op in {'ask_meaning','cognitive','observe','execute_native'} and 'meaning' in request:
                    request['meaning']=decode(request['meaning'])
                if op=='learn_composition':
                    if 'template' in request:request['template']=decode(request['template'])
                    if isinstance(request.get('parameters'),dict):
                        request['parameters']={role:decode(value) for role,value in request['parameters'].items()}
                if op=='execute_native' and isinstance(request.get('bindings'),dict):
                    request['bindings']={role:decode(value) for role,value in request['bindings'].items()}
                if op=='knowledge_change' and 'target' in request:
                    request['target']=decode(request['target'])
                result=getattr(engine,op)(**request)
                if isinstance(result,dict) and 'reader' in result:
                    result={key:value for key,value in result.items() if key!='reader'}
                if op=='ask':result={**result,'answer':engine.render(result),'replay_verified':engine.verify(result),
                                     **({'inspection_replay_verified':engine.verify_cognition(result)} if 'cognition' in result else {})}
                response={'ok':True,'result':encode(result)}
            except (Gap,ValueError,TypeError,KeyError) as exc:
                response={'ok':False,'error':str(exc),'detail':getattr(exc,'detail',{})}
            print(json.dumps(response,ensure_ascii=False,separators=(',',':')),flush=True)


if __name__=='__main__':main()
