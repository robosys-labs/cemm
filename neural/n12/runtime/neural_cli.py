"""Single-passage CEMM Neural reader."""
import argparse,json
from pathlib import Path
from engine import Machine
from bilateral import Reader
if __name__=='__main__':
    parser=argparse.ArgumentParser(description='CEMM Neural reading assessment')
    src=parser.add_mutually_exclusive_group(required=True)
    src.add_argument('--text')
    src.add_argument('--file',type=Path)
    parser.add_argument('--question',required=True)
    parser.add_argument('--option',action='append')
    parser.add_argument('--lesson',help='Question with one independently constrained answer in the same passage')
    parser.add_argument('--assessment',action='store_true',help='Include pre-validation exam proposals')
    args=parser.parse_args()
    m=Machine()
    m.retain(args.file.read_text(encoding='utf8') if args.file else args.text)
    reader=Reader()
    if args.lesson:
        try:reader.learn(m,args.lesson)
        except ValueError as exc:parser.error(str(exc))
    result=reader.read(m,args.question,choices=args.option)
    data=dict(answer=result.reply.a,status=result.reply.status,path=result.metrics['path'],
              evidence=result.metrics['sites'])
    if args.assessment:
        if args.option:
            data['forced_choice']=args.option[result.rank] if result.rank>=0 else None
        else:
            if result.metrics.get('route')=='full':data['u10_proposal']=result.metrics['native_raw']
            data['neural_proposal']=result.metrics['neural']
        data['audit']=result.metrics
    print(json.dumps(data,indent=2))
