"""Offline comparisons with explicitly declared experimental variables."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .results import Results

from collections import Counter
from contextlib import ExitStack
from copy import deepcopy
from statistics import mean, stdev

from .storage import digest, run_lock


def evaluation_identity(run: dict[str, Any]) -> dict[str, Any]:
    """Return the evaluation settings that must match across compared runs."""
    protocol = run["protocol"]
    return {
        key: value
        for key, value in protocol.items()
        if key not in {"model", "seed", "repeats"}
    }


def _variable(record: dict[str, Any], path: str, *, remove: bool = False) -> Any:
    parts = path.split(".")
    current = record
    for part in parts[:-1]:
        if not isinstance(current, dict) or part not in current:
            raise ValueError(f"Unknown comparison variable: {path}")
        current = current[part]
    if not isinstance(current, dict) or parts[-1] not in current:
        raise ValueError(f"Unknown comparison variable: {path}")
    return current.pop(parts[-1]) if remove else current[parts[-1]]


def summarize(
    results: Iterable[Results | str | Path],
    *,
    varying: Iterable[str],
    output: str | Path | None = None,
) -> list[dict[str, Any]]:
    """Group conditions and summarize repeats; seed/repeats are replicate axes.

    Example: summarize(runs, varying=("model.model", "seed")). All undeclared
    settings, evaluation snapshots, method identity and engine hashes must match.
    Standard deviations use the sample estimator and are None for one repeat.
    """
    from .results import Results, export

    resolved = [r if isinstance(r, Results) else Results(r) for r in results]
    varying = tuple(varying)
    if not resolved or not varying or any(not isinstance(v, str) for v in varying):
        raise ValueError("Provide runs and explicit variable names")
    if len(set(varying)) != len(varying) or any(
        a != b and b.startswith(a + ".") for a in varying for b in varying
    ):
        raise ValueError("Comparison variables must be unique and non-overlapping")
    if any(
        v not in {"seed", "repeats", "model", "method"}
        and not v.startswith(("model.", "method."))
        for v in varying
    ):
        raise ValueError(
            "Only model, method, seed and repeats may vary; evaluation stays fixed"
        )
    directories = [r.directory.resolve() for r in resolved]
    if len(set(directories)) != len(directories):
        raise ValueError("A run cannot be counted twice")
    groups: dict[str, dict[str, Any]] = {}
    fixed_identity = None
    with ExitStack() as stack:
        for directory in sorted(directories):
            stack.enter_context(run_lock(directory))
        for result in resolved:
            record = {
                **deepcopy(result.run["protocol"]),
                "method": deepcopy(result.run["method"]),
                "engine_hashes": result.run["engine_hashes"],
                "retries": result.run["retries"],
                "model_implementation": result.run["model_implementation"],
            }
            # Model configuration is already in protocol; retain implementation
            # identity.
            record["model_implementation"] = {
                k: v
                for k, v in record["model_implementation"].items()
                if k in {"class", "version", "files"}
            }
            values = {v: _variable(record, v) for v in varying}
            for variable in varying:
                _variable(record, variable, remove=True)
            identity = digest(record)
            if fixed_identity is not None and fixed_identity != identity:
                raise ValueError(
                    "Undeclared settings, samples, scoring or implementation differ"
                )
            fixed_identity = identity
            conditions = {
                k: v for k, v in values.items() if k not in {"seed", "repeats"}
            }
            group = groups.setdefault(
                digest(conditions),
                {
                    "conditions": conditions,
                    "rows": [],
                    "seeds": [],
                    "runs": [],
                    "counts": Counter(),
                },
            )
            group["rows"].extend(result.table())
            group["seeds"].append(result.run["protocol"]["seed"])
            group["runs"].append(str(result.directory.resolve()))
            for metrics in result._current_metrics()["repeats"]:
                group["counts"].update(metrics["status_counts"])
    table = []
    for group in groups.values():
        counts = group["counts"]
        row = {
            **group["conditions"],
            "seeds": group["seeds"],
            "runs": group["runs"],
            "repeat_count": len(group["rows"]),
            "n_per_repeat": group["rows"][0]["n"],
            "successful": counts["ok"],
            "abstained": counts["abstained"],
            "unfinished": counts["unfinished"],
            "failed": sum(
                v
                for k, v in counts.items()
                if k not in {"ok", "abstained", "unfinished"}
            ),
            "status_counts": dict(counts),
        }
        for metric in (
            "agent_accuracy",
            "step_accuracy",
            "joint_accuracy",
            "valid_prediction_rate",
        ):
            scores = [r[metric] for r in group["rows"]]
            row[metric + "_mean"] = mean(scores)
            row[metric + "_std"] = stdev(scores) if len(scores) > 1 else None
        table.append(row)
    if output is not None:
        export(table, output)
    return table
