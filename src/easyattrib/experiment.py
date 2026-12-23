"""Python experiment entry point. No method-specific scoring or algorithm logic."""

from __future__ import annotations

import inspect
import json
import platform
import time
import traceback
from collections import Counter
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import asdict, replace
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from .calls import CallContext, CallLedger, PersistenceError
from .contracts import check_execution_options, check_method, check_model, check_task
from .methods import get_method
from .models import ModelError, ParseError
from .schema import Dataset, Method, Model

if TYPE_CHECKING:
    from .presentation import RunProgress
    from .results import Results
from .source_identity import local_sources
from .storage import (
    _verify_snapshot,
    append_jsonl,
    atomic_json,
    digest,
    dumps,
    file_hash,
    read_jsonl,
    run_lock,
)
from .task import SingleErrorTask, _score_repeats

_SKIPPED_PARTS = {"__pycache__", ".venv", ".git", "build", "dist"}


def source_hashes(source: Path, *, explicit: bool = False) -> dict[str, str]:
    """Hash a package tree, or a standalone module and its static local imports.

    Args:
        source: The Python file that defines a component.
        explicit: True when the component declares extra files with source_files().

    Returns:
        A mapping from paths relative to the package or module folder to SHA256.
    """
    root = source.parent
    if not explicit and (root / "__init__.py").is_file():
        while (root.parent / "__init__.py").is_file():
            root = root.parent
        paths = sorted(root.rglob("*.py"))
    else:
        paths = local_sources(source, explicit=explicit)
    return {
        path.relative_to(root).as_posix(): file_hash(path)
        for path in paths
        if not any(part in _SKIPPED_PARTS for part in path.relative_to(root).parts)
    }


def implementation_identity(obj: Any) -> dict[str, Any]:
    """Hash a package boundary, or a standalone module plus declared resources."""
    files = {}
    declared = getattr(obj, "source_files", None)
    for cls in type(obj).__mro__:
        if cls.__module__ == "builtins":
            continue
        try:
            source = Path(inspect.getfile(cls)).resolve()
        except (OSError, TypeError):
            raise ValueError("Define components in importable source files") from None
        for name, checksum in source_hashes(
            source, explicit=declared is not None
        ).items():
            files[f"{cls.__module__}/{name}"] = checksum
    if declared is not None:
        for index, item in enumerate(declared()):
            path = Path(item).resolve()
            files[f"declared/{index}/{path.name}"] = file_hash(path)
    config = obj.configuration()
    json.dumps(config, allow_nan=False)
    return {
        "class": f"{type(obj).__module__}.{type(obj).__qualname__}",
        "name": getattr(obj, "name", type(obj).__name__),
        "version": getattr(obj, "version", "unversioned"),
        "files": files,
        "configuration": config,
    }


