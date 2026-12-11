"""One configuration contract for Python, example scripts and future front ends."""

import difflib
import json
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from .contracts import check_execution_options, check_method
from .datasets import load_traceelephant, load_tracertraj, load_whowhen
from .development import load_method
from .experiment import Experiment
from .methods import get_method
from .models import MockModel, OpenAICompatibleModel
from .results import Results
from .run_description import RunDescription
from .schema import Dataset, Method
from .task import SingleErrorTask
from .whowhen_pro import load_whowhen_pro


def read_config(path) -> dict[str, Any]:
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
    _check_placeholders(value)
    return value


def _check_placeholders(value, field=""):
    """Identify unfilled generated values without echoing credentials."""
    if isinstance(value, dict):
        for key, item in value.items():
            _check_placeholders(item, f"{field}.{key}".lstrip("."))
    elif isinstance(value, str) and value.startswith("[Enter ") and value.endswith("]"):
        raise ValueError(
            f"Fill in {field}; replace the placeholder and remove its brackets"
        )


@dataclass
class ConfiguredExperiment:
    """Compatibility wrapper; prefer Experiment.from_config(...).run()."""

    experiment: Experiment
    output: Path | None
    resume: bool = False
    retry_failed: bool = False
    replay_uncertain: bool = False

    def run(self) -> Results:
        """Execute the configured experiment with its selected recovery options."""
        return self.experiment.run(
            self.output,
            resume=self.resume,
            retry_failed=self.retry_failed,
            replay_uncertain=self.replay_uncertain,
        )


def configure_method(spec, *, base_dir) -> Method:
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
        unknown = sorted(set(config) - allowed)
        suggestions = [
            f"{item!r} -> {m[0]!r}"
            for item in unknown
            if (m := difflib.get_close_matches(item, allowed, n=1, cutoff=0.5))
        ]
        hint = f" (did you mean {', '.join(suggestions)}?)" if suggestions else ""
        raise ValueError(f"Unknown configuration fields: {unknown}{hint}")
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
    limit, ids = _check_dataset(source)
    automatic = "path" not in source and "entry" not in source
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
    task = configure_task(config)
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


def configure_task(config) -> SingleErrorTask:
    """Build the evaluation task from the task section of a configuration."""
    task_config = config.get("task", {})
    if not isinstance(task_config, dict):
        raise ValueError("task must be an object")
    if "profile" in task_config:
        raise ValueError(
            "task.profile has been removed; remove it from the configuration"
        )
    if set(task_config) - {"reveal_answer", "step_tolerance"}:
        raise ValueError("Unknown task configuration field")
    return SingleErrorTask(**task_config)


def configure_experiment(config, *, base_dir=None) -> ConfiguredExperiment:
    """Compatibility adapter for callers using the mutable job wrapper."""
    experiment = Experiment.from_config(config, base_dir=base_dir)
    return ConfiguredExperiment(
        experiment, experiment.output, **experiment._description.defaults
    )


def run_config(config, *, base_dir=None) -> Results:
    """Compatibility shortcut for Experiment.from_config(...).run()."""
    return Experiment.from_config(config, base_dir=base_dir).run()


_LOADERS = {
    "whowhen_pro": load_whowhen_pro,
    "whowhen": load_whowhen,
    "tracertraj": load_tracertraj,
    "traceelephant": load_traceelephant,
}
_DATASET_FIELDS = {
    "name",
    "entry",
    "path",
    "parameters",
    "limit",
    "sample_ids",
    "subset",
    "cache_dir",
}


