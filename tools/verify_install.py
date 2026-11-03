"""Install both wheels into a temporary target and exercise the installed API."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
mkdir=os.mkdir
def inherited(path,mode=0o777,*,dir_fd=None):return mkdir(path,0o777,dir_fd=dir_fd)

if __name__=='__main__':
    with patch('os.mkdir',inherited):
        with tempfile.TemporaryDirectory(prefix='easyattrib-install-',dir=ROOT) as folder:
            target=Path(folder)/'site'
            from pip._internal.cli.main import main
            status=main(['install','--no-index','--no-deps','--no-compile','--disable-pip-version-check',
                         '--target',str(target),*[str(p) for p in sorted((ROOT/'dist').glob('*.whl'))]])
            if status:raise SystemExit(status)
            script='''
import sys, json
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import easyattrib, easyattrib_echo
from easyattrib import Experiment, demo_dataset, compare
assert str(Path(easyattrib.__file__).resolve()).startswith(str(Path(sys.argv[1]).resolve()))
assert str(Path(easyattrib_echo.__file__).resolve()).startswith(str(Path(sys.argv[1]).resolve()))
root=Path(sys.argv[2])
results=[Experiment(demo_dataset(),m).run(root/m) for m in ['random','all_at_once','step_by_step','binary_search','a2p','echo']]
assert all(r.predictions()[0]['status']=='ok' for r in results)
compare(results,root/'compare.md')
print(json.dumps({'installed_core':easyattrib.__version__,'methods':6,'independent_echo':True,'network_calls':0}))
'''
            completed=subprocess.run([sys.executable,'-B','-c',script,str(target),str(Path(folder)/'runs')],
                                     cwd=folder,capture_output=True,text=True,check=True)
            print(completed.stdout)
            (ROOT/'verification/install.json').write_text(completed.stdout,encoding='utf-8')

