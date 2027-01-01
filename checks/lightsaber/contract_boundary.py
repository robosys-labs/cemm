import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PKG = ROOT / 'cemm_lightsaber'


class Boundary(unittest.TestCase):
    def test_package(self):
        self.assertTrue((PKG / '__init__.py').is_file())
        self.assertTrue((ROOT / 'checks' / '__init__.py').is_file())

    def test_stdlib_and_local_only(self):
        for f in PKG.rglob('*.py'):
            tree = ast.parse(f.read_text(encoding='utf8'))
            for n in ast.walk(tree):
                names = []
                if isinstance(n, ast.Import):
                    names = [x.name for x in n.names]
                elif isinstance(n, ast.ImportFrom):
                    if n.level:
                        self.assertLessEqual(n.level, len(f.relative_to(PKG).parts), str(f))
                    else:
                        names = [n.module]
                for name in names:
                    self.assertIn(name.split('.')[0],
                                  sys.stdlib_module_names | {PKG.name}, str(f))
                if isinstance(n, ast.Call):
                    func = n.func
                    self.assertNotIn(getattr(func, 'id', getattr(func, 'attr', '')),
                                     {'__import__', 'import_module'}, str(f))