def _check_dataset(source):
    """Validate a dataset section without reading data; return limit and IDs."""
    if not isinstance(source, dict) or ("name" not in source and "entry" not in source):
        raise ValueError(
            "dataset needs a name; path is optional for automatic preparation. "
            "User datasets use entry instead of name"
        )
    if "on_error" in source:
        raise ValueError(
            "dataset.on_error has been removed; dataset handling is automatic"
        )
    if set(source) - _DATASET_FIELDS:
        unknown = sorted(set(source) - _DATASET_FIELDS)
        suggestions = [
            f"{item!r} -> {m[0]!r}"
            for item in unknown
            if (m := difflib.get_close_matches(item, _DATASET_FIELDS, n=1, cutoff=0.5))
        ]
        hint = f" (did you mean {', '.join(suggestions)}?)" if suggestions else ""
        raise ValueError(f"Unknown dataset configuration field: {unknown}{hint}")
    if "entry" in source:
        if "name" in source:
            raise ValueError("dataset requires exactly one of name or entry")
        if "subset" in source or "cache_dir" in source:
            raise ValueError(
                "subset/cache_dir apply only to automatically prepared datasets"
            )
        if not isinstance(source.get("parameters", {}), dict):
            raise ValueError("dataset.parameters must be an object")
    else:
        if "parameters" in source:
            raise ValueError("dataset.parameters applies only to dataset.entry")
        if source["name"] not in _LOADERS:
            matches = difflib.get_close_matches(
                str(source["name"]), _LOADERS, n=1, cutoff=0.5
            )
            hint = f" (did you mean {matches[0]!r}?)" if matches else ""
            raise ValueError(f"Unknown dataset.name: {source['name']!r}{hint}")
        if "path" in source and ("subset" in source or "cache_dir" in source):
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
    return limit, ids


def prepare_from_config(config, *, base_dir=None) -> Dataset:
    """Prepare only the dataset section of an experiment configuration.

    Built-in automatic datasets are downloaded, verified and cached. Local
    paths and user dataset factories are loaded. No method or model is built,
    and no run directory is created or read.

    Args:
        config: Configuration file path, or a mapping with base_dir.
        base_dir: Base folder for relative paths in a mapping.

    Returns:
        The selected Dataset.
    """
    if isinstance(config, (str, Path)):
        if base_dir is not None:
            raise ValueError("base_dir is only used with a mapping")
        path = Path(config).resolve()
        base, config = path.parent, read_config(path)
    else:
        if base_dir is None:
            raise ValueError("Mapping configuration requires base_dir")
        base = Path(base_dir).resolve()
    if not isinstance(config, dict) or "dataset" not in config:
        raise ValueError("Missing configuration field: dataset")
    source = config["dataset"]
    limit, ids = _check_dataset(source)
    return _prepare_configured_dataset(source, None, base, limit, ids)


def _configure_model(config, method, base):
    """Construct a transport only after configuration validation."""
    model: Any = None
    from .methods import Random

    if type(method) is not Random or "model" in config:
        m = config.get("model")
        credential_file = None
        if isinstance(m, str):
            credential_file = str((base / m).resolve())
            m = read_config(credential_file)
        if not isinstance(m, dict):
            raise ValueError("A model configuration is required for this method")
        if "entry" in m:
            if set(m) - {"entry", "parameters"}:
                raise ValueError(
                    "model.entry accepts only parameters; remove backend and "
                    "provider settings"
                )
            from .development import load_model

            # Paths in a backbone file are relative to that file.
            root = Path(credential_file).parent if credential_file else base
            return load_model(m["entry"], parameters=m.get("parameters"), base_dir=root)
        backend = m.pop("backend", None)
        if backend == "mock":
            if m:
                raise ValueError("Mock does not accept provider settings")
            model = MockModel()
        elif backend == "openai-compatible":
            root = Path(credential_file).parent if credential_file else base
            m["env_file"] = str((root / m.get("env_file", ".env")).resolve())
            if credential_file:
                m["credential_file"] = credential_file
            if "YOUR_" in m.get("model", "") or "YOUR_" in m.get("base_url", ""):
                raise ValueError(
                    "Fill in your model ID and Base URL in the configuration"
                )
            model = OpenAICompatibleModel(**m)
        else:
            raise ValueError(
                "model.backend must be openai-compatible or explicit mock, "
                "or use model.entry for a user model"
            )
    return model


def _prepare_configured_dataset(source, output, base, limit, ids):
    """The only data preparation stage; callers validate options first."""
    loader = None
    if "entry" in source:
        from .development import load_dataset

        dataset = load_dataset(
            source["entry"],
            path=source.get("path"),
            parameters=source.get("parameters"),
            base_dir=base,
        )
        loader = cast(Any, dataset)._easyattrib_loader
    elif "path" not in source:
        from .data_preparation import prepare_dataset

        if output is not None and (output / "run.json").is_file():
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
        dataset = _LOADERS[source["name"]](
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
    if loader is not None:
        # The selection is recorded separately; the factory identity still applies.
        cast(Any, dataset)._easyattrib_loader = loader
    return dataset
