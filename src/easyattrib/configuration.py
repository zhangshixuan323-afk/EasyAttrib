"""One configuration contract for Python, example scripts and future front ends."""

import json
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

from .contracts import check_execution_options, check_method
from .datasets import load_traceelephant, load_tracertraj, load_whowhen
from .development import load_method
from .experiment import Experiment
from .methods import get_method
from .models import MockModel, OpenAICompatibleModel
from .run_description import RunDescription
from .task import SingleErrorTask


def read_config(path):
    """Load a JSON or YAML experiment configuration from disk."""
    path = Path(path).resolve()
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() in {".yaml", ".yml"}:
        import yaml

        value = yaml.safe_load(text)
    else:
        value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError(f"Configuration must be an object: {path}")
    return value


@dataclass
class ConfiguredExperiment:
    """Compatibility wrapper; prefer Experiment.from_config(...).run()."""

    experiment: Experiment
    output: Path
    resume: bool = False
    retry_failed: bool = False
    replay_uncertain: bool = False

    def run(self):
        """Execute the configured experiment with its selected recovery options."""
        return self.experiment.run(
            self.output,
            resume=self.resume,
            retry_failed=self.retry_failed,
            replay_uncertain=self.replay_uncertain,
        )


def configure_method(spec, *, base_dir):
    """Construct a built-in or custom method relative to the configuration folder."""
    if isinstance(spec, str):
        return get_method(spec)
    if not isinstance(spec, dict):
        raise ValueError("method must be a built-in name or an object")
    allowed = {"name", "entry", "parameters", "prompts", "prompt_files", "variant"}
    if set(spec) - allowed or ("name" in spec) == ("entry" in spec):
        raise ValueError(
            "method requires exactly one of name or entry, with supported fields"
        )
    parameters = spec.get("parameters", {})
    prompts, files = spec.get("prompts", {}), spec.get("prompt_files", {})
    if any(not isinstance(v, dict) for v in (parameters, prompts, files)):
        raise ValueError("parameters, prompts and prompt_files must be objects")
    if set(prompts) & set(files):
        raise ValueError("A prompt slot cannot have both inline text and a file")
    if set(parameters) & {"name", "version", "origin", "prompts"}:
        raise ValueError(
            "Use variant/prompts fields; method identity is not a parameter"
        )
    prompts = dict(prompts)
    for slot, filename in files.items():
        if not isinstance(filename, str) or not filename:
            raise ValueError("prompt_files values must be nonempty paths")
        prompts[slot] = (Path(base_dir) / filename).read_text(encoding="utf-8-sig")
    if "entry" in spec:
        method = load_method(spec["entry"], parameters=parameters, base_dir=base_dir)
        if prompts or "variant" in spec:
            if not hasattr(method, "with_overrides"):
                raise ValueError(
                    "Custom method must support with_overrides for "
                    "prompt/variant overrides"
                )
            method = method.with_overrides(name=spec.get("variant"), prompts=prompts)
    else:
        method = get_method(spec["name"])
        if parameters or prompts or "variant" in spec:
            method = method.with_overrides(
                name=spec.get("variant"), prompts=prompts, **parameters
            )
    return method


