"""Trusted local component loading, export and offline contract validation."""

import importlib
import importlib.util
import inspect
import json
import random
import shutil
import sys
from contextlib import suppress
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .contracts import check_method, check_task
from .schema import Dataset, Method, Model, Prediction
from .storage import digest

_CREDENTIAL_WORDS = (
    "api_key",
    "apikey",
    "secret",
    "token",
    "password",
    "authorization",
)


def _import_entry(entry, base_dir, kind):
    """Import the module of a module_or_path:factory entry and return the factory.

    Executes trusted Python code. Relative paths require base_dir. No global
    registry is modified.
    """
    if not isinstance(entry, str) or ":" not in entry:
        raise ValueError(f"{kind} entry must be module_or_path:factory")
    location, attribute = entry.rsplit(":", 1)
    if not attribute.isidentifier():
        raise ValueError("Factory must be a Python identifier")
    is_path = (
        "/" in location
        or "\\" in location
        or location.endswith(".py")
        or location.startswith(".")
    )
    if is_path:
        path = Path(location)
        if not path.is_absolute():
            if base_dir is None:
                raise ValueError(f"Relative {kind.lower()} path requires base_dir")
            path = Path(base_dir) / path
        path = path.resolve()
        if path.is_dir():
            path = path / "__init__.py"
        if not path.is_file():
            raise ValueError(f"{kind} source does not exist: {path}")
        module_name = "_easyattrib_user_" + digest(str(path))[:20]
        for key in list(sys.modules):
            if key == module_name or key.startswith(module_name + "."):
                del sys.modules[key]
        package = path.name == "__init__.py"
        spec = importlib.util.spec_from_file_location(
            module_name,
            path,
            submodule_search_locations=[str(path.parent)] if package else None,
        )
        if spec is None:
            raise ValueError("Cannot load factory module")
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        try:
            exec(
                compile(path.read_text(encoding="utf-8-sig"), str(path), "exec"),
                module.__dict__,
            )
        except BaseException:
            sys.modules.pop(module_name, None)
            raise
    else:
        module = importlib.import_module(location)
    factory = getattr(module, attribute, None)
    if not callable(factory):
        raise ValueError(f"{kind} factory {attribute!r} is not callable in {location}")
    return factory


def _check_parameters(parameters, kind):
    if parameters is None:
        return {}
    if not isinstance(parameters, dict):
        raise ValueError(f"{kind} parameters must be an object")
    json.dumps(parameters, allow_nan=False)
    return dict(parameters)


def _remember(obj, recipe):
    # Slot-only objects remain usable; configured runs save the recipe separately.
    with suppress(AttributeError, TypeError):
        object.__setattr__(obj, "_easyattrib_loader", recipe)


def factory_sources(factory) -> dict[str, str]:
    """Hash the source files that define a factory, using the method rules.

    A factory inside a package hashes the package tree. A standalone module
    hashes itself and its statically imported local modules.

    Args:
        factory: A function or class defined in an importable source file.

    Returns:
        A mapping from relative source names to SHA256 checksums.
    """
    from .experiment import source_hashes

    try:
        source = Path(inspect.getfile(factory)).resolve()
    except (OSError, TypeError):
        raise ValueError("Define factories in importable source files") from None
    return source_hashes(source)


def load_method(entry, *, parameters=None, base_dir=None) -> Method:
    """Load module:factory, file.py:factory, or package-directory:factory.

    Executes trusted Python code. Relative paths require base_dir. Imported
    methods use only public contracts; no global method registry is modified.
    """
    factory = _import_entry(entry, base_dir, "Method")
    method = factory(**(parameters or {}))
    check_method(method)
    _remember(
        method,
        {
            "entry": entry,
            "parameters": parameters or {},
            "base_dir": str(Path(base_dir or ".").resolve()),
        },
    )
    return method


def load_dataset(entry, *, path=None, parameters=None, base_dir=None) -> Dataset:
    """Load a user dataset from module:factory or file.py:factory.

    The factory receives ``path=`` (when given) and the parameters as keyword
    arguments and must return a ``Dataset``. Relative entry and data paths use
    base_dir. The dataset records the factory, its arguments and the hashes of
    its source files, so a saved run can detect changed loader code.

    Args:
        entry: ``module_or_path:factory`` of trusted Python code.
        path: Optional data file or folder passed to the factory as ``path``.
        parameters: Keyword arguments for the factory. Values must be JSON data.
        base_dir: Base folder for relative entry and data paths.

    Returns:
        The Dataset returned by the factory.

    Raises:
        ValueError: The entry, parameters or returned value are invalid.
        FileNotFoundError: The data path does not exist.
    """
    from .schema import Dataset

    parameters = _check_parameters(parameters, "Dataset")
    if "path" in parameters:
        raise ValueError("Use dataset.path for the data location, not a parameter")
    resolved = None
    if path is not None:
        if not isinstance(path, (str, Path)) or not str(path).strip():
            raise ValueError("dataset.path must be a nonempty path")
        resolved = Path(path)
        if not resolved.is_absolute():
            if base_dir is None:
                raise ValueError("Relative dataset path requires base_dir")
            resolved = Path(base_dir) / resolved
        resolved = resolved.resolve()
        if not resolved.exists():
            raise FileNotFoundError(f"Dataset path does not exist: {resolved}")
    factory = _import_entry(entry, base_dir, "Dataset")
    arguments = dict(parameters)
    if resolved is not None:
        arguments["path"] = resolved
    dataset = factory(**arguments)
    if not isinstance(dataset, Dataset):
        raise ValueError("Dataset factory must return an easyattrib Dataset")
    _remember(
        dataset,
        {
            "entry": entry,
            "path": None if resolved is None else str(resolved),
            "parameters": parameters,
            "base_dir": str(Path(base_dir or ".").resolve()),
            "files": factory_sources(factory),
        },
    )
    return dataset


