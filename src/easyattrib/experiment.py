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
from .task import SingleErrorTask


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

    def run(self, output, *, resume=False, retry_failed=False, replay_uncertain=False):
        """Use a new directory for an independent experiment; resume replays saved calls.

        retry_failed re-executes failed methods using existing call records. An
        uncertain request is never sent again without replay_uncertain=True.
        """
        output = Path(output)
        if output.exists() and not resume:
            raise FileExistsError("Output exists; use resume=True or a new directory")
        if resume and not (output / "run.json").exists():
            raise ValueError("Cannot resume without a saved run.json")
        output.mkdir(parents=True, exist_ok=True)
        with run_lock(output):
            result = self._run(output, resume, retry_failed, replay_uncertain)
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
        spec = {"format_version": 1, "easyattrib_version": "0.1.1", "python": platform.python_version(),
                "protocol": protocol, "protocol_id": digest(protocol),
                "method": implementation_identity(self.method), "model_implementation": implementation_identity(self.model),
                "engine_hashes": {p.name: file_hash(p) for p in sorted(Path(__file__).parent.glob("*.py"))},
                "dataset_provenance": self.dataset.provenance, "retries": self.retries}
        if self.model.redact(spec) != spec:
            raise ValueError('Active credential appears in method configuration; remove it before recording')
        fingerprint = digest(spec)
        if resume:
            existing = json.loads((output / "run.json").read_text(encoding="utf-8"))
            if existing["fingerprint"] != fingerprint:
                raise ValueError("Configuration, code, dataset, or model changed; use a new run directory")
            for name, expected in existing["evaluation_hashes"].items():
                if file_hash(output / name) != expected:
                    raise ValueError(f"Evaluation snapshot changed: {name}")
        else:
            # These are evaluation-only files. They are never passed to methods.
            atomic_json(output / "cases.json", snapshots["cases"])
            atomic_json(output / "labels.json", snapshots["labels"])
            spec.update(fingerprint=fingerprint, created_at=time.time(),
                        evaluation_hashes={n: file_hash(output/n) for n in ("cases.json", "labels.json")})
            atomic_json(output / "run.json", self.model.redact(spec))
        rows = read_jsonl(output / "predictions.jsonl", repair=True)
        known = {(r["repeat"], r["sample_id"]): r for r in rows}
        for repeat in range(self.repeats):
            for case in visible:
                key = repeat, case.id
                previous = known.get(key)
                if previous and (not retry_failed or previous["status"] in {"ok", "abstained"}):
                    continue
                case_seed = int(digest([self.seed, repeat, case.id])[:16], 16)
                ctx = CallContext(self.model, output / "calls.jsonl", f"repeat-{repeat}/{case.id}", case_seed,
                                  retries=self.retries, replay_uncertain=replay_uncertain)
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
                self._metrics(output, known)
        # Even random-only runs have a complete, empty call ledger.
        (output / "calls.jsonl").touch(exist_ok=True)
        self._metrics(output, known)
        from .results import Results
        return Results(output)

    def _metrics(self, output, known):
        metrics = [self.task.score(self.dataset.cases, self.dataset.labels,
                                  [r for (rep, _), r in known.items() if rep == repeat], self.dataset.actor_aliases)
                   for repeat in range(self.repeats)]
        spec = json.loads((output / "run.json").read_text(encoding="utf-8"))
        atomic_json(output / "metrics.json", {"format_version": 1, "protocol_id": spec["protocol_id"], "repeats": metrics})