def _experiment_from_config(config, *, base_dir=None):
    """JSON paths resolve relative to their file; mappings require base_dir.

    Model-based methods require an explicit transport, including for mock runs.
    """
    if isinstance(config, (str, Path)):
        path = Path(config).resolve()
        if base_dir is not None:
            raise ValueError("base_dir is only used with a mapping")
        base = path.parent
        config = read_config(path)
    else:
        if base_dir is None:
            raise ValueError("Mapping configuration requires base_dir")
        base = Path(base_dir).resolve()
    if not isinstance(config, dict):
        raise ValueError("Configuration must be an object")
    config = deepcopy(config)
    allowed = {
        "dataset",
        "method",
        "model",
        "task",
        "experiment",
        "output",
        "resume",
        "retry_failed",
        "replay_uncertain",
    }
    if set(config) - allowed:
        raise ValueError(
            f"Unknown configuration fields: {sorted(set(config) - allowed)}"
        )
    for key in ("dataset", "method", "output"):
        if key not in config:
            raise ValueError(f"Missing configuration field: {key}")
    flags = {
        k: config.get(k, False) for k in ("resume", "retry_failed", "replay_uncertain")
    }
    if any(
        type(flags[k]) is not bool for k in ("retry_failed", "replay_uncertain")
    ) or (type(flags["resume"]) is not bool and flags["resume"] != "auto"):
        raise ValueError('Resume options must be booleans; resume also accepts "auto"')
    execution = config.get("experiment", {})
    if not isinstance(execution, dict) or set(execution) - {
        "seed",
        "repeats",
        "retries",
    }:
        raise ValueError("experiment accepts only seed, repeats and retries")
    check_execution_options(**execution)
    source = config["dataset"]
    if not isinstance(source, dict) or "name" not in source:
        raise ValueError(
            "dataset needs a name; path is optional for automatic preparation"
        )
    if "on_error" in source:
        raise ValueError(
            "dataset.on_error has been removed; dataset handling is automatic"
        )
    if set(source) - {"name", "path", "limit", "sample_ids", "subset", "cache_dir"}:
        raise ValueError("Unknown dataset configuration field")
    loaders = {
        "whowhen": load_whowhen,
        "tracertraj": load_tracertraj,
        "traceelephant": load_traceelephant,
    }
    if source["name"] not in loaders:
        raise ValueError("Unknown dataset.name")
    automatic = "path" not in source
    if not automatic and ("subset" in source or "cache_dir" in source):
        raise ValueError(
            "subset/cache_dir apply only to automatically prepared datasets"
        )
    limit, ids = source.get("limit", "full"), source.get("sample_ids")
    if limit == "full":
        limit = None
    if limit is not None and (type(limit) is not int or limit < 1):
        raise ValueError('dataset.limit must be a positive integer or "full"')
    if ids is not None and (
        not isinstance(ids, list)
        or not ids
        or any(not isinstance(i, str) or not i for i in ids)
    ):
        raise ValueError("dataset.sample_ids must be a nonempty list of strings")
    if ids is not None and len(set(ids)) != len(ids):
        raise ValueError("dataset.sample_ids must be unique")
    if limit is not None and ids is not None:
        raise ValueError("Use sample_ids or limit, not both")
    if not isinstance(config["output"], str) or not config["output"].strip():
        raise ValueError("output must be a nonempty path")
    output = (base / config["output"]).resolve()
    # This check does not reject a saved run: run() may override configured resume
    # flags.
    # A pre-existing path without a run record cannot be used by any resume mode.
    if output.exists() and not (output.is_dir() and (output / "run.json").is_file()):
        raise FileExistsError("Output exists without run.json; use a new run directory")
    method = configure_method(config["method"], base_dir=base)
    check_method(method)
    task_config = config.get("task", {})
    if not isinstance(task_config, dict):
        raise ValueError("task must be an object")
    if "profile" in task_config:
        raise ValueError(
            "task.profile has been removed; remove it from the configuration"
        )
    if set(task_config) - {"reveal_answer", "step_tolerance"}:
        raise ValueError("Unknown task configuration field")
    task = SingleErrorTask(**task_config)
    model = _configure_model(config, method, base)
    output = (base / config["output"]).resolve()
    dataset = _prepare_configured_dataset(source, output, base, limit, ids)
    experiment = Experiment(
        dataset, method, model, task=task, **config.get("experiment", {})
    )
    description = RunDescription(
        dataset_request=source if automatic else None, defaults=flags
    )
    # Freeze external template contents so reopening needs neither the config nor prompt
    # files.
    if isinstance(config["method"], dict) and "entry" in config["method"]:
        saved = deepcopy(config["method"])
        if saved.get("prompt_files"):
            saved.setdefault("prompts", {}).update(
                {
                    slot: (base / filename).read_text(encoding="utf-8-sig")
                    for slot, filename in saved.pop("prompt_files").items()
                }
            )
        description.reconstruction = {
            "method": {"configured": saved, "base_dir": str(base)}
        }
    return description.bind(experiment, output)


def configure_experiment(config, *, base_dir=None):
    """Compatibility adapter for callers using the mutable job wrapper."""
    experiment = Experiment.from_config(config, base_dir=base_dir)
    return ConfiguredExperiment(
        experiment, experiment.output, **experiment._description.defaults
    )


def run_config(config, *, base_dir=None):
    """Compatibility shortcut for Experiment.from_config(...).run()."""
    return Experiment.from_config(config, base_dir=base_dir).run()


def _configure_model(config, method, base):
    """Construct a transport only after configuration validation."""
    model = None
    from .methods import Random

    if type(method) is not Random or "model" in config:
        m = config.get("model")
        credential_file = None
        if isinstance(m, str):
            credential_file = str((base / m).resolve())
            m = read_config(credential_file)
        if not isinstance(m, dict):
            raise ValueError("A model configuration is required for this method")
        backend = m.pop("backend", None)
        if backend == "mock":
            if m:
                raise ValueError("Mock does not accept provider settings")
            model = MockModel()
        elif backend == "openai-compatible":
            if credential_file:
                m["credential_file"] = credential_file
            if "YOUR_" in m.get("model", "") or "YOUR_" in m.get("base_url", ""):
                raise ValueError(
                    "Fill in your model ID and Base URL in the configuration"
                )
            model = OpenAICompatibleModel(**m)
        else:
            raise ValueError("model.backend must be openai-compatible or explicit mock")
    return model


def _prepare_configured_dataset(source, output, base, limit, ids):
    """The only data preparation stage; callers validate options first."""
    automatic = "path" not in source
    loaders = {
        "whowhen": load_whowhen,
        "tracertraj": load_tracertraj,
        "traceelephant": load_traceelephant,
    }
    if automatic:
        from .data_preparation import prepare_dataset

        if (output / "run.json").is_file():
            saved = json.loads((output / "run.json").read_text(encoding="utf-8"))
            if saved.get("dataset_request") != source:
                raise ValueError(
                    "Dataset selection changed; use a new output directory"
                )
            from .lifecycle import saved_dataset

            dataset = saved_dataset(output)
        else:
            cache = base / source["cache_dir"] if "cache_dir" in source else None
            dataset = prepare_dataset(
                source["name"],
                limit=limit,
                subset=source.get("subset"),
                cache_dir=cache,
            )
    else:
        if "subset" in source or "cache_dir" in source:
            raise ValueError(
                "subset/cache_dir apply only to automatically prepared datasets"
            )
        dataset = loaders[source["name"]](
            base / source["path"],
            on_error="exclude" if source["name"] == "traceelephant" else "raise",
        )
    if ids is not None:
        dataset = dataset.subset(ids)
    elif limit is not None:
        if limit > len(dataset.cases):
            raise ValueError(
                f"Requested {limit} samples; only {len(dataset.cases)} available"
            )
        dataset = dataset.subset([c.id for c in dataset.cases[:limit]])
    return dataset
