"""Command-line entry point. It parses arguments and calls the public API only.

The CLI owns argument parsing, configuration overrides, terminal output modes and
exit codes. Data preparation, execution, scoring, recovery and comparison remain
in the shared experiment kernel used by the Python API.
"""

from __future__ import annotations

import argparse
import io
import json
import platform
import re
import sys
import traceback
from collections.abc import Callable, Iterator, Sequence
from contextlib import ExitStack, contextmanager
from copy import deepcopy
from pathlib import Path
from typing import Any

from .cli_parser import UsageError, build_parser

SCHEMA = "easyattrib.cli/1"
EXIT_OK = 0
EXIT_RUNTIME = 1
EXIT_USAGE = 2
EXIT_ATTENTION = 3
EXIT_INTERRUPTED = 130
_RESERVED_KEYS = {"output", "resume", "retry_failed", "replay_uncertain"}
_KEY = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*(\.[A-Za-z_][A-Za-z0-9_-]*)*")
_HINTS = (
    (
        "Output exists; use resume=True",
        "This run directory already has records. Resume it with "
        "'easyattrib resume DIR' or 'easyattrib run -c CONFIG --resume auto', "
        "or choose a new --output.",
    ),
    (
        "Output exists without run.json",
        "Choose a new output directory. EasyAttrib does not write into a folder "
        "that holds no run record.",
    ),
    (
        "Configuration, code, dataset, or model changed",
        "Resume needs the original configuration, overrides, package version and "
        "method code. Use a new output directory for changed settings.",
    ),
    (
        "Dataset selection changed",
        "Resume needs the original dataset selection. Use a new output directory "
        "for a different selection.",
    ),
    (
        "Another process is writing this run",
        "Wait for the other process to finish. Check it with 'easyattrib status DIR'.",
    ),
    (
        "Custom transport requires",
        "This run uses a model object that only Python can supply. Resume it with "
        "Experiment.open(DIR).resume(model=your_model).",
    ),
    (
        "No method reconstruction recipe",
        "This run uses a method object that only Python can supply. Resume it with "
        "Experiment.open(DIR).resume(method=your_method).",
    ),
    (
        "Compare only identical protocols",
        "Compare runs with the same dataset, samples, task and model settings. "
        "Compare each group with a separate command.",
    ),
    (
        "Fill in your model ID",
        "Edit the backbone file, or create an offline example with "
        "'easyattrib init DIR --template demo'.",
    ),
    (
        "A model configuration is required",
        "Add a model section or backbone file. Use {backend: mock} for offline checks.",
    ),
    (
        "not /chat/completions",
        "Remove the trailing '/chat/completions' from base_url; EasyAttrib appends it "
        "automatically.",
    ),
    (
        "Model HTTP 401",
        "Check EASYATTRIB_API_KEY in your environment or .env, or api_key in "
        "backbone.yaml, then test with 'easyattrib doctor -c CONFIG --ping'.",
    ),
    (
        "Model HTTP 404",
        "Check your model ID and base_url (most providers expect a trailing /v1), "
        "then verify with 'easyattrib doctor -c CONFIG --ping'.",
    ),
)