def load_model(entry, *, parameters=None, base_dir=None) -> Model:
    """Load a user model transport from module:factory or file.py:factory.

    The factory receives the parameters as keyword arguments. The model must
    provide ``configuration()``, ``redact(value)`` and ``complete(messages,
    **parameters)``. Read credentials inside the factory, for example from an
    environment variable. Parameter names that look like credentials are
    rejected, because parameters are saved in run records.

    Args:
        entry: ``module_or_path:factory`` of trusted Python code.
        parameters: Keyword arguments for the factory. Values must be JSON data.
        base_dir: Base folder for a relative entry path.

    Returns:
        The model object. Saved runs record how to rebuild it.

    Raises:
        ValueError: The entry, parameters or model interface are invalid.
    """
    from .contracts import check_model
    from .methods import Random

    parameters = _check_parameters(parameters, "Model")
    if any(word in key.lower() for key in parameters for word in _CREDENTIAL_WORDS):
        raise ValueError(
            "Model parameters are saved in run records; read credentials from "
            "the environment inside the factory"
        )
    factory = _import_entry(entry, base_dir, "Model")
    model = factory(**parameters)
    if model is None:
        raise ValueError("Model factory returned None")
    check_model(Random(), model)
    _remember(
        model,
        {
            "entry": entry,
            "parameters": parameters,
            "base_dir": str(Path(base_dir or ".").resolve()),
        },
    )
    return model


@dataclass
class ValidationReport:
    """Collect method validation checks and their diagnostic messages."""

    ok: bool
    errors: list = field(default_factory=list)
    samples: list = field(default_factory=list)
    calls: list = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        """Return the validation result as a JSON-compatible dictionary."""
        return asdict(self)


class _ValidationContext:
    def __init__(self, responses, seed, max_calls):
        self.responses = iter(responses)
        self.rng = random.Random(seed)
        self.calls = []
        self.max_calls = max_calls

    def chat(self, messages, **parameters) -> str:
        if len(self.calls) >= self.max_calls:
            raise ValueError("Offline validation call limit exceeded")
        if (
            not isinstance(messages, list)
            or not messages
            or any(
                not isinstance(m, dict)
                or m.get("role") not in {"system", "user", "assistant", "tool"}
                or not isinstance(m.get("content"), str)
                for m in messages
            )
        ):
            raise ValueError("chat expects nonempty text messages with valid roles")
        self.calls.append({"messages": messages, "parameters": parameters})
        try:
            response = next(self.responses)
        except StopIteration:
            raise ValueError(
                "Provide enough scripted responses for this method and sample"
            ) from None
        if not isinstance(response, str) or not response.strip():
            raise ValueError("Scripted responses must be nonempty strings")
        return response


def validate_method(
    method,
    cases=(),
    *,
    responses=None,
    task=None,
    seed=0,
    max_calls=1000,
    actor_aliases=None,
) -> ValidationReport:
    """Validate trusted code offline using caller-supplied responses.

    responses maps case IDs to response lists. This is not a sandbox or a quality
    evaluation. With no cases, only the static contract/configuration is checked.
    """
    report = ValidationReport(True)
    try:
        check_method(method)
        task = check_task(task)
        if type(max_calls) is not int or max_calls < 1:
            raise ValueError("max_calls must be positive")
    except Exception as exc:
        return ValidationReport(False, [f"{type(exc).__name__}: {exc}"])
    from .schema import Dataset

    if isinstance(cases, Dataset):
        actor_aliases = cases.actor_aliases
        cases = cases.cases
    for original in cases:
        ctx = _ValidationContext(
            (responses or {}).get(original.id, []), seed, max_calls
        )
        try:
            case = task.input(original)
            prediction = method.predict(case, ctx)
            if not isinstance(prediction, Prediction):
                raise ValueError("predict must return Prediction")
            status = task.validate(prediction, case, actor_aliases or {})
            if status not in {"ok", "abstained"}:
                raise ValueError(f"Prediction failed task validation: {status}")
            report.samples.append({"sample_id": case.id, "status": status})
        except Exception as exc:
            report.errors.append(f"{original.id}: {type(exc).__name__}: {exc}")
        report.calls.extend({"sample_id": original.id, **call} for call in ctx.calls)
    report.ok = not report.errors
    return report


