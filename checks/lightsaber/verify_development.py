"""Recompute the stored development comparison and every intervention trace."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from . import diagnostics, pilot


def main():
    if not __debug__:
        raise RuntimeError('Assertions must be enabled')
    here = Path(__file__).parent
    folder = here / 'development'

    def check(path, value):
        if json.loads(path.read_text()) != json.loads(json.dumps(value, allow_nan=False)):
            raise AssertionError(f'Diverged from {path.name}')

    execution = json.loads((folder/'execution.json').read_text())
    if sha256((folder/'protocol.json').read_bytes()).hexdigest() != execution['protocol_sha256']:
        raise AssertionError('Protocol changed')
    result = pilot.run()
    check(folder/'items.json', result)
    check(folder/'diagnostics.json', diagnostics.experiment())
    trace = subprocess.check_output([sys.executable, '-B', '-m', 'checks.lightsaber.trace'])
    check(here/'trace.json', json.loads(trace))
    print('Verified development cases, pinned evidence and diagnostic replay.')
    print('Net wins', [r['net'] for r in result['paired']])
    print('Foil errors',result['foil_errors'],'of',result['foils'])


if __name__ == '__main__':
    main()
