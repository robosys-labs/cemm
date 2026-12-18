"""Local HTTP smoke test in a disposable working directory."""
from pathlib import Path
from tempfile import TemporaryDirectory
from subprocess import Popen
from urllib.request import urlopen,Request
from urllib.parse import urlencode
from time import sleep
from shutil import copy
import sys
if __name__=='__main__':
    url='http://localhost:8148'
    with TemporaryDirectory() as cwd:
        copy('CEMM_U3_Reasoning.html',cwd)
        process=Popen([sys.executable,str(Path('chat.py').resolve())],cwd=cwd)
        try:
            for _ in range(40):
                if process.poll() is not None:raise RuntimeError('Server failed to start')
                try:
                    assert b'Ask the history' in urlopen(url,timeout=2).read()
                    break
                except OSError:sleep(.08)
            else:raise RuntimeError('Server not ready')
            def post(q,**kw):
                data=urlencode(dict(t=14,q=q,**kw)).encode()
                return urlopen(Request(url,data,{'Origin':url}),timeout=2).read().decode()
            assert 'best guess' in post('Did Obi move?')
            assert 'best guess' in post('Did Obi Move')
            assert 'Can you confirm' in post('Did Obi move?',k=33)
            assert 'Lagos · supported' in post('Where was Obi 14 hours ago?')
            assert 'Ada · projected' in post('Who owns the ball?',k=35)
            assert 'Obi · projected' in post('Who owns the ball?',k=36)
            assert 'Enugu · assumed' in post('Where is Obi?',trip=1)
            assert 'unlearned operation' in post('/observe Obi pel dor the ball to Ada')
            assert 'Taught' in post('/teach give pel dor')
            assert 'Ada · supported' in post('Who owns the ball?')
            assert b'Evidence and inference' in urlopen(url+'/map',timeout=2).read()
            print('Local HTTP smoke passed.')
        finally:
            process.terminate()
            process.wait(timeout=5)