class CommandFailed(Exception):
    """Carry a structured command failure that keeps optional result details."""

    def __init__(
        self,
        message: str,
        *,
        code: int,
        kind: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        """Store the message, exit code, error kind and machine-readable details."""
        super().__init__(message)
        self.code, self.kind, self.details = code, kind, details or {}


class Output:
    """Route human text and the single JSON document to the selected streams."""

    def __init__(self, *, json_mode: bool, quiet: bool) -> None:
        """Select the output mode for one command invocation."""
        self.json_mode, self.quiet = json_mode, quiet

    @contextmanager
    def human(self) -> Iterator[None]:
        """Route all package console output according to the selected mode."""
        from .presentation import use_console

        if self.json_mode or self.quiet:
            with use_console(stderr=True, quiet=self.quiet):
                yield
        else:
            yield

    def say(self, text: str = "") -> None:
        """Print human-readable text unless output is suppressed."""
        from . import presentation

        presentation.console.print(text, markup=False, highlight=False, soft_wrap=True)

    def document(self, command: str, code: int, payload: dict[str, Any]) -> None:
        """Write the single machine-readable result document to stdout."""
        if not self.json_mode:
            return
        body = {
            "schema": SCHEMA,
            "command": command,
            "ok": code == EXIT_OK,
            "exit_code": code,
            **payload,
        }
        sys.stdout.write(json.dumps(body, indent=2, default=str) + "\n")
        sys.stdout.flush()


def _error_console() -> Any:
    from rich.console import Console

    return Console(stderr=True, highlight=False)


def _hint(message: str) -> str | None:
    return next((hint for key, hint in _HINTS if key in message), None)


def _cwd_path(value: str) -> Path:
    return Path(value).expanduser().resolve()


def _require_new(path: Path, force: bool) -> None:
    if path.exists() and not force:
        raise FileExistsError(f"{path} exists; use --force to overwrite it")
    if path.exists() and not path.is_file():
        raise FileExistsError(f"{path} is not a file")


def _parse_override(text: str) -> tuple[list[str], Any]:
    import yaml

    if "=" not in text:
        raise UsageError(f"--set expects KEY=VALUE, got {text!r}")
    key, raw = text.split("=", 1)
    key = key.strip()
    if not _KEY.fullmatch(key):
        raise UsageError(f"Invalid --set key {key!r}; use dotted field names")
    parts = key.split(".")
    if parts[0] in _RESERVED_KEYS:
        raise UsageError(
            f"Use the dedicated option instead of --set {parts[0]} "
            "(--output, --resume, --retry-failed, --replay-uncertain)"
        )
    try:
        value = yaml.safe_load(raw) if raw.strip() else ""
    except yaml.YAMLError as exc:
        raise UsageError(f"Cannot parse the value of --set {key}: {exc}") from None
    return parts, value


def apply_overrides(config: dict[str, Any], overrides: Sequence[str]) -> dict[str, Any]:
    """Return a copy of a configuration with dotted KEY=VALUE overrides applied.

    Args:
        config: Configuration mapping read from a file.
        overrides: KEY=VALUE strings, applied in order.

    Returns:
        A new mapping. The input mapping is not modified.

    Raises:
        UsageError: A key is malformed, reserved or crosses a non-mapping value.
    """
    result = deepcopy(config)
    for text in overrides:
        parts, value = _parse_override(text)
        current = result
        for index, part in enumerate(parts[:-1]):
            child = current.setdefault(part, {})
            if not isinstance(child, dict):
                where = ".".join(parts[: index + 1])
                raise UsageError(
                    f"Cannot set {'.'.join(parts)}: {where} is not an object. "
                    "Replace it as a whole, or edit the file it refers to."
                )
            current = child
        current[parts[-1]] = value
    return result


def _experiment(args: argparse.Namespace) -> Any:
    """Load the experiment exactly as the Python API does, plus CLI overrides."""
    from .configuration import read_config
    from .experiment import Experiment

    if not args.config:
        raise UsageError("Provide a configuration with -c CONFIG")
    path = _cwd_path(args.config)
    if not path.is_file():
        raise FileNotFoundError(f"Configuration not found: {path}")
    if not args.overrides and args.output is None:
        return Experiment.from_config(path)
    config = apply_overrides(read_config(path), args.overrides)
    if args.output is not None:
        config["output"] = str(_cwd_path(args.output))
    return Experiment.from_config(config, base_dir=path.parent)


def _reports(directory: Path) -> set[Path]:
    return set((directory / "reports").glob("*.md"))


def _run_payload(output: Path, before: set[Path], result: Any) -> dict[str, Any]:
    from .experiment import Experiment

    state = Experiment.open(output).status(display=False)
    created = sorted(_reports(output) - before)
    return {
        "output": str(output),
        "status": state,
        "metrics": result.table(),
        "usage": result.usage(),
        "report": str(created[-1]) if created else None,
        "metrics_report": str(output / "report.md"),
    }


def _recovery_actions(output: str, status: dict[str, Any]) -> list[dict[str, Any]]:
    counts = status.get("status_counts") or {}
    model_failed = int(counts.get("model_failed", 0))
    uncertain = int(counts.get("uncertain", 0))
    unconfirmed = int(status.get("unconfirmed_requests", 0))
    pending = int(status.get("pending_samples", 0))
    completed_failures = {
        key: int(counts[key])
        for key in ("parse_failed", "invalid_prediction", "method_failed")
        if counts.get(key)
    }
    actions: list[dict[str, Any]] = []
    if pending > 0 and not (model_failed or uncertain or unconfirmed):
        actions.append(
            {
                "kind": "resume_pending",
                "makes_new_model_calls": True,
                "command": f'easyattrib resume "{output}"',
                "message": (
                    "Continue pending samples (makes new model calls for "
                    f'unstarted samples): easyattrib resume "{output}"'
                ),
            }
        )
    if model_failed > 0:
        actions.append(
            {
                "kind": "retry_model_failed",
                "makes_new_model_calls": True,
                "command": f'easyattrib resume "{output}" --retry-failed',
                "message": (
                    "Retry transport/model failures (makes new model calls for failed "
                    "requests; reuses completed responses): "
                    f'easyattrib resume "{output}" --retry-failed'
                ),
            }
        )
    if uncertain > 0 or unconfirmed > 0:
        actions.append(
            {
                "kind": "replay_uncertain",
                "makes_new_model_calls": True,
                "command": (
                    f'easyattrib resume "{output}" --retry-failed --replay-uncertain'
                ),
                "message": (
                    "Unconfirmed requests are not resent automatically. To resend them "
                    "(makes new model calls; may incur duplicate charges): "
                    f'easyattrib resume "{output}" --retry-failed --replay-uncertain'
                ),
            }
        )
    if completed_failures:
        summary = ", ".join(f"{k}={v}" for k, v in completed_failures.items())
        actions.append(
            {
                "kind": "completed_response_failure",
                "makes_new_model_calls": False,
                "command": f'easyattrib inspect "{output}" SAMPLE_ID --json',
                "message": (
                    f"Completed-response failures ({summary}) replay saved responses "
                    "deterministically; --retry-failed will NOT make new model calls "
                    "for them. Inspect raw replies with "
                    f"'easyattrib inspect \"{output}\" SAMPLE_ID --json', or start a "
                    "new run directory (--output) after adjusting prompt/model/seed "
                    "(makes new model calls)."
                ),
            }
        )
    return actions


def _finish_run(out: Output, command: str, payload: dict[str, Any]) -> int:
    state = payload["status"]["state"]
    code = EXIT_OK if state == "completed" else EXIT_ATTENTION
    output = payload["output"]
    out.say()
    out.say(f"Run directory: {output}")
    if code == EXIT_ATTENTION:
        actions = _recovery_actions(output, payload["status"])
        payload["recovery"] = actions
        out.say(
            f"Run state: {state}. Some samples failed or have unconfirmed requests."
        )
        out.say(f'Inspect: easyattrib report "{output}"')
        for action in actions:
            out.say(action["message"])
    else:
        out.say(f'Next: easyattrib report "{output}" --out report.html')
    out.document(command, code, payload)
    return code


def _interrupted(output: Path | None) -> CommandFailed:
    details: dict[str, Any] = {}
    message = "Interrupted by the user."
    if output is not None and (output / "run.json").is_file():
        from .lifecycle import status

        details = {"output": str(output), "status": status(output)}
        message += f' Saved progress is kept. Resume: easyattrib resume "{output}"'
        if details["status"]["unconfirmed_requests"]:
            message += " (add --replay-uncertain to resend unconfirmed requests)"
    elif output is not None:
        message += " No checkpoint was saved."
    return CommandFailed(
        message, code=EXIT_INTERRUPTED, kind="interrupted", details=details
    )


@contextmanager
def _interrupt_guard(output: Callable[[], Path | None]) -> Iterator[None]:
    """Translate both interruption paths into one structured failure."""
    try:
        yield
    except KeyboardInterrupt:
        raise _interrupted(output()) from None
    except SystemExit as exc:
        if exc.code == EXIT_INTERRUPTED:
            raise _interrupted(output()) from None
        raise


def cmd_version(args: argparse.Namespace, out: Output) -> int:
    """Show the installed package version."""
    from . import __version__

    out.say(f"easyattrib {__version__}")
    out.say(f"Python {platform.python_version()}")
    out.document(
        "version",
        EXIT_OK,
        {"version": __version__, "python": platform.python_version()},
    )
    return EXIT_OK


def cmd_init(args: argparse.Namespace, out: Output) -> int:
    """Create a baseline or offline demo project."""
    from .onboarding import create_cli_project
    from .user_api import (
        create_demo_project,
        create_extension_project,
    )

    target = _cwd_path(args.directory)
    if target.exists():
        raise FileExistsError(f"{target} already exists; choose a new folder")
    create, config = {
        "baseline": (create_cli_project, ""),
        "demo": (create_demo_project, "demo.yaml"),
        "extension": (create_extension_project, "extension.yaml"),
    }[args.template]
    root = create(target)
    for directory in ("runs", "reports"):
        (root / directory).mkdir(exist_ok=True)
    files = sorted(
        p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()
    )
    steps = [f'cd "{root}"']
    if args.template == "baseline":
        steps.append("Edit backbone.yaml: model ID, Base URL and API key variable.")
    if config:
        steps.append(f"easyattrib run -c {config}")
    else:
        steps.append(
            "easyattrib experiment new ww-all --dataset whowhen --method all_at_once"
        )
    out.say(f"Created {args.template} project: {root}")
    for name in files:
        out.say(f"  {name}")
    out.say("Next steps:")
    for step in steps:
        out.say(f"  {step}")
    out.document(
        "init",
        EXIT_OK,
        {
            "project": str(root),
            "template": args.template,
            "files": files,
            "config": str(root / config) if config else None,
            "next_steps": steps,
        },
    )
    return EXIT_OK


def cmd_options(args: argparse.Namespace, out: Output) -> int:
    """List configuration options through list_options."""
    from .options import list_options

    result = list_options(
        args.section, method=args.method, display=not (out.json_mode or out.quiet)
    )
    out.document(
        "options",
        EXIT_OK,
        {"section": args.section, "method": args.method, "options": result},
    )
    return EXIT_OK


def _execute(
    args: argparse.Namespace,
    out: Output,
    command: str,
    load: Callable[[], Any],
    start: Callable[[Any], Any],
) -> int:
    """Load an experiment, run it and translate its final state to an exit code."""
    holder: dict[str, Path | None] = {"output": None}
    with _interrupt_guard(lambda: holder["output"]):
        experiment = load()
        output: Path = experiment.output
        holder["output"] = output
        before = _reports(output)
        result = start(experiment)
    payload = _run_payload(output, before, result)
    payload["overrides"] = list(args.overrides)
    return _finish_run(out, command, payload)


def cmd_doctor(args: argparse.Namespace, out: Output) -> int:
    """Inspect environment, cache settings, configuration, credentials and endpoint."""
    import os
    import time

    from . import __version__
    from .configuration import (
        _check_dataset,
        _configure_model,
        configure_method,
        configure_task,
    )
    from .contracts import check_execution_options, check_method
    from .data_preparation import _default_cache_dir, _hf_endpoint
    from .models import OpenAICompatibleModel

    if args.overrides and args.config is None:
        raise UsageError("--set applies only with -c CONFIG")
    if args.ping and args.config is None:
        raise UsageError("--ping requires -c CONFIG")
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "ok": ok, "detail": detail})
        marker = "OK" if ok else "FAIL"
        out.say(f"[{marker}] {name}: {detail}")

    add(
        "version",
        True,
        f"easyattrib {__version__} · Python {platform.python_version()}",
    )
    cache_dir = _default_cache_dir()
    cache_env = (
        "set" if os.environ.get("EASYATTRIB_CACHE_DIR", "").strip() else "default"
    )
    add("cache", True, f"{cache_dir} (EASYATTRIB_CACHE_DIR={cache_env})")
    add(
        "huggingface",
        True,
        f"endpoint={_hf_endpoint()} · HF_TOKEN="
        f"{'set' if os.environ.get('HF_TOKEN', '').strip() else 'unset'}",
    )
    if args.config is not None:
        config_path = _cwd_path(args.config)
        try:
            config, base = _config_mapping(args)
            add("config", True, f"loaded {config_path}")
        except Exception as exc:
            add("config", False, str(exc))
            out.document("doctor", EXIT_ATTENTION, {"ok_all": False, "checks": checks})
            return EXIT_ATTENTION
        method = None
        model = None
        try:
            source = config.get("dataset")
            if source is None:
                raise ValueError("Missing configuration field: dataset")
            limit, ids = _check_dataset(source)
            selection = (
                f"{len(ids)} sample_ids"
                if ids is not None
                else ("full" if limit is None else f"limit={limit}")
            )
            label = source.get("name") or source.get("entry")
            if "path" in source:
                raw_path = source["path"]
                if not isinstance(raw_path, str) or not raw_path.strip():
                    raise ValueError("dataset.path must be a nonempty path string")
                data_path = (base / raw_path).resolve()
                if not data_path.exists():
                    raise FileNotFoundError(
                        f"Local dataset path not found: {data_path}"
                    )
                _check_local_dataset_shape(source.get("name"), data_path)
                scope = (
                    f"local path exists and shape checked ({data_path}); "
                    "full record validation runs during prepare/run"
                )
            elif "entry" in source:
                scope = (
                    "config syntax checked; custom dataset factory loads "
                    "during prepare/run"
                )
            else:
                scope = (
                    "config syntax checked; automatic preparation runs "
                    "during prepare/run"
                )
            add("dataset", True, f"{label} ({selection}; {scope})")
        except Exception as exc:
            add("dataset", False, str(exc))
        try:
            if "method" not in config:
                raise ValueError("Missing configuration field: method")
            method = configure_method(config["method"], base_dir=base)
            check_method(method)
            add("method", True, f"{method.name} ({method.version})")
        except Exception as exc:
            add("method", False, str(exc))
        try:
            configure_task(config)
            execution = config.get("experiment", {})
            if not isinstance(execution, dict):
                raise ValueError("experiment must be an object")
            check_execution_options(**execution)
            add("task_and_experiment", True, "valid")
        except Exception as exc:
            add("task_and_experiment", False, str(exc))
        if method is not None:
            try:
                model = _configure_model(config, method, base)
                if model is None:
                    add("model", True, "no model required for this method")
                elif isinstance(model, OpenAICompatibleModel):
                    has_key = bool(model.credential())
                    add(
                        "model",
                        True,
                        f"{model.model} @ {model.base_url} (timeout={model.timeout}s)",
                    )
                    add(
                        "credentials",
                        has_key,
                        (
                            f"{model.api_key_env} available"
                            if has_key
                            else (
                                f"{model.api_key_env} missing "
                                f"(checked env, {model.env_file}, backbone api_key)"
                            )
                        ),
                    )
                else:
                    cfg = model.configuration()
                    add(
                        "model",
                        True,
                        f"{cfg.get('transport', type(model).__name__)} "
                        f"({cfg.get('model', 'custom')})",
                    )
            except Exception as exc:
                add("model", False, str(exc))
        if args.ping:
            if model is None:
                add("ping", False, "model is not configured")
            elif isinstance(model, OpenAICompatibleModel) and not model.credential():
                add("ping", False, f"skipped: {model.api_key_env} is not available")
            else:
                started = time.monotonic()
                try:
                    probe = model.complete(
                        [{"role": "user", "content": "Reply with OK."}],
                        max_tokens=8,
                    )
                    elapsed = time.monotonic() - started
                    add(
                        "ping",
                        True,
                        f"reachable in {elapsed:.2f}s "
                        f"(model={probe.model or 'unknown'})",
                    )
                except Exception as exc:
                    add("ping", False, str(exc))
    ok_all = all(item["ok"] for item in checks)
    code = EXIT_OK if ok_all else EXIT_ATTENTION
    out.document("doctor", code, {"ok_all": ok_all, "checks": checks})
    return code


