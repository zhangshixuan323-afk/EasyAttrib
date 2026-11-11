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
from typing import Any, NoReturn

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
)


class UsageError(Exception):
    """Report invalid command-line usage with exit code 2."""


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


class _Parser(argparse.ArgumentParser):
    """Raise usage errors instead of printing and exiting inside argparse."""

    def error(self, message: str) -> NoReturn:
        """Convert an argparse error into a UsageError with the usage line."""
        raise UsageError(f"{message}\n{self.format_usage().strip()}")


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


def _common(parser: argparse.ArgumentParser) -> None:
    group = parser.add_argument_group("output options")
    group.add_argument(
        "--json",
        action="store_true",
        help="Write one JSON document to stdout. Progress and messages go to stderr.",
    )
    group.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress progress and summaries. Errors are still written to stderr.",
    )
    group.add_argument(
        "--traceback",
        action="store_true",
        help="Show the full Python traceback for errors.",
    )


def _recovery(parser: argparse.ArgumentParser) -> None:
    group = parser.add_argument_group(
        "recovery options",
        "Omitted options inherit the configuration; explicit --no-... sets false.",
    )
    group.add_argument(
        "--retry-failed",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Re-execute recorded failed samples. Completed responses are reused.",
    )
    group.add_argument(
        "--replay-uncertain",
        action=argparse.BooleanOptionalAction,
        default=None,
        help=(
            "Resend requests whose completion is unknown. This may cause "
            "duplicate charges."
        ),
    )


