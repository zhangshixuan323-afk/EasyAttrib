"""Trusted local method loading, export and offline contract validation."""
from dataclasses import asdict, dataclass, field
import importlib
import importlib.util
import inspect
import json
from pathlib import Path
import random
import shutil
import sys
from .schema import Prediction
from .storage import digest, file_hash
from .task import SingleErrorTask


def load_method(entry, *, parameters=None, base_dir=None):
    """Load module:factory, file.py:factory, or package-directory:factory.

    Executes trusted Python code. Relative paths require base_dir. Imported
    methods use only public contracts; no global method registry is modified.
    """
    if not isinstance(entry, str) or ':' not in entry:
        raise ValueError('Method entry must be module_or_path:factory')
    location, attribute = entry.rsplit(':', 1)
    if not attribute.isidentifier():
        raise ValueError('Factory must be a Python identifier')
    is_path = '/' in location or '\\' in location or location.endswith('.py') or location.startswith('.')
    if is_path:
        path = Path(location)
        if not path.is_absolute():
            if base_dir is None:
                raise ValueError('Relative method path requires base_dir')
            path = Path(base_dir)/path
        path = path.resolve()
        if path.is_dir():
            path = path/'__init__.py'
        if not path.is_file():
            raise ValueError(f'Method source does not exist: {path}')
        module_name = '_easyattrib_user_'+digest(str(path))[:20]
        for key in list(sys.modules):
            if key == module_name or key.startswith(module_name+'.'):
                del sys.modules[key]
        package = path.name == '__init__.py'
        spec = importlib.util.spec_from_file_location(module_name, path,
                    submodule_search_locations=[str(path.parent)] if package else None)
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        try:
            exec(compile(path.read_text(encoding='utf-8-sig'), str(path), 'exec'), module.__dict__)
        except BaseException:
            sys.modules.pop(module_name, None)
            raise
    else:
        module = importlib.import_module(location)
    factory = getattr(module, attribute)
    method = factory(**(parameters or {}))
    check_method(method)
    try:
        object.__setattr__(method, '_easyattrib_loader', {'entry':entry, 'parameters':parameters or {},
                                                       'base_dir':str(Path(base_dir or '.').resolve())})
    except (AttributeError, TypeError):
        pass  # Slot-only custom objects remain usable; configured runs save the recipe separately.
    return method


def check_method(method):
    for key in ('name', 'version'):
        if not isinstance(getattr(method, key, None), str) or not getattr(method, key).strip():
            raise ValueError(f'Method requires a nonempty {key}')
    if not callable(getattr(method, 'predict', None)):
        raise ValueError('Method must implement predict(case, ctx)')
    inspect.signature(method.predict).bind(None, None)
    if not callable(getattr(method, 'configuration', None)):
        raise ValueError('Method must implement configuration() with all behavioral settings')
    config = method.configuration()
    if not isinstance(config, dict):
        raise ValueError('configuration() must return a dictionary')
    json.dumps(config, allow_nan=False)
    return config


@dataclass
class ValidationReport:
    ok: bool
    errors: list = field(default_factory=list)
    samples: list = field(default_factory=list)
    calls: list = field(default_factory=list)

    def as_dict(self):
        return asdict(self)


class _ValidationContext:
    def __init__(self, responses, seed, max_calls):
        self.responses = iter(responses)
        self.rng = random.Random(seed)
        self.calls = []
        self.max_calls = max_calls

    def chat(self, messages, **parameters):
        if len(self.calls) >= self.max_calls:
            raise ValueError('Offline validation call limit exceeded')
        if not isinstance(messages, list) or not messages or any(
                not isinstance(m, dict) or m.get('role') not in {'system', 'user', 'assistant', 'tool'}
                or not isinstance(m.get('content'), str) for m in messages):
            raise ValueError('chat expects nonempty text messages with valid roles')
        self.calls.append({'messages': messages, 'parameters': parameters})
        try:
            response = next(self.responses)
        except StopIteration:
            raise ValueError('Provide enough scripted responses for this method and sample') from None
        if not isinstance(response, str) or not response.strip():
            raise ValueError('Scripted responses must be nonempty strings')
        return response


def validate_method(method, cases=(), *, responses=None, task=None, seed=0, max_calls=1000):
    """Validate trusted code using caller-supplied responses; never creates an API model.

    responses maps case IDs to response lists. This is not a sandbox or a quality
    evaluation. With no cases, only the static contract/configuration is checked.
    """
    report = ValidationReport(True)
    try:
        check_method(method)
        if type(max_calls) is not int or max_calls < 1:
            raise ValueError('max_calls must be positive')
    except Exception as exc:
        return ValidationReport(False, [f'{type(exc).__name__}: {exc}'])
    task = task or SingleErrorTask()
    for original in cases:
        ctx = _ValidationContext((responses or {}).get(original.id, []), seed, max_calls)
        try:
            case = task.input(original)
            prediction = method.predict(case, ctx)
            if not isinstance(prediction, Prediction):
                raise ValueError('predict must return Prediction')
            status = task.validate(prediction, case, {})
            if status not in {'ok', 'abstained'}:
                raise ValueError(f'Prediction failed task validation: {status}')
            report.samples.append({'sample_id': case.id, 'status': status})
        except Exception as exc:
            report.errors.append(f'{original.id}: {type(exc).__name__}: {exc}')
        report.calls.extend({'sample_id': original.id, **call} for call in ctx.calls)
    report.ok = not report.errors
    return report


