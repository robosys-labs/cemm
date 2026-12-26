"""Replay the frozen panel from either an archive root or the current reader."""
from pathlib import Path
import sys,json
if __package__:from .panel_a6 import run as measure
else:from panel_a6 import run as measure

def run():
    return measure(Path(__file__).with_suffix('.txt'),'2616896da60485c452ae637a35d92b0cecaa62941664e06f7aaf24c37d31cd29')

if __name__=='__main__':
    sys.path.insert(0,str(Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()))
    print(json.dumps(run(),indent=2,ensure_ascii=False))