def _overrides(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-c",
        "--config",
        help="YAML or JSON experiment configuration, relative to the current folder.",
    )
    parser.add_argument(
        "--output",
        help=(
            "Run directory, relative to the current folder. Overrides the "
            "configured output."
        ),
    )
    parser.add_argument(
        "--set",
        dest="overrides",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help=(
            "Override one configuration field, for example dataset.limit=5. "
            "VALUE is parsed as YAML. Paths stay relative to the configuration. "
            "Repeat to set several fields."
        ),
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser for every EasyAttrib command."""
    from . import __version__

    parser = _Parser(
        prog="easyattrib",
        description=(
            "Run and manage failure-attribution experiments. Configuration paths "
            "are relative to the configuration file; command-line paths are "
            "relative to the current folder."
        ),
        epilog=(
            "Exit codes: 0 success; 1 runtime error; 2 usage or configuration "
            "error; 3 finished with failed or unconfirmed samples; 130 interrupted."
        ),
    )
    parser.add_argument(
        "--version", action="version", version=f"easyattrib {__version__}"
    )
    commands = parser.add_subparsers(dest="command", metavar="COMMAND")

    def command(name: str, text: str) -> argparse.ArgumentParser:
        sub = commands.add_parser(name, help=text, description=text)
        _common(sub)
        return sub

    command("version", "Show the package and Python versions.")

    init = command(
        "init", "Create a new project folder. Existing folders are never overwritten."
    )
    init.add_argument("directory", help="New project folder.")
    init.add_argument(
        "--template",
        choices=["baseline", "demo", "extension"],
        default="baseline",
        help=(
            "baseline: configs for your model service. demo: offline synthetic "
            "example without key or network. extension: offline user dataset, "
            "method and model loaded by entry."
        ),
    )

    options = command(
        "options",
        "List configuration fields, defaults and choices. Reads no credentials "
        "and prepares no data.",
    )
    options.add_argument(
        "section",
        nargs="?",
        choices=[
            "experiment_config",
            "dataset",
            "method",
            "model",
            "task",
            "experiment",
        ],
        help="Show one section only.",
    )
    options.add_argument(
        "--method", help="Built-in method whose parameters and prompt slots to show."
    )

    run = command(
        "run",
        "Prepare data and run an experiment from a configuration. Automatic "
        "datasets are downloaded on first use; model methods call your model "
        "service.",
    )
    _overrides(run)
    run.add_argument(
        "--resume",
        choices=["auto", "true", "false"],
        default=None,
        help=(
            "auto resumes a saved run or starts a new one. Omitted: inherit the "
            "configuration (default false)."
        ),
    )
    _recovery(run)

    status = command(
        "status", "Show saved progress without model calls or data preparation."
    )
    status.add_argument(
        "path",
        nargs="?",
        help="Run directory, or a folder of run directories (default: runs).",
    )
    status.add_argument(
        "-c",
        "--config",
        help="Read the run directory from this configuration's output field.",
    )

    resume = command(
        "resume",
        "Continue a saved run. Completed samples and responses are reused; "
        "unconfirmed requests are not resent unless requested.",
    )
    resume.add_argument(
        "run_dir",
        nargs="?",
        help="Saved run directory. The original configuration file is not needed.",
    )
    _overrides(resume)
    _recovery(resume)

    compare = command(
        "compare",
        "Compare runs with an identical evaluation protocol. Never calls a model.",
    )
    compare.add_argument(
        "paths",
        nargs="+",
        help="Run directories, or folders that contain run directories.",
    )
    compare.add_argument("--out", help="Write the comparison as .md or .csv.")
    compare.add_argument(
        "--force", action="store_true", help="Overwrite an existing --out file."
    )

    report = command(
        "report",
        "Export the report of one run. Without --out, write a metrics and "
        "per-sample report to RUN_DIR/reports/.",
    )
    report.add_argument("run_dir", help="Saved run directory.")
    report.add_argument(
        "--out", help="Write metrics as .md or .csv, or a local report as .html."
    )
    report.add_argument(
        "--force", action="store_true", help="Overwrite an existing --out file."
    )
    _analysis_commands(command)
    _method_commands(commands)
    _recipe_commands(commands)
    return parser


def _set_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--set",
        dest="overrides",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="Override one field of the -c configuration. Repeat for several.",
    )


def _out_option(parser: argparse.ArgumentParser, text: str) -> None:
    parser.add_argument("--out", help=text)
    parser.add_argument(
        "--force", action="store_true", help="Overwrite an existing --out file."
    )


def _limit(value: str) -> int | str:
    if value == "full":
        return value
    if not value.isdigit() or int(value) < 1:
        raise argparse.ArgumentTypeError('use a positive integer or "full"')
    return int(value)


def _analysis_commands(command: Callable[[str, str], argparse.ArgumentParser]) -> None:
    prepare = command(
        "prepare",
        "Prepare a dataset only. Builds no method or model and calls no model. "
        "Built-in datasets without path are downloaded, verified and cached; "
        "dataset.entry runs your local factory code.",
    )
    prepare.add_argument(
        "name",
        nargs="?",
        choices=["whowhen", "tracertraj", "traceelephant"],
        help="Built-in dataset to download and cache. Omit when using -c.",
    )
    prepare.add_argument(
        "-c", "--config", help="Prepare the dataset section of this configuration."
    )
    _set_option(prepare)
    prepare.add_argument(
        "--limit", type=_limit, help='Built-in name only: positive integer or "full".'
    )
    prepare.add_argument(
        "--subset",
        choices=["Algorithm-Generated", "Hand-Crafted"],
        help="Built-in name only: Who&When subset.",
    )
    prepare.add_argument(
        "--cache-dir", help="Built-in name only: cache folder (current folder base)."
    )

    rescore = command(
        "rescore",
        "Recompute and save metrics from saved predictions. Never calls a model.",
    )
    rescore.add_argument("paths", nargs="+", help="Runs, or folders of runs.")

    usage = command(
        "usage",
        "Show recorded requests, tokens, cost and model time. Unknown values "
        "stay null. Never calls a model.",
    )
    usage.add_argument("paths", nargs="+", help="Runs, or folders of runs.")

    inspect = command(
        "inspect",
        "Show one sample: visible trace, label, prediction and model calls.",
    )
    inspect.add_argument("run_dir", help="Saved run directory.")
    inspect.add_argument("sample_id", help="Sample ID as saved in the run.")
    inspect.add_argument(
        "--repeat",
        type=int,
        default=0,
        help="Zero-based repeat, as in the JSON 'repeat' field (default 0).",
    )

    summarize = command(
        "summarize",
        "Summarize runs that differ only in the variables named by --vary. "
        "This is not the strict comparison of 'compare'.",
    )
    summarize.add_argument("paths", nargs="+", help="Runs, or folders of runs.")
    summarize.add_argument(
        "--vary",
        action="append",
        required=True,
        metavar="VARIABLE",
        help=(
            "Variable that may differ: seed, repeats, model, model.*, method or "
            "method.*. Repeat for several."
        ),
    )
    _out_option(summarize, "Write the summary as .md or .csv.")

    diff = command(
        "diff",
        "Write a local HTML report of CURRENT with differences from BASELINE. "
        "Both runs need identical evaluation, repeats and engine.",
    )
    diff.add_argument("current", help="Run directory to report.")
    diff.add_argument("baseline", help="Run directory to compare against.")
    _out_option(diff, "HTML file to write (required).")


def _method_source(parser: argparse.ArgumentParser, *, entry: bool = True) -> None:
    group = parser.add_argument_group(
        "method source", "Select exactly one of --method, --entry or -c."
    )
    group.add_argument("--method", dest="method_name", help="Built-in method name.")
    if entry:
        group.add_argument(
            "--entry",
            help="Trusted module_or_path:factory, relative to the current folder.",
        )
        group.add_argument(
            "--param",
            dest="parameters",
            action="append",
            default=[],
            metavar="KEY=VALUE",
            help="Factory argument for --entry. VALUE is parsed as YAML.",
        )
    group.add_argument(
        "-c", "--config", help="Use the method section of this configuration."
    )
    _set_option(parser)


def _method_commands(commands: Any) -> None:
    method = commands.add_parser(
        "method",
        help="Method development: template, export, prompts and offline validation.",
        description=(
            "Method development tools. None of them call a model. Only "
            "'validate --mode samples' reads data."
        ),
    )
    actions = method.add_subparsers(dest="action", metavar="ACTION", required=True)

    def action(name: str, text: str) -> argparse.ArgumentParser:
        sub = actions.add_parser(name, help=text, description=text)
        _common(sub)
        return sub

    template = action(
        "template", "Create a runnable method file. Never overwrites a file."
    )
    template.add_argument("file", help="New Python file, for example my_method.py.")
    template.add_argument("--name", default="my_method", help="Method name.")

    export = action(
        "export",
        "Export a built-in method, including prompt edits from -c, as an "
        "editable package loadable with entry: ./DIR:Method.",
    )
    export.add_argument("directory", help="New package folder.")
    _method_source(export, entry=False)
    export.add_argument("--name", help="Name of the exported method.")

    prompts = action(
        "prompts", "Export every effective prompt slot of a method as text files."
    )
    prompts.add_argument("directory", help="New folder for the .txt files.")
    _method_source(prompts)

    validate = action(
        "validate",
        "Check a method offline. static (default): contract and configuration "
        "only; reads no data, builds no model, runs no sample. samples: runs "
        "the samples of -c with the scripted --responses instead of a model; "
        "built-in datasets without path may be downloaded.",
    )
    _method_source(validate)
    validate.add_argument("--mode", choices=["static", "samples"], default="static")
    validate.add_argument(
        "--responses",
        help=(
            "samples mode: YAML or JSON mapping of sample ID to a list of "
            "response strings, used in call order."
        ),
    )
    validate.add_argument("--seed", type=int, default=0, help="ctx.rng seed.")
    validate.add_argument(
        "--max-calls", type=int, default=1000, help="Call limit per sample."
    )


def _recipe_commands(commands: Any) -> None:
    recipe = commands.add_parser(
        "recipe",
        help="Pinned benchmark recipes and their paper reference tables.",
        description=(
            "Pinned benchmark recipes. list, show and reference read local "
            "files only. run downloads pinned data and calls the recipe's paid "
            "model."
        ),
    )
    actions = recipe.add_subparsers(dest="action", metavar="ACTION", required=True)

    def action(name: str, text: str) -> argparse.ArgumentParser:
        sub = actions.add_parser(name, help=text, description=text)
        _common(sub)
        return sub

    action("list", "List the recipes shipped with this package.")
    show = action("show", "Show one recipe: data, method, model, task and reference.")
    show.add_argument("recipe", help="Recipe name or id, or a recipe JSON file.")
    reference = action(
        "reference",
        "Build the reference table. Without --results the measured column stays "
        "empty. With --results the run must match the recipe. No model calls.",
    )
    reference.add_argument("recipe", help="Recipe name or id, or a recipe JSON file.")
    reference.add_argument("--results", help="Completed run of this recipe.")
    _out_option(reference, "Write the table as .csv or .md.")
    run = action(
        "run",
        "Run a recipe: downloads pinned data and makes paid calls to the "
        "recipe's model, billed by your provider. Writes "
        "reference-comparison.csv and analysis.html.",
    )
    run.add_argument("recipe", help="Recipe name or id, or a recipe JSON file.")
    run.add_argument("--output", required=True, help="Run directory.")
    run.add_argument("--cache-dir", help="Dataset cache folder.")
    run.add_argument(
        "--resume",
        action="store_true",
        help="Continue a saved run of this recipe. Unconfirmed requests are not "
        "resent.",
    )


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


def _finish_run(out: Output, command: str, payload: dict[str, Any]) -> int:
    state = payload["status"]["state"]
    code = EXIT_OK if state == "completed" else EXIT_ATTENTION
    output = payload["output"]
    out.say()
    out.say(f"Run directory: {output}")
    if code == EXIT_ATTENTION:
        out.say(
            f"Run state: {state}. Some samples failed or have unconfirmed requests."
        )
        out.say(f'Inspect: easyattrib report "{output}"')
        out.say(f'Retry failed samples: easyattrib resume "{output}" --retry-failed')
        if payload["status"]["unconfirmed_requests"]:
            out.say(
                "Unconfirmed requests are not resent automatically. Add "
                "--replay-uncertain to the retry command only if you accept "
                "possible duplicate charges."
            )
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
    from .user_api import (
        create_demo_project,
        create_extension_project,
        create_project,
    )

    target = _cwd_path(args.directory)
    if target.exists():
        raise FileExistsError(f"{target} already exists; choose a new folder")
    create, config = {
        "baseline": (create_project, "baseline.yaml"),
        "demo": (create_demo_project, "demo.yaml"),
        "extension": (create_extension_project, "extension.yaml"),
    }[args.template]
    root = create(target)
    files = sorted(
        p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()
    )
    steps = [f'cd "{root}"']
    if args.template == "baseline":
        steps.append("Edit backbone.yaml: model ID, Base URL and API key variable.")
    steps.append(f"easyattrib run -c {config}")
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
            "config": str(root / config),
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
        if target.suffix.lower() not in {".md", ".csv"}:
            raise ValueError("Comparison output must end in .md or .csv")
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
    if args.out is None:
        kind, target = "attempt", results.save_attempt_report()
    else:
        target = _cwd_path(args.out)
        suffix = target.suffix.lower()
        if suffix not in {".md", ".csv", ".html"}:
            raise ValueError("Report output must end in .md, .csv or .html")
        _require_new(target, args.force)
        if suffix == ".html":
            kind, target = "html", results.save_html(target)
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
        out.say(f"Rescored: {directory}")
    _show_rows(rows)
    out.document("rescore", EXIT_OK, {"runs": runs})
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
        if target.suffix.lower() not in {".md", ".csv"}:
            raise ValueError("Summary output must end in .md or .csv")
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
    path = Results(current).save_html(target, other=Results(baseline))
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
        scope = "Static contract check: no data loaded, no sample executed."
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
        scope = (
            "Sample check with scripted responses: no model was called. "
            "It checks interface and outputs, not attribution quality."
        )
        samples = len(dataset.cases)
    code = EXIT_OK if report.ok else EXIT_ATTENTION
    out.say(f"Method: {method.name} {method.version}")
    out.say(scope)
    for sample in report.samples:
        out.say(f"  {sample['sample_id']}: {sample['status']}")
    for error in report.errors:
        out.say(f"  Error: {error}")
    if args.mode == "samples":
        out.say(f"Model calls answered by scripted responses: {len(report.calls)}")
    out.say("Validation passed." if report.ok else "Validation failed.")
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


def cmd_recipe_list(args: argparse.Namespace, out: Output) -> int:
    """List shipped recipes through reproduction.list_recipes."""
    from .reproduction import list_recipes

    rows = list_recipes()
    for row in rows:
        out.say(
            f"{row['name']}: {row['dataset']} {row['subset'] or ''} "
            f"({row['samples']} samples), {row['method']}, {row['model']}; "
            f"{row['measurement_status']}"
        )
    out.document("recipe list", EXIT_OK, {"recipes": rows})
    return EXIT_OK


def cmd_recipe_show(args: argparse.Namespace, out: Output) -> int:
    """Show one recipe after the pinned-catalog check of read_recipe."""
    from .reproduction import read_recipe, recipe_path

    path = recipe_path(args.recipe)
    recipe = read_recipe(path)
    out.say(f"Recipe: {recipe['id']} ({path})")
    out.say(f"Comparability: {recipe['comparability']}")
    data = recipe["dataset"]
    out.say(
        f"Dataset: {data['name']} {data.get('subset', '')} at revision "
        f"{data['revision']}, {len(data['files'])} pinned files"
    )
    out.say(f"Method: {recipe['method']}")
    out.say(f"Model: {recipe['model']['model']} at {recipe['model']['base_url']}")
    out.say(f"Task: {json.dumps(recipe['task'])}")
    out.say(f"Experiment: {json.dumps(recipe['experiment'])}")
    out.say(f"Reference: {recipe['reference']['table']}")
    for note in recipe.get("adaptations", []):
        out.say(f"  - {note}")
    out.say("'easyattrib recipe run' downloads data and makes paid model calls.")
    out.document("recipe show", EXIT_OK, {"path": str(path), "recipe": recipe})
    return EXIT_OK


def _show_reference(rows: list[dict[str, Any]]) -> None:
    from rich.table import Table

    from . import presentation

    table = Table()
    for label in ("Metric", "Paper", "Measured", "Difference", "Status"):
        table.add_column(label)

    def number(value: Any) -> str:
        return "not available" if value is None else f"{value:.2%}"

    for row in rows:
        table.add_row(
            row["metric"],
            number(row["paper_reference"]),
            number(row["project_measured"]),
            number(row["difference"]),
            row["status"],
        )
    presentation.console.print(table)


def cmd_recipe_reference(args: argparse.Namespace, out: Output) -> int:
    """Build the reference table through reproduction.reference_table."""
    from .reproduction import recipe_path, reference_table

    path = recipe_path(args.recipe)
    results = None
    if args.results is not None:
        results = _cwd_path(args.results)
        if not (results / "run.json").is_file():
            raise FileNotFoundError(f"No saved run at {results}")
    target = None
    if args.out:
        target = _cwd_path(args.out)
        if target.suffix.lower() not in {".md", ".csv"}:
            raise ValueError("Reference table must end in .csv or .md")
        _require_new(target, args.force)
    rows = reference_table(path, results, target)
    _show_reference(rows)
    out.say(f"Comparability: {rows[0]['comparability']}")
    if target is not None:
        out.say(f"Saved: {target}")
    out.document(
        "recipe reference",
        EXIT_OK,
        {
            "recipe": str(path),
            "results": None if results is None else str(results),
            "out": None if target is None else str(target),
            "rows": rows,
        },
    )
    return EXIT_OK


def cmd_recipe_run(args: argparse.Namespace, out: Output) -> int:
    """Run a pinned recipe through reproduction.run_recipe."""
    from .reproduction import recipe_path, reference_table, run_recipe

    path = recipe_path(args.recipe)
    output = _cwd_path(args.output)
    cache = None if args.cache_dir is None else _cwd_path(args.cache_dir)
    before = _reports(output)
    with _interrupt_guard(lambda: output):
        result = run_recipe(path, output, cache_dir=cache, resume=args.resume)
    payload = _run_payload(output, before, result)
    payload.update(
        recipe=str(path),
        reference=reference_table(path, result),
        reference_table=str(output / "reference-comparison.csv"),
        analysis=str(output / "analysis.html"),
    )
    _show_reference(payload["reference"])
    return _finish_run(out, "recipe run", payload)


COMMANDS: dict[str, Callable[[argparse.Namespace, Output], int]] = {
    "version": cmd_version,
    "init": cmd_init,
    "options": cmd_options,
    "run": cmd_run,
    "status": cmd_status,
    "resume": cmd_resume,
    "compare": cmd_compare,
    "report": cmd_report,
    "prepare": cmd_prepare,
    "rescore": cmd_rescore,
    "usage": cmd_usage,
    "inspect": cmd_inspect,
    "summarize": cmd_summarize,
    "diff": cmd_diff,
    "method template": cmd_method_template,
    "method export": cmd_method_export,
    "method prompts": cmd_method_prompts,
    "method validate": cmd_method_validate,
    "recipe list": cmd_recipe_list,
    "recipe show": cmd_recipe_show,
    "recipe reference": cmd_recipe_reference,
    "recipe run": cmd_recipe_run,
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
    message = str(exc) or type(exc).__name__
    hint = _hint(message)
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
            **(details or {}),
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
