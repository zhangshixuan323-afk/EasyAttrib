"""Python experiment entry point. No method-specific scoring or algorithm logic."""
from dataclasses import asdict
import inspect
import json
from pathlib import Path
import platform
import time
from .calls import CallContext
from .models import MockModel, ModelError, ParseError
from .methods import get_method
from .schema import Prediction
from .storage import atomic_json, append_jsonl, read_jsonl, run_lock, digest, file_hash
from .task import SingleErrorTask, _score_repeats
from .storage import _verify_snapshot


def implementation_identity(obj):
    # Include inherited implementations and nested helper modules, not only the leaf class.
    files = {}
    for cls in type(obj).__mro__:
        if cls.__module__ == 'builtins':
            continue
        try:
            root = Path(inspect.getfile(cls)).resolve().parent
        except (OSError, TypeError):
            raise ValueError('Define methods in importable files for reproducible source identity') from None
        for path in sorted(root.rglob('*.py')):
            if any(part in {'__pycache__', '.venv', '.git', '.tools', 'build', 'dist', 'runs', 'data'}
                   for part in path.relative_to(root).parts):
                continue
            files[f'{cls.__module__}/{path.relative_to(root).as_posix()}'] = file_hash(path)
    # Non-Python resources or helpers outside that tree must be declared explicitly.
    if hasattr(obj, 'source_files'):
        for path in obj.source_files():
            path = Path(path).resolve()
            files['declared/'+str(path)] = file_hash(path)
    config = obj.configuration() if hasattr(obj, "configuration") else {}
    json.dumps(config, allow_nan=False)
    return {"class": f"{type(obj).__module__}.{type(obj).__qualname__}",
            "name": getattr(obj, "name", type(obj).__name__),
            "version": getattr(obj, "version", "unversioned"), "files": files, "configuration": config}


