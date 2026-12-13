"""Offline scoring, inspection and comparison; never calls a model."""

from __future__ import annotations

import csv
import json
import os
import tempfile
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from .storage import (
    _load_dataset,
    _load_run,
    _verify_snapshot,
    atomic_json,
    digest,
    file_hash,
    read_jsonl,
    run_lock,
)
from .task import SingleErrorTask, _score_repeats


class Results:
    """Read, validate, rescore, and export the records of a saved run."""

    def __init__(self, directory: str | Path) -> None:
        """Open a saved run and validate its persisted format version."""
        self.directory = Path(directory)
        self.run = _load_run(self.directory)
        self._metrics_cache: dict[str, Any] | None = None
        self._prediction_hash: str | None = None

    def predictions(self) -> list[dict[str, Any]]:
        """Read the latest prediction for each repeat and sample."""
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
        if (
            not force
            and self._metrics_cache is not None
            and fingerprint == self._prediction_hash
        ):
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
        """Validate saved snapshots and recompute metrics without making model calls."""
        with run_lock(self.directory):
            value = self._current_metrics(force=True)
            atomic_json(self.directory / "metrics.json", value)
        from copy import deepcopy

        return deepcopy(value)

    def usage(self) -> dict[str, Any]:
        """Summarize recorded requests, tokens, costs, and uncertain completions."""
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
                r["state"] == "started" or r.get("uncertain", False)
                for r in latest.values()
            ),
            "cost": 0.0 if not ledger else None,
            "elapsed_model_seconds": sum(
                r.get("elapsed_seconds", 0) for r in ledger if r["state"] != "started"
            ),
        }
        for key in token_keys:
            reported = [r["response"]["usage"].get(key) for r in completions]
            value[key] = (
                sum(reported)
                if all(isinstance(v, (int, float)) for v in reported)
                else None
            )
        if (
            completions
            and all(r["response"]["cost"] is not None for r in completions)
            and not value["uncertain_calls"]
        ):
            value["cost"] = sum(r["response"]["cost"] for r in completions)
        return value

    def table(self) -> list[dict[str, Any]]:
        """Read metric rows and recompute them when predictions change."""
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
                    **{
                        f"falat_{key}": count
                        for key, count in values.get("falat_verification", {}).items()
                    },
                }
            )
        return rows

    def inspect(self, sample_id: str, repeat: int = 0) -> dict[str, Any]:
        """Join a sample's visible trace, label, predictions, and model calls."""
        from .html_report import sample_records

        with run_lock(self.directory):
            for record in sample_records(self):
                if (
                    record["case"]["id"] == sample_id
                    and record["prediction"]["repeat"] == repeat
                ):
                    return record
        raise KeyError(sample_id)

    def save_html(
        self,
        path: str | Path,
        *,
        other: Results | str | Path | None = None,
        errors_only: bool = False,
        limit: int | None = None,
        include_calls: bool = True,
    ) -> Path:
        """Export an offline HTML error report with optional baseline and filters."""
        from .html_report import save_html

        return save_html(
            self,
            path,
            other=other,
            errors_only=errors_only,
            limit=limit,
            include_calls=include_calls,
        )

    def save_report(self, path: str | Path) -> None:
        """Export the metric table as CSV, Markdown, or LaTeX."""
        with run_lock(self.directory):
            self._save_report(path)

    def _save_report(self, path: str | Path) -> None:
        export(self.table(), path)

    def save_attempt_report(self) -> Path:
        """Write a uniquely named report with metrics and sample predictions."""
        with run_lock(self.directory):
            return self._save_attempt_report()

    def _save_attempt_report(self) -> Path:
        """A unique readable report for each successful run/resume invocation."""
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S.%fZ")
        path = self.directory / "reports" / f"{stamp}-{uuid4().hex[:8]}.md"
        self._save_report(
            path
        )  # Metrics first, including denominators and MAE coverage.
        expected = [
            (repeat, sid)
            for repeat in range(self.run["protocol"]["repeats"])
            for sid in self.run["protocol"]["sample_ids"]
        ]
        actual = {(row["repeat"], row["sample_id"]): row for row in self.predictions()}
        with path.open("a", encoding="utf-8") as stream:
            stream.write(
                "\nStep distances use original event order. MAE uses valid "
                "predictions only; MAE N reports its denominator. Accuracy "
                "and tolerance metrics use all samples.\n"
            )
            for repeat, sid in expected:
                row = actual.get(
                    (repeat, sid),
                    {"sample_id": sid, "repeat": repeat, "status": "unfinished"},
                )
                # Indent JSON rather than interpreting model output as Markdown/HTML.
                stream.write(f"\n## Sample / repeat {repeat + 1}\n\n")
                stream.write(
                    "\n".join(
                        "    " + line
                        for line in json.dumps(
                            row, ensure_ascii=False, indent=2
                        ).splitlines()
                    )
                    + "\n"
                )
        return path


def compare(
    results: Iterable[Results | str | Path], output: str | Path | None = None
) -> list[dict[str, Any]]:
    """Build comparable result rows and optionally export the comparison."""
    resolved = [r if isinstance(r, Results) else Results(r) for r in results]
    if not resolved or len({r.run["protocol_id"] for r in resolved}) != 1:
        raise ValueError(
            "Compare only identical protocols; group different datasets or "
            "settings separately"
        )
    rows = [row for r in resolved for row in r.table()]
    if output:
        export(rows, output)
    return rows


