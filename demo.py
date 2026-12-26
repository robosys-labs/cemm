"""Try replay, correction, source inspection and independent alternatives."""
from cemm_sapiens import Sapiens
from dataclasses import asdict
import argparse,json

def main():
    arg=argparse.ArgumentParser()
    arg.add_argument('story',nargs='?',default='Lina owns a toy. She gave it to Amos. Amos moved from Osu to Ketu.')
    arg.add_argument('questions',nargs='*',default=['Who owns the toy?','Where did the recipient of the toy move?'])
    arg.add_argument('--explain',action='store_true')
    arg.add_argument('--withdraw',type=int)
    args=arg.parse_args()
    reader=Sapiens().read(args.story)
    def show():
        for q in args.questions:
            d=reader.decide(q)
            print(json.dumps(dict(revision=reader.revision,question=q,status=d.status,value=d.value,evidence=d.evidence,
                                 missing=d.missing,alternatives=d.alternatives,
                                 replay=reader.verify(q,d) if d.value is not None else None,
                                 **(dict(trace=reader.explain(q)) if args.explain else {})),ensure_ascii=False))
    show()
    if args.withdraw:
        reader.withdraw(args.withdraw)
        show()

if __name__=='__main__':main()
