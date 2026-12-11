"""Argument definitions shared by the command-line entry point."""

import argparse
import difflib
import re
from collections.abc import Callable
from typing import Any, NoReturn

_INVALID_CHOICE = re.compile(r"invalid choice: '([^']+)' \(choose from ([^)]+)\)")


def _positive_int(value: str) -> int:
    if not value.isdigit() or int(value) < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return int(value)


class UsageError(Exception):
    """Report invalid command-line usage with exit code 2."""


class _Parser(argparse.ArgumentParser):
    """Raise usage errors instead of printing and exiting inside argparse."""

    def error(self, message: str) -> NoReturn:
        """Convert an argparse error into a UsageError with the usage line."""
        suggestion = ""
        match = _INVALID_CHOICE.search(message)
        if match:
            entered = match.group(1)
            choices = [item.strip().strip("'\"") for item in match.group(2).split(",")]
            close = difflib.get_close_matches(entered, choices, n=1, cutoff=0.5)
            if close:
                suggestion = f"\nDid you mean {close[0]!r}?"
        raise UsageError(f"{message}{suggestion}\n{self.format_usage().strip()}")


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
    group.add_argument(
        "--workers",
        type=_positive_int,
        default=1,
        metavar="N",
        help="Number of concurrent sample workers (default 1; protocol unchanged).",
    )
    group.add_argument(
        "--max-consecutive-errors",
        type=_positive_int,
        default=None,
        metavar="N",
        help=(
            "Pause scheduling after N consecutive model or uncertain failures so "
            "you can inspect and resume."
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

    doctor = command(
        "doctor",
        "Check environment, cache paths, configuration and credentials. "
        "Pass --ping to send a minimal model connectivity probe.",
    )
    doctor.add_argument(
        "-c",
        "--config",
        help="Optional YAML or JSON experiment configuration to validate.",
    )
    _set_option(doctor)
    doctor.add_argument(
        "--ping",
        action="store_true",
        help="Send one minimal chat completion to verify endpoint auth and model ID.",
    )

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
    compare.add_argument("--out", help="Write the comparison as .md, .csv or .tex.")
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
        "--out",
        help="Write metrics as .md, .csv or .tex, or a local report as .html.",
    )
    report.add_argument(
        "--force", action="store_true", help="Overwrite an existing --out file."
    )
    report.add_argument(
        "--errors-only",
        action="store_true",
        help=(
            "HTML only: include only incorrect, failed, abstained or unfinished cases."
        ),
    )
    report.add_argument(
        "--limit",
        type=_positive_int,
        default=None,
        metavar="N",
        help="HTML only: render at most N sample cards.",
    )
    report.add_argument(
        "--no-calls",
        action="store_true",
        help="HTML only: omit raw model prompt/response JSON to keep files compact.",
    )
    _analysis_commands(command)
    _method_commands(commands)
    _experiment_commands(commands)
    _metrics_commands(commands)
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
    from .data_preparation import BUILTIN_DATASETS

    prepare = command(
        "prepare",
        "Prepare a dataset only. Builds no method or model and calls no model. "
        "Built-in datasets without path are downloaded, verified and cached; "
        "dataset.entry runs your local factory code.",
    )
    prepare.add_argument(
        "name",
        nargs="?",
        choices=list(BUILTIN_DATASETS),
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
    _out_option(summarize, "Write the summary as .md, .csv or .tex.")

    diff = command(
        "diff",
        "Write a local HTML report of CURRENT with differences from BASELINE. "
        "Both runs need identical evaluation, repeats and engine.",
    )
    diff.add_argument("current", help="Run directory to report.")
    diff.add_argument("baseline", help="Run directory to compare against.")
    _out_option(diff, "HTML file to write (required).")
    diff.add_argument(
        "--errors-only",
        action="store_true",
        help="Include only incorrect, failed, abstained or unfinished cases.",
    )
    diff.add_argument(
        "--limit",
        type=_positive_int,
        default=None,
        metavar="N",
        help="Render at most N sample cards.",
    )
    diff.add_argument(
        "--no-calls",
        action="store_true",
        help="Omit raw model prompt/response JSON to keep files compact.",
    )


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


def _experiment_commands(commands: Any) -> None:
    from .data_preparation import BUILTIN_DATASETS
    from .methods import _BUILTINS

    experiment = commands.add_parser(
        "experiment", help="Create experiment configurations."
    )
    actions = experiment.add_subparsers(dest="action", required=True)
    new = actions.add_parser("new", help="Generate an experiment YAML file.")
    _common(new)
    new.add_argument("name", help="Experiment name, used for NAME.yaml and runs/NAME.")
    new.add_argument("--dataset", choices=list(BUILTIN_DATASETS))
    new.add_argument("--method", choices=list(_BUILTINS))
    new.add_argument("--subset", choices=["Hand-Crafted", "Algorithm-Generated"])
    new.add_argument(
        "--limit", type=_limit, default=20, help="Sample count (default: 20)."
    )


def _metrics_commands(commands: Any) -> None:
    metrics = commands.add_parser(
        "metrics", help="Read or recompute evaluation metrics."
    )
    actions = metrics.add_subparsers(dest="action", required=True)
    for name, description in (
        ("show", "Read saved evaluation metrics."),
        (
            "recompute",
            "Recompute evaluation metrics from saved predictions and labels.",
        ),
    ):
        action = actions.add_parser(name, help=description, description=description)
        _common(action)
        action.add_argument("paths", nargs="+", help="Runs, or folders of runs.")
