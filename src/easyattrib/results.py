"""Offline scoring, inspection and comparison; never calls a model."""

from __future__ import annotations
from typing import Any, Iterable
import csv
import json
from datetime import datetime, timezone
from uuid import uuid4
from pathlib import Path
from .task import SingleErrorTask, _score_repeats
from .storage import (
    run_lock,
    atomic_json,
    read_jsonl,
    file_hash,
    digest,
    _load_run,
    _load_dataset,
    _verify_snapshot,
)


class Results:
    def __init__(self, directory: str | Path) -> None:
        self.directory = Path(directory)
        self.run = _load_run(self.directory)
        self._metrics_cache: dict[str, Any] | None = None
        self._prediction_hash: str | None = None

    def predictions(self) -> list[dict[str, Any]]:
        latest = {}
        for row in read_jsonl(self.directory / "predictions.jsonl"):
            latest[row["repeat"], row["sample_id"]] = row
        return list(latest.values())

    def _cache_metrics(self, value: dict[str, Any]) -> dict[str, Any]:
        self._metrics_cache = value
        path = self.directory / "predictions.jsonl"
        self._prediction_hash = file_hash(path) if path.exists() else None
        return value

    def _current_metrics(self, *, force: bool = False) -> dict[str, Any]:
        _verify_snapshot(self.directory, self.run)
        path = self.directory / "predictions.jsonl"
        fingerprint = file_hash(path) if path.exists() else None
        if not force and self._metrics_cache is not None and fingerprint == self._prediction_hash:
            return self._metrics_cache
        dataset = _load_dataset(self.directory, self.run)
        protocol = self.run["protocol"]
        value = _score_repeats(
            dataset,
            SingleErrorTask.from_record(protocol["task"]),
            self.predictions(),
            protocol["repeats"],
            self.run["protocol_id"],
        )
        # Retain the pre-read fingerprint so a concurrent append invalidates this cache.
        self._metrics_cache, self._prediction_hash = value, fingerprint
        return value

    def rescore(self) -> dict[str, Any]:
        with run_lock(self.directory):
            value = self._current_metrics(force=True)
            atomic_json(self.directory / "metrics.json", value)
        from copy import deepcopy

        return deepcopy(value)

    def usage(self) -> dict[str, Any]:
        ledger = read_jsonl(self.directory / "calls.jsonl")
        completions = [r for r in ledger if r["state"] == "completed"]
        latest = {}
        for r in ledger:
            latest[r["call_id"]] = r
        token_keys = ("prompt_tokens", "completion_tokens", "total_tokens")
        value = {
            "api_attempts": sum(r["state"] == "started" for r in ledger),
            "completed_responses": len(completions),
            "uncertain_calls": sum(
                r["state"] == "started" or r.get("uncertain", False) for r in latest.values()
            ),
            "cost": 0.0 if not ledger else None,
            "elapsed_model_seconds": sum(
                r.get("elapsed_seconds", 0) for r in ledger if r["state"] != "started"
            ),
        }
        for key in token_keys:
            reported = [r["response"]["usage"].get(key) for r in completions]
            value[key] = (
                sum(reported) if all(isinstance(v, (int, float)) for v in reported) else None
            )
        if (
            completions
            and all(r["response"]["cost"] is not None for r in completions)
            and not value["uncertain_calls"]
        ):
            value["cost"] = sum(r["response"]["cost"] for r in completions)
        return value

    def table(self) -> list[dict[str, Any]]:
        metrics = self._current_metrics()["repeats"]
        rows = []
        for repeat, values in enumerate(metrics):
            rows.append(
                {
                    "dataset": self.run["protocol"]["dataset"],
                    "method": self.run["method"]["name"],
                    "method_id": digest(self.run["method"])[:16],
                    "method_version": self.run["method"]["version"],
                    "repeat": repeat,
                    "n": values["n"],
                    **{
                        k: values[k]
                        for k in (
                            "agent_accuracy",
                            "step_accuracy",
                            "joint_accuracy",
                            "valid_prediction_rate",
                            "step_mae",
                            "step_mae_n",
                            "step_within_1_accuracy",
                            "step_within_3_accuracy",
                            "step_within_5_accuracy",
                            "step_tolerance",
                            "step_within_k_accuracy",
                        )
                    },
                    "protocol_id": self.run["protocol_id"],
                }
            )
        return rows

    def inspect(self, sample_id: str, repeat: int = 0) -> dict[str, Any]:
        from .html_report import sample_records

        with run_lock(self.directory):
            for record in sample_records(self):
                if record["case"]["id"] == sample_id and record["prediction"]["repeat"] == repeat:
                    return record
        raise KeyError(sample_id)

    def save_html(self, path: str | Path, *, other: Results | str | Path | None = None) -> Path:
        """Export a self-contained offline error report, optionally against a baseline."""
        from .html_report import save_html

        return save_html(self, path, other=other)

    def save_report(self, path: str | Path) -> None:
        with run_lock(self.directory):
            self._save_report(path)

    def _save_report(self, path: str | Path) -> None:
        export(self.table(), path)

    def save_attempt_report(self) -> Path:
        with run_lock(self.directory):
            return self._save_attempt_report()

    def _save_attempt_report(self) -> Path:
        """A unique readable report for each successful run/resume invocation."""
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        path = self.directory / "reports" / f"{stamp}-{uuid4().hex[:8]}.md"
        self._save_report(path)  # Metrics first, including denominators and MAE coverage.
        expected = [
            (repeat, sid)
            for repeat in range(self.run["protocol"]["repeats"])
            for sid in self.run["protocol"]["sample_ids"]
        ]
        actual = {(row["repeat"], row["sample_id"]): row for row in self.predictions()}
        with path.open("a", encoding="utf-8") as stream:
            stream.write(
                "\nStep distances use original event order. MAE uses valid predictions only; "
                "MAE N reports its denominator. Accuracy and tolerance metrics use all samples.\n"
            )
            for repeat, sid in expected:
                row = actual.get(
                    (repeat, sid), {"sample_id": sid, "repeat": repeat, "status": "unfinished"}
                )
                # Indent JSON rather than interpreting model output as Markdown/HTML.
                stream.write(f"\n## Sample / repeat {repeat + 1}\n\n")
                stream.write(
                    "\n".join(
                        "    " + line
                        for line in json.dumps(row, ensure_ascii=False, indent=2).splitlines()
                    )
                    + "\n"
                )
        return path


def compare(
    results: Iterable[Results | str | Path], output: str | Path | None = None
) -> list[dict[str, Any]]:
    resolved = [r if isinstance(r, Results) else Results(r) for r in results]
    if not resolved or len({r.run["protocol_id"] for r in resolved}) != 1:
        raise ValueError(
            "Compare only identical protocols; group different datasets or settings separately"
        )
    rows = [row for r in resolved for row in r.table()]
    if output:
        export(rows, output)
    return rows


def export(rows: list[dict[str, Any]], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = list(rows[0])
    with path.open("w", encoding="utf-8", newline="") as f:
        if path.suffix.lower() == ".csv":
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(rows)
        elif path.suffix.lower() == ".md":

            def cell(value: Any) -> str:
                return str(value).replace("|", "\\|").replace("\n", " ")

            f.write("| " + " | ".join(keys) + " |\n| " + " | ".join("---" for _ in keys) + " |\n")
            for row in rows:
                f.write("| " + " | ".join(cell(row[k]) for k in keys) + " |\n")
        else:
            raise ValueError("Report extension must be .csv or .md")
