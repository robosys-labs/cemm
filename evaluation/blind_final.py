"""Replay the frozen panel from either an archive root or the current reader."""
from pathlib import Path
import sys,json
if __package__:from .panel_a6 import run as measure
else:from panel_a6 import run as measure

def run():
    return measure(Path(__file__).with_suffix('.txt'),'8eb1adfc9551c56e515d748173b4775c90f0f8818076fd47848f0ec8fb32b334')

if __name__=='__main__':
    sys.path.insert(0,str(Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()))
    print(json.dumps(run(),indent=2,ensure_ascii=False))