def _latex_escape(value: Any) -> str:
    text = str(value).replace("\n", " ")
    for old, new in (
        ("\\", r"\textbackslash{}"),
        ("&", r"\&"),
        ("%", r"\%"),
        ("$", r"\$"),
        ("#", r"\#"),
        ("_", r"\_"),
        ("{", r"\{"),
        ("}", r"\}"),
        ("~", r"\textasciitilde{}"),
        ("^", r"\textasciicircum{}"),
    ):
        text = text.replace(old, new)
    return text


def _render_latex(rows: list[dict[str, Any]]) -> str:
    keys = list(dict.fromkeys(key for row in rows for key in row))
    if {"agent_accuracy_mean", "step_accuracy_mean", "joint_accuracy_mean"} <= set(
        keys
    ):
        reserved = {
            "seeds",
            "runs",
            "repeat_count",
            "n_per_repeat",
            "successful",
            "abstained",
            "unfinished",
            "failed",
            "status_counts",
            "agent_accuracy_mean",
            "agent_accuracy_std",
            "step_accuracy_mean",
            "step_accuracy_std",
            "joint_accuracy_mean",
            "joint_accuracy_std",
            "valid_prediction_rate_mean",
            "valid_prediction_rate_std",
        }
        conds = [k for k in keys if k not in reserved]
        headers = [
            *(_latex_escape(k) for k in conds),
            "Repeats",
            "N",
            r"Agent (\%)",
            r"Step (\%)",
            r"Joint (\%)",
            r"Valid (\%)",
        ]
        align = "l" * len(conds) + "rrrrrr"
        body = []
        for row in rows:

            def fmt_stat(metric: str, item: dict[str, Any] = row) -> str:
                avg = item[metric + "_mean"] * 100
                std = item[metric + "_std"]
                if std is None:
                    return f"{avg:.1f}"
                return f"${avg:.1f} \\pm {std * 100:.1f}$"

            body.append(
                " & ".join(
                    [
                        *(_latex_escape(row.get(k, "")) for k in conds),
                        str(row["repeat_count"]),
                        str(row["n_per_repeat"]),
                        fmt_stat("agent_accuracy"),
                        fmt_stat("step_accuracy"),
                        fmt_stat("joint_accuracy"),
                        fmt_stat("valid_prediction_rate"),
                    ]
                )
                + r" \\"
            )
    elif {
        "dataset",
        "method",
        "agent_accuracy",
        "step_accuracy",
        "joint_accuracy",
    } <= set(keys):
        headers = [
            "Dataset",
            "Method",
            "Repeat",
            "N",
            r"Agent (\%)",
            r"Step (\%)",
            r"Joint (\%)",
            r"Valid (\%)",
            "Step MAE",
        ]
        align = "llrrrrrrr"
        body = []
        for row in rows:
            mae = row.get("step_mae")
            body.append(
                " & ".join(
                    [
                        _latex_escape(row["dataset"]),
                        _latex_escape(row["method"]),
                        str(int(row["repeat"]) + 1),
                        str(row["n"]),
                        f"{row['agent_accuracy'] * 100:.1f}",
                        f"{row['step_accuracy'] * 100:.1f}",
                        f"{row['joint_accuracy'] * 100:.1f}",
                        f"{row['valid_prediction_rate'] * 100:.1f}",
                        "N/A" if mae is None else f"{mae:.2f}",
                    ]
                )
                + r" \\"
            )
    else:
        headers = [_latex_escape(k) for k in keys]
        align = "l" * len(keys)
        body = [
            " & ".join(_latex_escape(row.get(k, "")) for k in keys) + r" \\"
            for row in rows
        ]
    lines = [
        "% Requires \\usepackage{booktabs}",
        f"\\begin{{tabular}}{{{align}}}",
        r"\toprule",
        " & ".join(headers) + r" \\",
        r"\midrule",
        *body,
        r"\bottomrule",
        r"\end{tabular}",
        "",
    ]
    return "\n".join(lines)


def export(rows: list[dict[str, Any]], path: str | Path) -> None:
    """Write result rows as CSV, Markdown, or LaTeX according to the file extension."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix not in {".csv", ".md", ".tex"}:
        raise ValueError("Report extension must be .csv, .md or .tex")
    if not rows:
        raise ValueError("Report rows must not be empty")
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = list(dict.fromkeys(key for row in rows for key in row))
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=path.parent, delete=False
        ) as f:
            temporary = Path(f.name)
            if suffix == ".csv":
                writer = csv.DictWriter(f, fieldnames=keys)
                writer.writeheader()
                writer.writerows(rows)
            elif suffix == ".md":

                def cell(value: Any) -> str:
                    return str(value).replace("|", "\\|").replace("\n", " ")

                f.write(
                    "| "
                    + " | ".join(keys)
                    + " |\n| "
                    + " | ".join("---" for _ in keys)
                    + " |\n"
                )
                for row in rows:
                    f.write(
                        "| " + " | ".join(cell(row.get(k, "")) for k in keys) + " |\n"
                    )
            elif suffix == ".tex":
                f.write(_render_latex(rows))
            else:
                raise ValueError("Report extension must be .csv, .md or .tex")
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
