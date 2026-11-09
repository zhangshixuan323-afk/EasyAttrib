"""Read-only progress and declarative reconstruction; never deserialize executable objects."""

from collections import Counter
from dataclasses import asdict
import json
from pathlib import Path
from .storage import run_lock, _load_run, _load_dataset


def ledger_snapshot(path):
    """Ignore only an incomplete final line; never modify an active writer's ledger."""
    path = Path(path)
    if not path.exists():
        return [], False
    lines = path.read_bytes().splitlines(keepends=True)
    rows = []
    for i, line in enumerate(lines):
        if i == len(lines) - 1 and not line.endswith(b"\n"):
            return rows, True
        rows.append(json.loads(line))
    return rows, False


def status(output):
    output = Path(output)
    if not (output / "run.json").exists():
        return {"state": "not_started", "output": str(output)}
    spec = _load_run(output)
    running = False
    if (output / ".lock").exists():
        try:
            with run_lock(output):
                pass
        except RuntimeError:
            running = True
    predictions, partial_predictions = ledger_snapshot(output / "predictions.jsonl")
    calls, partial_calls = ledger_snapshot(output / "calls.jsonl")
    latest = {(p["repeat"], p["sample_id"]): p for p in predictions}
    states = Counter(p["status"] for p in latest.values())
    total = len(spec["protocol"]["sample_ids"]) * spec["protocol"]["repeats"]
    call_states = {c["call_id"]: c for c in calls}
    unconfirmed = sum(
        c["state"] == "started" or c.get("uncertain", False) for c in call_states.values()
    )
    failed = sum(v for k, v in states.items() if k not in {"ok", "abstained"})
    partial = partial_calls or partial_predictions
    state = (
        "running"
        if running
        else "needs_attention"
        if failed or unconfirmed or partial
        else "completed"
        if len(latest) == total
        else "interrupted"
    )
    timestamps = [0]
    for path in output.glob("*.json*"):
        try:
            timestamps.append(path.stat().st_mtime)
        except FileNotFoundError:
            pass  # Atomic writer renamed its temporary file while we inspected.
    return {
        "state": state,
        "output": str(output),
        "total_samples": total,
        "progress_percent": round(100 * len(latest) / total, 2) if total else 100.0,
        "recorded_samples": len(latest),
        "successful_samples": states["ok"],
        "abstained_samples": states["abstained"],
        "failed_samples": failed,
        "pending_samples": total - len(latest),
        "status_counts": dict(states),
        "completed_responses": sum(c["state"] == "completed" for c in calls),
        "unconfirmed_requests": unconfirmed,
        "partial_record": partial,
        "last_updated": max(timestamps),
    }


def method_recipe(method):
    from .methods import _builtin_name

    name = _builtin_name(method)
    if name is not None:
        return {"builtin": name, "parameters": asdict(method)}
    return getattr(method, "_easyattrib_loader", None)


def saved_dataset(output):
    from .storage import _load_dataset

    return _load_dataset(output)


def restore(output, *, method=None, model=None):
    from .experiment import Experiment
    from .task import SingleErrorTask
    from .methods import _method_class
    from .configuration import configure_method
    from .development import load_method
    from .models import MockModel, ScriptedModel, OpenAICompatibleModel

    output = Path(output)
    spec = _load_run(output)
    dataset = _load_dataset(output, spec)
    recipe = spec.get("reconstruction", {})
    if method is None:
        m = recipe.get("method")
        if not m:
            raise ValueError("No method reconstruction recipe; supply resume(method=your_method)")
        if "builtin" in m:
            method = _method_class(m["builtin"])(**m["parameters"])
        elif "configured" in m:
            method = configure_method(m["configured"], base_dir=m["base_dir"])
        else:
            method = load_method(m["entry"], parameters=m["parameters"], base_dir=m["base_dir"])
    if model is None:
        m = dict(spec["protocol"]["model"])
        transport = m.pop("transport", None)
        if transport == "mock-v1":
            model = MockModel()
        elif transport == "scripted-v1":
            model = ScriptedModel(m["responses"])
            calls, _ = ledger_snapshot(output / "calls.jsonl")
            model.index = sum(c["state"] == "completed" for c in calls)
        elif transport == "openai-compatible-chat-v1":
            model = OpenAICompatibleModel(**m)
        else:
            raise ValueError("Custom transport requires resume(model=your_model)")
    p = spec["protocol"]
    experiment = Experiment(
        dataset,
        method,
        model,
        task=SingleErrorTask.from_record(p["task"]),
        seed=p["seed"],
        repeats=p["repeats"],
        retries=spec["retries"],
    )
    from .run_description import RunDescription

    return RunDescription.from_record(spec).bind(experiment, output)
