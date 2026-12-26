"""Replay the frozen panel from either an archive root or the current reader."""
from pathlib import Path
import sys,json
if __package__:from .panel_a6 import run as measure
else:from panel_a6 import run as measure

def run():
    return measure(Path(__file__).with_suffix('.txt'),'03e35e8f5ae20d556c7b3400ce5cb23a8162ef3a66efa7ba408bb2480f417a04')

if __name__=='__main__':
    sys.path.insert(0,str(Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()))
    print(json.dumps(run(),indent=2,ensure_ascii=False))
