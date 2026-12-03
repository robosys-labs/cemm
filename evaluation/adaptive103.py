"""Run the unchanged M92/M93 learning protocols against the situated profile."""
from cemm_grounded.continuous_meaning import ContinuousMeaning
import adaptive92,adaptive93
import sys
from pathlib import Path

def main(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    adaptive92.reader=lambda e:ContinuousMeaning(e,situated=True,incremental=True)
    def reader(e,text):
        s=ContinuousMeaning(e,situated=True,incremental=True);s.append(text);return s
    adaptive93.reader=reader
    adaptive92.main(str(out/'adaptive103_situated.json'))
    adaptive93.main(str(out/'explanation103_situated.json'))
if __name__=='__main__':main(sys.argv[1])