def cmd_run(args: argparse.Namespace, out: Output) -> int:
    """Run an experiment configuration through Experiment.from_config."""
    resume: bool | str | None = {
        None: None,
        "auto": "auto",
        "true": True,
        "false": False,
    }[args.resume]
    return _execute(
        args,
        out,
        "run",
        lambda: _experiment(args),
        lambda experiment: experiment.run(
            resume=resume,
            retry_failed=args.retry_failed,
            replay_uncertain=args.replay_uncertain,
            progress=not out.quiet,
            max_workers=args.workers,
            max_consecutive_errors=args.max_consecutive_errors,
        ),
    )


def cmd_resume(args: argparse.Namespace, out: Output) -> int:
    """Resume a saved run from its directory or from its original configuration."""
    from .experiment import Experiment

    if (args.run_dir is None) == (args.config is None):
        raise UsageError("Provide either RUN_DIR or -c CONFIG")
    if args.run_dir is not None and (args.overrides or args.output is not None):
        raise UsageError("--set and --output apply only with -c CONFIG")
    options = {
        "retry_failed": args.retry_failed,
        "replay_uncertain": args.replay_uncertain,
        "progress": not out.quiet,
        "max_workers": args.workers,
        "max_consecutive_errors": args.max_consecutive_errors,
    }
    if args.run_dir is not None:
        return _execute(
            args,
            out,
            "resume",
            lambda: Experiment.open(_cwd_path(args.run_dir)),
            lambda experiment: experiment.resume(**options),
        )
    return _execute(
        args,
        out,
        "resume",
        lambda: _experiment(args),
        lambda experiment: experiment.run(resume=True, **options),
    )