class Experiment:
    """Configure and execute reproducible failure-attribution experiments."""

    _display: RunProgress | None

    def __init__(
        self,
        dataset: Dataset,
        method: str | Method = "random",
        model: Model | None = None,
        *,
        task: SingleErrorTask | None = None,
        seed: int = 0,
        repeats: int = 1,
        retries: int = 2,
    ) -> None:
        """Validate and bind the dataset, method, model, task, and execution options."""
        check_execution_options(seed, repeats, retries)
        self.dataset = dataset
        self.method = get_method(method) if isinstance(method, str) else method
        check_method(self.method)
        self.model = check_model(self.method, model)
        self.task = check_task(task)
        if dataset.name == "whowhen":
            self.task = replace(self.task, version=SingleErrorTask.WHOWHEN)
        self.seed, self.repeats, self.retries = seed, repeats, retries
        self.output: Path | None = None
        self._opened = False
        from .run_description import RunDescription

        self._description = RunDescription()

    @classmethod
    def from_config(
        cls, config: str | Path | dict[str, Any], *, base_dir: str | Path | None = None
    ) -> Experiment:
        """Create an experiment from a configuration file or explicit mapping."""
        from .configuration import _experiment_from_config

        return _experiment_from_config(config, base_dir=base_dir)

    @classmethod
    def open(cls, output: str | Path) -> Experiment:
        """Open saved metadata for inspection. Custom code is loaded only on resume."""
        output = Path(output).resolve()
        if not (output / "run.json").is_file():
            raise ValueError("Cannot open a directory without run.json")
        instance = cls.__new__(cls)
        instance.output, instance._opened = output, True
        from .run_description import RunDescription

        instance._description = RunDescription()
        return instance

    def status(self, *, display: bool = True) -> dict[str, Any]:
        """Return the saved run state and optionally display it in the console."""
        from .lifecycle import status

        if self.output is None:
            state = {"state": "not_started", "output": None}
        else:
            state = status(self.output)
        if display:
            from .presentation import show_status

            show_status(state)
        return state

    def resume(
        self,
        *,
        retry_failed: bool | None = None,
        replay_uncertain: bool | None = None,
        progress: bool | Callable[[dict[str, Any]], None] = True,
        method: Method | None = None,
        model: Model | None = None,
        max_workers: int = 1,
        max_consecutive_errors: int | None = None,
    ) -> Results:
        """Continue a saved run while validating inputs and recovery overrides."""
        if self.output is None:
            raise ValueError("No output directory; use from_config or open first")
        if self._opened:
            from .lifecycle import restore

            experiment = restore(self.output, method=method, model=model)
        else:
            if method is not None or model is not None:
                raise ValueError(
                    "Component overrides are only supported for "
                    "Experiment.open(...).resume(...)"
                )
            experiment = self
        return experiment.run(
            self.output,
            resume=True,
            retry_failed=retry_failed,
            replay_uncertain=replay_uncertain,
            progress=progress,
            max_workers=max_workers,
            max_consecutive_errors=max_consecutive_errors,
        )

    def _report_progress(self) -> None:
        if not self._progress:
            return
        states = self._sample_states
        recorded = sum(states.values())
        total = len(self.dataset.cases) * self.repeats
        state = {
            "state": "running",
            "output": str(self.output),
            "total_samples": total,
            "recorded_samples": recorded,
            "progress_percent": 100 * recorded / total,
            "successful_samples": states["ok"],
            "abstained_samples": states["abstained"],
            "failed_samples": recorded - states["ok"] - states["abstained"],
            "pending_samples": total - recorded,
            "status_counts": dict(states),
            "completed_responses": self._ledger.completed_responses,
            "unconfirmed_requests": self._ledger.unconfirmed_requests,
            "partial_record": False,
            "last_updated": time.time(),
        }
        if callable(self._progress):
            self._progress(state)
        else:
            from .presentation import RunProgress

            if self._display is None:
                self._display = RunProgress()
            self._display.update(state)

    def run(
        self,
        output: str | Path | None = None,
        *,
        resume: bool | Literal["auto"] | None = None,
        retry_failed: bool | None = None,
        replay_uncertain: bool | None = None,
        progress: bool | Callable[[dict[str, Any]], None] = True,
        max_workers: int = 1,
        max_consecutive_errors: int | None = None,
    ) -> Results:
        """Run in a new directory or resume by replaying saved calls.

        None inherits configuration defaults (False without a config); explicit
        arguments, including False, override them.
        retry_failed re-executes failed methods, reuses completed responses and
        permits a new attempt for recorded known failures. An
        uncertain request is never sent again without replay_uncertain=True.
        max_workers enables sample-level concurrency without changing seeds or
        protocol fingerprints. max_consecutive_errors pauses scheduling when
        consecutive model/uncertain failures reach the threshold.
        Ctrl+C releases the run lock and exits with SystemExit(130), without a
        traceback. Saved progress and unconfirmed requests remain on disk.
        """
        if type(max_workers) is not int or max_workers < 1:
            raise ValueError("max_workers must be a positive integer")
        if max_consecutive_errors is not None and (
            type(max_consecutive_errors) is not int or max_consecutive_errors < 1
        ):
            raise ValueError(
                "max_consecutive_errors must be a positive integer or None"
            )
        defaults = self._description.defaults
        resume = defaults.get("resume", False) if resume is None else resume
        retry_failed = (
            defaults.get("retry_failed", False)
            if retry_failed is None
            else retry_failed
        )
        replay_uncertain = (
            defaults.get("replay_uncertain", False)
            if replay_uncertain is None
            else replay_uncertain
        )
        if type(retry_failed) is not bool or type(replay_uncertain) is not bool:
            raise ValueError(
                "retry_failed and replay_uncertain must be booleans or None"
            )
        if self._opened:
            if output is not None and Path(output).resolve() != self.output:
                raise ValueError(
                    "Opened experiments cannot be redirected to another directory"
                )
            if resume not in (True, "auto"):
                raise ValueError(
                    'Use resume() or run(resume="auto") for an opened experiment'
                )
            return self.resume(
                retry_failed=retry_failed,
                replay_uncertain=replay_uncertain,
                progress=progress,
                max_workers=max_workers,
                max_consecutive_errors=max_consecutive_errors,
            )
        output = self.output if output is None else Path(output).resolve()
        if output is None:
            raise ValueError("Provide output or create the experiment with from_config")
        if type(resume) is not bool and resume != "auto":
            raise ValueError('resume must be a boolean or "auto"')
        self.output, self._progress = output, progress
        self._display = None
        if resume == "auto":
            resume = (output / "run.json").exists()
        if output.exists() and not resume:
            raise FileExistsError("Output exists; use resume=True or a new directory")
        if resume and not (output / "run.json").exists():
            raise ValueError("Cannot resume without a saved run.json")
        output.mkdir(parents=True, exist_ok=True)
        try:
            with run_lock(output):
                if not resume and (output / "run.json").exists():
                    raise FileExistsError(
                        "Output was created by another run; reopen explicitly"
                    )
                result = self._run(
                    output,
                    resume,
                    retry_failed,
                    replay_uncertain,
                    max_workers=max_workers,
                    max_consecutive_errors=max_consecutive_errors,
                )
        except KeyboardInterrupt:
            if self._display is not None:
                self._display.close()
                self._display = None
            if progress is True:
                from .presentation import console, line

                console.print("Experiment interrupted.")
                line("Experiment", output)
                if (output / "run.json").exists():
                    state = self.status(display=False)
                    line(
                        "Progress",
                        (
                            f"{state['progress_percent']:.1f}"
                            "% ("
                            f"{state['recorded_samples']}"
                            "/"
                            f"{state['total_samples']}"
                            ")"
                        ),
                    )
                    line("Unconfirmed requests", state["unconfirmed_requests"])
                    console.print(
                        "Keep the configuration and package version "
                        "unchanged. Run again to resume."
                    )
                    if state["unconfirmed_requests"]:
                        console.print(
                            "Unconfirmed requests are not resent "
                            "automatically. Use replay_uncertain=True only "
                            "if you accept possible duplicate charges."
                        )
                else:
                    console.print(
                        "No checkpoint was saved. Start again with a new "
                        "output directory."
                    )
            # Stop the caller too: an interrupted experiment must not look like
            # a successful return. SystemExit keeps the shell exit code without
            # displaying Python's KeyboardInterrupt traceback.
            raise SystemExit(130) from None
        finally:
            if self._display is not None:
                self._display.close()
        if callable(progress):
            progress(self.status(display=False))
        elif progress:
            from .presentation import show_result

            show_result(result, self.status(display=False), self._last_report)
        return result

    def _evaluate_sample(
        self,
        output: Path,
        repeat: int,
        case: Any,
        *,
        retry_failed: bool,
        replay_uncertain: bool,
    ) -> dict[str, Any]:
        case_seed = int(digest([self.seed, repeat, case.id])[:16], 16)
        ctx = CallContext(
            self.model,
            output / "calls.jsonl",
            f"repeat-{repeat}/{case.id}",
            case_seed,
            retries=self.retries,
            retry_failed=retry_failed,
            replay_uncertain=replay_uncertain,
            ledger=self._ledger,
        )
        started = time.monotonic()
        prediction, error = None, None
        serialized = None
        stack = None
        try:
            prediction = self.method.predict(case, ctx)
            status = self.task.validate(prediction, case, self.dataset.actor_aliases)
            candidate = self.model.redact(asdict(prediction))
            dumps(candidate)
            serialized = candidate
        except PersistenceError:
            raise
        except ParseError as exc:
            status, error = "parse_failed", str(exc)
        except ModelError as exc:
            status, error = (
                ("uncertain" if exc.uncertain else "model_failed"),
                str(exc),
            )
        except Exception as exc:
            status, error = "method_failed", f"{type(exc).__name__}: {exc}"
            stack = "".join(
                traceback.TracebackException.from_exception(
                    exc, capture_locals=False
                ).format()
            )
        row = {
            "sample_id": case.id,
            "repeat": repeat,
            "status": status,
            "prediction": serialized,
            "error": error.encode("utf-8", "backslashreplace").decode("utf-8")
            if error is not None
            else None,
            "traceback": stack.encode("utf-8", "backslashreplace").decode("utf-8")
            if stack is not None
            else None,
            "elapsed_seconds": time.monotonic() - started,
        }
        return self.model.redact(row)

    def _run(
        self,
        output: Path,
        resume: bool,
        retry_failed: bool,
        replay_uncertain: bool,
        *,
        max_workers: int = 1,
        max_consecutive_errors: int | None = None,
    ) -> Results:
        visible = tuple(self.task.input(c) for c in self.dataset.cases)
        snapshots = {
            "cases": [asdict(c) for c in visible],
            "labels": {k: asdict(v) for k, v in self.dataset.labels.items()},
            "model": self.model.configuration(),
        }
        if self.model.redact(snapshots) != snapshots:
            raise ValueError(
                "Active credential appears in input or configuration; remove "
                "it before recording"
            )
        protocol = {
            "dataset": self.dataset.name,
            "dataset_version": self.dataset.version,
            "sample_ids": [c.id for c in visible],
            "inputs_hash": digest([asdict(c) for c in visible]),
            "labels_hash": digest(
                {k: asdict(v) for k, v in self.dataset.labels.items()}
            ),
            "actor_aliases": self.dataset.actor_aliases,
            "task": asdict(self.task),
            "model": self.model.configuration(),
            "seed": self.seed,
            "repeats": self.repeats,
            "missing_policy": "count_wrong",
            "input_policy": "paper_method_no_extra_truncation",
        }
        from . import __version__
        from .lifecycle import method_recipe

        spec = {
            "format_version": 1,
            "easyattrib_version": __version__,
            "python": platform.python_version(),
            "protocol": protocol,
            "protocol_id": digest(protocol),
            "method": implementation_identity(self.method),
            "model_implementation": implementation_identity(self.model),
            "engine_hashes": {
                p.name: file_hash(p) for p in sorted(Path(__file__).parent.glob("*.py"))
            },
            "dataset_provenance": self.dataset.provenance,
            "retries": self.retries,
            "dataset_request": self._description.dataset_request,
            "reconstruction": self._reconstruction(method_recipe),
        }
        dataset_implementation = self._description.dataset_implementation or getattr(
            self.dataset, "_easyattrib_loader", None
        )
        if dataset_implementation is not None:
            # Only user dataset factories add this field; built-in records keep
            # their existing format.
            spec["dataset_implementation"] = dataset_implementation
        if self.model.redact(spec) != spec:
            raise ValueError(
                "Active credential appears in method configuration; remove "
                "it before recording"
            )
        fingerprint = digest(spec)
        if resume:
            existing = json.loads((output / "run.json").read_text(encoding="utf-8"))
            if existing["fingerprint"] != fingerprint:
                raise ValueError(
                    "Configuration, code, dataset, or model changed; use a "
                    "new run directory"
                )
            _verify_snapshot(output, existing)
        else:
            # These are evaluation-only files. They are never passed to methods.
            atomic_json(output / "cases.json", snapshots["cases"])
            atomic_json(output / "labels.json", snapshots["labels"])
            spec.update(
                fingerprint=fingerprint,
                created_at=time.time(),
                evaluation_hashes={
                    n: file_hash(output / n) for n in ("cases.json", "labels.json")
                },
            )
            atomic_json(output / "run.json", self.model.redact(spec))
        rows = read_jsonl(output / "predictions.jsonl", repair=True)
        known = {(r["repeat"], r["sample_id"]): r for r in rows}
        self._ledger = CallLedger(output / "calls.jsonl")
        self._sample_states = Counter(row["status"] for row in known.values())
        self._report_progress()
        next_checkpoint = max(1, len(known) * 2)
        pending = [
            (repeat, case)
            for repeat in range(self.repeats)
            for case in visible
            if not (
                (previous := known.get((repeat, case.id)))
                and (not retry_failed or previous["status"] in {"ok", "abstained"})
            )
        ]
        consecutive_errors = 0
        tripped = False

        def record_row(key: tuple[int, str], row: dict[str, Any]) -> None:
            nonlocal next_checkpoint, consecutive_errors, tripped
            append_jsonl(output / "predictions.jsonl", row)
            if key in known:
                self._sample_states[known[key]["status"]] -= 1
            status = row["status"]
            self._sample_states[status] += 1
            known[key] = row
            if status in {"model_failed", "uncertain"}:
                consecutive_errors += 1
            else:
                consecutive_errors = 0
            if (
                max_consecutive_errors is not None
                and consecutive_errors >= max_consecutive_errors
            ):
                tripped = True
            # Checkpoint metrics retain unfinished cases in the denominator.
            if len(known) >= next_checkpoint:
                self._metrics(output, known)
                next_checkpoint *= 2
            self._report_progress()

        if max_workers == 1 or len(pending) <= 1:
            for repeat, case in pending:
                if tripped:
                    break
                row = self._evaluate_sample(
                    output,
                    repeat,
                    case,
                    retry_failed=retry_failed,
                    replay_uncertain=replay_uncertain,
                )
                record_row((repeat, case.id), row)
        else:
            if hasattr(self.model, "ensure_credentials"):
                self.model.ensure_credentials()
            queue = iter(pending)
            in_flight: dict[Future[dict[str, Any]], tuple[int, str]] = {}
            with ThreadPoolExecutor(max_workers=max_workers) as pool:
                try:
                    while not tripped and len(in_flight) < max_workers:
                        item = next(queue, None)
                        if item is None:
                            break
                        repeat, case = item
                        fut = pool.submit(
                            self._evaluate_sample,
                            output,
                            repeat,
                            case,
                            retry_failed=retry_failed,
                            replay_uncertain=replay_uncertain,
                        )
                        in_flight[fut] = (repeat, case.id)
                    while in_flight:
                        done, _ = wait(in_flight, return_when=FIRST_COMPLETED)
                        for fut in done:
                            key = in_flight.pop(fut)
                            row = fut.result()
                            record_row(key, row)
                        while not tripped and len(in_flight) < max_workers:
                            item = next(queue, None)
                            if item is None:
                                break
                            repeat, case = item
                            fut = pool.submit(
                                self._evaluate_sample,
                                output,
                                repeat,
                                case,
                                retry_failed=retry_failed,
                                replay_uncertain=replay_uncertain,
                            )
                            in_flight[fut] = (repeat, case.id)
                except KeyboardInterrupt:
                    for fut in in_flight:
                        fut.cancel()
                    raise
        if tripped and self._progress is True:
            from .presentation import console

            if self._display is not None:
                self._display.close()
                self._display = None
            console.print(
                f"Paused after {consecutive_errors} consecutive model/uncertain "
                "failures. Inspect the report and continue with resume --retry-failed."
            )
        # Even random-only runs have a complete, empty call ledger.
        (output / "calls.jsonl").touch(exist_ok=True)
        metrics = self._metrics(output, known)
        from .results import Results

        result = Results(output)
        result._cache_metrics(metrics)
        result._save_report(output / "report.md")
        result._save_report(output / "report.csv")
        self._last_report = result._save_attempt_report()
        return result

    def _reconstruction(self, method_recipe: Callable[[Any], Any]) -> dict[str, Any]:
        """Return how to rebuild the method and, for factory models, the model."""
        recipe = dict(
            self._description.reconstruction or {"method": method_recipe(self.method)}
        )
        model = getattr(self.model, "_easyattrib_loader", None)
        if model is not None and "model" not in recipe:
            recipe["model"] = model
        return recipe

    def _metrics(
        self, output: Path, known: dict[tuple[int, str], dict[str, Any]]
    ) -> dict[str, Any]:
        spec = json.loads((output / "run.json").read_text(encoding="utf-8"))
        metrics = _score_repeats(
            self.dataset, self.task, known.values(), self.repeats, spec["protocol_id"]
        )
        atomic_json(output / "metrics.json", metrics)
        return metrics