def create_method_template(destination, *, name='my_method'):
    """Create a standalone, runnable non-LLM starter; never overwrite a file."""
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    source = '''from easyattrib import Prediction


class MyMethod:
    # Demonstration policy only. Replace predict with your research algorithm.
    name = NAME
    version = "1"

    def __init__(self, offset=0):
        if type(offset) is not int or offset < 0:
            raise ValueError("offset must be a nonnegative integer")
        self.offset = offset

    def configuration(self):
        return {"offset": self.offset, "policy": "demonstration-event-selection"}

    def predict(self, case, ctx):
        events = [e for e in case.events if e.attributable]
        if self.offset >= len(events):
            return Prediction.abstain("No candidate at configured offset")
        event = events[self.offset]
        return Prediction(event.actor, event.id, "Demonstration selection; not an LLM attribution.")
'''.replace('NAME', repr(name))
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(source)
    return path


def _license_path(filename):
    source = Path(__file__).resolve().parents[2]/'licenses'/filename
    if source.exists():
        return source
    from importlib.metadata import distribution
    dist = distribution('easyattrib')
    for item in dist.files or []:
        if str(item).replace('\\', '/').endswith('/licenses/'+filename):
            return Path(dist.locate_file(item))
    raise FileNotFoundError(f'Installed distribution is missing {filename}')


def export_baseline(method, destination, *, name=None):
    """Export editable algorithm sources and prompts as an importable package."""
    from .methods import get_method
    from .experiment import implementation_identity
    method = get_method(method) if isinstance(method, str) else method
    from .methods import Random, AllAtOnce, StepByStep, BinarySearch, A2P
    known = (Random, AllAtOnce, StepByStep, BinarySearch, A2P)
    echo = type(method).__module__ == 'easyattrib_echo' and type(method).__name__ == 'Echo'
    if type(method) not in known and not echo:
        raise ValueError('Export supports shipped baselines; distribute custom methods from their own source')
    target = Path(destination)
    identity = implementation_identity(method)
    license_paths = [_license_path(n) for n in ('WhoWhen-MIT.txt', 'A2P-MIT.txt')]
    root = Path(inspect.getfile(type(method))).parent
    sources = sorted(root.glob('*.py')) if echo else [root/n for n in ('methods.py', 'a2p_prompt.py', 'whowhen_prompts.py')]
    target.mkdir(parents=True, exist_ok=False)
    for path in sources:
        text = path.read_text(encoding='utf-8-sig')
        if not echo:
            for module in ('schema', 'models', 'method_support'):
                text = text.replace('from .'+module+' import', 'from easyattrib.'+module+' import')
        dest = 'algorithm.py' if path.name in {'__init__.py', 'methods.py'} else path.name
        (target/dest).write_text(text, encoding='utf-8')
    for path in license_paths:
        shutil.copyfile(path, target/path.name)
    if echo:
        notice = root.parents[1]/'NOTICE.txt'
        if not notice.exists():
            notice = root.parents[1]/'NOTICE.md'  # Read historical standalone source layouts.
        if not notice.exists():
            from importlib.metadata import distribution, PackageNotFoundError
            notice = None
            for package in ('easyattrib', 'easyattrib-echo'):
                try:
                    dist = distribution(package)
                except PackageNotFoundError:
                    continue
                notice = next((Path(dist.locate_file(f)) for f in dist.files or []
                               if str(f).replace('\\', '/').endswith(('/NOTICE.txt','/NOTICE.md'))), None)
                if notice is not None:
                    break
        if notice is None or not notice.exists():
            raise FileNotFoundError('ECHO distribution is missing its attribution notice')
        shutil.copyfile(notice, target/'ECHO-NOTICE.txt')
    parameters = {k: v for k, v in asdict(method).items() if k not in {'prompts', 'origin', 'name', 'version'}}
    config = {'name': name or method.name+'-exported', 'version': method.version,
              **parameters, 'origin': identity}
    (target/'settings.json').write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding='utf-8')
    (target/'prompts.json').write_text(json.dumps(method.prompt_templates(), ensure_ascii=False, indent=2), encoding='utf-8')
    (target/'__init__.py').write_text('from pathlib import Path\nimport json\n'
        f'from .algorithm import {type(method).__name__}\n\n'
        'def Method(**overrides):\n'
        '    root = Path(__file__).parent\n'
        '    settings = json.loads((root/"settings.json").read_text(encoding="utf-8-sig"))\n'
        '    settings["prompts"] = json.loads((root/"prompts.json").read_text(encoding="utf-8-sig"))\n'
        '    settings.update(overrides)\n'
        f'    return {type(method).__name__}(**settings)\n', encoding='utf-8')
    (target/'requirements.txt').write_text('easyattrib>=0.1.1,<0.2\n', encoding='utf-8')
    (target/'README.md').write_text('# Editable method export\n\n'
        'Edit algorithm.py and its sibling modules for algorithm changes. Edit prompts.json for prompts; '
        'edit settings.json for parameters. Keep the origin and license notices.\n\n'
        'Install requirements.txt. Load with load_method("./this-directory:Method", base_dir=...). '
        'Run validate_method with your own scripted responses before real API experiments. '
        'This package depends on public EasyAttrib contracts, not on its Runner.\n', encoding='utf-8')
    return target