def cmd_status(args: argparse.Namespace, out: Output) -> int:
    """Show saved run states through the public status function."""
    from .configuration import read_config
    from .presentation import show_status
    from .user_api import status

    if args.path is not None and args.config is not None:
        raise UsageError("Provide either PATH or -c CONFIG")
    if args.config is not None:
        config_path = _cwd_path(args.config)
        config = read_config(config_path)
        if not isinstance(config.get("output"), str) or not config["output"].strip():
            raise ValueError("output must be a nonempty path")
        root = (config_path.parent / config["output"]).resolve()
        if not (root / "run.json").is_file():
            raise FileNotFoundError(f"No saved run at {root}")
    elif args.path is not None:
        root = _cwd_path(args.path)
        if not root.exists():
            raise FileNotFoundError(f"No run or run folder at {root}")
    else:
        root = _cwd_path("runs")
    states = status(root, display=False) if root.is_dir() else []
    if not states:
        out.say(f"No saved experiments in {root}.")
    for index, state in enumerate(states):
        if index:
            out.say()
        show_status(state)
    out.document("status", EXIT_OK, {"root": str(root), "runs": states})
    return EXIT_OK


def _run_dirs(paths: Sequence[str]) -> list[Path]:
    found: list[Path] = []
    for value in paths:
        path = _cwd_path(value)
        if (path / "run.json").is_file():
            found.append(path)
        elif path.is_dir():
            children = sorted(p.parent for p in path.glob("*/run.json"))
            if not children:
                raise FileNotFoundError(f"No saved runs in {path}")
            found.extend(children)
        else:
            raise FileNotFoundError(f"No run or run folder at {path}")
    if len(set(found)) != len(found):
        raise ValueError("A run is listed more than once")
    return found


def cmd_compare(args: argparse.Namespace, out: Output) -> int:
    """Compare runs with the strict protocol check of results.compare."""
    from .results import compare

    runs = _run_dirs(args.paths)
    target = None
    if args.out:
        target = _cwd_path(args.out)
        if target.suffix.lower() not in {".md", ".csv", ".tex"}:
            raise ValueError("Comparison output must end in .md, .csv or .tex")
        _require_new(target, args.force)
    rows = compare(runs, target)
    _show_rows(rows)
    if target is not None:
        out.say(f"Saved: {target}")
    out.document(
        "compare",
        EXIT_OK,
        {
            "runs": [str(p) for p in runs],
            "out": None if target is None else str(target),
            "rows": rows,
        },
    )
    return EXIT_OK