def create_method_template(destination, *, name="my_method") -> Path:
    """Create a standalone, runnable non-LLM starter; never overwrite a file."""
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    source = (
        "from easyattrib import Prediction\n\n\nclass MyMethod:\n    # "
        "Demonstration policy only. Replace predict with your research "
        'algorithm.\n    name = NAME\n    version = "1"\n\n    def '
        "__init__(self, offset=0):\n        if type(offset) is not int or "
        'offset < 0:\n            raise ValueError("offset must be a '
        'nonnegative integer")\n        self.offset = offset\n\n    def '
        'configuration(self):\n        return {"offset": self.offset, '
        '"policy": "demonstration-event-selection"}\n\n    def '
        "predict(self, case, ctx):\n        events = [e for e in case.events "
        "if e.attributable]\n        if self.offset >= len(events):\n        "
        '    return Prediction.abstain("No candidate at configured '
        'offset")\n        event = events[self.offset]\n        return '
        'Prediction(event.actor, event.id, "Demonstration selection; not an '
        'LLM attribution.")\n'
    ).replace("NAME", repr(name))
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(source)
    return path


def _license_path(filename):
    source = Path(__file__).resolve().parents[2] / "licenses" / filename
    if source.exists():
        return source
    from importlib.metadata import distribution

    dist = distribution("easyattrib")
    for item in dist.files or []:
        if str(item).replace("\\", "/").endswith("/licenses/" + filename):
            return Path(str(dist.locate_file(item)))
    raise FileNotFoundError(f"Installed distribution is missing {filename}")


def export_baseline(method, destination, *, name=None) -> Path:
    """Export editable algorithm sources and prompts as an importable package."""
    from . import __version__
    from .experiment import implementation_identity
    from .methods import get_method

    method = get_method(method) if isinstance(method, str) else method
    from .methods import _builtin_name

    builtin = _builtin_name(method)
    package_method = builtin in {"echo", "falat", "correct"}
    if builtin is None:
        raise ValueError(
            "Export supports shipped baselines; distribute custom methods "
            "from their own source"
        )
    target = Path(destination)
    identity = implementation_identity(method)
    license_paths = [_license_path(n) for n in ("WhoWhen-MIT.txt", "A2P-MIT.txt")]
    root = Path(inspect.getfile(type(method))).parent
    sources = (
        sorted(root.glob("*.py"))
        if package_method
        else [root / n for n in ("methods.py", "a2p_prompt.py", "whowhen_prompts.py")]
    )
    target.mkdir(parents=True, exist_ok=False)
    for path in sources:
        text = path.read_text(encoding="utf-8-sig")
        if not package_method:
            for module in ("schema", "models", "method_support"):
                text = text.replace(
                    "from ." + module + " import",
                    "from easyattrib." + module + " import",
                )
        dest = (
            "algorithm.py" if path.name in {"__init__.py", "methods.py"} else path.name
        )
        (target / dest).write_text(text, encoding="utf-8")
    for path in license_paths:
        shutil.copyfile(path, target / path.name)
    if builtin == "correct":
        shutil.copyfile(root / "neighbors.json", target / "neighbors.json")
    elif package_method:
        notice = builtin.upper() + "-NOTICE.txt"
        shutil.copyfile(_license_path(notice), target / notice)
    parameters = {
        k: v
        for k, v in asdict(method).items()
        if k not in {"prompts", "origin", "name", "version"}
    }
    config = {
        "name": name or method.name + "-exported",
        "version": method.version,
        **parameters,
        "origin": identity,
    }
    (target / "settings.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (target / "prompts.json").write_text(
        json.dumps(method.prompt_templates(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (target / "__init__.py").write_text(
        "from pathlib import Path\nimport "
        "json\n"
        f"from .algorithm import {type(method).__name__}\n\n"
        "def Method(**overrides):\n"
        "    root = Path(__file__).parent\n"
        '    settings = json.loads((root/"sett'
        'ings.json").read_text(encod'
        'ing="utf-8-sig"))\n'
        '    settings["prompts"] = '
        'json.loads((root/"prompts.json").rea'
        'd_text(encoding="utf-8-sig"))\n'
        "    settings.update(overrides)\n"
        f"    return {type(method).__name__}(**settings)\n",
        encoding="utf-8",
    )
    (target / "requirements.txt").write_text(
        f"easyattrib=={__version__}\n", encoding="utf-8"
    )
    (target / "README.md").write_text(
        (
            "# Editable method export\n\nEdit algorithm.py and its sibling "
            "modules for algorithm changes. Edit prompts.json for prompts; edit "
            "settings.json for parameters. Keep the origin and license notices.\n"
            "\nInstall requirements.txt. Load with "
            'load_method("./this-directory:Method", base_dir=...). Run '
            "validate_method with your own scripted responses before real API "
            "experiments. This package depends on public EasyAttrib contracts, "
            "not on its Runner.\n"
        ),
        encoding="utf-8",
    )
    return target