class Experiment:
    def __init__(self, dataset, method="random", model=None, *, task=None, seed=0, repeats=1, retries=2):
        if type(seed) is not int or type(repeats) is not int or repeats < 1 or type(retries) is not int or retries < 0:
            raise ValueError("seed must be an integer; repeats positive; retries nonnegative")
        self.dataset = dataset
        self.method = get_method(method) if isinstance(method, str) else method
        self.model = model if model is not None else MockModel()
        self.task = task or SingleErrorTask()
        self.seed, self.repeats, self.retries = seed, repeats, retries
        self.output = None
        self._opened = False
        self._run_defaults = {}

    @classmethod
    def from_config(cls, config, *, base_dir=None):
        from .configuration import _experiment_from_config
        return _experiment_from_config(config, base_dir=base_dir)

    @classmethod
    def open(cls, output):
        """Open saved metadata for inspection. Custom code is loaded only on resume."""
        output = Path(output).resolve()
        if not (output/'run.json').is_file():
            raise ValueError('Cannot open a directory without run.json')
        instance = cls.__new__(cls)
        instance.output, instance._opened = output, True
        instance._run_defaults = {}
        return instance

    def status(self, *, display=True):
        from .lifecycle import status
        if self.output is None:
            state = {'state':'not_started', 'output':None}
        else:
            state = status(self.output)
        if display:
            from .presentation import show_status
            show_status(state)
        return state

    def resume(self, *, retry_failed=None, replay_uncertain=None, progress=True, method=None, model=None):
        if self.output is None:
            raise ValueError('No output directory; use from_config or open first')
        if self._opened:
            from .lifecycle import restore
            experiment = restore(self.output, method=method, model=model)
        else:
            if method is not None or model is not None:
                raise ValueError('Component overrides are only supported for Experiment.open(...).resume(...)')
            experiment = self
        return experiment.run(self.output, resume=True, retry_failed=retry_failed,
                              replay_uncertain=replay_uncertain, progress=progress)

    def _report_progress(self):
        if not self._progress:
            return
        state = self.status(display=False)
        if callable(self._progress):
            self._progress(state)
        else:
            from .presentation import RunProgress
            if self._display is None:
                self._display = RunProgress()
            self._display.update(state)

    def run(self, output=None, *, resume=None, retry_failed=None, replay_uncertain=None, progress=True):
        """Use a new directory for an independent experiment; resume replays saved calls.

        None inherits configuration defaults (False without a config); explicit
        arguments, including False, override them.
        retry_failed re-executes failed methods, reuses completed responses and
        permits a new attempt for recorded known failures. An
        uncertain request is never sent again without replay_uncertain=True.
        Ctrl+C releases the run lock and exits with SystemExit(130), without a
        traceback. Saved progress and unconfirmed requests remain on disk.
        """
        defaults = self._run_defaults
        resume = defaults.get('resume', False) if resume is None else resume
        retry_failed = defaults.get('retry_failed', False) if retry_failed is None else retry_failed
        replay_uncertain = defaults.get('replay_uncertain', False) if replay_uncertain is None else replay_uncertain
        if type(retry_failed) is not bool or type(replay_uncertain) is not bool:
            raise ValueError('retry_failed and replay_uncertain must be booleans or None')
        if self._opened:
            if output is not None and Path(output).resolve() != self.output:
                raise ValueError('Opened experiments cannot be redirected to another directory')
            if resume not in (True, 'auto'):
                raise ValueError('Use resume() or run(resume="auto") for an opened experiment')
            return self.resume(retry_failed=retry_failed, replay_uncertain=replay_uncertain, progress=progress)
        output = self.output if output is None else Path(output).resolve()
        if output is None:
            raise ValueError('Provide output or create the experiment with from_config')
        if type(resume) is not bool and resume != 'auto':
            raise ValueError('resume must be a boolean or "auto"')
        self.output, self._progress = output, progress
        self._display = None
        if resume == 'auto':
            resume = (output/'run.json').exists()
        if output.exists() and not resume:
            raise FileExistsError("Output exists; use resume=True or a new directory")
        if resume and not (output / "run.json").exists():
            raise ValueError("Cannot resume without a saved run.json")
        output.mkdir(parents=True, exist_ok=True)
        try:
            with run_lock(output):
                if not resume and (output/'run.json').exists():
                    raise FileExistsError('Output was created by another run; reopen explicitly')
                result = self._run(output, resume, retry_failed, replay_uncertain)
        except KeyboardInterrupt:
            if self._display is not None:
                self._display.close()
                self._display = None
            if progress is True:
                from .presentation import console, line
                console.print('Experiment interrupted.')
                line('Experiment', output)
                if (output/'run.json').exists():
                    state = self.status(display=False)
                    line('Progress', f"{state['progress_percent']:.1f}% ({state['recorded_samples']}/{state['total_samples']})")
                    line('Unconfirmed requests', state['unconfirmed_requests'])
                    console.print('Keep the configuration and package version unchanged. Run again to resume.')
                    if state['unconfirmed_requests']:
                        console.print('Unconfirmed requests are not resent automatically. '
                                      'Use replay_uncertain=True only if you accept possible duplicate charges.')
                else:
                    console.print('No checkpoint was saved. Start again with a new output directory.')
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

    def _run(self, output, resume, retry_failed, replay_uncertain):
        visible = tuple(self.task.input(c) for c in self.dataset.cases)
        snapshots = {"cases": [asdict(c) for c in visible],
                     "labels": {k: asdict(v) for k, v in self.dataset.labels.items()},
                     "model": self.model.configuration()}
        if self.model.redact(snapshots) != snapshots:
            raise ValueError("Active credential appears in input or configuration; remove it before recording")
        protocol = {"dataset": self.dataset.name, "dataset_version": self.dataset.version,
                    "sample_ids": [c.id for c in visible], "inputs_hash": digest([asdict(c) for c in visible]),
                    "labels_hash": digest({k: asdict(v) for k, v in self.dataset.labels.items()}),
                    "actor_aliases": self.dataset.actor_aliases, "task": asdict(self.task),
                    "model": self.model.configuration(), "seed": self.seed, "repeats": self.repeats,
                    "missing_policy": "count_wrong", "input_policy": "paper_method_no_extra_truncation"}
        from .lifecycle import method_recipe
        spec = {"format_version": 1, "easyattrib_version": "0.1.8", "python": platform.python_version(),
                "protocol": protocol, "protocol_id": digest(protocol),
                "method": implementation_identity(self.method), "model_implementation": implementation_identity(self.model),
                "engine_hashes": {p.name: file_hash(p) for p in sorted(Path(__file__).parent.glob("*.py"))},
                "dataset_provenance": self.dataset.provenance, "retries": self.retries,
                'dataset_request':getattr(self, '_dataset_request', None),
                "reconstruction": getattr(self, '_reconstruction', {'method':method_recipe(self.method)})}
        if self.model.redact(spec) != spec:
            raise ValueError('Active credential appears in method configuration; remove it before recording')
        fingerprint = digest(spec)
        if resume:
            existing = json.loads((output / "run.json").read_text(encoding="utf-8"))
            if existing["fingerprint"] != fingerprint:
                raise ValueError("Configuration, code, dataset, or model changed; use a new run directory")
            _verify_snapshot(output, existing)
        else:
            # These are evaluation-only files. They are never passed to methods.
            atomic_json(output / "cases.json", snapshots["cases"])
            atomic_json(output / "labels.json", snapshots["labels"])
            spec.update(fingerprint=fingerprint, created_at=time.time(),
                        evaluation_hashes={n: file_hash(output/n) for n in ("cases.json", "labels.json")})
            atomic_json(output / "run.json", self.model.redact(spec))
        rows = read_jsonl(output / "predictions.jsonl", repair=True)
        known = {(r["repeat"], r["sample_id"]): r for r in rows}
        self._report_progress()
        metrics = None
        for repeat in range(self.repeats):
            for case in visible:
                key = repeat, case.id
                previous = known.get(key)
                if previous and (not retry_failed or previous["status"] in {"ok", "abstained"}):
                    continue
                case_seed = int(digest([self.seed, repeat, case.id])[:16], 16)
                ctx = CallContext(self.model, output / "calls.jsonl", f"repeat-{repeat}/{case.id}", case_seed,
                                  retries=self.retries, retry_failed=retry_failed,
                                  replay_uncertain=replay_uncertain)
                started = time.monotonic()
                prediction, error = None, None
                try:
                    prediction = self.method.predict(case, ctx)
                    status = self.task.validate(prediction, case, self.dataset.actor_aliases)
                except ParseError as exc:
                    status, error = "parse_failed", str(exc)
                except ModelError as exc:
                    status, error = ("uncertain" if exc.uncertain else "model_failed"), str(exc)
                except Exception as exc:
                    status, error = "method_failed", f"{type(exc).__name__}: {exc}"
                row = {"sample_id": case.id, "repeat": repeat, "status": status,
                       "prediction": asdict(prediction) if isinstance(prediction, Prediction) else None,
                       "error": error, "elapsed_seconds": time.monotonic()-started}
                row = self.model.redact(row)
                append_jsonl(output / "predictions.jsonl", row)
                known[key] = row
                # Checkpoint metrics retain unfinished cases in the denominator.
                metrics = self._metrics(output, known)
                self._report_progress()
        # Even random-only runs have a complete, empty call ledger.
        (output / "calls.jsonl").touch(exist_ok=True)
        if metrics is None:
            metrics = self._metrics(output, known)
        from .results import Results
        result = Results(output)
        result._cache_metrics(metrics)
        result.save_report(output/'report.md')
        result.save_report(output/'report.csv')
        self._last_report = result.save_attempt_report()
        return result

    def _metrics(self, output, known):
        spec = json.loads((output / 'run.json').read_text(encoding='utf-8'))
        metrics = _score_repeats(self.dataset, self.task, known.values(), self.repeats, spec['protocol_id'])
        atomic_json(output / 'metrics.json', metrics)
        return metrics
