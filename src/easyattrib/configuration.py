"""One configuration contract for Python, example scripts and future front ends."""
from copy import deepcopy
from dataclasses import dataclass
import json
from pathlib import Path
from .datasets import load_whowhen, load_tracertraj, load_traceelephant
from .experiment import Experiment
from .methods import get_method
from .models import OpenAICompatibleModel, MockModel
from .task import SingleErrorTask
from .development import load_method


@dataclass
class ConfiguredExperiment:
    experiment: Experiment
    output: Path
    resume: bool = False
    retry_failed: bool = False
    replay_uncertain: bool = False

    def run(self):
        return self.experiment.run(self.output, resume=self.resume,
                                   retry_failed=self.retry_failed, replay_uncertain=self.replay_uncertain)


def configure_method(spec, *, base_dir):
    if isinstance(spec, str):
        return get_method(spec)
    if not isinstance(spec, dict):
        raise ValueError('method must be a built-in name or an object')
    allowed = {'name', 'entry', 'parameters', 'prompts', 'prompt_files', 'variant'}
    if set(spec)-allowed or ('name' in spec) == ('entry' in spec):
        raise ValueError('method requires exactly one of name or entry, with supported fields')
    parameters = spec.get('parameters', {})
    prompts, files = spec.get('prompts', {}), spec.get('prompt_files', {})
    if any(not isinstance(v, dict) for v in (parameters, prompts, files)):
        raise ValueError('parameters, prompts and prompt_files must be objects')
    if set(prompts) & set(files):
        raise ValueError('A prompt slot cannot have both inline text and a file')
    if set(parameters) & {'name', 'version', 'origin', 'prompts'}:
        raise ValueError('Use variant/prompts fields; method identity is not a parameter')
    prompts = dict(prompts)
    for slot, filename in files.items():
        if not isinstance(filename, str) or not filename:
            raise ValueError('prompt_files values must be nonempty paths')
        prompts[slot] = (Path(base_dir)/filename).read_text(encoding='utf-8-sig')
    if 'entry' in spec:
        method = load_method(spec['entry'], parameters=parameters, base_dir=base_dir)
        if prompts or 'variant' in spec:
            if not hasattr(method, 'with_overrides'):
                raise ValueError('Custom method must support with_overrides for prompt/variant overrides')
            method = method.with_overrides(name=spec.get('variant'), prompts=prompts)
    else:
        method = get_method(spec['name'])
        if parameters or prompts or 'variant' in spec:
            method = method.with_overrides(name=spec.get('variant'), prompts=prompts, **parameters)
    return method


def configure_experiment(config, *, base_dir=None):
    """JSON paths resolve relative to their file; mappings require base_dir.
    Model-based methods require an explicit transport, including for mock runs.
    """
    if isinstance(config, (str, Path)):
        path = Path(config).resolve()
        if base_dir is not None:
            raise ValueError("base_dir is only used with a mapping")
        base = path.parent
        config = json.loads(path.read_text(encoding="utf-8-sig"))
    else:
        if base_dir is None:
            raise ValueError("Mapping configuration requires base_dir")
        base = Path(base_dir).resolve()
    if not isinstance(config, dict):
        raise ValueError("Configuration must be an object")
    config = deepcopy(config)
    allowed = {"dataset", "method", "model", "task", "experiment", "output", "resume", "retry_failed", "replay_uncertain"}
    if set(config)-allowed:
        raise ValueError(f"Unknown configuration fields: {sorted(set(config)-allowed)}")
    for key in ("dataset", "method", "output"):
        if key not in config:
            raise ValueError(f"Missing configuration field: {key}")
    flags = {k: config.get(k, False) for k in ("resume", "retry_failed", "replay_uncertain")}
    if any(type(v) is not bool for v in flags.values()):
        raise ValueError("Resume options must be JSON booleans")
    source = config["dataset"]
    if not isinstance(source, dict) or not {"name", "path"} <= set(source):
        raise ValueError("dataset needs name and path")
    if set(source)-{"name", "path", "on_error", "limit", "sample_ids"}:
        raise ValueError("Unknown dataset configuration field")
    loaders = {"whowhen": load_whowhen, "tracertraj": load_tracertraj, "traceelephant": load_traceelephant}
    if source["name"] not in loaders:
        raise ValueError("Unknown dataset.name")
    limit, ids = source.get("limit"), source.get("sample_ids")
    if limit is not None and (type(limit) is not int or limit < 1):
        raise ValueError("dataset.limit must be a positive integer or null")
    if ids is not None and (not isinstance(ids, list) or not ids or any(not isinstance(i, str) for i in ids)):
        raise ValueError("dataset.sample_ids must be a nonempty list of strings")
    if limit is not None and ids is not None:
        raise ValueError("Use sample_ids or limit, not both")
    if not isinstance(config["output"], str) or not config["output"].strip():
        raise ValueError("output must be a nonempty path")
    method = configure_method(config['method'], base_dir=base)
    task = SingleErrorTask(**config.get("task", {}))
    if type(task.reveal_answer) is not bool:
        raise ValueError("task.reveal_answer must be a JSON boolean")
    model = None
    from .methods import Random
    if type(method) is not Random or 'model' in config:
        m = config.get("model")
        if not isinstance(m, dict):
            raise ValueError("A model configuration is required for this method")
        backend = m.pop("backend", None)
        if backend == "mock":
            if m:
                raise ValueError("Mock does not accept provider settings")
            model = MockModel()
        elif backend == "openai-compatible":
            if "YOUR_" in m.get("model", "") or "YOUR_" in m.get("base_url", ""):
                raise ValueError("Fill in your model ID and Base URL in the configuration")
            model = OpenAICompatibleModel(**m)
        else:
            raise ValueError("model.backend must be openai-compatible or explicit mock")
    dataset = loaders[source["name"]](base/source["path"], on_error=source.get("on_error", "raise"))
    if ids is not None:
        dataset = dataset.subset(ids)
    elif limit is not None:
        dataset = dataset.subset([c.id for c in dataset.cases[:limit]])
    experiment = Experiment(dataset, method, model, task=task, **config.get("experiment", {}))
    return ConfiguredExperiment(experiment, (base/config["output"]).resolve(), **flags)


def run_config(config, *, base_dir=None):
    return configure_experiment(config, base_dir=base_dir).run()
