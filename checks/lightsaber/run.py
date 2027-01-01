"""Run opt-in package contracts explicitly. Never count missing code as a pass."""
import argparse
from pathlib import Path
import sys
import unittest

A = ('boundary', 'state', 'solve', 'native')
B = ('learning', 'validation', 'credit')


def run(groups):
    suite = unittest.TestSuite()
    for name in groups:
        tests = unittest.defaultTestLoader.loadTestsFromName(
            'checks.lightsaber.contract_' + name)
        if not tests.countTestCases():
            print(f'BLOCKED: empty module {name}', file=sys.stderr)
            return 2
        suite.addTests(tests)
    report = unittest.TextTestRunner(verbosity=2).run(suite)
    return int(not report.wasSuccessful() or bool(report.skipped)
               or bool(report.expectedFailures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('1a', '1b'))
    phase = parser.parse_args().phase
    package = Path(__file__).resolve().parents[2] / 'cemm_lightsaber'
    if not (package / '__init__.py').is_file():
        print('BLOCKED: missing cemm_lightsaber in this checkout', file=sys.stderr)
        return 2
    first = run(A)
    if first or phase == '1a':
        return first
    return run(B)


if __name__ == '__main__':
    sys.exit(main())