def _show_rows(rows: list[dict[str, Any]]) -> None:
    from rich.table import Table

    from . import presentation

    table = Table(show_lines=False)
    columns: tuple[tuple[str, str, Callable[[Any], str]], ...] = (
        ("dataset", "Dataset", str),
        ("method", "Method", str),
        ("repeat", "Repeat", lambda v: str(v + 1)),
        ("n", "N", str),
        ("agent_accuracy", "Agent", "{:.2%}".format),
        ("step_accuracy", "Step", "{:.2%}".format),
        ("joint_accuracy", "Joint", "{:.2%}".format),
        ("valid_prediction_rate", "Valid", "{:.2%}".format),
    )
    for _, label, _ in columns:
        table.add_column(label)
    for row in rows:
        table.add_row(*(render(row[key]) for key, _, render in columns))
    presentation.console.print(table)


def cmd_report(args: argparse.Namespace, out: Output) -> int:
    """Export one run report through the Results API."""
    from .results import Results

    directory = _cwd_path(args.run_dir)
    if not (directory / "run.json").is_file():
        raise FileNotFoundError(f"No saved run at {directory}")
    results = Results(directory)
    html_options = args.errors_only or args.limit is not None or args.no_calls
    if args.out is None:
        if html_options:
            raise UsageError(
                "--errors-only, --limit and --no-calls require --out FILE.html"
            )
        kind, target = "attempt", results.save_attempt_report()
    else:
        target = _cwd_path(args.out)
        suffix = target.suffix.lower()
        if suffix not in {".md", ".csv", ".tex", ".html"}:
            raise ValueError("Report output must end in .md, .csv, .tex or .html")
        if html_options and suffix != ".html":
            raise UsageError(
                "--errors-only, --limit and --no-calls apply only to .html reports"
            )
        _require_new(target, args.force)
        if suffix == ".html":
            kind, target = (
                "html",
                results.save_html(
                    target,
                    errors_only=args.errors_only,
                    limit=args.limit,
                    include_calls=not args.no_calls,
                ),
            )
        else:
            kind = "metrics"
            results.save_report(target)
    rows = results.table()
    _show_rows(rows)
    out.say(f"Report: {target}")
    out.document(
        "report",
        EXIT_OK,
        {"run": str(directory), "kind": kind, "report": str(target), "metrics": rows},
    )
    return EXIT_OK


def _config_mapping(args: argparse.Namespace) -> tuple[dict[str, Any], Path]:
    """Read -c CONFIG with --set overrides; return the mapping and its folder."""
    from .configuration import read_config

    path = _cwd_path(args.config)
    if not path.is_file():
        raise FileNotFoundError(f"Configuration not found: {path}")
    return apply_overrides(read_config(path), args.overrides), path.parent


