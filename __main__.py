"""Repository entry point. Each reader runs in its own import namespace."""
from pathlib import Path
import hashlib,json,subprocess,sys
BASE=Path(__file__).resolve().parent/'neural'/'n12'
ROOT=BASE/'runtime'
def main(args):
 if args==['--version']:
  print('CEMM Neural N12');return 0
 if args==['verify']:
  hashes=json.loads((BASE/'runtime-lock.json').read_bytes())
  for name,h in hashes.items():
   if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=h:
    print('Changed runtime file',name,file=sys.stderr);return 1
  print('N12 runtime verified',len(hashes),'files');return 0
 if args==['test']:
  return subprocess.call([sys.executable,'-B','-m','unittest','-q'],cwd=ROOT)
 if args and args[0] in ('read','book','journal'):
  script={'read':'neural_cli.py','book':'book12.py','journal':'chat.py'}[args[0]]
  return subprocess.call([sys.executable,'-B',str(ROOT/script),*args[1:]])
 print('CEMM Neural N12\npython . read --help\npython . book --help\npython . journal\npython . verify\npython . test')
 return 0 if not args or args==['--help']else 2
if __name__=='__main__':raise SystemExit(main(sys.argv[1:]))
