"""Install only the full EasyAttrib wheel and exercise its installed public API."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import argparse
import tomllib
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
mkdir=os.mkdir
def inherited(path,mode=0o777,*,dir_fd=None):return mkdir(path,0o777,dir_fd=dir_fd)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',default='verification/install.json')
    parser.add_argument('--wheel',help='Explicit wheel path for an isolated packaging check')
    parser.add_argument('--allow-index', action='store_true', help='Allow dependency downloads in CI')
    args=parser.parse_args()
    version=tomllib.loads((ROOT/'pyproject.toml').read_text())['project']['version']
    quickstart = (ROOT/'README.md').read_text(encoding='utf-8').split('```python', 1)[1].split('```', 1)[0]
    with patch('os.mkdir',inherited):
        with tempfile.TemporaryDirectory(prefix='easyattrib-install-',dir=ROOT) as folder:
            target=Path(folder)/'site'
            from pip._internal.cli.main import main
            status=main(['install', *([] if args.allow_index else ['--no-index','--find-links',str(ROOT/'.tools/wheels')]),
                         '--no-compile','--disable-pip-version-check',
                         '--target',str(target),args.wheel or str(ROOT/'dist'/f'easyattrib-{version}-py3-none-any.whl')])
            if status:raise SystemExit(status)
            script='''
import sys, json
from unittest.mock import patch
patch("socket.socket.connect", side_effect=AssertionError("Wheel smoke test is offline")).start()
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import easyattrib, easyattrib_echo
assert easyattrib.__version__ == sys.argv[3]
exec(compile(sys.argv[4], 'README quickstart', 'exec'))
import pyarrow, yaml
from importlib.metadata import distributions, distribution
assert 'easyattrib-echo' not in {d.metadata['Name'] for d in distributions(path=[sys.argv[1]])}
bundled_files = [str(f).replace(chr(92), '/') for f in distribution('easyattrib').files]
assert 'easyattrib_echo/__init__.py' in bundled_files
assert 'easyattrib/py.typed' in bundled_files and 'easyattrib_echo/py.typed' in bundled_files
assert any(f.endswith('/licenses/ECHO-NOTICE.txt') for f in bundled_files)
assert not any('/plugins/' in f for f in bundled_files)
assert str(Path(pyarrow.__file__).resolve()).startswith(str(Path(sys.argv[1]).resolve()))
from easyattrib.data_preparation import _catalog
assert len(_catalog()['files'])==184
from easyattrib import Experiment, demo_dataset, compare, export_baseline, load_method, validate_method, create_method_template, create_project, status, resume, list_options
assert str(Path(easyattrib.__file__).resolve()).startswith(str(Path(sys.argv[1]).resolve()))
assert str(Path(easyattrib_echo.__file__).resolve()).startswith(str(Path(sys.argv[1]).resolve()))
root=Path(sys.argv[2])
interrupt_code = '; '.join([
    'import sys, signal',
    'sys.path.insert(0, sys.argv[1])',
    'from unittest.mock import patch',
    'from easyattrib import Experiment, MockModel, demo_dataset',
    "patch.object(MockModel, 'complete', side_effect=lambda *a, **k: signal.raise_signal(signal.SIGINT)).start()",
    "Experiment(demo_dataset(), 'all_at_once', MockModel()).run(sys.argv[2])",
    "print('CALLER_CONTINUED')",
])
import subprocess
stopped = subprocess.run([sys.executable, '-B', '-c', interrupt_code, sys.argv[1],
                          str(root/'interrupted')], capture_output=True, text=True, timeout=30)
assert stopped.returncode == 130, stopped.stdout + stopped.stderr
assert stopped.stderr == ''
assert 'Experiment interrupted.' in stopped.stdout
assert 'CALLER_CONTINUED' not in stopped.stdout
state = Experiment.open(root/'interrupted').status(display=False)
assert state['unconfirmed_requests'] == 1 and state['recorded_samples'] == 0
Experiment.open(root/'interrupted').resume(replay_uncertain=True, progress=False)
assert Experiment.open(root/'interrupted').status(display=False)['state'] == 'completed'
from easyattrib import MockModel
results=[Experiment(demo_dataset(),m,MockModel()).run(root/m,progress=False) for m in ['random','all_at_once','step_by_step','binary_search','a2p','echo']]
assert all(r.predictions()[0]['status']=='ok' for r in results)
assert results[0].run['easyattrib_version'] == easyattrib.__version__
from unittest.mock import patch
from easyattrib import MockModel
from easyattrib.models import ModelError
retry_model = MockModel()
retry_run = root/'known-failure-retry'
with patch.object(retry_model, 'complete', side_effect=ModelError('Model HTTP 429', retryable=True)):
    failed = Experiment(demo_dataset(), 'all_at_once', retry_model, retries=0).run(retry_run, progress=False)
    assert failed.predictions()[0]['status'] == 'model_failed'
with patch.object(retry_model, 'complete', wraps=retry_model.complete) as request:
    opened = Experiment.open(retry_run)
    opened.resume(model=retry_model, progress=False)
    request.assert_not_called()
    recovered = opened.resume(model=retry_model, retry_failed=True, progress=False)
    assert recovered.predictions()[0]['status'] == 'ok'
    assert request.call_count == 1
    assert recovered.usage()['api_attempts'] == 2
compare(results,root/'compare.md')
from easyattrib import summarize
assert summarize([results[0]], varying=('seed',))[0]['repeat_count'] == 1
assert results[0].save_html(root/'analysis.html').is_file()
assert 'case' in results[0].inspect('demo-1')
exports=[]
for name in ['random','all_at_once','step_by_step','binary_search','a2p','echo']:
    folder=export_baseline(name,root/'exports'/name)
    method=load_method(str(folder)+':Method')
    result=Experiment(demo_dataset(),method,MockModel()).run(root/('export-'+name),progress=False)
    assert result.predictions()[0]['status']=='ok'
    if name == 'echo':
        notice = (folder/'ECHO-NOTICE.txt').read_text(encoding='utf-8')
        assert 'CC BY 4.0' in notice and '2510.04886v2' in notice
    exports.append(name)
template=create_method_template(root/'custom.py')
assert validate_method(load_method(str(template)+':MyMethod'),demo_dataset().cases).ok
for result in results:
    opened=Experiment.open(result.directory)
    opened.resume(progress=False)
    assert opened.status(display=False)['state']=='completed'
(root/'sample.json').write_text(json.dumps({'question':'Q','history':[{'name':'A','content':'act'}],
    'mistake_agent':'A','mistake_step':0}),encoding='utf-8')
import yaml
config={'dataset':{'name':'whowhen','path':'sample.json','limit':1},'method':'all_at_once',
        'model':{'backend':'mock'},'output':'configured','resume':'auto'}
(root/'experiment.yaml').write_text(yaml.safe_dump(config),encoding='utf-8')
experiment=Experiment.from_config(root/'experiment.yaml')
experiment.run(progress=False)
assert experiment.run(progress=False).usage()['api_attempts'] == 1
(root/'sample.json').unlink()
(root/'experiment.yaml').unlink()
Experiment.open(root/'configured').resume(progress=False)
project=create_project(root/'user-project')
options=list_options(display=False)
assert 'profile' not in options['task'] and 'on_error' not in options['dataset']
assert options['task']['step_tolerance']['default']==0
assert 'variant' not in yaml.safe_load((project/'modified.yaml').read_text())['method']
assert len((project/'prompts/all_at_once/user.txt').read_text(encoding='utf-8'))>1000
assert yaml.safe_load((project/'baseline.yaml').read_text())['dataset']['limit']=='full'
assert yaml.safe_load((project/'backbone.yaml').read_text())['parameters']['max_tokens']==20000
assert status(root=root/'configured',display=False)[0]['state']=='completed'
resume(root=root/'configured',progress=False)
assert len(list((root/'configured/reports').glob('*.md')))>=3
print(json.dumps({'installed_core':easyattrib.__version__,'methods':6,'bundled_echo':True,
                  'single_easyattrib_wheel':True,'parquet_dependency':True,'data_catalog':True,
                  'exports':exports,'custom_template':True,'reopen_resume':True,'yaml_user_project':True,
                  'user_project_generator':True,'public_status_resume':True,'list_options':True,
                  'known_failure_retry':True,'clean_interrupt_and_resume':True,'readme_quickstart':True,'typed_package_markers':True,'network_calls':0}))
'''
            completed=subprocess.run([sys.executable,'-B','-c',script,str(target),str(Path(folder)/'runs'),version,quickstart],
                                     cwd=folder,capture_output=True,text=True,check=True)
            print(completed.stdout)
            evidence=ROOT/args.output
            evidence.parent.mkdir(parents=True,exist_ok=True)
            evidence.write_text(completed.stdout,encoding='utf-8')