def _parameters(values: Sequence[str]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for text in values:
        parts, value = _parse_override(text)
        if len(parts) != 1:
            raise UsageError(f"--param expects a plain KEY=VALUE, got {text!r}")
        result[parts[0]] = value
    return result


def _method_from_args(args: argparse.Namespace) -> Any:
    """Build the method from exactly one of --method, --entry or -c."""
    from .configuration import configure_method
    from .development import load_method
    from .methods import get_method

    entry = getattr(args, "entry", None)
    chosen = [v is not None for v in (args.method_name, entry, args.config)]
    if sum(chosen) != 1:
        raise UsageError("Select exactly one of --method, --entry or -c CONFIG")
    if getattr(args, "parameters", []) and entry is None:
        raise UsageError("--param applies only with --entry")
    if args.overrides and args.config is None:
        raise UsageError("--set applies only with -c CONFIG")
    if args.method_name is not None:
        return get_method(args.method_name)
    if entry is not None:
        return load_method(
            entry, parameters=_parameters(args.parameters), base_dir=Path.cwd()
        )
    config, base = _config_mapping(args)
    if "method" not in config:
        raise ValueError("Missing configuration field: method")
    return configure_method(config["method"], base_dir=base)


def _dataset_payload(dataset: Any) -> dict[str, Any]:
    provenance = dataset.provenance
    return {
        "dataset": dataset.name,
        "dataset_version": dataset.version,
        "samples": len(dataset.cases),
        "sample_ids": [c.id for c in dataset.cases],
        "excluded": len(provenance.get("excluded", [])),
        "preparation": provenance.get("preparation"),
        "factory": getattr(dataset, "_easyattrib_loader", None),
    }


def cmd_prepare(args: argparse.Namespace, out: Output) -> int:
    """Prepare a dataset through prepare_dataset or the configuration loader."""
    if (args.name is None) == (args.config is None):
        raise UsageError("Provide a dataset NAME or -c CONFIG")
    with _interrupt_guard(lambda: None):
        if args.config is not None:
            from .configuration import prepare_from_config

            if args.limit is not None or args.subset or args.cache_dir:
                raise UsageError(
                    "With -c, set the selection in the configuration or with --set"
                )
            config, base = _config_mapping(args)
            dataset = prepare_from_config(config, base_dir=base)
            cache = None
        else:
            from .data_preparation import prepare_dataset

            if args.overrides:
                raise UsageError("--set applies only with -c CONFIG")
            cache = None if args.cache_dir is None else _cwd_path(args.cache_dir)
            dataset = prepare_dataset(
                args.name,
                limit="full" if args.limit is None else args.limit,
                subset=args.subset,
                cache_dir=cache,
                progress=not out.quiet,
            )
    payload = _dataset_payload(dataset)
    payload["cache_dir"] = None if cache is None else str(cache)
    out.say(f"Prepared {payload['samples']} samples of {payload['dataset']}.")
    if payload["excluded"]:
        out.say(f"Excluded records: {payload['excluded']} (see provenance).")
    out.say("No model was called and no run directory was written.")
    out.document("prepare", EXIT_OK, payload)
    return EXIT_OK


def cmd_rescore(args: argparse.Namespace, out: Output) -> int:
    """Recompute metrics for saved runs through Results.rescore."""
    from .results import Results

    runs = []
    rows: list[dict[str, Any]] = []
    for directory in _run_dirs(args.paths):
        result = Results(directory)
        metrics = result.rescore()
        table = result.table()
        rows.extend(table)
        runs.append({"run": str(directory), "metrics": metrics, "rows": table})
        out.say(f"Metrics recomputed: {directory / 'metrics.json'}")
    _show_rows(rows)
    out.document("metrics recompute", EXIT_OK, {"runs": runs})
    return EXIT_OK


def cmd_usage(args: argparse.Namespace, out: Output) -> int:
    """Show recorded model usage through Results.usage."""
    from .results import Results

    runs = []
    for index, directory in enumerate(_run_dirs(args.paths)):
        usage = Results(directory).usage()
        runs.append({"run": str(directory), "usage": usage})
        if index:
            out.say()
        out.say(f"Run: {directory}")
        for key, value in usage.items():
            out.say(f"  {key}: {'unknown' if value is None else value}")
    out.document("usage", EXIT_OK, {"runs": runs})
    return EXIT_OK


def _clip(text: str, limit: int = 160) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


def cmd_inspect(args: argparse.Namespace, out: Output) -> int:
    """Show one saved sample through Results.inspect."""
    from .results import Results

    directory = _cwd_path(args.run_dir)
    if not (directory / "run.json").is_file():
        raise FileNotFoundError(f"No saved run at {directory}")
    try:
        record = Results(directory).inspect(args.sample_id, args.repeat)
    except KeyError:
        raise LookupError(
            f"No sample {args.sample_id!r} with repeat {args.repeat} in {directory}"
        ) from None
    row = record["prediction"]
    prediction = row.get("prediction") or {}
    gold = record["gold"]
    out.say(f"Sample: {args.sample_id} (repeat {args.repeat})")
    out.say(f"Status: {row['status']}; correct: {'yes' if record['correct'] else 'no'}")
    out.say(f"Gold: {gold['actor']} / {gold['event_id']}")
    out.say(
        f"Prediction: {prediction.get('actor')} / {prediction.get('event_id')}"
        if prediction
        else f"Prediction: none ({row.get('error') or row['status']})"
    )
    out.say("Events (G = gold, P = predicted):")
    for event in record["case"]["events"]:
        marks = ("G" if event["id"] == gold["event_id"] else " ") + (
            "P" if event["id"] == prediction.get("event_id") else " "
        )
        out.say(f"  {marks} {event['id']} {event['actor']}: {_clip(event['text'])}")
    out.say(
        f"Model calls: {len(record['calls'])}. Use --json for prompts and raw "
        "responses."
    )
    out.document(
        "inspect",
        EXIT_OK,
        {"run": str(directory), "repeat": args.repeat, "record": record},
    )
    return EXIT_OK


def cmd_summarize(args: argparse.Namespace, out: Output) -> int:
    """Summarize runs with explicitly declared variables through summarize."""
    from rich.table import Table

    from . import presentation
    from .analysis import summarize

    runs = _run_dirs(args.paths)
    target = None
    if args.out:
        target = _cwd_path(args.out)
        if target.suffix.lower() not in {".md", ".csv", ".tex"}:
            raise ValueError("Summary output must end in .md, .csv or .tex")
        _require_new(target, args.force)
    rows = summarize(runs, varying=args.vary, output=target)
    table = Table()
    conditions = [v for v in args.vary if v not in {"seed", "repeats"}]
    metrics = ("agent_accuracy", "step_accuracy", "joint_accuracy")
    for label in (*conditions, "Repeats", "N", "Agent", "Step", "Joint", "Failed"):
        table.add_column(label)
    for row in rows:
        table.add_row(
            *(_clip(json.dumps(row[v], default=str), 48) for v in conditions),
            str(row["repeat_count"]),
            str(row["n_per_repeat"]),
            *(f"{row[m + '_mean']:.2%}" for m in metrics),
            str(row["failed"]),
        )
    presentation.console.print(table)
    out.say("Means over repeats; standard deviations are in --json or --out.")
    if target is not None:
        out.say(f"Saved: {target}")
    out.document(
        "summarize",
        EXIT_OK,
        {
            "runs": [str(p) for p in runs],
            "varying": list(args.vary),
            "out": None if target is None else str(target),
            "rows": rows,
        },
    )
    return EXIT_OK


def cmd_diff(args: argparse.Namespace, out: Output) -> int:
    """Write an HTML difference report through Results.save_html(other=...)."""
    from .results import Results

    if not args.out:
        raise UsageError("Provide --out FILE.html")
    current, baseline = _cwd_path(args.current), _cwd_path(args.baseline)
    for directory in (current, baseline):
        if not (directory / "run.json").is_file():
            raise FileNotFoundError(f"No saved run at {directory}")
    if current == baseline:
        raise ValueError("CURRENT and BASELINE must be different runs")
    target = _cwd_path(args.out)
    if target.suffix.lower() != ".html":
        raise ValueError("Difference report must end in .html")
    _require_new(target, args.force)
    path = Results(current).save_html(
        target,
        other=Results(baseline),
        errors_only=args.errors_only,
        limit=args.limit,
        include_calls=not args.no_calls,
    )
    out.say(f"Difference report: {path}")
    out.document(
        "diff",
        EXIT_OK,
        {"current": str(current), "baseline": str(baseline), "report": str(path)},
    )
    return EXIT_OK


def cmd_method_template(args: argparse.Namespace, out: Output) -> int:
    """Create a method file through create_method_template."""
    from .development import create_method_template

    path = create_method_template(_cwd_path(args.file), name=args.name)
    entry = f"./{Path(args.file).as_posix().removeprefix('./')}:MyMethod"
    steps = [
        f"easyattrib method validate --entry {entry}",
        f"Use method: {{entry: {entry}}} in an experiment configuration.",
    ]
    out.say(f"Created method template: {path}")
    for step in steps:
        out.say(f"  {step}")
    out.document(
        "method template",
        EXIT_OK,
        {"file": str(path), "entry": entry, "next_steps": steps},
    )
    return EXIT_OK


def cmd_method_export(args: argparse.Namespace, out: Output) -> int:
    """Export a built-in method through export_baseline."""
    from .development import export_baseline

    method = _method_from_args(args)
    target = _cwd_path(args.directory)
    if target.exists():
        raise FileExistsError(f"{target} already exists; choose a new folder")
    path = export_baseline(method, target, name=args.name)
    entry = f"./{Path(args.directory).as_posix().removeprefix('./')}:Method"
    out.say(f"Exported {method.name} to {path}")
    out.say(f"  Validate: easyattrib method validate --entry {entry}")
    out.document(
        "method export",
        EXIT_OK,
        {
            "directory": str(path),
            "method": method.name,
            "entry": entry,
            "files": sorted(p.name for p in path.iterdir()),
        },
    )
    return EXIT_OK


def cmd_method_prompts(args: argparse.Namespace, out: Output) -> int:
    """Export effective prompt slots through export_prompts."""
    from .user_api import export_prompts

    method = _method_from_args(args)
    if not callable(getattr(method, "prompt_templates", None)):
        raise ValueError(f"Method {method.name} has no editable prompt slots")
    files = export_prompts(method, _cwd_path(args.directory))
    out.say(f"Exported {len(files)} prompt slots of {method.name}:")
    for slot, path in files.items():
        out.say(f"  {slot}: {path}")
    out.say("Use them with method.prompt_files in an experiment configuration.")
    out.document(
        "method prompts", EXIT_OK, {"method": method.name, "prompt_files": files}
    )
    return EXIT_OK


def _responses(path: Path) -> dict[str, list[str]]:
    from .configuration import read_config

    if not path.is_file():
        raise FileNotFoundError(f"Responses file not found: {path}")
    value = read_config(path)
    if any(
        not isinstance(k, str)
        or not isinstance(v, list)
        or any(not isinstance(item, str) for item in v)
        for k, v in value.items()
    ):
        raise ValueError("Responses must map sample IDs to lists of strings")
    return value


def cmd_method_validate(args: argparse.Namespace, out: Output) -> int:
    """Validate a method offline through validate_method."""
    from .development import validate_method

    if args.mode == "static":
        if args.responses is not None:
            raise UsageError("--responses applies only with --mode samples")
        method = _method_from_args(args)
        report = validate_method(method, seed=args.seed, max_calls=args.max_calls)
        samples = 0
    else:
        from .configuration import configure_task, prepare_from_config

        if args.config is None or args.method_name or args.entry:
            raise UsageError(
                "--mode samples takes the method and data from -c CONFIG; "
                "use --set method=... to change the method"
            )
        method = _method_from_args(args)
        config, base = _config_mapping(args)
        responses = {}
        if args.responses is not None:
            responses = _responses(_cwd_path(args.responses))
        with _interrupt_guard(lambda: None):
            dataset = prepare_from_config(config, base_dir=base)
        unknown = sorted(set(responses) - {c.id for c in dataset.cases})
        if unknown:
            raise ValueError(f"Responses name samples not in the dataset: {unknown}")
        report = validate_method(
            method,
            dataset,
            responses=responses,
            task=configure_task(config),
            seed=args.seed,
            max_calls=args.max_calls,
        )
        samples = len(dataset.cases)
    code = EXIT_OK if report.ok else EXIT_ATTENTION
    out.say(f"Method: {method.name} {method.version}")
    for sample in report.samples:
        out.say(f"  {sample['sample_id']}: {sample['status']}")
    for error in report.errors:
        out.say(f"  Error: {error}")
    if args.mode == "samples":
        out.say(f"Model calls answered by scripted responses: {len(report.calls)}")
    out.say("Method validation: passed." if report.ok else "Method validation: failed.")
    out.document(
        "method validate",
        code,
        {
            "mode": args.mode,
            "method": {"name": method.name, "version": method.version},
            "samples_checked": samples,
            "report": report.as_dict(),
        },
    )
    return code


def cmd_experiment_new(args: argparse.Namespace, out: Output) -> int:
    """Generate one independent experiment configuration."""
    from .onboarding import create_experiment

    path = create_experiment(
        Path.cwd(),
        args.name,
        dataset=args.dataset,
        method=args.method,
        subset=args.subset,
        limit=args.limit,
    )
    out.say(f"Created experiment: {path}")
    if not args.dataset or not args.method:
        out.say(
            "Replace [Enter ...] values, removing the brackets and keeping the quotes."
        )
    out.say(f"Run: easyattrib run -c {path.name}")
    out.document("experiment new", EXIT_OK, {"config": str(path)})
    return EXIT_OK


def cmd_metrics_show(args: argparse.Namespace, out: Output) -> int:
    """Read persisted metrics without recomputing them."""
    runs = []
    for directory in _run_dirs(args.paths):
        metrics = json.loads((directory / "metrics.json").read_text(encoding="utf-8"))
        runs.append({"run": str(directory), "metrics": metrics})
        out.say(f"Metrics: {directory}")
        out.say(json.dumps(metrics, indent=2))
    out.document("metrics show", EXIT_OK, {"runs": runs})
    return EXIT_OK


COMMANDS: dict[str, Callable[[argparse.Namespace, Output], int]] = {
    "version": cmd_version,
    "doctor": cmd_doctor,
    "init": cmd_init,
    "options": cmd_options,
    "run": cmd_run,
    "status": cmd_status,
    "resume": cmd_resume,
    "compare": cmd_compare,
    "report": cmd_report,
    "prepare": cmd_prepare,
    "metrics recompute": cmd_rescore,
    "metrics show": cmd_metrics_show,
    "experiment new": cmd_experiment_new,
    "usage": cmd_usage,
    "inspect": cmd_inspect,
    "summarize": cmd_summarize,
    "diff": cmd_diff,
    "method template": cmd_method_template,
    "method export": cmd_method_export,
    "method prompts": cmd_method_prompts,
    "method validate": cmd_method_validate,
}


def _category(exc: BaseException) -> tuple[int, str]:
    import yaml

    usage = (
        UsageError,
        ValueError,
        LookupError,
        FileExistsError,
        FileNotFoundError,
        NotADirectoryError,
        IsADirectoryError,
        ImportError,
        yaml.YAMLError,
    )
    if isinstance(exc, usage):
        return EXIT_USAGE, "usage" if isinstance(exc, UsageError) else "input"
    return EXIT_RUNTIME, "runtime"


def _check_local_dataset_shape(name: str | None, data_path: Path) -> None:
    """Check that a local built-in dataset path matches expected shapes."""
    if name is None:
        return
    if name == "whowhen_pro":
        if data_path.is_dir():
            if not (
                (data_path / "data/text.jsonl").is_file()
                or (data_path / "text.jsonl").is_file()
            ):
                raise ValueError(
                    "Who&When Pro directory lacks text.jsonl or data/text.jsonl: "
                    f"{data_path}"
                )
        elif data_path.suffix.lower() not in {".jsonl", ".json"}:
            raise ValueError(
                "Who&When Pro expects a .jsonl/.json file or directory, "
                f"got {data_path.name}"
            )
        return
    if name == "traceelephant":
        if data_path.is_dir():
            if not any(data_path.rglob("trace_metadata.json")):
                raise ValueError(
                    "TraceElephant directory contains no trace_metadata.json files: "
                    f"{data_path}"
                )
        elif data_path.suffix.lower() != ".zip":
            raise ValueError(
                "TraceElephant expects a .zip archive or extracted directory, "
                f"got {data_path.name}"
            )
        return
    if name in {"whowhen", "tracertraj"}:
        if data_path.is_file():
            if data_path.suffix.lower() not in {".json", ".jsonl", ".parquet", ".zip"}:
                raise ValueError(
                    f"{name} expects a .json, .jsonl, .parquet or .zip file, "
                    f"got {data_path.name}"
                )
        elif data_path.is_dir():
            files = [
                p
                for p in data_path.rglob("*")
                if p.suffix.lower() in {".json", ".jsonl", ".parquet"}
            ]
            if not files:
                raise ValueError(
                    f"{name} directory contains no .json, .jsonl or .parquet files: "
                    f"{data_path}"
                )
            if name == "tracertraj":
                from .datasets import _select_tracertraj_dir_files

                _select_tracertraj_dir_files(data_path, files)


def _format_anomaly(item: dict[str, Any]) -> str:
    where = item.get("source") or ""
    if item.get("line") is not None:
        where = f"{where}:{item['line']}" if where else f"line {item['line']}"
    ident = item.get("id") or ""
    loc = f"{where} ({ident})" if where and ident else (where or ident or "record")
    return f"{loc}: {item.get('error', 'invalid record')}"


def _report_error(
    out: Output,
    command: str,
    exc: BaseException,
    code: int,
    kind: str,
    *,
    show_traceback: bool,
    details: dict[str, Any] | None = None,
) -> int:
    from .datasets import DatasetLoadError

    message = str(exc) or type(exc).__name__
    hint = _hint(message)
    extra_details = dict(details or {})
    anomaly_lines: list[str] = []
    if isinstance(exc, DatasetLoadError):
        anomalies = exc.anomalies
        shown = anomalies[:5]
        anomaly_lines = [_format_anomaly(item) for item in shown]
        extra_details["total_anomalies"] = len(anomalies)
        extra_details["anomalies"] = anomalies[:20]
        has_parquet = any(
            str(item.get("source", "")).lower().endswith(".parquet")
            for item in anomalies
        )
        if exc.dataset_name == "whowhen" and has_parquet:
            hint = (
                "CLI configurations do not accept dataset.on_error. For Who&When, "
                "use the pinned JSON release (automatic preparation or the Who&When "
                "JSON directory); Parquet mirrors may contain inconsistent labels "
                "that require cleaning or Python load_whowhen(..., on_error='exclude')."
            )
        else:
            hint = (
                "CLI configurations do not accept dataset.on_error. Fix or remove "
                "the invalid records, use the supported release format, or inspect "
                "them in Python with on_error='exclude'."
            )
    errors = _error_console()
    if show_traceback and not isinstance(exc, (UsageError, CommandFailed)):
        errors.print(
            "".join(traceback.format_exception(exc)),
            markup=False,
            highlight=False,
            soft_wrap=True,
        )
    label = "Interrupted" if kind == "interrupted" else "Error"
    errors.print(
        f"{label}: {message}" if label == "Error" else message,
        markup=False,
        highlight=False,
        soft_wrap=True,
    )
    if anomaly_lines:
        total = extra_details["total_anomalies"]
        errors.print(
            f"First invalid records ({len(anomaly_lines)} of {total}):",
            markup=False,
            highlight=False,
            soft_wrap=True,
        )
        for line in anomaly_lines:
            errors.print(f"  - {line}", markup=False, highlight=False, soft_wrap=True)
    if hint:
        errors.print(f"Hint: {hint}", markup=False, highlight=False, soft_wrap=True)
    out.document(
        command,
        code,
        {
            "error": {
                "type": kind if kind == "interrupted" else type(exc).__name__,
                "category": kind,
                "message": message,
                "hint": hint,
            },
            **extra_details,
        },
    )
    return code


def _safe_streams() -> None:
    """Avoid crashes when a non-UTF-8 console cannot encode a path or message."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="backslashreplace")


def main(argv: Sequence[str] | None = None) -> int:
    """Run the EasyAttrib command line and return the process exit code.

    Args:
        argv: Arguments without the program name. Defaults to sys.argv[1:].

    Returns:
        The exit code. See the module constants for their meanings.
    """
    _safe_streams()
    arguments = list(sys.argv[1:] if argv is None else argv)
    json_mode = "--json" in arguments
    out = Output(json_mode=json_mode, quiet="--quiet" in arguments)
    parser = build_parser()
    try:
        args = parser.parse_args(arguments)
    except UsageError as exc:
        return _report_error(
            out, "usage", exc, EXIT_USAGE, "usage", show_traceback=False
        )
    except SystemExit as exc:  # --help and --version finish inside argparse.
        return exc.code if isinstance(exc.code, int) else EXIT_OK
    if args.command is None:
        from .presentation import banner

        banner()
        parser.print_help()
        return EXIT_OK
    out = Output(json_mode=args.json, quiet=args.quiet)
    name = " ".join(filter(None, (args.command, getattr(args, "action", None))))
    with ExitStack() as stack:
        stack.enter_context(out.human())
        try:
            return COMMANDS[name](args, out)
        except CommandFailed as exc:
            return _report_error(
                out,
                name,
                exc,
                exc.code,
                exc.kind,
                show_traceback=args.traceback,
                details=exc.details,
            )
        except KeyboardInterrupt:
            failure = _interrupted(None)
            return _report_error(
                out,
                name,
                failure,
                failure.code,
                failure.kind,
                show_traceback=False,
            )
        except Exception as exc:
            code, kind = _category(exc)
            return _report_error(
                out, name, exc, code, kind, show_traceback=args.traceback
            )
    return EXIT_RUNTIME
